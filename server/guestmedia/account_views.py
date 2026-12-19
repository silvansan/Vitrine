"""Staff accounts in /manage/: everyone edits their own account; superusers manage the team."""
import secrets

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth import get_user_model, update_session_auth_hash
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from .models import JoinRequest, Organization
from .orgs import org_view, user_orgs

User = get_user_model()


def _new_password():
    return "-".join(secrets.token_urlsafe(4) for _ in range(3))


def _password_problems(password, user=None):
    try:
        validate_password(password, user)
    except ValidationError as exc:
        return " ".join(exc.messages)
    return ""


@org_view
def account(request):
    user = request.user
    password_form = PasswordChangeForm(user)
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "profile":
            user.first_name = request.POST.get("first_name", "").strip()[:150]
            user.last_name = request.POST.get("last_name", "").strip()[:150]
            user.email = request.POST.get("email", "").strip()[:254]
            user.save(update_fields=["first_name", "last_name", "email"])
            messages.success(request, "Saved.")
            return redirect("manage-account")
        if action == "password":
            password_form = PasswordChangeForm(user, request.POST)
            if password_form.is_valid():
                password_form.save()
                update_session_auth_hash(request, password_form.user)  # stay signed in here
                messages.success(request, "Password changed.")
                return redirect("manage-account")
            messages.error(request, "The password wasn't changed: see below.")
    return render(request, "guestmedia/manage/account.html", {"password_form": password_form})


MAX_PENDING_JOINS = 3


@staff_member_required
def join(request):
    """Signed in, but not in any organization yet: ask a superuser to be added to one."""
    user = request.user
    if user.is_superuser or user_orgs(user).exists():
        return redirect("manage-dashboard")
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "request":
            org = Organization.objects.filter(pk=request.POST.get("organization") or 0).first()
            pending = JoinRequest.objects.filter(user=user, status=JoinRequest.PENDING)
            if org is None:
                messages.error(request, "Choose an organization.")
            elif pending.filter(organization=org).exists():
                messages.info(request, f"You already asked to join {org.name}.")
            elif pending.count() >= MAX_PENDING_JOINS:
                messages.error(request, "Wait for an answer to your other requests first.")
            else:
                join_request = JoinRequest.objects.create(user=user, organization=org,
                                                          note=request.POST.get("note", "").strip()[:300])
                from . import alerts

                try:
                    alerts.join_requested(join_request)
                except Exception:
                    import logging

                    logging.getLogger(__name__).exception("join request alert failed")
                messages.success(request, f"Request sent. You'll get access to {org.name} once an admin approves it.")
        elif action == "cancel":
            JoinRequest.objects.filter(user=user, status=JoinRequest.PENDING, pk=request.POST.get("id") or 0).delete()
            messages.success(request, "Request withdrawn.")
        return redirect("manage-join")
    requests_ = list(JoinRequest.objects.filter(user=user).select_related("organization")[:10])
    asked = {r.organization_id for r in requests_ if r.status == JoinRequest.PENDING}
    return render(request, "guestmedia/manage/join.html", {
        "join_requests": requests_,
        "organizations": Organization.objects.exclude(pk__in=asked).order_by("name"),
        "bare": True,
    })


def _decide_join(request, approve):
    join_request = JoinRequest.objects.select_related("organization", "user").filter(pk=request.POST.get("id") or 0).first()
    if join_request is None:
        return
    who = request.user.get_full_name() or request.user.get_username()
    if join_request.decide(approve, f"{who} on the Team page"):
        action = "added to" if approve else "not added to"
        messages.success(request, f"{join_request.user.get_username()} {action} {join_request.organization.name}.")
    else:
        messages.info(request, f"That request was already answered ({join_request.outcome()}).")
    from . import config, telegram

    if config.telegram_token():
        telegram.resolve_later.delay("join", [join_request.pk], join_request.outcome())


def _superuser_only(request):
    if not request.user.is_superuser:
        raise Http404()


def _superuser_count():
    return User.objects.filter(is_superuser=True, is_active=True).count()


