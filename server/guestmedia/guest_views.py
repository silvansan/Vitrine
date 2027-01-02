"""The page a guest opens from their link: My set, Upload, Library."""
import json

from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import F, Q
from django.http import Http404, HttpResponseRedirect, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from . import config as vitrine_config
from . import i18n, pins
from .files import serve_field
from .models import Favorite, Guest, Marker, MediaAsset, MediaSet, Person, PersonAlias, SetItem

# Files a guest's library lists at most: this many of the organization's own, and as many shared ones.
LIBRARY_LIMIT = 400


def load_person(token, request=None, check_pin=True):
    """The person behind a link. With a request, also checks this device entered the PIN (pins.PinRequired)."""
    person = Person.objects.prefetch_related("organizations").filter(token=token).first()
    if person is None:
        alias = PersonAlias.objects.select_related("person").filter(token=token).first()
        if alias is None:
            raise Http404("This link doesn't work (any more). Ask the production team for a new one.")
        person = alias.person
    if person.is_expired:
        raise Http404("This link has expired")
    if request is not None and check_pin:
        pins.require(request, person)
    return person


def load_guest(request, token, required=True, check_pin=True):
    """The person's participation in the event the page is about (?e=<event id>, else the current one)."""
    person = load_person(token, request, check_pin)
    event_id = request.GET.get("e", "")
    guest = None
    if event_id.isdigit():
        guest = person.guests.select_related("service", "service__location__organization", "person").filter(service_id=int(event_id)).first()
    if guest is None:
        guest = person.current_participation()
    if guest is None and required:
        raise Http404("You aren't in an event yet. The production team will add you.")
    return person, guest


def event_org(guest):
    """The organization whose library the person picks from on this event."""
    return guest.service.organization or guest.person.organization


def read_json(request):
    try:
        return json.loads(request.body or b"{}")
    except json.JSONDecodeError:
        return {}


def event_label(event, lang="en"):
    where = f" · {event.location.name}" if event.location_id else ""
    return f"{event.name} · {i18n.when(event, lang)}{where}"


def lang_context(request, person):
    """What every guest template needs for its language."""
    lang = i18n.language_for(request, person)
    return {"lang": lang, "languages": i18n.LANGUAGES, "chosen_language": getattr(person, "language", "")}


def asset_for_guest(asset, guest):
    person = guest.person
    lang = getattr(guest, "_lang", "en")
    if asset.uploaded_by_id == person.id:
        when = i18n.t(lang, "Your upload")
        group = "mine"
    elif asset.organization_id and asset.organization_id != getattr(event_org(guest), "pk", None):
        when = i18n.t(lang, "Shared by {name}", name=asset.organization.name)
        group = "shared"
    elif asset.service_id == guest.service_id:
        when = i18n.t(lang, "This event")
        group = "today"
    else:
        when = i18n.t(lang, "From {name}", name=asset.service.name) if asset.service else i18n.t(lang, "From the library")
        group = "earlier"
    q = f"?e={guest.service_id}"
    favs = getattr(guest, "_fav_ids", None)
    if favs is None:
        favs = guest._fav_ids = set(Favorite.objects.filter(person=person).values_list("asset_id", flat=True))
    return {
        "id": asset.pk,
        "fav": asset.pk in favs,
        "kind": asset.kind or "processing",
        "owner": asset.owner_name,
        "name": asset.original_name,
        "status": asset.status,
        "approval": asset.approval,
        "private": asset.private,
        "mine": asset.uploaded_by_id == person.id,
        "duration_ms": asset.duration_ms,
        "thumb": f"/g/{person.token}/thumb/{asset.pk}{q}&v={asset.thumb_version}" if asset.thumb else "",
        "file": f"/g/{person.token}/file/{asset.pk}{q}" if asset.processed and asset.status == MediaAsset.STATUS_READY else "",
        "when": when,
        "group": group,
        "markers": [
            {"id": m.pk, "label": m.label, "t_ms": m.t_ms, "mine": m.created_by == person.name}
            for m in asset.markers.all()
        ],
    }


