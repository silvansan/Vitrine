"""Telegram bot: check the token, and link an organization's chat without typing ids.

Linking: /manage/organization/ shows a link t.me/<bot>?start=<code> (private chat) or
?startgroup=<code> (a group). Opening it sends "/start <code>" to the bot. The server
then reads the bot's updates (getUpdates, no webhook needed), finds the code, and saves
that chat for the organization the code was made for. Codes live 15 minutes in the cache.

Guests link their own private chat the same way from their page (new_person_link_code): the
bot then sends them sign-in links when they forget their password or PIN, and short notices.
"""
import json
import re
import secrets
import urllib.error
import urllib.parse
import urllib.request

from django.core.cache import cache

from . import config

CODE_TTL = 15 * 60
START_RE = re.compile(r"^/start(?:@\w+)?\s+([A-Za-z0-9_-]{6,64})\s*$")


class TelegramError(Exception):
    def __init__(self, message, parameters=None):
        super().__init__(message)
        self.parameters = parameters or {}


def api(method, token=None, files=None, **params):
    """Call the Bot API. files={"photo": (filename, bytes)} sends multipart (a photo upload)."""
    token = token or config.telegram_token()
    if not token:
        raise TelegramError("No bot token: add it under Settings.")
    url = f"https://api.telegram.org/bot{token}/{method}"
    fields = {k: json.dumps(v) if isinstance(v, (list, dict)) else str(v) for k, v in params.items()}
    if files:
        data, content_type = _multipart(fields, files)
        request = urllib.request.Request(url, data=data, headers={"Content-Type": content_type})
    else:
        request = urllib.request.Request(url, data=urllib.parse.urlencode(fields).encode())
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            body = json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as exc:
        try:
            body = json.loads(exc.read() or b"{}")
        except ValueError:
            raise TelegramError(f"Telegram answered {exc.code}") from exc
    except urllib.error.URLError as exc:
        raise TelegramError(f"Can't reach Telegram: {exc.reason}") from exc
    if not body.get("ok"):
        raise TelegramError(body.get("description", "Telegram refused the request"), body.get("parameters"))
    return body.get("result")


def _multipart(fields, files):
    boundary = "vitrine" + secrets.token_hex(12)
    out = []
    for name, value in fields.items():
        out.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode())
    for name, (filename, content) in files.items():
        out.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"; filename="{filename}"\r\n'
            f"Content-Type: application/octet-stream\r\n\r\n".encode() + content + b"\r\n"
        )
    out.append(f"--{boundary}--\r\n".encode())
    return b"".join(out), f"multipart/form-data; boundary={boundary}"


def bot_info(token=None, fresh=False):
    """{'username', 'name'} of the bot, cached for 10 minutes. Raises TelegramError."""
    token = token or config.telegram_token()
    key = "vitrine:tg:me:" + token[-12:]
    info = None if fresh else cache.get(key)
    if info is None:
        try:
            me = api("getMe", token=token)
        except TelegramError as exc:
            cache.set(key, {"error": str(exc)}, 60)  # don't make every page wait on a down Telegram
            raise
        info = {"username": me.get("username", ""), "name": me.get("first_name", "")}
        cache.set(key, info, 600)
    if "error" in info:
        raise TelegramError(info["error"])
    return info


def send(chat_id, text):
    """Send a message; returns the chat id actually used (groups move when they become supergroups)."""
    try:
        api("sendMessage", chat_id=chat_id, text=text, disable_web_page_preview="true")
        return str(chat_id)
    except TelegramError as exc:
        new_id = exc.parameters.get("migrate_to_chat_id")
        if not new_id:
            raise
        api("sendMessage", chat_id=new_id, text=text, disable_web_page_preview="true")
        return str(new_id)


def new_link_code(org, target=None):
    """A /start code for an organization's chat (target: "p<id>" for a guest's own chat instead)."""
    code = secrets.token_urlsafe(9).replace("-", "x").replace("_", "y")
    cache.set(_code_key(code), target or org.pk, CODE_TTL)
    pending = [c for c in (cache.get("vitrine:tg:pending") or []) if cache.get(_code_key(c))]
    cache.set("vitrine:tg:pending", (pending + [code])[-50:], CODE_TTL)
    return code


def new_person_link_code(person):
    return new_link_code(None, target=f"p{person.pk}")


def _link_person(code, target, chat):
    """A guest pressed Start in their private chat with the bot."""
    from .models import Person

    person = Person.objects.filter(pk=int(target[1:])).first() if target[1:].isdigit() else None
    if person is None:
        return None
    if chat.get("type") != "private":
        try:
            send(chat["id"], "Connect Vitrine in your own private chat with the bot, not in a group.")
        except TelegramError:
            pass
        return None
    title = _chat_title(chat)
    try:
        send(chat["id"], f"✅ Hi {person.name}! Vitrine will send you messages here: sign-in links if you forget "
                         "your password or PIN, and news about your events. Disconnect on your page any time.")
    except TelegramError:
        pass
    person.telegram_chat = str(chat["id"])
    person.telegram_name = title[:120]
    person.save(update_fields=["telegram_chat", "telegram_name"])
    return {"chat_id": person.telegram_chat, "title": title}


