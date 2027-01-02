"""Data model.

Organization → Locations (one agent = one vMix PC each) → Events.
People (guests) are accounts that can belong to several organizations and roam:
one permanent link, used at any event of any location of any of their
organizations. Their own uploads go with them. Being in an event (Guest) gives
the person a set there.

Files live once in the library (MediaAsset). A set (MediaSet) is an ordered
list that points at library files, so the same file can be in several sets
without being copied. An agent only downloads the files in the sets of its
own location's upcoming events.

Events are still called "Service" in code and in the agent protocol.
"""
import hashlib
import secrets
import uuid
from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.text import slugify


def new_tablet_slug():
    return secrets.token_urlsafe(9)


def new_pin():
    """A 6-digit PIN for a person's link."""
    return f"{secrets.randbelow(10**6):06d}"


def new_guest_token():
    return secrets.token_urlsafe(18)


def new_nonce():
    return secrets.token_hex(12)


class Organization(models.Model):
    """A team with its own staff, people, locations and library."""

    name = models.CharField(max_length=120, unique=True)
    staff = models.ManyToManyField(
        settings.AUTH_USER_MODEL, blank=True, related_name="vitrine_orgs",
        help_text="Staff accounts that manage this organization. Superusers see every organization.",
    )
    shares_with = models.ManyToManyField(
        "self", symmetrical=False, blank=True, related_name="shared_from",
        help_text="Organizations that may use our shared files.",
    )
    share_all = models.BooleanField(
        default=False,
        help_text="Share every approved, non-private file. Otherwise only files marked 'shared'.",
    )
    # Where staff hear about things that need them (see guestmedia/alerts.py).
    notify_telegram_chat = models.CharField(
        max_length=64, blank=True, help_text="Telegram chat or group id (linked from /manage/organization/)."
    )
    notify_telegram_title = models.CharField(max_length=120, blank=True, help_text="Name of the linked chat.")
    notify_emails = models.TextField(blank=True, help_text="Email addresses, one per line or separated by commas.")
    notify_uploads = models.BooleanField(default=True, help_text="Uploads waiting for approval.")
    notify_offline = models.BooleanField(default=True, help_text="A vMix PC goes offline before or during an event.")
    notify_sync = models.BooleanField(default=True, help_text="The day before an event: are all its files on the vMix PC?")
    notify_backup = models.BooleanField(default=True, help_text="A backup failed, or the server's disk is nearly full.")
    notify_control = models.BooleanField(default=True, help_text="A guest asks to control the screen from their own tablet view.")
    notify_failed = models.BooleanField(default=True, help_text="A file couldn't be converted for vMix.")
    notify_first_upload = models.BooleanField(default=True, help_text="Someone uploads for the first time.")
    notify_summary = models.BooleanField(default=True, help_text="Morning summary on event days.")
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def shares_asset(self, asset):
        return self.share_all or asset.shared

    def shared_assets(self):
        """The files the organizations we share with can see now."""
        files = MediaAsset.objects.filter(
            organization=self, status=MediaAsset.STATUS_READY, approval=MediaAsset.APPROVAL_APPROVED, private=False
        )
        return files if self.share_all else files.filter(shared=True)


class Location(models.Model):
    """A venue or hall. One location is one agent, which is one vMix PC."""

    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="locations")
    name = models.CharField(max_length=120)
    agent = models.OneToOneField(
        "Agent", null=True, blank=True, on_delete=models.SET_NULL, related_name="location",
        help_text="The vMix PC at this location.",
    )
    # /t/<slug>/ always leads paired tablets to this location's vMix PC, whatever its IP.
    tablet_slug = models.CharField(max_length=24, unique=True, default=new_tablet_slug)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["organization__name", "name"]

    def __str__(self):
        return f"{self.name} ({self.organization.name})"