@require_http_methods(["GET", "POST"])
def page(request, token):
    person = load_person(token)
    if not pins.is_authorized(request, person):
        return pin_page(request, person)
    person, guest = load_guest(request, token, required=False)
    lc = lang_context(request, person)
    lang = lc["lang"]
    if guest is None:
        return render(request, "guestmedia/guest_waiting.html", {"person": person, **lc}, status=200)
    return render(
        request,
        "guestmedia/guest.html",
        {
            "guest": guest,
            "person": person,
            "service": guest.service,
            "event_label": event_label(guest.service, lang),
            "events": [
                {"id": g.service_id, "label": event_label(g.service, lang), "current": g.pk == guest.pk}
                for g in person.upcoming_participations()
            ] + ([] if any(g.pk == guest.pk for g in person.upcoming_participations())
                 else [{"id": guest.service_id, "label": event_label(guest.service, lang), "current": True}]),
            "max_upload_mb": vitrine_config.max_upload_mb(),
            "on_device": pins.device_for(request, person) is not None,
            **lc,
        },
    )


def pin_page(request, person):
    """Ask for the PIN; on success remember this device and show the page."""
    error = ""
    choosing = not person.has_pin and not person.has_account
    if request.method == "POST":
        if choosing:
            ok, error = pins.choose_pin(request, person, request.POST.get("pin", ""), request.POST.get("pin2", ""))
        else:
            ok, error = pins.check_pin(request, person, request.POST.get("pin", ""))
        if ok:
            target = request.get_full_path()
            return pins.remember_device(request, HttpResponseRedirect(target), person)
    lc = lang_context(request, person)
    return render(
        request,
        "guestmedia/guest_pin.html",
        {"person": person, "error": i18n.message(lc["lang"], error), "locked": person.is_locked, "choosing": choosing,
         "min_len": pins.MIN_LEN, "max_len": pins.MAX_LEN, **lc},
        status=401 if error else 200,
    )


@require_http_methods(["GET", "POST"])
def change_pin(request, token):
    """A signed-in person picks a new PIN (needs the current one)."""
    person = load_person(token, request)
    error = ""
    done = False
    if request.method == "POST":
        if person.has_pin and not person.check_pin_value(request.POST.get("current", "").strip()):
            error = "Your current PIN isn't right."
        else:
            ok, error = pins.choose_pin(request, person, request.POST.get("pin", ""), request.POST.get("pin2", ""))
            done = ok
    return render(
        request,
        "guestmedia/guest_pin_change.html",
        {"person": person, "error": i18n.message(i18n.language_for(request, person), error), "done": done,
         "min_len": pins.MIN_LEN, "max_len": pins.MAX_LEN, **lang_context(request, person)},
    )