def send_to_person(person, text):
    """A message to a guest's own chat, if they connected one. Returns True when it was sent."""
    if not (person.telegram_chat and config.telegram_token()):
        return False
    try:
        send(person.telegram_chat, text)
        return True
    except TelegramError as exc:
        import logging

        logging.getLogger(__name__).warning("telegram message to person %s failed: %s", person.pk, exc)
        return False


def _code_key(code):
    return "vitrine:tg:code:" + code


def _chat_title(chat):
    if chat.get("title"):
        return chat["title"]
    name = " ".join(x for x in (chat.get("first_name"), chat.get("last_name")) if x)
    if chat.get("username"):
        name = f"{name} (@{chat['username']})" if name else "@" + chat["username"]
    return name or str(chat.get("id"))


def check_links():
    """Read the bot's new messages and button presses (see process_updates); returns the codes linked now."""
    return process_updates().get("linked", {})


def process_updates():
    """Handle everything the bot received since last time, once (a lock keeps two processes apart):
    - "/start <code>" from a chat that is being linked (Organization → Connect Telegram);
    - presses on the buttons under upload alerts, screen requests and join requests.
    """
    if not cache.add("vitrine:tg:lock", 1, 30):
        return {}
    try:
        return _process_updates()
    finally:
        cache.delete("vitrine:tg:lock")


def _process_updates():
    from .models import Organization

    pending = set(cache.get("vitrine:tg:pending") or [])
    updates = api("getUpdates", timeout=0, allowed_updates=["message", "callback_query"])
    linked = {}
    last = None
    for update in updates:
        last = update.get("update_id", last)
        if update.get("callback_query"):
            try:
                handle_button(update["callback_query"])
            except Exception:  # one bad press must not block the others
                import logging

                logging.getLogger(__name__).exception("telegram button")
            continue
        message = update.get("message") or {}
        match = START_RE.match(message.get("text") or "")
        if not match or match.group(1) not in pending:
            continue
        code = match.group(1)
        org_id = cache.get(_code_key(code))
        chat = message.get("chat") or {}
        if isinstance(org_id, str) and org_id.startswith("p"):
            done = _link_person(code, org_id, chat)
            if done:
                cache.delete(_code_key(code))
                cache.set("vitrine:tg:done:" + code, done, CODE_TTL)
                linked[code] = done
            continue
        org = Organization.objects.filter(pk=org_id).first() if org_id else None
        if org is None:
            continue
        title = _chat_title(chat)
        try:
            chat_id = send(chat["id"], f"✅ Vitrine alerts for {org.name} will arrive in this chat.")
        except TelegramError:
            chat_id = str(chat["id"])
        org.notify_telegram_chat = chat_id
        org.notify_telegram_title = title[:120]
        org.save(update_fields=["notify_telegram_chat", "notify_telegram_title"])
        cache.delete(_code_key(code))
        cache.set("vitrine:tg:done:" + code, {"chat_id": chat_id, "title": title}, CODE_TTL)
        linked[code] = {"chat_id": chat_id, "title": title}
    if last is not None:
        api("getUpdates", offset=last + 1, timeout=0)  # mark them read
    return {"linked": linked}


# ---------- uploads with Approve / Reject buttons ----------

def approval_buttons(asset):
    from . import alerts

    return {"inline_keyboard": [[
        {"text": "✅ Approve", "callback_data": f"a:{asset.pk}"},
        {"text": "❌ Reject", "callback_data": f"r:{asset.pk}"},
        {"text": "Open", "url": alerts.manage_url(f"/manage/asset/{asset.pk}/")},
    ]]}


def upload_caption(asset):
    parts = [f"📥 {asset.owner_name}: {asset.original_name}"]
    details = [asset.get_kind_display() if hasattr(asset, "get_kind_display") else asset.kind]
    if asset.duration_ms:
        seconds = asset.duration_ms // 1000
        details.append(f"{seconds // 60}:{seconds % 60:02d}")
    if asset.service_id:
        details.append(f"for {asset.service.name}")
    parts.append(" · ".join(str(d) for d in details if d))
    parts.append("Waiting for approval.")
    return "\n".join(parts)[:1000]