class Person(models.Model):
    """Someone who brings media (a guest). Roams between events, locations and organizations
    with one permanent link; their own uploads go with them.

    `organizations` are the organizations they belong to (each one's staff can add them to its
    events). `organization` is their home: the first one, kept for things that need a single
    organization (e.g. alerts outside any event). It is always one of `organizations`.
    """

    organization = models.ForeignKey(
        Organization, null=True, blank=True, on_delete=models.SET_NULL, related_name="home_people",
        help_text="Home organization (always one of their organizations).",
    )
    organizations = models.ManyToManyField(
        Organization, blank=True, related_name="people", help_text="Organizations this person belongs to."
    )
    name = models.CharField(max_length=120)
    # Optional account: with an email and a password they can sign in at /me/ on any device,
    # without their link. The password also unlocks their link on a new device, like the PIN.
    email = models.EmailField(null=True, blank=True, unique=True)
    password = models.CharField(max_length=128, blank=True, default="")
    # Optional: their own private chat with the Vitrine bot (they connect it on their page).
    # Used for sign-in links when they forget their password or PIN, and to tell them things.
    telegram_chat = models.CharField(max_length=64, blank=True, default="")
    telegram_name = models.CharField(max_length=120, blank=True, default="")
    token = models.CharField(max_length=64, unique=True, default=new_guest_token)
    can_upload = models.BooleanField(default=True)
    can_browse = models.BooleanField(default=True, help_text="May pick files from the shared library.")
    expires_at = models.DateTimeField(null=True, blank=True)
    # Asked once per phone or computer; that device is then remembered until signed out.
    # Normally set by staff (kept readable so staff can tell it to the person). The
    # person can change it on their page; a PIN they chose is stored hashed, like a
    # password. Staff can also clear it: then the next device that opens the link
    # chooses one.
    pin = models.CharField(max_length=12, blank=True, default=new_pin, help_text="A PIN set by staff (readable).")
    pin_hash = models.CharField(max_length=128, blank=True, default="", help_text="A PIN the person chose (hashed).")
    pin_set_at = models.DateTimeField(null=True, blank=True)
    pin_set_from = models.CharField(max_length=160, blank=True, default="", help_text="Device that chose the PIN.")
    failed_pins = models.PositiveIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)
    # The language of their page and tablet view. Empty: their browser's language (see i18n.py).
    language = models.CharField(
        max_length=5, blank=True, default="",
        choices=[("", "Their browser's language"), ("en", "English"), ("de", "Deutsch"), ("fr", "Français"), ("ro", "Română")],
    )
    created = models.DateTimeField(auto_now_add=True)

    MAX_PIN_TRIES = 5
    LOCK_MINUTES = 15

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "people"

    def save(self, *args, **kwargs):
        if self.email:
            self.email = self.email.strip().lower()
        else:
            self.email = None
        super().save(*args, **kwargs)
        if self.organization_id:
            self.organizations.add(self.organization_id)

    # --- organizations -------------------------------------------------------------------

    def org_ids(self):
        if not hasattr(self, "_org_ids"):
            self._org_ids = set(self.organizations.values_list("pk", flat=True))
        return self._org_ids

    def belongs_to(self, organization):
        return organization is not None and organization.pk in self.org_ids()

    def join(self, organization):
        """Add them to an organization (their home too if they have none)."""
        self.organizations.add(organization)
        self.__dict__.pop("_org_ids", None)
        if self.organization_id is None:
            self.organization = organization
            Person.objects.filter(pk=self.pk).update(organization=organization)

    def leave(self, organization):
        """Take them out of an organization. Past events there stay as history; upcoming ones are
        dropped. Their files stay theirs. Returns how many upcoming events were dropped."""
        yesterday = timezone.localdate() - timedelta(days=1)
        upcoming = self.guests.filter(service__location__organization=organization).filter(
            models.Q(service__ends_on__isnull=True) | models.Q(service__ends_on__gte=yesterday)
        )
        dropped = upcoming.count()
        upcoming.delete()
        self.organizations.remove(organization)
        self.__dict__.pop("_org_ids", None)
        if self.organization_id == organization.pk:
            self.organization = self.organizations.order_by("pk").first()
            Person.objects.filter(pk=self.pk).update(organization=self.organization)
        return dropped

    # --- account -------------------------------------------------------------------------

    @property
    def has_account(self):
        return bool(self.email and self.password)

    def set_password(self, raw):
        from django.contrib.auth.hashers import make_password

        self.password = make_password(raw) if raw else ""

    def check_password(self, raw):
        from django.contrib.auth.hashers import check_password

        return bool(self.password and raw) and check_password(raw, self.password)

    @property
    def has_pin(self):
        return bool(self.pin or self.pin_hash)

    @property
    def pin_chosen_by_person(self):
        return bool(self.pin_hash)

    def check_pin_value(self, value):
        import hmac

        from django.contrib.auth.hashers import check_password

        if self.pin_hash:
            return check_password(value, self.pin_hash)
        return bool(self.pin) and hmac.compare_digest(value, self.pin)

    def choose_pin(self, value, device_label=""):
        """The person picks their own PIN (stored hashed)."""
        from django.contrib.auth.hashers import make_password

        self.pin_hash = make_password(value)
        self.pin = ""
        self.pin_set_at = timezone.now()
        self.pin_set_from = device_label[:160]
        self.failed_pins = 0
        self.locked_until = None

    def set_staff_pin(self):
        self.pin = new_pin()
        self.pin_hash = ""
        self.pin_set_at = timezone.now()
        self.pin_set_from = ""
        self.failed_pins = 0
        self.locked_until = None

    def reset_pin(self):
        """No PIN: the next device that opens the link chooses one."""
        self.pin = ""
        self.pin_hash = ""
        self.pin_set_at = None
        self.pin_set_from = ""
        self.failed_pins = 0
        self.locked_until = None

    @property
    def is_locked(self):
        return self.locked_until is not None and self.locked_until > timezone.now()

    def __str__(self):
        return self.name

    @property
    def is_expired(self):
        return self.expires_at is not None and self.expires_at < timezone.now()

    def link_for(self, request=None, event=None):
        """The person's link. Uses VITRINE_PUBLIC_URL, or else the address of the current request."""
        base = settings.VITRINE_PUBLIC_URL
        if not base and request is not None:
            base = f"{request.scheme}://{request.get_host()}"
        link = f"{base}/g/{self.token}/"
        return f"{link}?e={event.pk}" if event else link

    @property
    def link(self):
        return self.link_for()

    def participations(self):
        return self.guests.select_related("service", "service__location").order_by("service__starts_on", "service_id")

    def upcoming_participations(self):
        """Events that aren't over (from yesterday on), today's first."""
        yesterday = timezone.localdate() - timedelta(days=1)
        today = timezone.localdate()
        guests = [g for g in self.participations() if not g.service.is_past(yesterday)]
        return sorted(guests, key=lambda g: g.service.sort_key(today))

    def current_participation(self):
        """The event to show by default: one that is on today, else the next one, else the latest."""
        active = [g for g in self.upcoming_participations() if g.service.is_active]
        if active:
            return active[0]
        return self.participations().order_by("-service__starts_on", "-service_id").first()


