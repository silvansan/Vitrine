"""Download links for the vMix PC: the latest agent and Bitfocus Companion module from GitHub.

/download/agent and /download/companion redirect to the file of the latest GitHub release, so
the address stays the same with every version (and can be typed on the vMix PC). The latest
version is looked up with GitHub's API and kept for 15 minutes.
"""

import json
import logging
import re
import urllib.request

from django.conf import settings
from django.core.cache import cache

log = logging.getLogger(__name__)

DOWNLOADS = {
    "agent": {"repo_setting": "VITRINE_AGENT_REPO", "repo": "silvansan/Vitrine", "asset": r"^vitrine-agent\.exe$",
              "fallback": "releases/latest/download/vitrine-agent.exe"},
    "companion": {"repo_setting": "VITRINE_COMPANION_REPO", "repo": "silvansan/companion-module-vitrine",
                  "asset": r"\.tgz$", "fallback": "releases/latest"},
}


def repo(kind):
    d = DOWNLOADS[kind]
    return getattr(settings, d["repo_setting"], "") or d["repo"]


def latest(kind):
    """{"version": "0.1.35", "url": …, "name": "vitrine-agent.exe", "page": …} or None (GitHub not reachable)."""
    key = f"vitrine-download-{kind}"
    found = cache.get(key)
    if found is not None:
        return found or None
    found = {}
    try:
        req = urllib.request.Request(f"https://api.github.com/repos/{repo(kind)}/releases/latest",
                                     headers={"Accept": "application/vnd.github+json", "User-Agent": "vitrine-server"})
        with urllib.request.urlopen(req, timeout=4) as resp:
            release = json.load(resp)
        for asset in release.get("assets", []):
            if re.search(DOWNLOADS[kind]["asset"], asset.get("name", "")):
                found = {"version": release.get("tag_name", "").lstrip("v"), "url": asset["browser_download_url"],
                         "name": asset["name"], "page": release.get("html_url", "")}
                break
    except Exception as exc:  # offline, rate limit…: the fixed links still work
        log.info("GitHub latest release of %s: %s", repo(kind), exc)
    cache.set(key, found, 15 * 60 if found else 2 * 60)
    return found or None


def fallback_url(kind):
    return f"https://github.com/{repo(kind)}/{DOWNLOADS[kind]['fallback']}"


def version_tuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", v or "")[:3])


def is_older(version, than):
    return bool(version and than) and version_tuple(version) < version_tuple(than)