@require_http_methods(["GET", "POST"])
def account(request, token):
    """A signed-in person creates their account (email + password) or changes it."""
    from django.contrib.auth.password_validation import validate_password
    from django.core.exceptions import ValidationError
    from django.core.validators import validate_email

    person = load_person(token, request)
    lang = i18n.language_for(request, person)
    error = ""
    done = False
    tg_key = f"vitrine_ptg_{person.pk}"
    reset_key = f"vitrine_reset_{person.pk}"
    action = request.POST.get("action", "") if request.method == "POST" else ""
    if action == "telegram_connect":
        from . import telegram

        try:
            telegram.bot_info()
            request.session[tg_key] = telegram.new_person_link_code(person)
        except telegram.TelegramError:
            error = "Telegram isn't available right now. Try again later."
    elif action == "telegram_cancel":
        request.session.pop(tg_key, None)
    elif action == "telegram_disconnect":
        person.telegram_chat = ""
        person.telegram_name = ""
        person.save(update_fields=["telegram_chat", "telegram_name"])
    elif request.method == "POST":
        email = request.POST.get("email", "").strip().lower()
        password = request.POST.get("password", "")
        try:
            validate_email(email)
        except ValidationError:
            error = "Enter a valid email address."
        if not error and person.has_account and not pins.staff_can_open(request, person) \
                and not request.session.get(reset_key) and not person.check_password(request.POST.get("current", "")):
            error = "Your current password isn't right."
        if not error and Person.objects.filter(email=email).exclude(pk=person.pk).exists():
            error = "That email is already used by another account."
        if not error and (password or not person.has_account):
            if password != request.POST.get("password2", ""):
                error = "The two passwords aren't the same."
            else:
                try:
                    validate_password(password)
                except ValidationError:
                    error = "Choose a password of at least 8 characters that isn't too common."
        if not error:
            person.email = email
            if password:
                person.set_password(password)
            person.save(update_fields=["email", "password"])
            request.session.pop(reset_key, None)
            done = True
    tg = {}
    code = request.session.get(tg_key)
    if vitrine_config.telegram_token():
        from . import telegram

        try:
            bot = telegram.bot_info()
            tg = {"ready": True, "bot": bot["username"]}
            if code:
                tg["link"] = f"https://t.me/{bot['username']}?start={code}"
        except telegram.TelegramError:
            tg = {}
    return render(
        request,
        "guestmedia/guest_account.html",
        {"person": person, "error": i18n.message(lang, error), "done": done, "tg": tg,
         "resetting": bool(request.session.get(reset_key)), **lang_context(request, person)},
    )


@require_GET
def telegram_check(request, token):
    """Polled by the account page while the Telegram link is open."""
    from . import telegram

    person = load_person(token, request)
    code = request.session.get(f"vitrine_ptg_{person.pk}")
    if not code:
        return JsonResponse({"status": "linked" if person.telegram_chat else "none"})
    try:
        result = telegram.link_status(code)
    except telegram.TelegramError:
        return JsonResponse({"status": "waiting"})
    if not result:
        return JsonResponse({"status": "waiting"})
    request.session.pop(f"vitrine_ptg_{person.pk}", None)
    return JsonResponse({"status": "expired" if result.get("expired") else "linked"})


# ---------- forgot password or PIN: a one-time sign-in link in their Telegram chat ----------

SIGN_IN_LINK_MINUTES = 30


def send_sign_in_link(request, person):
    """Send a one-time link to the person's Telegram chat (if they connected one). Returns True if sent."""
    import secrets as _secrets

    from django.core import signing
    from django.core.cache import cache

    from . import telegram

    if not person.telegram_chat or person.is_expired:
        return False
    if not cache.add(f"vitrine:signin-link:{person.pk}", 1, 60):
        return True  # one a minute is plenty; act as if sent
    nonce = _secrets.token_urlsafe(12)
    cache.set(f"vitrine:signin-nonce:{nonce}", person.pk, SIGN_IN_LINK_MINUTES * 60)
    raw = signing.dumps({"p": person.pk, "n": nonce}, salt="vitrine-signin")
    base = settings.VITRINE_PUBLIC_URL or f"{request.scheme}://{request.get_host()}"
    what = "reset your password" if person.has_account else "open your set on a new device"
    return telegram.send_to_person(
        person,
        f"🔑 Someone (hopefully you) asked to {what}. This link works once, for {SIGN_IN_LINK_MINUTES} minutes:\n"
        f"{base}/me/t/{raw}\n\nDidn't ask? Ignore this message.",
    )


def _neutral_sent_page(request, lang, person=None):
    return render(request, "guestmedia/guest_forgot.html", {"sent": True, "lang": lang, "person": person})


@require_http_methods(["GET", "POST"])
def forgot(request):
    """/me/forgot: their account email; the sign-in link goes to their Telegram chat."""
    lang = i18n.language_for(request, None)
    if request.method == "POST":
        email = request.POST.get("email", "").strip().lower()
        person = Person.objects.filter(email=email).first() if email else None
        if person is not None:
            send_sign_in_link(request, person)
        return _neutral_sent_page(request, lang)  # same answer either way: emails can't be probed
    return render(request, "guestmedia/guest_forgot.html", {"lang": lang})


