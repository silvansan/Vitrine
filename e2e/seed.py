"""Test data for the end-to-end run (python manage.py shell < ../e2e/seed.py). Writes e2e/out/seed.json."""
import json
import os
from pathlib import Path

from django.contrib.auth.models import User
from django.utils import timezone

from guestmedia.models import Agent, Guest, Location, Organization, Person, Service

out = Path(os.environ["E2E_OUT"])
User.objects.create_superuser("admin", "admin@example.com", "pw")
org = Organization.objects.create(name="Main")
agent, agent_token = Agent.create_with_token("vMix PC")
location = Location.objects.create(organization=org, name="Hall", agent=agent)
today = timezone.localdate()
event = Service.objects.create(name="Sunday", location=location, starts_on=today, ends_on=today, auto_approve=True)
person = Person.objects.create(organization=org, name="Maria", pin="482913")
Guest.objects.create(service=event, person=person)
(out / "seed.json").write_text(json.dumps({
    "agent_token": agent_token, "event": event.pk, "token": person.token, "pin": person.pin,
}))
print("seeded")