class PersonDevice(models.Model):
    """A phone or computer that entered the person's PIN. Remembered until signed out."""

    person = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="devices")
    token_hash = models.CharField(max_length=64, unique=True)
    label = models.CharField(max_length=160, blank=True, help_text="Browser and system, from the user agent.")
    ip = models.GenericIPAddressField(null=True, blank=True)
    created = models.DateTimeField(auto_now_add=True)
    last_seen = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-last_seen"]

    def __str__(self):
        return f"{self.person.name}: {self.label or 'device'}"


class PersonAlias(models.Model):
    """An older link that still opens a person's page (e.g. from before people were merged)."""

    person = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="aliases")
    token = models.CharField(max_length=64, unique=True)

    def __str__(self):
        return f"{self.person.name} ({self.token[:6]}…)"


class ServiceQuerySet(models.QuerySet):
    def not_over(self, day):
        """Events that haven't ended before this day."""
        return self.filter(models.Q(ends_on__isnull=True) | models.Q(ends_on__gte=day))

    def overlapping(self, first, last):
        """Events that are on at some point between first and last (inclusive)."""
        return self.filter(
            (models.Q(starts_on__isnull=True) | models.Q(starts_on__lte=last))
            & (models.Q(ends_on__isnull=True) | models.Q(ends_on__gte=first))
        )


class Service(models.Model):
    """An event: a date at a location (called "service" in code and in the agent protocol)."""

    location = models.ForeignKey(
        Location, null=True, blank=True, on_delete=models.SET_NULL, related_name="events",
        help_text="The agent of this location shows the event and downloads its files ahead of time.",
    )
    name = models.CharField(max_length=200)
    # A single day, several days (e.g. a 3-day conference), open-ended (only a start or
    # only an end) or ongoing (neither).
    starts_on = models.DateField(null=True, blank=True, default=timezone.localdate, help_text="Empty: already running.")
    ends_on = models.DateField(null=True, blank=True, help_text="Empty: no end. Same as the start for a one-day event.")
    is_active = models.BooleanField(
        default=True,
        help_text="Active events that are on, or start within the next days, are sent to their location's agent.",
    )

    objects = ServiceQuerySet.as_manager()
    auto_approve = models.BooleanField(
        default=False,
        help_text="Skip the approval queue for uploads from this event's people.",
    )
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-starts_on", "-id"]
        verbose_name = "event"

    def __str__(self):
        where = f" · {self.location.name}" if self.location_id else ""
        return f"{self.name} · {self.when}{where}"

    def is_on(self, day):
        return (self.starts_on is None or self.starts_on <= day) and (self.ends_on is None or self.ends_on >= day)

    def is_past(self, day):
        return self.ends_on is not None and self.ends_on < day

    @property
    def when(self):
        """'Sun 29 Nov 2026', '27–29 Nov 2026', 'from 27 Nov 2026', 'until 29 Nov 2026' or 'ongoing'."""
        start, end = self.starts_on, self.ends_on
        if start and end:
            if start == end:
                return f"{start:%a} {start.day} {start:%b %Y}"
            if (start.year, start.month) == (end.year, end.month):
                return f"{start.day}–{end.day} {end:%b %Y}"
            if start.year == end.year:
                return f"{start.day} {start:%b} – {end.day} {end:%b %Y}"
            return f"{start.day} {start:%b %Y} – {end.day} {end:%b %Y}"
        if start:
            return f"from {start.day} {start:%b %Y}"
        if end:
            return f"until {end.day} {end:%b %Y}"
        return "ongoing"

    @property
    def short_when(self):
        """Like when, without years: for menus and chips."""
        start, end = self.starts_on, self.ends_on
        if start and end:
            if start == end:
                return f"{start:%a} {start.day} {start:%b}"
            if (start.year, start.month) == (end.year, end.month):
                return f"{start.day}–{end.day} {end:%b}"
            return f"{start.day} {start:%b} – {end.day} {end:%b}"
        if start:
            return f"from {start.day} {start:%b}"
        if end:
            return f"until {end.day} {end:%b}"
        return "ongoing"

    def sort_key(self, today):
        """Happening today first, then by start (no start counts as already started)."""
        from datetime import date

        return (not self.is_on(today), self.starts_on or date.min, self.id)

    @property
    def organization(self):
        return self.location.organization if self.location_id else None


