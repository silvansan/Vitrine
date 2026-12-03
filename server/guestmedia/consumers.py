"""WebSocket the agent keeps open, so it hears about changes within seconds."""
from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from django.core.cache import cache

from .models import Agent, hash_token
from .notify import AGENTS_GROUP
from .relay import agent_group, live_key, result_key


@database_sync_to_async
def find_agent(raw):
    if not raw:
        return None
    return Agent.objects.filter(token_hash=hash_token(raw)).first()


@database_sync_to_async
def current_version(agent_id):
    return Agent.objects.filter(pk=agent_id).values_list("manifest_version", flat=True).first()


class AgentConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        raw = ""
        for name, value in self.scope.get("headers", []):
            if name == b"authorization" and value.startswith(b"Bearer "):
                raw = value[7:].decode("utf-8", "ignore").strip()
        if not raw:
            query = parse_qs(self.scope.get("query_string", b"").decode())
            raw = (query.get("token") or [""])[0]
        agent = await find_agent(raw)
        if agent is None:
            await self.close(code=4401)
            return
        self.agent_id = agent.pk
        await self.channel_layer.group_add(AGENTS_GROUP, self.channel_name)
        await self.channel_layer.group_add(agent_group(agent.pk), self.channel_name)
        await self.accept()
        await self.send_json({"type": "hello", "manifest_version": agent.manifest_version})

    async def disconnect(self, code):
        if hasattr(self, "agent_id"):
            await self.channel_layer.group_discard(AGENTS_GROUP, self.channel_name)
            await self.channel_layer.group_discard(agent_group(self.agent_id), self.channel_name)
            await database_sync_to_async(cache.delete)(live_key(self.agent_id))

    async def receive_json(self, content, **kwargs):
        kind = content.get("type")
        if kind == "ping":
            await self.send_json({"type": "pong"})
        elif kind == "live":
            # What is on the projector, who has control: shown on guests' pages.
            await database_sync_to_async(self.store_live)(content)
        elif kind == "command_result" and content.get("id"):
            await database_sync_to_async(cache.set)(result_key(content["id"]), content, 60)

    def store_live(self, content):
        from . import control

        old = cache.get(live_key(self.agent_id))
        cache.set(live_key(self.agent_id), content, 60)
        if old != content:
            # Guests' tablet views of this location get it right away.
            from asgiref.sync import async_to_sync

            async_to_sync(self.channel_layer.group_send)(live_group(self.agent_id), {"type": "live.changed"})
        try:
            control.on_live(self.agent_id, old, content)  # one location at a time
        except Exception:
            import logging

            logging.getLogger(__name__).exception("one-location control check failed")

    async def guest_command(self, event):
        """A command from a guest's phone, relayed to this agent."""
        await self.send_json(event["command"])

    async def manifest_changed(self, event):
        version = await current_version(self.agent_id)
        await self.send_json({"type": "manifest", "manifest_version": version})


def live_group(agent_id):
    return f"live-{agent_id}"


class GuestLiveConsumer(AsyncJsonWebsocketConsumer):
    """A guest's tablet view: the live state is pushed whenever their location's vMix PC
    reports a change (instead of the page asking every second). Same PIN check as the page."""

    async def connect(self):
        from urllib.parse import parse_qs

        token = self.scope["url_route"]["kwargs"]["token"]
        event = parse_qs(self.scope.get("query_string", b"").decode()).get("e", [""])[0]
        self.guest, self.agent_id = await database_sync_to_async(self.load)(token, event)
        if self.guest is None:
            await self.close(code=4403)
            return
        await self.accept()
        if self.agent_id:
            await self.channel_layer.group_add(live_group(self.agent_id), self.channel_name)
        await self.send_live()

    def load(self, token, event):
        from types import SimpleNamespace

        from . import pins
        from .models import Person

        person = Person.objects.select_related("organization").filter(token=token).first()
        if person is None:
            return None, None
        request = SimpleNamespace(COOKIES=self.scope.get("cookies") or {}, user=self.scope.get("user"))
        if not pins.is_authorized(request, person):
            return None, None
        guests = person.guests.select_related("service", "service__location", "person__organization")
        guest = guests.filter(service_id=int(event)).first() if event.isdigit() else person.current_participation()
        if guest is None:
            return None, None
        agent_id = guest.service.location.agent_id if guest.service.location_id else None
        return guest, agent_id

    async def disconnect(self, code):
        if getattr(self, "agent_id", None):
            await self.channel_layer.group_discard(live_group(self.agent_id), self.channel_name)

    async def receive_json(self, content, **kwargs):
        if content.get("type") == "refresh":
            await self.send_live()

    async def live_changed(self, event):
        await self.send_live()

    async def send_live(self):
        from .guest_views import _live_for

        await self.send_json(await database_sync_to_async(_live_for)(self.guest))