@require_POST
def forgot_pin(request, token):
    """From the PIN screen: send a sign-in link to the person's Telegram chat."""
    person = load_person(token)
    send_sign_in_link(request, person)
    return _neutral_sent_page(request, i18n.language_for(request, person), person)


@require_http_methods(["GET", "POST"])
def sign_in_link(request, raw):
    """/me/t/<signed>: the link from Telegram. GET asks to confirm (link previews mustn't use it up)."""
    from django.core import signing
    from django.core.cache import cache

    lang = i18n.language_for(request, None)
    try:
        data = signing.loads(raw, salt="vitrine-signin", max_age=SIGN_IN_LINK_MINUTES * 60)
    except signing.BadSignature:
        data = None
    person = None
    if data and cache.get(f"vitrine:signin-nonce:{data.get('n')}") == data.get("p"):
        person = Person.objects.filter(pk=data.get("p")).first()
    if person is None or person.is_expired:
        return render(request, "guestmedia/guest_forgot.html", {"expired": True, "lang": lang}, status=410)
    lang = i18n.language_for(request, person)
    if request.method == "POST":
        cache.delete(f"vitrine:signin-nonce:{data['n']}")
        if person.has_account:
            request.session[f"vitrine_reset_{person.pk}"] = True
            target = f"/g/{person.token}/account"
        else:
            target = f"/g/{person.token}/"
        person.failed_pins = 0
        person.locked_until = None
        person.save(update_fields=["failed_pins", "locked_until"])
        return pins.remember_device(request, HttpResponseRedirect(target), person)
    return render(request, "guestmedia/guest_forgot.html", {"confirm": True, "person": person, "lang": lang})


# ---------- Report: a message to the super-admins ----------

@require_http_methods(["GET", "POST"])
def report(request, token):
    from django.core.cache import cache

    from . import alerts
    from .models import GuestReport

    person, guest = load_guest(request, token, required=False)
    lc = lang_context(request, person)
    error = ""
    sent = False
    text = ""
    if request.method == "POST":
        text = request.POST.get("text", "").strip()[:4000]
        if len(text) < 3:
            error = "Write a few words first."
        elif cache.get(f"vitrine:reports:{person.pk}", 0) >= 5:
            error = "You've sent several reports in the last hour. Please wait a little."
        else:
            report = GuestReport.objects.create(
                person=person, person_name=person.name, event=guest.service if guest else None, text=text,
                page=request.POST.get("page", "")[:300],
            )
            cache.add(f"vitrine:reports:{person.pk}", 0, 3600)
            cache.incr(f"vitrine:reports:{person.pk}")
            try:
                alerts.guest_reported(report)
            except Exception:  # the report is saved either way
                import logging

                logging.getLogger(__name__).exception("report alert failed")
            sent = True
    return render(
        request,
        "guestmedia/guest_report.html",
        {"person": person, "guest": guest, "error": i18n.message(lc["lang"], error), "sent": sent, "text": text, **lc},
    )


@require_http_methods(["GET", "POST"])
def sign_in(request):
    """/me/: sign in with an account's email and password, on any device, without the link."""
    error = ""
    email = ""
    if request.method == "POST":
        email = request.POST.get("email", "")
        person, error = pins.sign_in(request, email, request.POST.get("password", ""))
        if person is not None:
            return pins.remember_device(request, HttpResponseRedirect(f"/g/{person.token}/"), person)
    lang = i18n.language_for(request, None)
    return render(
        request,
        "guestmedia/guest_signin.html",
        {"error": i18n.message(lang, error), "email": email, "lang": lang},
        status=401 if error else 200,
    )


@require_POST
def sign_out_device(request, token):
    person = load_person(token)
    return pins.forget_device(request, HttpResponseRedirect(f"/g/{token}/"), person)


@require_POST
def set_language(request, token):
    """The language picker on the guest page: remembered for the person (empty: the browser's)."""
    person = load_person(token, request)
    code = request.POST.get("language", "")
    if code in i18n.CODES or code == "":
        person.language = code
        person.save(update_fields=["language"])
    back = request.POST.get("next", "")
    return HttpResponseRedirect(back if back.startswith(f"/g/{token}/") else f"/g/{token}/")