class Guest(models.Model):
    """A person taking part in one event. Gives them a set there."""

    service = models.ForeignKey(Service, on_delete=models.CASCADE, related_name="guests")
    person = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="guests")
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["person__name"]
        constraints = [
            models.UniqueConstraint(fields=["service", "person"], name="person_once_per_event"),
        ]

    def __str__(self):
        return f"{self.person.name} ({self.service.name})"

    # The link, rights and expiry belong to the person.
    @property
    def name(self):
        return self.person.name

    @property
    def token(self):
        return self.person.token

    @property
    def can_upload(self):
        return self.person.can_upload

    @property
    def can_browse(self):
        return self.person.can_browse

    @property
    def is_expired(self):
        return self.person.is_expired

    def link_for(self, request=None):
        return self.person.link_for(request, self.service)

    @property
    def link(self):
        return self.link_for()

    def get_set(self):
        media_set, _ = MediaSet.objects.get_or_create(
            service=self.service, guest=self, defaults={"title": f"{self.name}"}
        )
        return media_set


class AliveAssetManager(models.Manager):
    def get_queryset(self):
        return super().get_queryset().filter(deleted_at__isnull=True)


def original_upload_path(instance, filename):
    return f"originals/{uuid.uuid4().hex}/{filename}"


class MediaAsset(models.Model):
    KIND_PHOTO = "photo"
    KIND_VIDEO = "video"
    KIND_AUDIO = "audio"
    KIND_CHOICES = [(KIND_PHOTO, "Photo"), (KIND_VIDEO, "Video"), (KIND_AUDIO, "Audio")]
    TIMED_KINDS = (KIND_VIDEO, KIND_AUDIO)

    STATUS_PROCESSING = "processing"
    STATUS_READY = "ready"
    STATUS_FAILED = "failed"
    STATUS_CHOICES = [
        (STATUS_PROCESSING, "Processing"),
        (STATUS_READY, "Ready"),
        (STATUS_FAILED, "Failed"),
    ]

    APPROVAL_PENDING = "pending"
    APPROVAL_APPROVED = "approved"
    APPROVAL_REJECTED = "rejected"
    APPROVAL_CHOICES = [
        (APPROVAL_PENDING, "Waiting for approval"),
        (APPROVAL_APPROVED, "Approved"),
        (APPROVAL_REJECTED, "Rejected"),
    ]

    owner_name = models.CharField(max_length=120, help_text="Shown as 'from …' on the tablets.")
    organization = models.ForeignKey(
        Organization, null=True, blank=True, on_delete=models.SET_NULL, related_name="assets",
        help_text="Whose library the file is in.",
    )
    uploaded_by = models.ForeignKey(Person, null=True, blank=True, on_delete=models.SET_NULL, related_name="uploads")
    service = models.ForeignKey(Service, null=True, blank=True, on_delete=models.SET_NULL, related_name="uploads")
    original_name = models.CharField(max_length=255)
    original = models.FileField(upload_to=original_upload_path, max_length=500, blank=True)
    original_size = models.BigIntegerField(default=0)

    kind = models.CharField(max_length=10, choices=KIND_CHOICES, blank=True)
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default=STATUS_PROCESSING)
    error = models.TextField(blank=True)
    approval = models.CharField(max_length=10, choices=APPROVAL_CHOICES, default=APPROVAL_PENDING)
    private = models.BooleanField(default=False, help_text="Only the uploader can pick it; hidden from the shared library.")
    shared = models.BooleanField(
        default=False, help_text="Other organizations we share with may use it (always, if the organization shares everything)."
    )
    pending_notified = models.BooleanField(default=False, help_text="Staff were told it waits for approval.")

    processed = models.FileField(max_length=500, blank=True)
    processed_size = models.BigIntegerField(default=0)
    sha256 = models.CharField(max_length=64, blank=True)
    thumb = models.FileField(max_length=500, blank=True)
    # How the thumbnail was made (processing.THUMB_VERSION); older ones are made again.
    thumb_version = models.PositiveSmallIntegerField(default=0)
    filmstrip = models.FileField(max_length=500, blank=True)
    filmstrip_count = models.PositiveIntegerField(default=0)
    filmstrip_cols = models.PositiveIntegerField(default=0)
    filmstrip_interval_ms = models.PositiveIntegerField(default=5000)
    duration_ms = models.PositiveIntegerField(default=0)
    width = models.PositiveIntegerField(default=0)
    height = models.PositiveIntegerField(default=0)

    created = models.DateTimeField(auto_now_add=True)
    last_used = models.DateTimeField(null=True, blank=True)
    deleted_at = models.DateTimeField(null=True, blank=True)

    objects = AliveAssetManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ["-created"]

    def __str__(self):
        return f"#{self.pk} {self.original_name} ({self.owner_name})"

    @property
    def is_playable(self):
        return (
            self.status == self.STATUS_READY
            and self.approval == self.APPROVAL_APPROVED
            and self.deleted_at is None
        )

    @property
    def ext(self):
        return ".mp4" if self.is_timed else ".jpg"

    @property
    def is_timed(self):
        """Videos and audio play over time (progress, cue, markers)."""
        return self.kind in self.TIMED_KINDS

    @property
    def local_name(self):
        """File name the agent uses on the vMix PC."""
        stem = slugify(self.original_name.rsplit(".", 1)[0])[:60] or "file"
        return f"{self.pk}-{stem}{self.ext}"

    @property
    def owner_slug(self):
        return slugify(self.owner_name)[:60] or "guest"

    def visible_to(self, who):
        """May this person see and pick this file?

        Their own uploads go with them everywhere. Other files come from a library: with a Guest
        (a person in one event), the library of that event's organization; with a Person, the
        libraries of all their organizations.
        """
        guest = who if isinstance(who, Guest) else None
        person = getattr(who, "person", who)
        if self.deleted_at is not None or self.status == self.STATUS_FAILED:
            return False
        if self.uploaded_by_id == person.id:
            return self.approval != self.APPROVAL_REJECTED
        if not person.can_browse:
            return False
        if not (self.approval == self.APPROVAL_APPROVED and not self.private and self.status == self.STATUS_READY):
            return False
        if self.organization_id is None:
            return True
        event_org = guest.service.organization if guest is not None else None
        orgs = [event_org] if event_org is not None else list(person.organizations.all())
        return any(self.organization_id == org.pk or self.is_shared_with(org) for org in orgs)

    def is_shared_with(self, organization):
        owner = self.organization
        if owner is None or organization is None or owner.pk == organization.pk:
            return False
        return owner.shares_asset(self) and owner.shares_with.filter(pk=organization.pk).exists()

    @classmethod
    def library_for(cls, organization):
        """Approved, ready, non-private files an organization's people may pick: its own and those shared with it."""
        from django.db.models import Q

        base = cls.objects.filter(status=cls.STATUS_READY, approval=cls.APPROVAL_APPROVED, private=False)
        if organization is None:
            return base.filter(organization__isnull=True)
        sharing = Organization.objects.filter(shares_with=organization)
        return base.filter(
            Q(organization=organization)
            | Q(organization__isnull=True)
            | Q(organization__in=sharing.filter(share_all=True))
            | Q(organization__in=sharing, shared=True)
        )


