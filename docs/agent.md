# Agent on the vMix PC

The agent is one Windows service (`vitrine-agent.exe`) plus a tray icon (`vitrine-tray.exe`). It downloads the files, controls vMix, and serves the tablet pages on the venue network. It uses almost no CPU: conversions happen on the server.

## 1. Prepare vMix

- **Settings → Web Controller**: enable it (port 8088). The agent only talks to `127.0.0.1:8088`, so no password is needed.
- Decide which **mix** feeds the projector (e.g. Mix 2) and which input is the **default** (e.g. your banner).
- Optional: add two **List** inputs named `GM_A` and `GM_B` and save them in your preset. If they're missing, the agent tries to create them on the first take.

## 2. Install or update

1. Download **`vitrine-agent.exe`**: on the vMix PC open `https://<your server>/download/agent` (no login; always the latest version), or use **Download the agent** on **Locations & tablets**, or take it from the latest GitHub release (it carries the tray icon program inside it; from 0.1.29 that one file is all you need) and put it anywhere, e.g. Downloads.
2. **Double-click `vitrine-agent.exe`** and allow the Windows permission prompt. It:
   - stops the agent and tray if an older version is running,
   - copies itself and `vitrine-tray.exe` to `C:\Program Files\Vitrine\`,
   - installs (or updates) the `VitrineAgent` service, which starts at boot and restarts itself after a crash,
   - opens TCP port 8090 in the Windows firewall for all network types (venue networks are often marked Public),
   - starts the tray icon (and sets it to start at every logon),
   - opens the settings page in your browser.
3. In the settings page, under **Connection**, paste the **server address** (e.g. `https://vitrine.yourdomain.ch`) and the **agent token** from the backend (**Locations & tablets**, on the location of this PC), then **Save and restart agent**. The agent checks the connection before saving.