def remember(kind, object_id, chat_id, sent, text, photo=False):
    """Keep a message with buttons, to update it when answered elsewhere (see resolve)."""
    from .models import TelegramMessage

    try:
        TelegramMessage.objects.create(kind=kind, object_id=object_id, chat_id=str(chat_id),
                                       message_id=int(sent["message_id"]), text=text, photo=photo)
    except (KeyError, TypeError, ValueError):
        pass
    return sent


def resolve(kind, object_ids, outcome, chat_id=None, message_id=None):
    """The thing was answered: put the outcome under the message(s) and take the buttons away.
    chat_id/message_id: a message already edited by its own button (only marked here)."""
    from .models import TelegramMessage

    found = TelegramMessage.objects.filter(kind=kind, object_id__in=list(object_ids), resolved=False)
    for msg in found:
        if not (chat_id is not None and str(msg.chat_id) == str(chat_id) and msg.message_id == message_id):
            field = "caption" if msg.photo else "text"
            try:
                api("editMessageCaption" if msg.photo else "editMessageText", chat_id=msg.chat_id,
                    message_id=msg.message_id, reply_markup={"inline_keyboard": []},
                    **{field: f"{msg.text}\n{outcome}"[:1000]})
            except TelegramError:
                pass  # deleted in Telegram, or too old to edit
        msg.resolved = True
        msg.save(update_fields=["resolved"])


def send_upload(chat_id, asset):
    """One upload as a photo (or text) with Approve / Reject / Open buttons."""
    markup = approval_buttons(asset)
    caption = upload_caption(asset)
    thumb = None
    try:
        if asset.thumb:
            with asset.thumb.open("rb") as f:
                thumb = f.read()
    except OSError:
        thumb = None
    base = caption.replace("Waiting for approval.", "").rstrip()
    if thumb:
        sent = api("sendPhoto", chat_id=chat_id, caption=caption, reply_markup=markup,
                   files={"photo": ("thumb.jpg", thumb)})
        return remember("upload", asset.pk, chat_id, sent, base, photo=True)
    sent = api("sendMessage", chat_id=chat_id, text=caption, reply_markup=markup)
    return remember("upload", asset.pk, chat_id, sent, base)


def send_control_request(chat_id, guest, text):
    """A guest asks for control of the screen: Allow / Refuse buttons (answered on the vMix PC)."""
    set_id = guest.get_set().pk
    markup = {"inline_keyboard": [[
        {"text": "✅ Allow", "callback_data": f"ca:{set_id}"},
        {"text": "❌ Refuse", "callback_data": f"cr:{set_id}"},
    ]]}
    sent = api("sendMessage", chat_id=chat_id, text=text[:1000], reply_markup=markup)
    return remember("control", set_id, chat_id, sent, text[:1000])


def handle_control_button(press, action, set_id, chat_id, who, message):
    from . import relay
    from .models import MediaSet

    media_set = MediaSet.objects.select_related("service__location__organization", "service__location__agent").filter(
        pk=int(set_id) if set_id.isdigit() else 0
    ).first()
    location = media_set.service.location if media_set and media_set.service_id else None
    if location is None or location.organization is None:
        api("answerCallbackQuery", callback_query_id=press["id"], text="That request doesn't exist any more.")
        return
    if str(location.organization.notify_telegram_chat) != chat_id:
        api("answerCallbackQuery", callback_query_id=press["id"], text="Not allowed from this chat.", show_alert="true")
        return
    allow = action == "ca"
    result = {"ok": False, "error": "This location has no vMix PC."}
    if location.agent_id:
        result = relay.send_command(location.agent, {"action": "desk_control", "set_id": media_set.pk, "on": allow,
                                                     "by": f"{who} in Telegram"})
    if result.get("ok"):
        outcome = f"✅ Allowed by {who}" if allow else f"❌ Refused by {who}"
        done = True
    else:
        error = result.get("error") or "the vMix PC didn't answer"
        if "unknown" in error.lower() or "no control" in error.lower():
            error = "update the Vitrine agent on the vMix PC to answer from Telegram"
        outcome = f"⚠️ Couldn't {'allow' if allow else 'refuse'}: {error}"
        done = "already has control" in error
    api("answerCallbackQuery", callback_query_id=press["id"], text=outcome[:190])
    if not done and not result.get("ok"):
        return  # keep the buttons: they can try again
    text = (message.get("text") or "").rstrip()
    try:
        api("editMessageText", chat_id=chat_id, message_id=message.get("message_id"),
            reply_markup={"inline_keyboard": []}, text=f"{text}\n{outcome}"[:1000])
    except TelegramError:
        pass
    # Other messages about the same request (asked twice): answered too.
    resolve("control", [media_set.pk], outcome, chat_id=chat_id, message_id=message.get("message_id"))