class MediaSet(models.Model):
    """Ordered list of library files for one guest in one service."""

    service = models.ForeignKey(Service, on_delete=models.CASCADE, related_name="sets")
    guest = models.ForeignKey(Guest, null=True, blank=True, on_delete=models.CASCADE, related_name="sets")
    title = models.CharField(max_length=200)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["title"]
        constraints = [
            models.UniqueConstraint(fields=["service", "guest"], name="one_set_per_guest_per_service"),
        ]

    def __str__(self):
        return f"{self.title} ({self.service.name})"

    def asset_ids(self):
        """The files in the set, in order (a file with several clips is listed once)."""
        out = []
        for asset_id in self.items.order_by("position", "id").values_list("asset_id", flat=True):
            if asset_id not in out:
                out.append(asset_id)
        return out

    def next_position(self):
        last = self.items.order_by("-position").first()
        return (last.position + 1) if last else 0

    def add_asset(self, asset, position=None):
        """Put a file at the end of the set, unless it is already in it (as itself or as a clip)."""
        if self.items.filter(asset=asset).exists():
            return None
        return SetItem.objects.create(
            media_set=self, asset=asset, position=self.next_position() if position is None else position
        )


class SetItem(models.Model):
    """One entry of a set: a file, or a clip of a video (mark in / mark out). The same video can be
    in a set several times, once per clip."""

    AT_END_HOLD = "hold"
    AT_END_FADE = "fade"
    AT_END_CHOICES = [(AT_END_HOLD, "Hold the last frame"), (AT_END_FADE, "Fade to the background")]

    media_set = models.ForeignKey(MediaSet, on_delete=models.CASCADE, related_name="items")
    asset = models.ForeignKey(MediaAsset, on_delete=models.CASCADE, related_name="set_items")
    position = models.PositiveIntegerField(default=0)
    in_ms = models.PositiveIntegerField(null=True, blank=True, help_text="Mark in: the clip starts here.")
    out_ms = models.PositiveIntegerField(null=True, blank=True, help_text="Mark out: the clip stops here.")
    label = models.CharField(max_length=60, blank=True, help_text="Name of the clip, e.g. 'Baptism'.")
    at_end = models.CharField(max_length=5, choices=AT_END_CHOICES, default=AT_END_HOLD,
                              help_text="At the mark out.")

    class Meta:
        ordering = ["position", "id"]

    @property
    def is_clip(self):
        return self.in_ms is not None or self.out_ms is not None

    def clip_json(self):
        if not self.is_clip:
            return None
        return {"in_ms": self.in_ms or 0, "out_ms": self.out_ms or 0, "label": self.label, "at_end": self.at_end}

    def set_clip(self, in_ms, out_ms, label="", at_end=AT_END_HOLD):
        """Store a mark in / mark out. None for both (and no name) makes it the whole file again.
        Raises ValueError for a clip that can't work."""
        duration = self.asset.duration_ms or 0

        def clean(value):
            if value in (None, ""):
                return None
            value = max(0, int(value))
            return min(value, duration) if duration else value

        in_ms, out_ms = clean(in_ms), clean(out_ms)
        label = (label or "").strip()[:60]
        if out_ms is not None and duration and out_ms >= duration - 200:
            out_ms = None  # to the end
        if in_ms is None and (out_ms is not None or label):
            in_ms = 0
        if in_ms is not None and not self.asset.is_timed:
            raise ValueError("Only videos and audio can have a mark in / mark out.")
        if in_ms is not None and out_ms is not None and out_ms - in_ms < 1000:
            raise ValueError("The mark out has to be at least a second after the mark in.")
        if in_ms is not None and duration and in_ms > duration - 1000:
            raise ValueError("The mark in is too close to the end of the video.")
        self.in_ms, self.out_ms = in_ms, out_ms
        self.label = label if in_ms is not None else ""
        self.at_end = at_end if at_end in (self.AT_END_HOLD, self.AT_END_FADE) else self.AT_END_HOLD