@require_GET
def tablet_help(request, token):
    """How the pulpit tablet works, with screenshots, so guests can prepare. Needs no PIN."""
    person, guest = load_guest(request, token, required=False, check_pin=False)
    return render(request, "guestmedia/tablet_help.html", {"person": person, "guest": guest})


def previous_set(guest):
    """The person's most recent other non-empty set, to start this one from."""
    return (
        MediaSet.objects.filter(guest__person=guest.person)
        .exclude(guest=guest)
        .filter(items__isnull=False)
        .select_related("service")
        .order_by("-service__starts_on", "-service_id")
        .distinct()
        .first()
    )


@require_GET
def api_state(request, token):
    person, guest = load_guest(request, token)
    guest._lang = i18n.language_for(request, person)
    media_set = guest.get_set()
    in_set = media_set.asset_ids()
    set_assets = {
        a.pk: a
        for a in MediaAsset.objects.filter(pk__in=in_set).select_related("service", "organization").prefetch_related("markers")
    }
    # One entry per set item: a file, or a clip of a video (the same video can come several times).
    my_set = []
    for item in media_set.items.order_by("position", "id"):
        asset = set_assets.get(item.asset_id)
        if asset is None or not asset.visible_to(guest):
            continue
        entry = asset_for_guest(asset, guest)
        entry["item_id"] = item.pk
        entry["clip"] = item.clip_json()
        my_set.append(entry)

    library = []
    if person.can_browse:
        org = event_org(guest)
        candidates = (
            MediaAsset.library_for(org)
            .exclude(pk__in=in_set)
            .select_related("service", "organization")
            .prefetch_related("markers")
        )
        # The newest of each, so a big library of their own doesn't push out what others share.
        from_others = Q(organization__isnull=False) & ~Q(organization=org)
        newest = [*candidates.exclude(from_others)[:LIBRARY_LIMIT], *candidates.filter(from_others)[:LIBRARY_LIMIT]]
        newest.sort(key=lambda a: a.created, reverse=True)
        library = [asset_for_guest(a, guest) for a in newest]
    own_extra = (
        MediaAsset.objects.filter(uploaded_by=person)
        .exclude(pk__in=in_set)
        .exclude(approval=MediaAsset.APPROVAL_REJECTED)
        .select_related("service", "organization")
        .prefetch_related("markers")
    )
    library_ids = {item["id"] for item in library}
    favorites = []
    for fav in Favorite.objects.filter(person=person).select_related("asset__service", "asset__organization").prefetch_related("asset__markers"):
        if fav.asset.visible_to(guest):
            item = asset_for_guest(fav.asset, guest)
            item["in_set"] = fav.asset_id in in_set
            favorites.append(item)
    for asset in own_extra:
        if asset.pk not in library_ids:
            library.insert(0, asset_for_guest(asset, guest))

    previous = previous_set(guest) if not in_set else None
    return JsonResponse(
        {
            "guest": {"name": person.name, "can_upload": person.can_upload, "can_browse": person.can_browse},
            "service": {
                "id": guest.service_id,
                "name": guest.service.name,
                "starts_on": guest.service.starts_on.isoformat() if guest.service.starts_on else None,
                "ends_on": guest.service.ends_on.isoformat() if guest.service.ends_on else None,
                "when": i18n.when(guest.service, guest._lang, short=False),
            },
            "set": my_set,
            "library": library,
            "favorites": favorites,
            "previous_set": (
                {"id": previous.pk, "label": event_label(previous.service, guest._lang), "count": previous.items.count()}
                if previous else None
            ),
        }
    )


