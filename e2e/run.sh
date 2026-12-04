#!/usr/bin/env bash
# End-to-end test: server (daphne, SQLite, tasks run in-process), the agent and a fake vMix,
# driven through real browsers by flow.py. Needs Python with server/requirements.txt and
# playwright, Go, ffmpeg. Logs and screenshots go to e2e/out/.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT=$PWD
export E2E_OUT=$ROOT/e2e/out
rm -rf "$E2E_OUT" && mkdir -p "$E2E_OUT/data" "$E2E_OUT/agent"
PY=${PYTHON:-python}

export DJANGO_SETTINGS_MODULE=vitrine_server.settings DJANGO_DEBUG=1
export MEDIA_ROOT=$E2E_OUT/data/media STATIC_ROOT=$E2E_OUT/data/static
export VITRINE_KEY_PATH=$E2E_OUT/data/key.pem VITRINE_PUBLIC_URL=http://127.0.0.1:8000
export VITRINE_FILMSTRIP_INTERVAL=2
# SQLite next to the test data, not the developer's own database.
export VITRINE_SQLITE_PATH=$E2E_OUT/data/db.sqlite3
unset POSTGRES_HOST REDIS_URL || true

pids=()
cleanup() { for pid in "${pids[@]}"; do kill "$pid" 2>/dev/null || true; done; }
trap cleanup EXIT

echo "== test files"
ffmpeg -loglevel error -y -f lavfi -i "testsrc=size=1280x720:rate=25:duration=8" -f lavfi -i "sine=frequency=440:duration=8" \
  -shortest -c:v libx264 -pix_fmt yuv420p -c:a aac "$E2E_OUT/clip.mp4"
ffmpeg -loglevel error -y -f lavfi -i "testsrc2=size=1600x1200" -frames:v 1 "$E2E_OUT/photo.jpg"

echo "== server"
(cd server && $PY manage.py migrate -v0 && $PY manage.py collectstatic --noinput -v0 && $PY manage.py shell < "$ROOT/e2e/seed.py")
(cd server && exec $PY -m daphne -b 127.0.0.1 -p 8000 vitrine_server.asgi:application) > "$E2E_OUT/server.log" 2>&1 &
pids+=($!)

echo "== agent and fake vMix"
(cd agent && go build -o "$E2E_OUT/agent/vitrine-agent" ./cmd/vitrine-agent && go build -o "$E2E_OUT/agent/fakevmix" ./cmd/vitrine-fakevmix)
"$E2E_OUT/agent/fakevmix" -listen 127.0.0.1:8088 > "$E2E_OUT/fakevmix.log" 2>&1 &
pids+=($!)
for _ in $(seq 60); do curl -sf -o /dev/null http://127.0.0.1:8000/login/ && break; sleep 1; done
$PY - <<PYEOF
import json, os
seed = json.load(open(os.environ["E2E_OUT"] + "/seed.json"))
d = os.environ["E2E_OUT"] + "/agent"
json.dump({"server_url": "http://127.0.0.1:8000", "agent_token": seed["agent_token"], "media_dir": d + "/media",
           "data_dir": d, "vmix_url": "http://127.0.0.1:8088", "listen": "127.0.0.1:8090",
           "advertise_ip": "127.0.0.1", "mix_param_offset": -1}, open(d + "/config.json", "w"))
PYEOF
"$E2E_OUT/agent/vitrine-agent" run -config "$E2E_OUT/agent/config.json" > "$E2E_OUT/agent.log" 2>&1 &
pids+=($!)
for _ in $(seq 30); do curl -sf -o /dev/null http://127.0.0.1:8090/api/companion/state && break; sleep 1; done

echo "== browsers"
if ! $PY e2e/flow.py; then
  echo "== failed; last lines of the logs (all logs and screenshots are in e2e/out)"
  for log in server agent fakevmix; do echo "--- $log"; tail -n 40 "$E2E_OUT/$log.log"; done
  exit 1
fi