class Marker(models.Model):
    """A named start point in a video, e.g. 'Baptism · 1:12'."""

    asset = models.ForeignKey(MediaAsset, on_delete=models.CASCADE, related_name="markers")
    label = models.CharField(max_length=60)
    t_ms = models.PositiveIntegerField()
    created_by = models.CharField(max_length=120, blank=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["t_ms"]

    def __str__(self):
        return f"{self.label} @ {self.t_ms} ms"


class Upload(models.Model):
    """A resumable (tus) upload in progress."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    guest = models.ForeignKey(Guest, null=True, blank=True, on_delete=models.CASCADE, related_name="tus_uploads")
    # Uploads by staff from /manage/ (no guest): who, for which organization, and optionally
    # for which person (their library) and event (their set in it).
    staff = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.CASCADE, related_name="+")
    organization = models.ForeignKey(Organization, null=True, blank=True, on_delete=models.CASCADE, related_name="+")
    person = models.ForeignKey(Person, null=True, blank=True, on_delete=models.CASCADE, related_name="+")
    service = models.ForeignKey(Service, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    # "" = a media file; "import" = a full backup to restore (Settings → Move to another server).
    purpose = models.CharField(max_length=20, blank=True)
    filename = models.CharField(max_length=255)
    mime = models.CharField(max_length=120, blank=True)
    length = models.BigIntegerField()
    offset = models.BigIntegerField(default=0)
    completed = models.BooleanField(default=False)
    asset = models.ForeignKey(MediaAsset, null=True, blank=True, on_delete=models.SET_NULL)
    created = models.DateTimeField(auto_now_add=True)

    @property
    def temp_path(self):
        return settings.UPLOAD_TMP_ROOT / f"{self.id}.part"


def hash_token(raw):
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class Agent(models.Model):
    """A Vitrine agent running on a vMix PC."""

    name = models.CharField(max_length=120)
    token_hash = models.CharField(max_length=64, unique=True, editable=False)
    token_prefix = models.CharField(max_length=8, editable=False)
    created = models.DateTimeField(auto_now_add=True)
    last_seen = models.DateTimeField(null=True, blank=True)
    lan_ip = models.CharField(max_length=64, blank=True)
    listen_port = models.PositiveIntegerField(default=8090)
    version = models.CharField(max_length=40, blank=True)
    status = models.JSONField(default=dict, blank=True, help_text="Last heartbeat from the agent.")
    manifest_version = models.PositiveIntegerField(default=1)
    offline_notified = models.BooleanField(default=False, help_text="Staff were told it went offline.")

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    @classmethod
    def create_with_token(cls, name):
        raw = "vta_" + secrets.token_urlsafe(32)
        agent = cls.objects.create(name=name, token_hash=hash_token(raw), token_prefix=raw[4:12])
        return agent, raw

    def rotate_token(self):
        raw = "vta_" + secrets.token_urlsafe(32)
        self.token_hash = hash_token(raw)
        self.token_prefix = raw[4:12]
        self.save(update_fields=["token_hash", "token_prefix"])
        return raw

    @property
    def offline_since(self):
        return self.last_seen if self.last_seen and not self.is_online else None

    @property
    def current_manifest_version(self):
        """Changes with every content change and once a day, so the agent picks up the moving event window."""
        return self.manifest_version * 1000 + timezone.localdate().toordinal() % 1000

    @property
    def is_online(self):
        return self.last_seen is not None and (timezone.now() - self.last_seen).total_seconds() < 90

    @property
    def tablet_base_url(self):
        if not self.lan_ip:
            return ""
        return f"http://{self.lan_ip}:{self.listen_port}"


class ScreenGrant(models.Model):
    """A pairing code issued from the backend for one tablet."""

    ROLE_BACK = "back"
    ROLE_PULPIT = "pulpit"
    ROLE_CHOICES = [(ROLE_BACK, "Back (full control)"), (ROLE_PULPIT, "Pulpit (kiosk)")]

    agent = models.ForeignKey(Agent, on_delete=models.CASCADE, related_name="grants")
    role = models.CharField(max_length=10, choices=ROLE_CHOICES)
    name = models.CharField(max_length=120)
    nonce = models.CharField(max_length=32, unique=True, default=new_nonce)
    created = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    revoked = models.BooleanField(default=False, help_text="Unpairs the tablet that used this code.")

    class Meta:
        ordering = ["-created"]

    def __str__(self):
        return f"{self.name} ({self.role})"


class BackupRun(models.Model):
    """One backup: database dump plus media, copied to VITRINE_BACKUP_TARGET with rclone."""

    started = models.DateTimeField(auto_now_add=True)
    finished = models.DateTimeField(null=True, blank=True)
    ok = models.BooleanField(default=False)
    target = models.CharField(max_length=300)
    database_file = models.CharField(max_length=200, blank=True)
    database_bytes = models.BigIntegerField(default=0)
    log = models.TextField(blank=True)

    class Meta:
        ordering = ["-started"]

    def __str__(self):
        return f"Backup {self.started:%Y-%m-%d %H:%M} {'ok' if self.ok else 'failed'}"

    @property
    def duration(self):
        return (self.finished - self.started) if self.finished else None


class SiteSettings(models.Model):
    """Server-wide settings edited in /manage/settings/ (one row). Empty fields fall back to the stack environment."""

    BACKUP_KINDS = [
        ("off", "Off"),
        ("folder", "Folder on the server (USB disk, NAS mounted on the host)"),
        ("s3", "S3-compatible (Hetzner, AWS, MinIO, Wasabi, Backblaze…)"),
        ("azure", "Azure Blob Storage"),
        ("gdrive", "Google Drive"),
        ("opendrive", "OpenDrive"),
        ("ftp", "FTP / FTPS"),
        ("sftp", "SFTP"),
        ("smb", "SMB / Windows share / NAS"),
        ("custom", "Other rclone remote (paste its configuration)"),
    ]

    telegram_bot_token = models.CharField(max_length=200, blank=True)
    email_host = models.CharField(max_length=200, blank=True)
    email_port = models.PositiveIntegerField(null=True, blank=True)
    email_user = models.CharField(max_length=200, blank=True)
    email_password = models.CharField(max_length=200, blank=True)
    email_security = models.CharField(
        max_length=10, blank=True, choices=[("starttls", "STARTTLS"), ("ssl", "SSL/TLS"), ("none", "None")]
    )
    email_from = models.CharField(max_length=200, blank=True)
    offline_alert_minutes = models.PositiveIntegerField(null=True, blank=True)
    video_preset = models.CharField(max_length=10, blank=True, help_text="x264 speed for converting videos.")
    cleanup_days = models.PositiveIntegerField(
        null=True, blank=True, help_text="Files of events that ended this many days ago go to the trash; empty: never."
    )
    last_cleanup = models.CharField(max_length=200, blank=True)
    max_upload_mb = models.PositiveIntegerField(null=True, blank=True, help_text="Largest upload per file; empty: VITRINE_MAX_UPLOAD_MB.")
    sync_check_time = models.CharField(max_length=5, blank=True, help_text="HH:MM")
    summary_time = models.CharField(max_length=5, blank=True, help_text="HH:MM, morning summary on event days")
    last_summary_day = models.DateField(null=True, blank=True)

    backup_kind = models.CharField(max_length=12, blank=True, choices=BACKUP_KINDS)
    backup_path = models.CharField(
        max_length=300, blank=True, help_text="Folder, bucket/folder or share/folder on the target."
    )
    backup_options = models.JSONField(default=dict, blank=True, help_text="Connection details of the chosen kind.")
    backup_time = models.CharField(max_length=5, blank=True, help_text="HH:MM")
    backup_keep_days = models.PositiveIntegerField(null=True, blank=True)
    last_backup_day = models.DateField(null=True, blank=True)
    last_sync_check_day = models.DateField(null=True, blank=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "settings"
        verbose_name_plural = "settings"

    def __str__(self):
        return "Vitrine settings"

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class Favorite(models.Model):
    """A person's ♥ on a file (guest page → Favorites). Kept across events, until removed."""

    person = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="favorites")
    asset = models.ForeignKey(MediaAsset, on_delete=models.CASCADE, related_name="favorited_by")
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("person", "asset")]
        ordering = ["-created"]


