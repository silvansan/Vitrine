# Using Vitrine

## Full screen

The **full-screen button** (four corners, top right) hides the browser's address bar and tabs; press it again or swipe from the edge to leave. It works on Android tablets and computers. Safari on iPhone, and on some iPads, can't put a page in full screen (it would show the small keep-awake video full screen instead): there the button opens the **Add to Home Screen** steps, and the tablet view opened from that icon has no browser bars. The button then stays hidden on that tablet.

The tablet pages (back, pulpit and a guest's own tablet view) don't zoom: pinching and double-tapping do nothing, so a quick second tap on a tile never enlarges the page. Scrolling through the pages of files still works. The pages also fit the screen exactly: nothing scrolls up or down, only the tiles slide sideways from page to page (a guest's tablet view too, in any browser size).

The **Add to home screen** button (a tablet with an arrow, next to it) is the best option for a pulpit tablet: opened from the Vitrine icon, the tablet view starts without browser bars and stays that way. The button shows how to do it on that device (Chrome's own install prompt where the browser offers one).

- **iPad / iPhone:** Safari → Share → *Add to Home Screen*. iOS keeps the home-screen app's sign-in apart from Safari's, so the sheet also shows a **6-digit code**: open Vitrine from the new icon and enter it (valid 10 minutes). The tablet then works from the icon, keeping its name, role and settings, and the Safari tab is signed out. Wrong codes are limited to 10 a minute.
- **Android:** Chrome menu ⋮ → *Add to Home screen* / *Install app*. The sign-in is shared, nothing to enter. Over the local network (http) Chrome may still show its address bar: tap the full-screen button once.
- The button hides itself when the view is already opened from the home screen.

## Which event the tablets show

The tablets show the location's name and the event they are on (e.g. *Vitrine · Zurich hall* / *Youth night · Wed 25 Nov*); the pulpit shows it under the guest's name. The vMix PC receives the location's upcoming events, and by default follows **today's or the next event** (*Automatic*). On the back tablet, the event menu under the title switches to another one, e.g. to prepare Sunday on Wednesday; choose *Automatic* again afterwards. All tablets follow the choice.

## Organizations, locations, events and people

- An **organization** has its staff, people, locations and library. With more than one, pick the one you work in at the top left of `/manage/`.
- A **location** is a venue or hall with one vMix PC (its agent): **Locations & tablets**.
- An **event** happens at a location over a period: **From** and **Until**. One day (both the same, the default), several days (a 3-day conference is *one* event), only a start (runs until you stop it), or neither (an ongoing event, e.g. "Sunday services"). It used to be called "service" and had one date.
- A **person** has **one permanent link** for every event. Their uploads, markers and library follow them to any location you add them to. Their link opens their next event; if they are in several, they switch at the top of the page.
- A person can **belong to several organizations**, with the same link, PIN, account and their own files in each. See [People in several organizations](#people-in-several-organizations).

## People in several organizations

- **Add someone from another organization**: on **People**, enter their account email or paste their link and press *Add to this organization*. They are in your organization straight away, and you can add them to your events. Nothing changes for them except that your events appear in their event switcher.
- **Super-admins** tick a person's organizations on their page (**Organizations**), the same way as for team accounts.
- **Remove from an organization** (on their page): their past events there stay as history, they leave its upcoming events, and their files stay theirs. Staff can only *Delete person* when the person is in just their organization.
- **Their files go with them.** Files they upload are approved by, and stay in the library of, the organization of the event they uploaded for, and they can use them in any of their events. On each event they pick from that event's organization's library (plus what is shared with it), never another organization's.
- Staff only see a person's events and uploads in their own organizations.

## Guest accounts (email and password)

On their page a person can choose **Create an account**: an email and a password (at least 8 characters). Then they can sign in at **`/me/`** on any phone or computer without their link, and the password also unlocks their link on a new device instead of the PIN. Their link keeps working either way. Staff can set or correct the email on the person's page; if they forget the password, **Reset password** on their page clears it and signs out every device, and they choose a new one after opening their link with their PIN.

### Telegram for guests

On **My account** a guest can also **Connect Telegram** (optional): they open the server's bot and press *Start*, in their own private chat (groups are refused). Then:

- **Forgot the password?** `/me/` → *Forgot your password?* → their email: the bot sends a sign-in link that works once, for 30 minutes. It signs that device in and lets them choose a new password without the old one.
- **Forgot the PIN?** The PIN screen shows *Get a sign-in link on Telegram*, same kind of link.
- They get a message when staff add them to an event, with their link.

The person's page in `/manage/` shows whether Telegram is connected. Without Telegram, staff still reset passwords and PINs as before. It uses the same bot as the staff alerts (**Settings**).

### Report a problem

A guest's page has **Report a problem**: a short message to the super-admins, with the guest's name, organizations, event and contact. It goes to the Telegram chats of organizations that have a super-admin on their staff and by email to super-admins, and it is listed under **Team → Reports from guests** until someone presses *Handled*. At most 5 reports per guest per hour.

The agent of a location receives its active events that are on, ended yesterday, or start within the next two weeks (`VITRINE_PRESYNC_DAYS`), and downloads their files **before the day**. Events that are on today come first, so the tablets open on them. The "ready for tomorrow?" alert runs the day before an event starts. Add someone to next month's event in Geneva and their files are on the Geneva vMix PC as soon as that event is within the window.

## Links are protected by a PIN

Every person has a 6-digit **PIN** next to their link (event page and person page). The first time a phone or computer opens the link, it asks for the PIN; that device is then **remembered until it is signed out**, so speakers type it only once. Their set and uploads stay available to them between events.

- **Send the PIN separately** from the link: say it, text it, or put it in a different message. **Copy link + PIN** on the person page copies both if you prefer one message.
- After **5 wrong PINs** the link locks for 15 minutes; the person page shows it and has **Unlock**.
- **Signed-in devices** on the person page lists every device (browser, system, when, IP). **Sign out** one, or **Sign out all**. A person can also sign out a phone that isn't theirs from their own page.
- **Change my PIN** on their page lets a person replace your PIN with their own (they type the current one first). Their own PIN is stored like a password: you can't see it any more, the person page shows "chosen by …" with when and from which device.
- **New PIN** gives them a new PIN you can see and send; devices already signed in stay signed in unless you sign them out.
- **Reset: let them choose** clears the PIN and signs out every device; the next phone that opens the link chooses a new PIN. Use it when someone forgot the PIN they chose.
- **New link** changes the link *and* signs out every device: use it when a link has leaked.
- Staff signed in to `/manage/` open people's pages without the PIN. The pulpit-tablet tips page needs no PIN.

## Before an event (backend, `/manage/`)

1. **Locations & tablets → Add a location**, then **Create agent token** for its vMix PC (once per venue).
2. **Events → New event** (name, From / Until, location). Press **Clear** next to *Until* for an event without an end, next to both for an ongoing one (phone date pickers often have no way to empty a date). Keep it **active** so the location's agent receives it. Tick **auto-approve** only for events where you trust every person.
3. **Add people** on the event page: pick someone you already know or create a new person. **Copy link**, or print/show the QR. **Open their set here** lets you fill a set for someone. **People** lists everyone with their upcoming events; a person's page has **New link** (the old one stops working), **Add to** another event, and their uploads.
4. People open their link on their phone:
   - **Use it**: when their set for this event is empty, they can start from their set of an earlier event.
   - **Upload**: photos, videos and audio from the gallery. Uploads resume after Wi-Fi dropouts while the page stays open. Each upload goes **straight into their set** for the event chosen at the top of the page, at the end of the list, so there is nothing to add afterwards. Until the team approves it, it shows *Waiting for approval* in their set and the tablets don't show it yet; when the event has **Auto approve** on, it is approved as soon as it is converted.
   - **Library**: pick files others uploaded ("This event", "Earlier events", "My uploads", and "Shared" from other organizations) and **Add to my set**.
   - **My set**: drag by the ⠿ handle to change the order; **Options** to remove a file, mark own uploads private, and add markers to videos (name + time, e.g. "Baptism · 1:12"). For a video, **Options** also shows a player: pause where you want a start point and press **Add marker here**. Markers show up as jump buttons on the tablets and in the cue panel.
   - **Clips** (videos): to play only a part, open **Options** on the video and set a **Mark in** and **Mark out** (type the time, or play the preview and press *Mark in here* / *Mark out here*; the markers jump the preview), give it a name and choose what happens at the mark out: **hold the last frame** (paused on screen until the next item) or **fade to the background**. **Make this a clip** trims this entry; **Add as another clip** puts the same video in the set once more, right after it, with these marks, so one video can give two or three separate parts ("Baptism", then a photo, then "Prayer"). Each clip is its own tile, can be dragged anywhere, and its preview plays only the clip. **Whole video again** removes the marks. Leaving the mark out empty plays to the end.
   - **Tips: learn how to use the tablet at the pulpit** (link under the greeting, `/g/<token>/tablet/`): a short illustrated guide to the pulpit tablet: the name at the top, changing pages, how to tell what is live, the vMix indicator, tapping a photo, video and song controls, Resume / From start, and markers. Worth sending to speakers who haven't used it before.

While a video converts, its tile in the Library shows a progress bar and the time left ("Converting · 42% · about 1 min left"; "Waiting to be converted…" while others go first), and the thumbnail appears by itself when it's ready. Thumbnails are made to be recognized at a glance on the tablets: black bars inside a video are cut away and a typical frame is used (not a black first second); landscape pictures fill the tile, and portrait ones are shown whole on a blurred copy of themselves. **Cleaning up old events** (off until you set it, **Settings → Storage**: *Move files of past events to the trash after … days*): every night, files uploaded for an event that ended that many days ago go to the trash. Kept anyway: favorites, files in the sets of events that haven't ended that long ago (or have no end date), and files used on screen recently. The trash is emptied after `VITRINE_TRASH_DAYS` (30) days, so a file can be restored from the Library's trash until then. The card shows the last cleanup. Thumbnails made before 0.1.30 are made again by themselves in the background after the update, and the vMix PCs pick them up within a few minutes. How fast videos convert is chosen in **Settings → Storage**: *Fastest* (the default) has them ready soonest but makes files about 2–3× bigger, which also takes more disk and a longer download to the vMix PCs; *Smallest files* is the slowest.

Tip: videos that are already H.264 1920×1080 at your project frame rate (`VITRINE_VIDEO_FPS`) are ready in seconds, because they are copied instead of converted.
5. **Waiting for approval** on the event page: approve or reject. Rejected files never reach the vMix PC. Converted files appear on the tablets as soon as the agent has downloaded them.

## Editing and deleting

Everything can be changed or removed from `/manage/`; `/admin/` is only needed for raw data.

| What | Edit | Delete |
|---|---|---|
| **Event** | Its page → *Settings* (name, From/Until with **Clear**, location, active, auto-approve). **Duplicate** makes a copy with new dates, optionally with its people and the files in their sets (e.g. next year's edition). | Its page → *Delete event*, typing the name to confirm. Its sets go; people, their links and all files stay. Untick *Active* to hide it from the vMix PC without deleting it. |
| **Person** | Their page: name, events, link, PIN, signed-in devices. | Their page → *Delete person*: the link and PIN stop working and their own sets go, but **their files stay in the organization's library** (still shown as from them, usable as banners and in other people's sets); files they had marked private become normal library files. Remove them from one event only on the event's page. |
| **File** | Add: Library → **Add photos, videos or audio** (for the organization or a person, optionally straight into their set in an event), or the same box on a person's page. Staff uploads are approved right away. Library → select files → **Add to the set of…** puts existing files in someone's set. Its page in the Library: name, markers, private/shared, approval. | Library → *Move to trash* (30 days, *Restore*) → *Delete for good*. |
| **Location / vMix PC** | Locations & tablets → *Rename or delete location*; new token, unpair tablets. | Same place: *Delete location* (its events stay, without a location), *Delete agent*. |
| **Organization** | Organization: name, sharing, staff, alerts. | Superusers, Organization → *Delete*: only once it has no locations, people or files. |
| **Staff accounts** | Superusers, **Team**: add (a password is made for you and shown once, ready to copy), organizations, superuser, *Can sign in*, new password. Everyone: **My account** for name, email and password. An account in no organization yet signs in to **Join an organization**: it picks one and asks; superusers get the request in Telegram (the chats of organizations they're staff of) with **Approve** / **Deny**, by email if no such chat is linked, and on **Team → Asking to join**. | Team → the account → *Delete account* (you can't delete or demote yourself, nor the last superuser). |

## Settings (superusers)

**Storage**: how full the disk is and what takes the space; a warning on Events and an alert when it is nearly full. See [Storage and more space](server.md#storage-and-more-space).

**Move to another server**: one archive with the database, all files and the pairing key, to download or to import on a new Vitrine from a link. See [Moving to another server](server.md#moving-to-another-server).

**Settings** in `/manage/` holds what the whole server shares: how alerts are sent (Telegram bot, email server), when the "ready for tomorrow?" check and the morning summary run, and where and when backups go (folder/NAS, S3, Azure, Google Drive, OpenDrive, FTP, SFTP, SMB or another rclone remote), with a connection test, **Back up now** and the backup history. Email providers like Brevo have a preset that fills in the server details. Who receives alerts is chosen per organization on **Organization**: **Connect Telegram** links your team group (or your own chat) by tapping a link, no chat id needed, and uploads can then be approved or rejected right in Telegram with buttons under each one; see [Alerts to the team](server.md#alerts-to-the-team).

On a phone, `/manage/` shows the sections as a row you swipe sideways, forms one field per line, and wide tables scroll sideways.

## Sharing between organizations

On **Organization**, tick the organizations that may use your shared files, and either share every approved, non-private file or only those you mark **Shared** (library: select files → **Share with other organizations**, or on a file's page). Both are needed: a file marked **Shared** is seen by nobody until an organization is ticked, and a ticked organization sees nothing until files are marked (or everything is shared). The Organization page says how many files are shared now. Sharing goes one way: for both directions, each organization ticks the other. Their staff see them under **Library → Shared with us**, their people under **Shared** in the guest library. Their agents download a shared file only when one of their events uses it. Superusers create organizations and choose each organization's staff accounts there.

## Library housekeeping (`/manage/library/`)

Filter by name, guest, type, approval, or **not used for 30/90/365 days** ("used" = shown live from a tablet). Select files and **Move to trash**: if a file is still in a set of an active service you'll be warned first. Trash keeps files for 30 days (**Restore** or **Delete for good**). **Make private** hides a file from other guests' libraries; **Process again** re-runs conversion.

Each file's page has a preview, the original download, the sets it is in, and markers.

## Pairing tablets

Either in the backend (**Locations & tablets → Show pairing QR** on the location, choose Pulpit or Back) or in the tray companion (**Pair a tablet…**). Scan the QR with the tablet's camera while it is on the venue network. A code works once, for 15 minutes.

**Tablet can't scan QR codes** (old camera): on the back tablet open **Tablets → Pair a new tablet** and choose Pulpit or Back (the vMix PC's settings page, *Pair a tablet*, does the same). It shows a QR code **and a 6-digit code**. On the new tablet open the vMix PC's address shown there (e.g. `http://192.168.1.105:8090`): it says *This tablet isn't paired yet*; type the code and tap **Pair**. The code works once, for 15 minutes.

Add the page to the home screen; on iPad use **Guided Access**, on Android **screen pinning**, so the pulpit can't leave the page.

**Tablet link** (Locations & tablets, under each location, with a QR and *Copy link*): a permanent address, `https://<server>/t/<code>/`, that opens that location's tablet view on its vMix PC whatever the PC's IP address is at the moment. The pairing link is used once; bookmark this one instead, or add it to the home screen. A tablet that was paired before lands signed in; a new tablet still needs a pairing QR first. If the vMix PC is offline (or hasn't reported its address yet) the link shows a "not reachable" page that retries by itself every 15 seconds.

Unpair from the companion, or **Unpair** next to the code in the backend (takes effect at the agent's next sync).

## Back tablet

- **Guest chips** filter the tiles; the small screen icon marks the guest the pulpit shows.
- **Tap a tile**: it turns amber (**SENDING…**) and then red (**LIVE · MIX 2**) once vMix confirms. **Tap again** or **Back to default** returns the projector to the default input.
- **Videos**: a playback bar appears: **From start**, **−10 s**, pause/play, **+10 s**, marker buttons, time left. Jumps use the second input and a short crossfade, so the audience doesn't see the picture skip.
- **Resume 0:47** appears on a video that was taken off mid-way. A normal tap always starts from 0:00.
- **Audio files** (MP3 and others) have a note icon or their cover. By default a tap plays only the sound while the projector keeps showing the default input; the tile shows **PLAYING · AUDIO**, the playback bar gets **Stop audio**, and it stops by itself at the end. A picture can be put on the projector while audio plays. To show the audio's cover/title card on the projector instead, untick *Audio files: keep the default input on the projector* in the settings page on the vMix PC.
- **⋯** (in the corner of each video tile) opens the **cue panel**: drag along the bar, tap a filmstrip frame or a marker, nudge ±10/30 s, then **Start here**. Nothing changes on the projector until you press it.
- **Clips** show as their own tiles with a blue label (name and range); their time and bar count from the mark in, ±10 s and markers stay inside the clip, and **Resume** works per clip. At the mark out the agent pauses on the last frame (*then holds*) or fades back to the default input (*then fades out*), within a frame or two; take the next item whenever you're ready. **Play** on a clip that is holding at its mark out plays the clip again from its mark in (not on past the mark out). Audio clips work the same, also when audio plays behind the default picture: at the mark out it pauses (*holds*) or fades out. On the back tablet, **⋯** on a video tile also makes clips: cue to a point and press **Mark in here**, cue on and press **Mark out here**, name it, choose what happens at the end, then **Make this tile a clip** / **Save clip** or **Add as another clip** (the same video once more in that guest's set). **Whole video again** and **Remove this clip** are there too. Clips are saved on the server (it has to be connected) and show on every tablet and on the guest's page.
- **Add marker here**: in the cue panel (at the cued point) or on the playback bar while a video is live (**Marker**, at the current position). Give it a name or leave it empty ("Marker 1:12"). Markers appear on every tablet at once and are saved on the server, also when added offline (they are sent when the connection is back). The back tablet can remove a marker with the × next to it.
- **Send Maria to pulpit**: the pulpit switches to Maria's set immediately.
- **Tablets** button (top right): for each pulpit tablet choose the set, **Jump to page 1**, **Mirror my page**, **Files per page** (4, 6, 8, 9, 12 or 16), what is visible (Clear button, title, switching sets, connection status, basic video controls, free seeking) and its theme.
- **Guest control from their own phone or laptop**: when a guest taps *Ask for access* on their tablet view (see below), every back tablet chimes and shows a pop-up, "Maria asks to project": **Give control**, **Decline** or **Later** (the request then stays as a red banner at the top until you answer; it expires after 10 minutes). A guest with control has a small phone icon on their chip; select the chip to see **Take control back**. Control lasts until you take it back or the end of the day, and only covers that guest's own files. **One location at a time**: someone who is a guest at two locations can control only one of them. If they ask at a second location, the pop-up there says "Dan controls Zurich hall right now", and giving control there takes it back at the first location (its back tablets show "Dan now controls Bern hall"). The Telegram alert says the same. Every action they take shows a short note on the back tablets ("Maria (phone) put … on screen"), and you can take over at any time: tapping a tile or *Back to default* on the back tablet always wins.
- Sun/moon button: dark or light theme for this tablet.
- **Many guests**: the row of guest chips scrolls sideways (finger, mouse drag or mouse wheel); a fade at the edge shows there are more On a narrow screen the buttons next to it (*Give control*, *Send to pulpit*) move to a second line, so the chips always keep room.
- **Sliding through the files**: the tiles are one strip that slides sideways under the finger (or a mouse drag). As it slides, the next column comes in while the first one leaves, so you can stop between two "pages"; it settles on a whole column. The files run down the columns (1 and 2 in the first column, 3 and 4 in the second…). The dots under the tiles show where you are and jump a whole screen; the small arrows do the same. With more than 8 screens the dots become a slider.
- **Files per page** (dropdown next to the dots): how many tiles are visible at once (4, 6, 8, 9, 12 or 16) on this tablet; fewer means bigger tiles. Names, length and buttons lie over the bottom of the picture, and a tile never gets taller than 4:3, so pictures aren't cropped to thin strips. Only on a very low screen Vitrine shows fewer rows so the tiles stay usable. Each tablet remembers its own choice; the pulpit has the same dropdown, and you can also set it from the **Tablets** panel. The guest's own tablet view has the same dropdown, remembered on their device.
- **Screen stays on**: the tablet pages keep the screen from dimming or locking while they are open. Over the vMix PC's http address browsers don't allow the official "keep awake", so Vitrine plays an invisible, silent 2 KB video loop instead; it starts with the first tap after the page opens. To be safe for long services, also set the tablet's own screen timeout (Android: *Settings → Display → Screen timeout*; iPad: *Settings → Display & Brightness → Auto-Lock → Never*), and on an iPad *Guided Access* keeps guests in the page.

## Phones

The tablet pages also work on a phone (upright or sideways): the bars get smaller and the tiles scroll instead of shrinking; the page arrows are left out on an upright phone (swipe or tap the dots). Use Chrome, Samsung Internet or Safari; Brave's HTTPS upgrade blocks the local address unless you turn its Shields down for it.

## Languages of the guest page

People's pages, their PIN screens and their own tablet view come in **English, German (Deutsch), French (Français) and Romanian (Română)**. The page opens in the phone's language when it is one of these, otherwise in English. The picker under their name changes it; that choice is remembered for the person on every phone (and used for their tablet view). The pulpit-tablet tips page, the back and pulpit tablets and `/manage/` stay in English.

To add or correct a translation, edit `server/guestmedia/i18n.py`: each English text has its German, French and Romanian version, with the same `{placeholders}`. A test checks that every text has all three and that the placeholders match.

## Favorites on the guest page

Guests tap the ♡ on a picture (in the library, in their set, or in the **Favorites** tab) to keep it in **Favorites**. Favorites belong to the person, not to one event, so banners and pictures they use often are there at every event. In Favorites they select pictures and press **Add to my set**; pictures already in the set are marked *In my set*. Tapping ♥ again removes it from Favorites (never from the set or the library).

## Ordering a set on the guest page

In **My set**, guests drag a file by its ⠿ handle (left of the picture) to change the order; the list moves under the finger and scrolls near the edges, and the order is saved when they let go. One drag can move a file any number of places (from the bottom straight to 3rd), and drifting left or right off the handle on the way doesn't drop it. With a keyboard: focus the handle and press ↑ / ↓. *Options* → *Move up* / *Move down* does the same.

The bin button at the right of each file removes it from the set at once (the file stays in their library); **Undo** in the bar at the bottom puts it back in the same place for a few seconds.

## Previewing files on the guest page

On their page, guests tap a picture in **My set** (or the ⤢ button on a picture in the library) to see it full screen on black, as it will fill the 16:9 screen; videos and audio play there too. Arrows, a swipe or the keyboard's ← → go to the next file, Esc or ✕ closes.

## A guest's own tablet view

On their page, guests have **Open my tablet**: their set in the same layout as the pulpit, on their phone, tablet or laptop, from anywhere with internet (it goes through the server, not the venue network).

- A big badge at the top shows where they stand: **Ask for access** (red) → **Waiting for the desk… (cancel)** (amber) → **You control the screen** (green). Grey means the vMix PC is offline or the tablets are on another event; nothing can be sent then.
- Without access, taps only play a *practice* run on the page itself (nothing reaches the projector), so they can learn the buttons beforehand.
- Everything sits in one header row (what's on screen, the pages, *Back to the banner*, *My set* and the access button), so the tiles get the rest of the screen. The tip about practice (or, with access, about their taps going to the projector) floats in the bottom corner; ✕ closes it for good on that device.
- With access: tap a tile to put it on screen, **Back to the banner**, and for videos **From start**, ±10 s, pause/play and their markers. They only ever see details of their own files; when someone else's file is live they see "Something else is on screen".
- If the desk takes control back, the badge turns red again and a note tells them.

## Pulpit tablet

Shows the set chosen from the back as numbered tiles, with one slim bar above (name, event) and one below: the status ("Screen shows the banner" / "A picture is on screen"), the pages, **Files per page** (4, 6, 8, 9, 12 or 16; 6 to start with) and, if allowed, **Clear screen**. Also if allowed: the video bar (From start, Pause, markers) and free seeking (cue panel, ±10 s, Add marker here). Free seeking is on by default; untick it in the back tablet's Tablets panel to keep the pulpit simpler. When a speaker asks for a picture they can't find, switch their set or page from the back; the pulpit follows within a second.

## When things go wrong

- **"This file is not on the vMix PC yet"**: it is still downloading; the tile shows *Downloading…*.
- **Red message "vMix didn't switch Mix 2"**: check the projector mix and `mix_param_offset` (docs/agent.md).
- **"No default input set"**: choose it in the companion.
- **Server offline**: tablets keep working with the files already downloaded; new uploads arrive when the connection is back.
- **Someone switches the mix in vMix directly**: the tablets clear the red frame and follow vMix.