def send_join_request(chat_id, join, text):
    """A staff account asks to join an organization: Approve / Deny buttons (superusers' chats only)."""
    from . import alerts

    markup = {"inline_keyboard": [[
        {"text": "✅ Approve", "callback_data": f"ja:{join.pk}"},
        {"text": "❌ Deny", "callback_data": f"jd:{join.pk}"},
        {"text": "Open", "url": alerts.manage_url("/manage/team/")},
    ]]}
    sent = api("sendMessage", chat_id=chat_id, text=text[:1000], reply_markup=markup)
    return remember("join", join.pk, chat_id, sent, text[:1000])


def handle_join_button(press, action, pk, chat_id, who, message):
    from . import alerts
    from .models import JoinRequest

    join = JoinRequest.objects.select_related("organization", "user").filter(pk=int(pk) if pk.isdigit() else 0).first()
    if join is None:
        api("answerCallbackQuery", callback_query_id=press["id"], text="That request doesn't exist any more.")
        return
    if chat_id not in alerts.superuser_chats():
        api("answerCallbackQuery", callback_query_id=press["id"], text="Not allowed from this chat.", show_alert="true")
        return
    join.decide(action == "ja", f"{who} in Telegram")
    outcome = join.outcome()
    api("answerCallbackQuery", callback_query_id=press["id"], text=outcome[:190])
    text = (message.get("text") or "").rstrip()
    try:
        api("editMessageText", chat_id=chat_id, message_id=message.get("message_id"),
            reply_markup={"inline_keyboard": []}, text=f"{text}\n{outcome}"[:1000])
    except TelegramError:
        pass
    resolve("join", [join.pk], outcome, chat_id=chat_id, message_id=message.get("message_id"))


def handle_button(press):
    """A press on Approve / Reject (uploads), Allow / Refuse (control requests) or Approve / Deny (join requests).
    Uploads and screen requests count only from the organization's own linked chat, join requests
    only from a chat of an organization with a superuser on its staff."""
    from .models import MediaAsset

    data = press.get("data") or ""
    message = press.get("message") or {}
    chat_id = str((message.get("chat") or {}).get("id", ""))
    who = (press.get("from") or {}).get("first_name") or "someone"
    action, _, pk = data.partition(":")
    if action in ("ca", "cr"):
        handle_control_button(press, action, pk, chat_id, who, message)
        return
    if action in ("ja", "jd"):
        handle_join_button(press, action, pk, chat_id, who, message)
        return
    asset = MediaAsset.all_objects.filter(pk=int(pk) if pk.isdigit() else 0).select_related("organization").first()
    if action not in ("a", "r") or asset is None or asset.organization is None:
        api("answerCallbackQuery", callback_query_id=press["id"], text="This file doesn't exist any more.")
        return
    if str(asset.organization.notify_telegram_chat) != chat_id:
        api("answerCallbackQuery", callback_query_id=press["id"], text="Not allowed from this chat.", show_alert="true")
        return
    if asset.deleted_at:
        result = "🗑 It was deleted meanwhile."
    else:
        asset.approval = MediaAsset.APPROVAL_APPROVED if action == "a" else MediaAsset.APPROVAL_REJECTED
        asset.save(update_fields=["approval"])
        result = f"✅ Approved by {who}" if action == "a" else f"❌ Rejected by {who}"
    api("answerCallbackQuery", callback_query_id=press["id"], text=result)
    caption = (message.get("caption") or message.get("text") or "").replace("Waiting for approval.", "").rstrip()
    edit = "editMessageCaption" if message.get("photo") else "editMessageText"
    field = "caption" if message.get("photo") else "text"
    try:
        api(edit, chat_id=chat_id, message_id=message.get("message_id"), reply_markup={"inline_keyboard": []},
            **{field: f"{caption}\n{result}"[:1000]})
    except TelegramError:
        pass
    resolve("upload", [asset.pk], result, chat_id=chat_id, message_id=message.get("message_id"))


try:
    from celery import shared_task
except ImportError:  # pragma: no cover
    shared_task = None

if shared_task:
    @shared_task
    def resolve_later(kind, object_ids, outcome):
        """resolve() from a web page, without making it wait for Telegram."""
        if config.telegram_token():
            resolve(kind, object_ids, outcome)

    @shared_task
    def tell_person(person_id, text):
        """A short notice to a guest's own Telegram chat, without making a page wait."""
        from .models import Person

        person = Person.objects.filter(pk=person_id).first()
        if person is not None:
            send_to_person(person, text)

    @shared_task
    def poll_updates():
        """Every few seconds (scheduler): pick up button presses without a public webhook."""
        if not config.telegram_token():
            return
        try:
            process_updates()
        except TelegramError:
            pass


def link_status(code):
    """None (still waiting), or {"chat_id", "title"} once the chat is linked."""
    done = cache.get("vitrine:tg:done:" + code)
    if done:
        return done
    if not cache.get(_code_key(code)):
        return {"expired": True}
    return check_links().get(code)
