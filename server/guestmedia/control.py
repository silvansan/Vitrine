"""One person controls one location at a time.

A guest can be given control of the projector from their own tablet (back tablet or Telegram).
Each vMix PC reports which sets have control there (relay.live_state). When a person gets
control at one location while they still have it at another, the other location takes it
back. The back tablet's request pop-up says where they have control already.
"""
import logging

from .models import Agent, MediaSet
from . import relay

log = logging.getLogger(__name__)


def person_sets(person_id):
    return set(MediaSet.objects.filter(guest__person_id=person_id).values_list("pk", flat=True))


def controls_elsewhere(person_id, here_agent_id):
    """[(agent, set_id)] where this person has control, other than at here_agent_id."""
    sets = person_sets(person_id)
    found = []
    if not sets:
        return found
    for agent in Agent.objects.exclude(pk=here_agent_id).select_related("location"):
        live = relay.live_state(agent) or {}
        for set_id in live.get("controls") or []:
            if set_id in sets:
                found.append((agent, set_id))
    return found


def location_name(agent):
    location = getattr(agent, "location", None)
    return location.name if location else agent.name


def elsewhere_text(person_id, here_agent_id):
    """For the request pop-up: 'Zurich hall' (or '' when nowhere else)."""
    return ", ".join(location_name(agent) for agent, _ in controls_elsewhere(person_id, here_agent_id))


def requests_answered(old, new):
    """Requests that were open in the last report and aren't any more: answered on the back
    tablet (or in Telegram, already updated there) or expired. Their Telegram messages say how."""
    if not old:
        return
    gone = set(old.get("requests") or []) - set(new.get("requests") or [])
    if not gone:
        return
    from . import config, telegram

    if not config.telegram_token():
        return
    controls = set(new.get("controls") or [])
    for set_id in gone:
        outcome = "✅ Allowed on the back tablet" if set_id in controls else "❌ Not allowed (answered on the back tablet, or it expired)"
        telegram.resolve_later.delay("control", [set_id], outcome)


def on_live(agent_id, old, new):
    """An agent reported its live state. Guests who just got control here lose it elsewhere.
    old is None right after the agent connected: then nothing is new (it may have had
    control from before the disconnect), so nothing is taken back."""
    if not old:
        return []
    requests_answered(old, new)
    gained = set(new.get("controls") or []) - set(old.get("controls") or [])
    if not gained:
        return []
    here = Agent.objects.filter(pk=agent_id).select_related("location").first()
    revoked = []
    for media_set in MediaSet.objects.filter(pk__in=gained).select_related("guest__person"):
        if media_set.guest is None:
            continue
        person = media_set.guest.person
        for agent, set_id in controls_elsewhere(person.pk, agent_id):
            log.info("%s got control at %s; taking it back at %s", person.name, location_name(here), location_name(agent))
            relay.send_command(agent, {
                "action": "desk_control", "set_id": set_id, "on": False, "revoke": True,
                "by": f"{person.name} now controls {location_name(here) if here else 'another location'}",
            }, wait=0)
            revoked.append((agent.pk, set_id))
    return revoked
