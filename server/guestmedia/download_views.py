"""/download/agent and /download/companion: always the latest version (see downloads.py)."""

from django.http import Http404, HttpResponseRedirect
from django.views.decorators.http import require_GET

from . import downloads


@require_GET
def download(request, kind):
    """Public on purpose: the same files are public on GitHub, and the vMix PC needs no login."""
    kind = {"vitrine-agent.exe": "agent", "agent.exe": "agent"}.get(kind, kind)
    if kind not in downloads.DOWNLOADS:
        raise Http404()
    found = downloads.latest(kind)
    return HttpResponseRedirect(found["url"] if found else downloads.fallback_url(kind))