@org_view
def team(request):
    """All staff accounts (superusers)."""
    _superuser_only(request)
    if request.method == "POST" and request.POST.get("action") in ("join_approve", "join_deny"):
        _decide_join(request, request.POST["action"] == "join_approve")
        return redirect("manage-team")
    if request.method == "POST" and request.POST.get("action") == "report_handled":
        from .models import GuestReport

        GuestReport.objects.filter(pk=request.POST.get("id")).update(handled=True)
        messages.success(request, "Report marked as handled.")
        return redirect(reverse("manage-team") + "#reports")
    if request.method == "POST":
        username = request.POST.get("username", "").strip()[:150]
        email = request.POST.get("email", "").strip()[:254]
        password = request.POST.get("password", "")
        if not username:
            messages.error(request, "Choose a user name.")
            return redirect("manage-team")
        if User.objects.filter(username__iexact=username).exists():
            messages.error(request, f"{username} already exists.")
            return redirect("manage-team")
        generated = not password
        password = password or _new_password()
        problem = "" if generated else _password_problems(password)
        if problem:
            messages.error(request, f"Password: {problem}")
            return redirect("manage-team")
        user = User.objects.create_user(username=username, email=email, password=password, is_staff=True)
        user.first_name = request.POST.get("first_name", "").strip()[:150]
        user.is_superuser = request.POST.get("is_superuser") == "on"
        user.save()
        ids = [int(i) for i in request.POST.getlist("orgs") if i.isdigit()]
        for org in Organization.objects.filter(pk__in=ids):
            org.staff.add(user)
        if generated:
            request.session["vitrine_new_password"] = {"username": username, "password": password}
        messages.success(request, f"Account {username} created.")
        return redirect("manage-team-member", user.pk)
    users = User.objects.filter(is_staff=True).prefetch_related("vitrine_orgs").order_by("-is_active", "username")
    return render(request, "guestmedia/manage/team.html", {
        "users": users, "organizations": Organization.objects.all(),
        "join_requests": JoinRequest.objects.filter(status=JoinRequest.PENDING).select_related("user", "organization"),
        "reports": _open_reports(),
    })


def _open_reports():
    from .models import GuestReport

    return GuestReport.objects.filter(handled=False).select_related("person", "event")[:50]


@org_view
def team_member(request, pk):
    _superuser_only(request)
    member = get_object_or_404(User, pk=pk, is_staff=True)
    is_me = member.pk == request.user.pk
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "update":
            member.first_name = request.POST.get("first_name", "").strip()[:150]
            member.last_name = request.POST.get("last_name", "").strip()[:150]
            member.email = request.POST.get("email", "").strip()[:254]
            make_super = request.POST.get("is_superuser") == "on"
            active = request.POST.get("is_active") == "on"
            if is_me and (not make_super or not active):
                messages.error(request, "You can't remove your own superuser rights or deactivate yourself.")
                make_super, active = member.is_superuser, member.is_active
            member.is_superuser = make_super
            member.is_active = active
            member.save()
            ids = [int(i) for i in request.POST.getlist("orgs") if i.isdigit()]
            member.vitrine_orgs.set(Organization.objects.filter(pk__in=ids))
            messages.success(request, "Saved.")
        elif action == "password":
            password = request.POST.get("password", "")
            generated = not password
            password = password or _new_password()
            problem = "" if generated else _password_problems(password, member)
            if problem:
                messages.error(request, f"Password: {problem}")
            else:
                member.set_password(password)
                member.save(update_fields=["password"])  # signs them out everywhere
                if is_me:
                    update_session_auth_hash(request, member)
                if generated:
                    request.session["vitrine_new_password"] = {"username": member.username, "password": password}
                messages.success(request, f"New password set for {member.username}. They are signed out everywhere.")
        elif action == "delete":
            if is_me:
                messages.error(request, "You can't delete your own account.")
            elif member.is_superuser and _superuser_count() <= 1:
                messages.error(request, "This is the last superuser.")
            else:
                name = member.username
                member.delete()
                messages.success(request, f"Account {name} deleted.")
                return redirect("manage-team")
        return redirect("manage-team-member", member.pk)
    return render(request, "guestmedia/manage/team_member.html", {
        "member": member,
        "is_me": is_me,
        "organizations": Organization.objects.all(),
        "member_org_ids": set(member.vitrine_orgs.values_list("pk", flat=True)),
        "new_password": request.session.pop("vitrine_new_password", None),
        "login_url": request.build_absolute_uri(reverse("login")),
    })
