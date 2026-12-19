# Vitrine

Guests upload photos and videos through a link, or pick from what others already uploaded. The files are converted for vMix, synced to the vMix PC, and shown on a projector mix from a tablet with one tap: tap again and the projector goes back to the banner.

```
Guests ──upload link──▶ Vitrine server (Portainer: Django + worker + ffmpeg + nginx)
                              │  WebSocket + file sync over Tailscale
                              ▼
              Agent on the vMix PC (Windows service + tray companion)
               ├─ files in a local folder, per guest
               ├─ controls GM_A / GM_B in vMix, fades them onto your projector mix
               └─ serves the tablet pages on the LAN ◀── back tablet + pulpit tablet (paired by QR)
```

## Screenshots

*All names and pictures are made up.*

| Back tablet | Pulpit tablet |
|---|---|
| ![Back tablet: guest chips, six tiles, one live on Mix 2](docs/screenshots/back-tablet.png) | ![Pulpit tablet: a guest's set with a video playing](docs/screenshots/pulpit-tablet.png) |
| Tap a tile to put it on the projector mix, tap again for the banner. | Only the guest's set, with the controls you allow. |

| Cue panel | Pulpit settings (from the back) |
|---|---|
| ![Cue panel with filmstrip and markers](docs/screenshots/cue-panel.png) | ![Drawer to choose what the pulpit shows](docs/screenshots/pulpit-settings.png) |
| Pick a start point off-air: filmstrip, markers, ±10/30 s. | Choose the pulpit's set, page, buttons and theme. |

| Guest link: my set | Guest link: library |
|---|---|
| <img src="docs/screenshots/guest-set.png" alt="Guest page with the guest's ordered set" width="300"> | <img src="docs/screenshots/guest-library.png" alt="Guest page picking files from the library" width="300"> |

| Backend: service and guest links | Settings on the vMix PC |
|---|---|
| ![Backend service page with guest links and QR codes](docs/screenshots/backend-service.png) | ![Agent settings page: connection, status, projector](docs/screenshots/companion.png) |

## What it does

- **Photos, videos and audio** (MP3, M4A, WAV…). Audio plays with the default input staying on the projector, or shows its cover/title card, as you choose.
- **Organizations, locations and roaming people**: each venue's vMix PC (location) gets only its own events and downloads their files before the day. A person keeps **one link** for every event and location, can belong to several organizations, and can have an account (email and password) whose files go with them; organizations can share media with each other.
- **Alerts** to Telegram or email (uploads to approve, with Approve / Reject buttons right in Telegram; guests asking for the screen; files that couldn't be converted; first uploads; a morning summary on event days; vMix PC offline; "all files ready for tomorrow?") and **nightly backups** of the database and media to a NAS, S3, Azure, FTP/SFTP or SMB.
- **Personal link** with a QR code, protected by a **PIN** asked once per device (devices can be signed out from the backend). Guests upload (resumable, so venue Wi-Fi dropouts don't matter), pick files from the shared library, put them in order, and add named start points (markers) to videos.
- **Approval queue** before anything can be shown, plus a library with filters ("not used for 90 days"), bulk delete, a 30-day trash and private files.
- **Conversion** on the server: photos to 1920×1080 with EXIF rotation and a blurred fill for portrait shots; videos to H.264 1080p at your project's frame rate, AAC 48 kHz; thumbnails and a filmstrip for cueing.
- **Agent** on the vMix PC: downloads only what the active service needs, checks every file, slows down downloads while something is live, and keeps working when the internet is down.
- **Back tablet** (`/screen`, role back): all guests, 6 tiles per page, tap = live on your mix, tap again = default input. Sending/live states confirmed by vMix, video progress, From start, ±10 s, pause, markers, Resume where you stopped, clips (mark in / mark out, hold or fade at the end; one video can be in a set several times), a cue panel with filmstrip to pick a start point off-air, and seamless jumps (A/B crossfade). Sends a guest's set to the pulpit and sets what the pulpit shows.
- **Pulpit tablet** (role pulpit): only the guest's tiles and pages, with the options you allow from the back. Dark or light theme.
- **Pulpit tablet tips for guests**: the guest link has an illustrated "how the pulpit tablet works" page (pages, what's live, vMix status, photos, videos and songs, Resume, markers).
- **Bitfocus Companion module** ([companion-module-vitrine](https://github.com/silvansan/companion-module-vitrine)): guest and file buttons, Clear screen, transport, markers, and a `live_kind` variable to drive lights and mics with triggers.
- **Tray companion** on the vMix PC: connection (server address, token, folders), restart/start/stop of the agent, projector mix, default input by vMix name (pick again when the banner changes), transition, video-end behaviour, tablets and pairing, the log.

## Quick start

1. **Server**: deploy `deploy/docker-compose.yml` as a Portainer stack, point a Nginx Proxy Manager host at `vitrine-nginx:80`. See [docs/server.md](docs/server.md).
2. **Agent**: in **Locations & tablets** (`/manage/agents/`) add a location and create its agent token. On the vMix PC double-click `vitrine-agent.exe` (it installs or updates itself and opens its settings page), then paste the server address and token under **Connection**. See [docs/agent.md](docs/agent.md).
3. **Tablets**: pair each tablet by scanning a QR code from the backend or the tray companion.
4. **Use it**: create an event at that location, add people, send them their links. See [docs/usage.md](docs/usage.md).

All of this is also on the server itself at **`/docs/`**: a searchable knowledge base built from this README and the `docs/` folder (press `/` to search). How organizations, locations and roaming people fit together: [docs/organizations.md](docs/organizations.md).

How it works inside (data model, vMix control, pairing, offline behaviour, APIs): [docs/architecture.md](docs/architecture.md). Moving it into Integr8 later: [docs/integr8.md](docs/integr8.md).

## Repository

| Path | What |
|---|---|
| `server/` | Django project; the app `guestmedia` holds everything (models, guest page, backend, agent API, conversion) |
| `deploy/` | Portainer stack, nginx image and config, environment template |
| `e2e/` | End-to-end test: `run.sh` (starts everything), `flow.py` (the browsers), `seed.py` (test data) |
| `agent/` | Go agent: `cmd/vitrine-agent` (service), `cmd/vitrine-tray` (tray icon), `cmd/vitrine-fakevmix` (vMix stand-in for testing) |
| `agent/internal/web/static/` | Tablet app and companion page (plain HTML/JS, embedded in the agent) |
| `docs/` | Setup and operating guides |

## Releasing

**Actions → release → Run workflow**, choose *patch*, *minor* or *major* (or type an exact version such as `0.2.0`). It tags `main`, creates the GitHub release, attaches the agent files (`vitrine-agent.exe`, `vitrine-tray.exe`, …) and pushes the server images tagged with the version (`latest` follows `main`). Its notes say what changed and what to update (server, vMix PCs or both) — see `.github/scripts/release-notes.sh`. The Companion module has the same button in its own repository.

## Development

```bash
# Server (SQLite, no Redis needed; Celery runs inline)
cd server && pip install -r requirements.txt
python manage.py migrate && python manage.py createsuperuser
python manage.py test guestmedia
daphne -p 8000 vitrine_server.asgi:application

# Agent against a fake vMix
cd agent
go test ./...
go run ./cmd/vitrine-fakevmix &
go run ./cmd/vitrine-agent run -config ./dev/config.json

# End to end in real browsers (needs ffmpeg, Go, and pip install playwright && playwright install chromium)
e2e/run.sh
```

`e2e/run.sh` starts the server on a fresh SQLite database, a fake vMix and the agent, then `e2e/flow.py` drives a guest phone, the back tablet and the guest's tablet view: PIN, upload of a photo and a video, conversion, download by the agent, both files on the mix, back to the banner, and the guest page in German. Logs and screenshots land in `e2e/out/`. It uses ports 8000, 8088 and 8090.

GitHub Actions runs both test suites and the end-to-end test (its screenshots and logs are attached to each run as *e2e-screenshots-and-logs*), publishes `ghcr.io/silvansan/vitrine-server` and `ghcr.io/silvansan/vitrine-nginx` (the images the Portainer stack pulls), and builds the Windows executables (attached to releases for `v*` tags).