@csrf_exempt
@require_POST
def api_set_copy(request, token):
    """Start this event's set from the person's set of another event."""
    person, guest = load_guest(request, token)
    source = get_object_or_404(MediaSet, pk=read_json(request).get("set_id"), guest__person=person)
    media_set = guest.get_set()
    with transaction.atomic():
        last = media_set.items.order_by("-position").first()
        position = (last.position + 1) if last else 0
        for item in source.items.select_related("asset").order_by("position", "id"):
            if not item.asset.visible_to(guest):
                continue
            same = media_set.items.filter(asset=item.asset, in_ms=item.in_ms, out_ms=item.out_ms)
            if same.exists():
                continue
            SetItem.objects.create(media_set=media_set, asset=item.asset, position=position, in_ms=item.in_ms,
                                   out_ms=item.out_ms, label=item.label, at_end=item.at_end)
            position += 1
    return api_state(request_as_get(request), token)


@csrf_exempt
@require_POST
def api_set_add(request, token):
    person, guest = load_guest(request, token)
    ids = [int(i) for i in read_json(request).get("asset_ids", []) if str(i).isdigit()]
    media_set = guest.get_set()
    with transaction.atomic():
        for asset in MediaAsset.objects.filter(pk__in=ids):
            if asset.visible_to(guest):
                media_set.add_asset(asset)
    return api_state(request_as_get(request), token)


@csrf_exempt
@require_POST
def api_set_remove(request, token):
    person, guest = load_guest(request, token)
    body = read_json(request)
    items = guest.get_set().items
    if body.get("item_id"):
        items.filter(pk=body.get("item_id")).delete()
    else:  # older pages: the file and all its clips
        items.filter(asset_id=body.get("asset_id")).delete()
    return api_state(request_as_get(request), token)


@csrf_exempt
@require_POST
def api_set_order(request, token):
    person, guest = load_guest(request, token)
    body = read_json(request)
    media_set = guest.get_set()
    with transaction.atomic():
        if "item_ids" in body:
            ids = [int(i) for i in body.get("item_ids", []) if str(i).isdigit()]
            for position, item_id in enumerate(ids):
                media_set.items.filter(pk=item_id).update(position=position)
        else:  # older pages
            ids = [int(i) for i in body.get("asset_ids", []) if str(i).isdigit()]
            for position, asset_id in enumerate(ids):
                media_set.items.filter(asset_id=asset_id).update(position=position)
    from .notify import notify_agents

    notify_agents()  # .update() sends no signal
    return api_state(request_as_get(request), token)


def save_clip(media_set, body):
    """Shared by the guest page and the back tablet. body: item_id, in_ms, out_ms, label, at_end and
    mode: "update" (this entry), "new" (a new clip right after it), "clear" (the whole file again) or
    "restore" (put a removed entry back: asset_id and position). Returns the item. Raises ValueError."""
    mode = body.get("mode") or "update"
    if mode == "restore":
        asset = MediaAsset.objects.filter(pk=body.get("asset_id")).first()
        if asset is None:
            raise ValueError("That file doesn't exist any more.")
        item = SetItem(media_set=media_set, asset=asset, position=int(body.get("position") or 0))
    else:
        item = media_set.items.select_related("asset").filter(pk=body.get("item_id")).first()
        if item is None:
            raise ValueError("That entry isn't in the set any more.")
    if mode == "clear":
        item.set_clip(None, None)
        item.save()
        return item
    if mode == "new":
        item = SetItem(media_set=media_set, asset=item.asset, position=item.position + 1)
    item.set_clip(body.get("in_ms"), body.get("out_ms"), body.get("label", ""), body.get("at_end", SetItem.AT_END_HOLD))
    with transaction.atomic():
        if item.pk is None:  # make room after the source entry
            media_set.items.filter(position__gte=item.position).update(position=F("position") + 1)
        item.save()
    return item


@csrf_exempt
@require_POST
def api_set_clip(request, token):
    """Mark in / mark out on an entry of the set (see save_clip)."""
    person, guest = load_guest(request, token)
    body = read_json(request)
    media_set = guest.get_set()
    if body.get("mode") == "restore":
        asset = MediaAsset.objects.filter(pk=body.get("asset_id")).first()
        if asset is None or not asset.visible_to(guest):
            raise Http404()
    try:
        save_clip(media_set, body)
    except (ValueError, TypeError) as exc:
        return JsonResponse({"ok": False, "error": i18n.message(i18n.language_for(request, person), str(exc))}, status=400)
    return api_state(request_as_get(request), token)