class TelegramMessage(models.Model):
    """A Telegram message with buttons (an upload to approve, a request for the screen), so it
    can be updated when the same thing is answered elsewhere (Library, back tablet)."""

    KIND_UPLOAD = "upload"  # object_id: MediaAsset
    KIND_CONTROL = "control"  # object_id: MediaSet
    KIND_JOIN = "join"  # object_id: JoinRequest

    kind = models.CharField(max_length=10)
    object_id = models.PositiveIntegerField()
    chat_id = models.CharField(max_length=40)
    message_id = models.BigIntegerField()
    text = models.TextField(blank=True)  # without the "Waiting for approval." line
    photo = models.BooleanField(default=False)  # a photo with a caption (else a text message)
    resolved = models.BooleanField(default=False)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["kind", "object_id", "resolved"])]


class JoinRequest(models.Model):
    """A staff account that isn't in any organization asks to join one. A superuser answers it
    on the Team page or with the Approve / Deny buttons in Telegram."""

    PENDING = "pending"
    APPROVED = "approved"
    DENIED = "denied"
    STATUSES = [(PENDING, "Waiting"), (APPROVED, "Approved"), (DENIED, "Denied")]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="join_requests")
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="join_requests")
    note = models.CharField(max_length=300, blank=True)
    status = models.CharField(max_length=10, choices=STATUSES, default=PENDING)
    decided_by = models.CharField(max_length=150, blank=True)
    decided_at = models.DateTimeField(null=True, blank=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created"]

    def __str__(self):
        return f"{self.user} → {self.organization} ({self.status})"

    def decide(self, approve, who):
        """Approve (adds them to the organization's staff) or deny. False if it was already answered."""
        from django.db import transaction
        from django.utils import timezone

        with transaction.atomic():
            fresh = JoinRequest.objects.select_for_update().get(pk=self.pk)
            if fresh.status != self.PENDING:
                self.status, self.decided_by, self.decided_at = fresh.status, fresh.decided_by, fresh.decided_at
                return False
            self.status = self.APPROVED if approve else self.DENIED
            self.decided_by = (who or "")[:150]
            self.decided_at = timezone.now()
            self.save(update_fields=["status", "decided_by", "decided_at"])
            if approve:
                self.organization.staff.add(self.user)
        return True

    def outcome(self):
        return f"✅ Approved by {self.decided_by}" if self.status == self.APPROVED else f"❌ Denied by {self.decided_by}"


class GuestReport(models.Model):
    """A message a guest sends to the super-admins with the Report button on their page."""

    person = models.ForeignKey(Person, null=True, on_delete=models.SET_NULL, related_name="reports")
    person_name = models.CharField(max_length=120)
    event = models.ForeignKey("Service", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    text = models.TextField(max_length=4000)
    page = models.CharField(max_length=300, blank=True, help_text="Where they were when they pressed Report.")
    created = models.DateTimeField(auto_now_add=True)
    handled = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created"]

    def __str__(self):
        return f"{self.person_name}: {self.text[:60]}"