**Updating** is the same: unzip the new version and double-click its `vitrine-agent.exe`. Your settings, tablets and downloaded files are kept (they live in `C:\ProgramData\Vitrine\`).

### Automatic updates (from 0.1.28)

From version 0.1.28 the agent updates itself from the GitHub releases; install 0.1.28 by hand once, later versions come by themselves. Settings page → **Updates**:

- **Install new versions: Automatically** (the default): it checks GitHub every 6 hours and installs a new version **at night (2–5 am)** or **in the first 10 minutes after the PC starts**, and only while nothing is on the projector and no audio plays. **Only when I press Update now** turns that off.
- **Update now** installs it straight away (it asks first if something is on the projector; the projector keeps what it shows, the tablets reconnect after a few seconds). **Check now** looks for a new version; **What's new** opens the release.
- How it works: it downloads `vitrine-agent.exe` from the release, checks it against the release's `SHA256SUMS` and that it starts, then the new version stops the service, replaces `C:\Program Files\Vitrine\vitrine-agent.exe` (the old one is kept as `vitrine-agent.old.exe`), starts the service and checks that it keeps running for 20 seconds. If it doesn't, the old version is put back and started. The page then shows "Updated to …" or why it failed; details are in the agent log.
- It needs the agent installed as the Windows service (the normal install) and access to github.com.
- The tray icon comes along (from 0.1.29): the agent carries the matching `vitrine-tray.exe` inside it and puts it next to itself on every install and update. A running tray notices the agent has a new version, starts the new tray and closes itself, so the icon blinks once and stays.
- A failed automatic update is tried again after 24 hours.

### Tray menu

| Item | Does |
|---|---|
| Open settings… | Connection, projector mix, default input, tablets, status, log |
| Pair a tablet… | Shows a pairing QR code |
| Open media folder / Open log | Opens them in Explorer / Notepad |
| Restart agent | Restarts the agent (no admin rights needed); tablets reconnect by themselves |
| Start agent / Stop agent | Starts or stops the Windows service; Windows asks for permission |
| Close tray icon | Closes only the icon; the agent keeps running |

### Connection settings

All of these are in **Open settings… → Connection** (the first two) and **More connection settings**. They are saved in `C:\ProgramData\Vitrine\config.json`, which you can still edit by hand if you prefer (then use **Restart agent**). They can only be changed on the vMix PC itself, not from the back tablet.

| Setting | config.json key | Meaning |
|---|---|---|
| Server address | `server_url` | The Vitrine server: your public domain, or `http://<tailscale-ip>:8080` |
| Agent token | `agent_token` | From the backend (Locations & tablets); shown only as its first characters |
| Media folder | `media_dir` | Where files are kept; vMix plays them from here. Use a local disk |
| vMix address | `vmix_url` | Keep `http://127.0.0.1:8088` when the agent runs on the vMix PC |
| Tablet port | `listen` | Port for the tablets (default 8090) |
| Network the tablets use | `advertise_adapter`, `advertise_ip` | The address in the QR codes and the tablet link. *Automatic* prefers a network with a router over VPNs, virtual machines and separate NDI/Dante networks (Tailscale is skipped). If it picks the wrong one, choose the network adapter: its address is followed when it changes. *Another address…* sets a fixed one (`advertise_ip`) |
| vMix Mix parameter offset | `mix_param_offset` | vMix's API `Mix` parameter = mix number + this. With `-1`, Mix 2 is sent as `Mix=1`. Check with **Show default on the projector**; if the wrong mix switches, try `0` |
| Download limit while live | `live_throttle_kbps` | KB/s while something is on the projector; `0` = no limit |

Command line, if you ever need it (as administrator): `vitrine-agent setup` (same as double-click), `install` (register the service from the exe's current folder), `uninstall`, `start`, `stop`, `run` (in the console, for testing), `version`. Log file: `C:\ProgramData\Vitrine\agent.log` (also under **Agent log** in the settings page).

## 3. Companion (tray icon → Open settings)

The companion is a page at `http://127.0.0.1:8090/companion` (on the vMix PC, its own network IP works too); the back tablet can open it as well, without the Connection section, the API keys and the log. It sets, for this PC:

- **Session**: which active service the tablets show.
- **Projector output**: the mix the tablets switch.
- **Default input**: chosen by number and name from vMix's live input list. The agent stores vMix's input key, so the right input is found even if numbers shift; if the banner changes, pick the new one here.
- **Transition** and duration for taking media, and separately the **transition back to the default** (choose **AlphaFade** when the default input has transparency and Fade looks like a cut). Only transitions that can target the projector mix are listed; vMix's Transition 1–4 buttons and stingers act on the main output, so they aren't offered.
- **Play the sound of videos (and audio cards) in vMix** (on by default): Vitrine turns the audio of `GM_A` / `GM_B` on while a video is live and off when it leaves (it also turns vMix's *Audio Auto* off for them). vMix's Audio Auto only follows the main output (Mix 1), so a video on Mix 2 or higher would otherwise play silently. The inputs' audio goes to the Master bus unless you route it elsewhere in vMix. Untick to manage the audio in vMix yourself.
- **Fade the sound in and out (ms)** (800 by default; 0 = cut): the sound of videos and audio files fades in when they start and fades out when they leave the screen, are replaced or stopped; a jump inside a video crossfades the sound with the picture. Each input's own volume in vMix is kept: Vitrine fades up to it and puts it back afterwards. vMix's fade only takes whole numbers, so a volume like 84.63 is faded to 85; if vMix refuses a fade anyway, the volume is set at once so the sound is never left silent. Vitrine remembers each input's own volume to fade back up to, but never a volume read while one of its own fades is running (stopping an audio and starting the next within the fade used to leave it fading up only part-way, e.g. to 30). Errors from vMix now include vMix's own reason (e.g. *Input not found*).
- **Audio files: keep the default input on the projector** (on by default): only the sound plays, through a third List input (`GM_AUDIO`, created if missing; make sure its audio goes to your Master bus in vMix). Untick it to show the audio's cover/title card on the projector like a video. The fader of `GM_AUDIO` is managed by the agent: it fades up when a file starts and back down when it stops, and it is checked after every start, so a quick stop-and-play on the tablet no longer leaves the music playing silently.
- **Go back to default when a video ends**, **jump mode** (crossfade between GM_A/GM_B, or jump in place), input names.
- **Tablet address**: the address of the tablet view on this PC (`http://<LAN IP>:8090/screen`) with a QR, for tablets that are already paired. The permanent link in the backend (Locations & tablets → *Tablet link*) points here too and keeps working when the IP changes.
- **Tablets**: the paired list, unpair, and **Show pairing QR** (signed by the server when online, by the agent itself when the server is unreachable). Each QR also comes with a 6-digit code, for tablets that can't scan: type it on the tablet at the address shown. The back tablet makes the same codes under **Tablets → Pair a new tablet** (`POST /api/pair-new`, back role).
- **Integrations (Bitfocus Companion)**: API keys for controllers (only on the vMix PC itself). See below.

The tray icon turns red while guest media is live and grey when vMix or the agent isn't reachable. Only one tray icon runs per user; starting `vitrine-tray.exe` again does nothing. **Close tray icon** closes just the icon: the agent keeps running as a service.

## 4. Bitfocus Companion (Stream Deck)

The module lives in its own repo, [silvansan/companion-module-vitrine](https://github.com/silvansan/companion-module-vitrine): guest buttons, file buttons for the selected guest, Clear screen, play/pause/seek, markers, pulpit page, and variables like `live_kind` for triggers (dim the lights and open the Wing playback channel while a video plays).

1. On the settings page, under **Integrations**, click **Create API key**. The key is copied right away, and **Copy key** copies it again (it is shown once; only its hash is stored). **Revoke** stops it at once.
2. Download the module: `https://<your server>/download/companion` (or **Download the Companion module** on **Locations & tablets**) gives the `.tgz` of its latest release. In Companion, import it (**Modules → Import module package**), add a **Vitrine** connection with the agent address, port 8090 and the key.
3. If Companion runs on another PC, the agent must listen on the LAN (`"listen": "0.0.0.0:8090"` under Connection settings; the installer's firewall rule already allows port 8090).

A key acts like a back tablet. It is sent as `Authorization: Bearer vik_…` or, for the WebSocket, as `/ws?key=vik_…`. Besides the tablet endpoints, integrations can address files by number: `POST /api/take {"guest": 2, "file": 3, "from": "start"|"resume"}` (1-based, in tablet order, counting only files on this PC; a clip counts as its own file and plays from its mark in to its mark out) and `POST /api/pulpit {"guest": 2}`.

File buttons in Companion show the file's picture (photo, video frame or audio card). The module fetches it as a small PNG from `GET /m/thumb/{id}?w=72&h=41&dim=0` (`w`, `h` up to 512 pixels, scaled to cover and cropped in the middle; `dim` darkens it by 0–90 %). Without `w`/`h` the address gives the tablet's JPEG as before. Agents older than this give only the JPEG, so the buttons stay text-only until the agent is updated.

## Files on disk

```
D:\Vitrine\media\<guest>\<id>-<name>.jpg|.mp4    played by vMix
C:\ProgramData\Vitrine\thumbs\                     tablet thumbnails and filmstrips
C:\ProgramData\Vitrine\state.json                  settings, tablets, last manifest, positions
```

The agent receives the active events of its location that are on now (a several-day or ongoing event counts every day), ended yesterday, or start within `VITRINE_PRESYNC_DAYS` (14) days, and downloads their files ahead of time. Files that leave all of them are removed at the next sync (unless they're on air). Moving this PC to another venue: in the backend, assign its agent to that location (**Locations & tablets**); nothing changes on the PC.

## Testing without vMix

`vitrine-fakevmix.exe` pretends to be vMix on port 8088 (inputs "Banner Sunday" and "Camera 1", Mix 2–4) and logs every function call. Stop real vMix first, run the fake, then `vitrine-agent run`.

## Running the agent on another PC

Not the recommended setup, but possible: set `vmix_url` to `http://<vmix-pc>:8088`, enable the Web Controller on the network, and make sure the vMix PC can read `media_dir` at the same path (for example a share mapped to the same drive letter). See the discussion in docs/architecture.md.