@csrf_exempt
@require_POST
def api_marker_add(request, token):
    person, guest = load_guest(request, token)
    body = read_json(request)
    asset = get_object_or_404(MediaAsset, pk=body.get("asset_id"))
    if not asset.visible_to(guest) or not asset.is_timed:
        raise Http404()
    label = str(body.get("label", "")).strip()[:60]
    try:
        t_ms = max(0, int(body.get("t_ms", 0)))
    except (TypeError, ValueError):
        t_ms = 0
    if asset.duration_ms:
        t_ms = min(t_ms, asset.duration_ms)
    if label:
        Marker.objects.create(asset=asset, label=label, t_ms=t_ms, created_by=person.name)
    return api_state(request_as_get(request), token)


@csrf_exempt
@require_POST
def api_marker_delete(request, token):
    person, guest = load_guest(request, token)
    marker = get_object_or_404(Marker, pk=read_json(request).get("marker_id"))
    if marker.created_by == person.name or marker.asset.uploaded_by_id == person.id:
        marker.delete()
    return api_state(request_as_get(request), token)


@csrf_exempt
@require_POST
def api_private(request, token):
    person, guest = load_guest(request, token)
    body = read_json(request)
    asset = get_object_or_404(MediaAsset, pk=body.get("asset_id"), uploaded_by=person)
    asset.private = bool(body.get("private"))
    asset.save(update_fields=["private"])
    return api_state(request_as_get(request), token)


def thumb(request, token, asset_id):
    person = load_person(token, request)
    asset = get_object_or_404(MediaAsset, pk=asset_id)
    if not asset.visible_to(person):
        raise Http404()
    return serve_field(request, asset.thumb)


def request_as_get(request):
    request.method = "GET"
    return request


def media_file(request, token, asset_id):
    """The converted file, for previewing a video and placing markers."""
    person = load_person(token, request)
    asset = get_object_or_404(MediaAsset, pk=asset_id)
    if not asset.visible_to(person) or asset.status != MediaAsset.STATUS_READY:
        raise Http404()
    return serve_field(request, asset.processed, asset.local_name)


# ---------- the guest's own tablet view (practice, or live once the desk gives control) ----------


def _live_for(guest):
    """What this guest may know about the projector, and whether they have control."""
    from . import relay

    event = guest.service
    agent = event.location.agent if event.location_id else None
    data = relay.live_state(agent) if agent else None
    set_id = guest.get_set().pk
    out = {
        "set_id": set_id,
        "online": bool(data),
        "here": bool(data) and data.get("service_id") == event.pk,
        "control": False,
        "requested": False,
        "live": None,
        "audio": None,
        "other_on_screen": False,
    }
    if not data:
        return out
    out["control"] = out["here"] and set_id in (data.get("controls") or [])
    out["requested"] = out["here"] and set_id in (data.get("requests") or [])
    theirs = set(guest.get_set().asset_ids())
    engine = data.get("engine") or {}
    for key, src in (("live", engine), ("audio", engine.get("audio") or {})):
        asset_id = src.get("asset_id") or 0
        pending = src.get("pending_id") or 0
        if asset_id in theirs or pending in theirs:
            out[key] = {
                "asset_id": asset_id if asset_id in theirs else 0,
                "pending_id": pending if pending in theirs else 0,
                "kind": src.get("kind", "audio" if key == "audio" else ""),
                "position_ms": src.get("position_ms", 0),
                "duration_ms": src.get("duration_ms", 0),
                "paused": bool(src.get("paused")),
                # Which clip is on screen (0: the whole file), and its marks.
                "entry_id": src.get("entry_id", 0),
                "pending_entry": src.get("pending_entry", 0),
                "in_ms": src.get("in_ms", 0),
                "out_ms": src.get("out_ms", 0),
            }
        elif asset_id:
            out["other_on_screen"] = True  # someone else's file: no details
    return out


