#!/usr/bin/env bash
# Release notes from the commits since the previous tag: what changed, and what to update.
# Usage: release-notes.sh <previous tag> <new tag>  (writes Markdown to stdout)
set -euo pipefail
prev="$1"; next="$2"
range="$next"
if git rev-parse -q --verify "refs/tags/$prev" >/dev/null; then range="$prev..$next"; fi

files=$(git diff --name-only ${prev:+$prev} "$next" 2>/dev/null || git ls-files)
server=$(grep -E '^(server/|deploy/|docker-compose|\.env\.example)' <<< "$files" | grep -v '/tests\.py$' || true)
agent=$(grep -E '^agent/' <<< "$files" | grep -vE '_test\.go$|/go\.local\.' || true)
migrations=$(grep -E '^server/guestmedia/migrations/' <<< "$files" || true)

echo "## What to update"
echo
if [ -n "$server" ]; then
  echo "- **Server**: redeploy the stack (Portainer: pull and redeploy)."
  if [ -n "$migrations" ]; then echo "  The database is updated by itself when the new version starts."; fi
fi
if [ -n "$agent" ]; then
  echo "- **vMix PCs**: new \`vitrine-agent.exe\`. Agents from 0.1.28 update themselves (at night or right after the PC starts, or *Update now* on their settings page); older ones: download it below and double-click it."
fi
if [ -z "$server" ] && [ -z "$agent" ]; then
  echo "- Nothing to update (documentation or build changes only)."
fi
echo
echo "## What changed"
echo
# One line per commit (its title), newest first; the details are in the commit messages.
git log --no-merges --format='- %s' "$range" | grep -vE '^- (Agent test|Test|Docs?:)' || echo "- Maintenance."
if [ -n "$prev" ]; then
  echo
  echo "Full list: https://github.com/${GITHUB_REPOSITORY:-silvansan/Vitrine}/compare/$prev...$next"
fi