@require_GET
def screen(request, token):
    """The guest's tablet view: their set in the pulpit layout."""
    person, guest = load_guest(request, token)
    return render(request, "guestmedia/guest_screen.html",
                  {"person": person, "guest": guest, "service": guest.service, **lang_context(request, person)})


@require_GET
def api_live(request, token):
    person, guest = load_guest(request, token)
    return JsonResponse(_live_for(guest))


LIVE_ACTIONS = {"take", "clear", "pause", "play", "seek", "stop_audio", "request_access", "cancel_request"}


@csrf_exempt
@require_POST
def api_live_action(request, token, action):
    from . import relay

    person, guest = load_guest(request, token)
    if action not in LIVE_ACTIONS:
        raise Http404()
    lang = i18n.language_for(request, person)
    event = guest.service
    agent = event.location.agent if event.location_id else None
    if agent is None or relay.live_state(agent) is None:
        return JsonResponse({"ok": False, "error": i18n.t(lang, "The vMix PC isn't connected right now.")}, status=409)
    state = _live_for(guest)
    if not state["here"]:
        return JsonResponse({"ok": False, "error": i18n.t(lang, "The tablets are on another event right now.")}, status=409)
    if action not in ("request_access", "cancel_request") and not state["control"]:
        return JsonResponse({"ok": False, "error": i18n.t(lang, "Ask for access first: the production desk hasn't given you control.")}, status=403)
    body = read_json(request)
    payload = {
        "action": action,
        "set_id": state["set_id"],
        "asset_id": int(body.get("asset_id") or 0),
        "entry_id": int(body.get("entry_id") or 0),
        "start_ms": int(body.get("start_ms") or 0),
        "position_ms": int(body.get("position_ms") or 0),
        "by": person.name,
    }
    if action == "request_access":
        from . import control

        # One location at a time: the back tablet's pop-up says where they have control now.
        payload["elsewhere"] = control.elsewhere_text(person.pk, agent.pk)
    if action == "take" and payload["asset_id"] not in guest.get_set().asset_ids():
        return JsonResponse({"ok": False, "error": i18n.t(lang, "That file isn't in your set.")}, status=403)
    if action == "take" and payload["entry_id"] and not guest.get_set().items.filter(
        pk=payload["entry_id"], asset_id=payload["asset_id"]
    ).exists():
        return JsonResponse({"ok": False, "error": i18n.t(lang, "That clip isn't in your set.")}, status=403)
    result = relay.send_command(agent, payload)
    if action == "request_access" and result.get("ok"):
        from . import alerts

        alerts.control_requested(person, event)
    return JsonResponse({"ok": bool(result.get("ok")), "error": i18n.message(lang, result.get("error", "")), "live": _live_for(guest)},
                        status=200 if result.get("ok") else 409)


# ---------- permanent tablet link per location ----------


@require_GET
def location_tablet(request, slug):
    """/t/<slug>/: open this location's tablet view on its vMix PC (paired tablets land signed in)."""
    from .models import Location

    location = get_object_or_404(Location.objects.select_related("agent"), tablet_slug=slug)
    agent = location.agent
    if agent and agent.tablet_base_url:
        return HttpResponseRedirect(f"{agent.tablet_base_url}/screen")
    return render(request, "guestmedia/tablet_offline.html", {"location": location}, status=503)


@csrf_exempt
@require_POST
def api_favorite(request, token):
    """♥ a file or take the ♥ away: {"asset_id": 12, "on": true}."""
    person, guest = load_guest(request, token)
    data = read_json(request)
    asset = MediaAsset.objects.filter(pk=data.get("asset_id") or 0).first()
    if asset is not None and asset.visible_to(guest):
        if data.get("on"):
            Favorite.objects.get_or_create(person=person, asset=asset)
        else:
            Favorite.objects.filter(person=person, asset=asset).delete()
    return api_state(request_as_get(request), token)
