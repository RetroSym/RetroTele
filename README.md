# RetroTele

A small Telegram client for **Nokia S60 3rd Edition** phones (S60v3; tested on the Nokia N79, N82, E72, E71 and N95), in Python for S60 1.4.5.

Modern Symbian Telegram apps such as Symbigram need Qt Quick Components (Symbian^3/Anna/Belle), so they don't install on S60 3rd Edition. RetroTele speaks Telegram's MTProto 2.0 protocol itself, so it doesn't need a PC or a bridge. SHA-1, SHA-256, SHA-512, AES-IGE, Diffie-Hellman and the TL serializer are all pure Python 2.2.

![RetroTele screens](docs/screenshots.png)

## Status (0.34.0)

Tested on a real Nokia N79 (marked *N79* below; the 0.19.3 reaction, typing, presence and saving
changes still need a run on the phone, their log lines are in `E:\retrotele_log.txt`):

- chats: log in (incl. two-step password), read, write, reply, edit, delete, forward, pictures, files, music, emoji (N79)
- search in chats, polls and bot buttons (N79)
- reactions, typing indicators, the Archived entry at the top of All, copy text (to check on 0.19.3)
- voice messages: playing inside the chat, recording and sending (N79, 0.29.0). Not tested on S60 3rd FP1 phones (N82, N95) yet
- Telegram voice calls with current official apps: Telegram Desktop 7.2.9 over call library 7.0.0, both directions, clear audio, handshake about 0.45 s (N79, 0.22.0). Older apps still use 2.7.7 (N79). Not tested on the N82 yet
- sound through the **phone speaker** or the **phone earpiece**, with the **phone's own microphone**; mic boost in calls (Settings), mute, call options (N79)
- the dark theme and its message menu: new in 0.34.0, checked in the PC preview, not yet on a phone

Not supported yet / known issues:

- **Video notes are sent from a file, not recorded in the app** (the Symbian^3 version records them). Record a clip with the phone's camera first, then use *Send video note*.
- **Bluetooth and wired headsets in calls.** They are ignored: calls always use the phone microphone and the phone speaker or earpiece (key 2 toggles); RetroTele asks the phone to keep the call audio on its own speaker/earpiece even when a headset is connected. (Modern earbuds such as the Galaxy Buds 2 Pro connect to the N79 for music (A2DP) only. An experimental Bluetooth routing exists behind a config flag, see docs/CALL-277-SPEC.md.)
- If call audio ever stays silent, restart the phone (the Nokia VoIP audio service can get stuck).

## Symbian^3, Anna and Belle phones (touch): 0.39.2, pre-release

<p>
<img src="docs/screens/808-chat.jpg" width="180" alt="A chat with a video and a sticker">
<img src="docs/screens/808-emoji.jpg" width="180" alt="The emoji panel">
<img src="docs/screens/808-stickers.jpg" width="180" alt="Trending sticker packs">
</p>

Made for all Symbian^3, Anna and Belle phones: N8, C7, C6-01, E7, E6, X7, 500, 603, 700, 701 and 808.
So far it was tested on the 808 only; reports from other phones are welcome.

`pys60/build_sis_808.sh` builds RetroTele for touch phones on **Python for S60 2.0.0**. The build for
S60v3 phones is separate and still uses 1.4.5. The screens follow **Telegram for Android**
(`pys60/tgdroid.py`); yes/no questions and "pick one" lists are the phone's own pop-ups
(`pys60/tgask.py`).

- **proxy**: MTProto (plain, `dd` and `ee` secrets) and SOCKS5 (with or without a user name and
  password) in *Settings > Connection*, with a switch. `t.me/proxy`, `t.me/socks` and `tg://` proxy links
  work from a message's menu, a bot's button and the search. Sign-in, chats, downloads and uploads use
  it; calls do not (they need UDP). When the proxy fails, RetroTele connects directly and says so,
  or keeps to the proxy if you turn that off
- chat list with real profile pictures, unread badges and ticks
- chats with message bubbles, profile pictures beside group messages, pictures, voice messages that
  play in the bubble, files, polls, reactions, day labels, the pinned message and a jump-to-newest button
- in a group, a tap on the picture beside a message opens that person's profile
- typing inside the chat with the phone's own split keyboard, which stays open after Send; an emoji
  panel; reply (swipe a message to the left) and edit
- voice and video calls: front and rear camera, tap the small picture to swap it with the big one. Video can
  also be turned on and off during a voice call (not when the other side is on a current Telegram Desktop)
- a gallery of the phone's photos and videos to pick from (up to 10 at once, with a caption); other
  files go through the file list
- stickers as in Telegram for Android: still, animated and video stickers show and move in the chat;
  behind the smiley are the emoji and the stickers with recent ones, favourites and your packs. Tap a
  sticker in a chat to see its pack and add or remove it, hold one for the menu. *Settings > Stickers*
  has your packs (move, archive, remove), trending packs with a search through all of Telegram, and the
  archived ones. `t.me/addstickers/...` works in the search as well. In a chat, stickers load after messages and pictures
- a camera button in the message field: take a photo or a video with either camera, with flash (off,
  auto, on) or the lamp for video, look at it, add a caption of several lines, send it
- delete messages for yourself or for everyone, one or many (hold a message > *Select*); clear a chat's
  history or delete the chat from its menu
- the picture viewer zooms (double tap or two fingers) and has forward, save and delete
- downloads show how much is there, on the file itself; a tap stops them
- hold the message field to paste
- new messages, groups, channels and contacts; edit your name, bio, username, birthday and photo; shared
  media of a chat; a dark or light chat (*Settings > Chat settings*)
- Settings as in Telegram for Android: notifications, privacy and security, data and storage, chat
  settings, chat folders, devices, language
- round video messages: record up to a minute with either camera, look at it, send it; they play in
  the chat, in their own circle
- voice messages and music (MP3, M4A, AAC, WMA, WAV, FLAC, Ogg Vorbis and Opus) play in the chat, in
  their own bubble, with a line to drag to another place
- videos open full screen inside RetroTele: tap for the controls, double tap the left or right side to
  jump 10 seconds, turn button, swipe up or down to close
- the volume keys work in music, videos, voice messages and calls
- the screens are drawn by the phone's graphics chip (OpenGL ES 2.0). A phone without that chip gets
  the same screens, drawn by the processor, and so does one where the chip turns out to be too slow
- phones with 256 MB of memory keep fewer pictures ready; when the graphics memory is full, RetroTele makes
  room and goes on; without a front camera the rear one is used; on the E6 the screen stays wide

The softkeys are hidden in the chat, which gets their space; the phone's status bar stays.

**Tested on a Nokia 808 with 0.39.2** (30 December 2026): a voice call to an official Telegram app in which
video was turned on, with both pictures; a tap on the picture beside a group message, which opens the profile.

With 0.39.0 (the same day): the proxy settings, a proxy link in a chat, the
way back to a direct connection when the proxy cannot be reached (about 9 seconds), the phone's own
questions and lists; a photo with a caption of three lines, sent and shown; flash and lamp; recording a
video and looking at it; a message of two lines; selecting two messages and deleting them in Saved
Messages. The camera shows its first picture 0.7 to 0.8 seconds after it is started (its start used to
take about 4 seconds), the other camera 1.1 seconds after the switch. Lists move at 61 frames a second,
page slides at 61 to 66. Not tried on a phone: deleting for everyone and actually clearing a history. **No working proxy was
tried on a phone:** MTProto and SOCKS5 were tested on a PC against stand-in proxies only.

With 0.38.0 (29 December 2026), not repeated since: photos and a video with the in-chat camera,
taking, sending and showing them; the picture viewer with double tap and dragging; download progress and
stopping a download; copy and paste; shared media and the jump to a file; the light theme.
Stickers: still, animated and video ones in the panel, in the preview and in a chat, sending, the pack
of a sticker, trending packs, the settings page.
With 0.36.1 and 0.37.0, not repeated since: voice and video calls to a current official Telegram app with
both cameras; voice messages and music in the chat (FLAC, M4A, MP3, Ogg, Opus, WAV, WMA); video
messages; full-screen video; sending from the gallery.
Measured on the 808 in 0.38.0: lists 60 to 61 frames a second, page slides 59 to 63, menus 55 to 66. Also
run on the 808 with the limits for 256 MB phones (lists still 60 to 61) and with the graphics chip turned
off (about 24 ms for a picture).
**Not tested:** any phone other than the 808 (the E6's wide screen was only drawn on a PC); adding, removing or archiving sticker packs, favourites, the pack
search; zooming with two fingers; saving changes to the profile, privacy, folders or devices; incoming
calls; a new sign-in; sending a reaction; forum topics.
Known limits: one account; no emoji-to-sticker suggestions; stickers in the panel stand still; custom
(Premium) emoji show as ordinary emoji; an animated or video sticker takes one to four seconds the first time, until then its
small picture shows; without the graphics chip a sticker is its emoji; videos in the gallery show an icon
and their length, no picture; the loudspeaker button is missing while your own camera is on; a video
takes one to two seconds to start; after a jump to an old message the ones between it and the newest are
not loaded.

Install:

1. The phone must be hacked, with Open4All on (see below): the call helpers need capabilities a
   self-signed package can't get.
2. Install `pips.sis`, then `Python_2.0.0.sis` (Python for S60 2.0.0).
3. If *RetroTele S^3* 0.35.0 is installed, uninstall it. This version has another UID (0xE7A3D5B8) and
   would sit beside it. The login in `RetroTele\` is kept.
4. Install `RetroTele-Symbian3-0.39.2.sis`, on E: or the drive you like.

Sign in with a **QR code** (Telegram > Settings > Devices > Link Desktop Device). The phone-number
login stays as a fallback.

## Requirements: a hacked (unlocked) phone

**RetroTele needs a hacked phone.** Its call helpers (`tgcallaudio.exe` and the other native helpers in `RetroTele.sis`) are built with the capabilities **MultimediaDD, ReadDeviceData and WriteDeviceData**, which are needed for the phone's audio and camera/video hardware. A self-signed package on a stock S60 3rd Edition phone can only be granted the user-grantable capabilities (NetworkServices, LocalServices, ReadUserData, WriteUserData, UserEnvironment, Location), so on a stock phone the install is refused. The rest of the package (the app and the `.pyd` modules) uses only user-grantable capabilities.

On the N79 this means the "Easy Hack Kit" (EasyHackKit 2.0, which installs **RomPatcher+**), with **Install Server RP+** and **Open4All RP+** applied:

1. Hack the phone once with EasyHackKit (see the [unlock guide](https://github.com/RetroSym/symbian-unlock-guide) for the step-by-step).
2. Before installing, open **RomPatcher+**, tick **Open4All rp+** and apply it (a green tick). Use *Options > Add to Auto* so it is applied on every boot.
3. Then install `RetroTele.sis`.

If it isn't on, the install fails with **"Update error"** or **"requested application access not granted"**. Only do this on a phone you own; a hacked phone no longer checks signatures. The same Open4All patch also lets the memory-card fix (below) write to `\resource`.

## Features

- Telegram-style look, dark by default (Settings > *Theme* switches to the light one with the blue header): round avatars (initials or the chat's photo thumbnail), unread badges, online dots, chat bubbles, read ticks
- Tabs in the same order as Telegram for Android: **All**, then your own folders, then **Unread, Personal, Groups, Channels, Archived** and **Contacts**. Switch with left/right.
- Log in with your phone number and the code Telegram sends you, including the two-step verification password
- Read chats and load older messages automatically by scrolling up. Replies, forwards and media show as labels such as `Photo`, `Voice message 0:04` and `Sticker`.
- Write messages and reply to a selected one. Any number key in a chat starts a message. To change the writing language, use Options > *Input language* in the message box and pick one of the languages installed on your phone; it applies to the whole phone.
- **Edit**, **delete** (for you, or for everyone) and **forward** messages
- **Pictures:** photos, GIFs and videos show a preview in the chat (a blurry one at once, then the real picture). Select a message, then *View picture* to see it full screen. Downloads can be turned off in Settings. **Language** (Settings > Language): English, Russian, Ukrainian, German, Spanish, French, Portuguese and Turkish, like the official app; a language is only offered if the phone's font can draw its letters. The chat list, chats, player, call screen, profile, file picker and error messages are translated; long labels end in … instead of running off the screen. The screen stays on by itself during a download or upload.
- **Music and audio files** (MP3, M4A, AAC, AMR, WAV): select the message > *Play audio* (play/pause, position bar, 4/6 skip 10 s; up/down or 2/8 play the previous/next audio of the chat, and the next one starts by itself when a track ends) or *Save audio* to the media folder.
- **Type inside the chat** (new in 0.30.0): press the centre key or any number key and write in the bar at the bottom while the conversation stays on screen. The bar grows to three lines, then scrolls; the centre key sends. If the phone cannot open this text box, RetroTele uses the old full-screen one.
- **Connection** (chat list Options > Connection, new in 0.30.0): choose the first network (for example Wi-Fi) and a backup (for example the SIM's internet). RetroTele starts on the first and moves to the backup when it cannot connect. You can also switch at any time without a restart, or turn on *Ask every time*. The backup may cost mobile data.
- **Voice messages** (new in 0.29.0): press the centre key on one and it plays inside the chat, with a position bar, while you keep reading; press it again to pause. RetroTele decodes Telegram's Opus/OGG itself, because the phone cannot. To send one, use Options > *Record voice message*: the centre key stops, then you can listen (0), send it (centre key) or discard it. Reply, forward, save and delete for a voice message are under Options > *Selected message*.
- **Send files, voice notes and round video notes**: Options > Attach file picks one or more files (any type, with captions). *Send voice note* and *Send video note* send a recording or clip that is already on the phone as a voice message or a round video message.
- **Save any file**: select a document, video, GIF or voice note and choose *Save video* / *Save file*: it downloads with progress, a big-file warning and resume. Saves stay organised and keep the sender's file name, also with *Open file*: pictures in `media\Pictures\`, videos in `media\Videos\`, music and voice notes in `media\Sounds\`, everything else in `media\Files\` (under `E:\RetroTele\` or `C:\Data\RetroTele\`). A file that is already there is not downloaded again. *Save picture (original)* saves a photo at its largest size instead of the 320 px chat preview, named by its date.
- **Open files with the phone's own apps**: *Open file* downloads a PDF/zip/anything and starts the app registered for that type; *Play video* does the same with the phone's video player.
- **Emoji** are drawn as pictures (the phone's fonts have none), and **stickers** show as their big emoji
- **Send stickers**: Options > Send sticker lists your installed sticker packs; pick one, scroll its stickers left/right and press Select to send. Stickers are WebP/Lottie/WebM pictures this phone can't draw, so each one is shown as the emoji it stands for
- An **incoming Telegram call** pops up so you can decline it, call back by phone, or reply with a message
- **Auto-answer calls** (Settings > Auto-answer calls, off by default, new in 0.27.0, not tested on a phone yet): voice calls from the contacts you choose are answered by themselves after 5, 10 or 20 s of ringing, on the speaker or the earpiece. Everyone else rings as usual. During the countdown the call screen says *Auto-answering in N s*, and you can still answer or decline; an answered call shows *Auto-answered* and is written to the log. Video is never turned on by it.
- Live incoming messages with a small banner, or a small global note while RetroTele is in the background (muted chats stay quiet); choose Off / In-app banner / Popup in Settings. Plus read receipts and online status
- **Typing indicator** both ways: they see `typing...` while you write; their typing shows in the chat header and in the chat-list row
- **Reactions**: select a message > React and pick from a scrollable strip of emoji (left/right to scroll, Select to send; the last slot removes your reaction). The chips under the bubble update live
- **Copy link** of a message in a channel or group (a t.me link, pasted like copied text), and **Settings > Clear cache** deletes the cached pictures and audio and shows how much space it freed (files you saved stay)
- **Copy text** from the message menu, then *Paste* it in the message box (this Python has no system clipboard), and the folder tabs show how many chats are unread
- Search your chats and contacts, or open any @username
- **Pinned message**: a chat with a pinned message shows it as a one-line banner under the header; Options > *Pinned message* jumps to it
- **Mark all read** (chat list Options) marks every unread chat of the open tab as read, after asking; the requests go out one at a time so Telegram doesn't make you wait
- **Forum topics**: a group with topics opens on its list of topics (unread count and last message for each); open one to read and write in it as a normal chat, replies stay inside the topic, Back returns to the topics
- **Call** a contact's phone number as a normal phone call
- **Telegram voice calls** with the official Telegram apps: call library 7.0.0 (current apps, for example Telegram Desktop 7.2.9) or 2.7.7 (older apps), with full-duplex audio. Calls are voice only.
- The chat list is cached, so it appears instantly when the app starts
- **Text size** (Settings > Text size, or Options in a chat, new in 0.32.0): message text at 15 (Normal), 13 (Small), 11 (Tiny), 9 or 8, so more of a chat fits on the screen
- **Chat background** (Settings > Chat background): Telegram blue, Mint, Sunset, Lavender, Light grey or Night, solid or gradient
- **Profile** of any chat (Options > View profile): big photo, status, phone, username, bio or description, members, and Mute/Unmute
- **Fast mode** (on by default): received data is decrypted but its SHA-256 integrity hash isn't checked, which makes loading 2-3x faster on the phone. Switch it off in Settings for the full check. Big packets are decrypted in slices so keys keep working meanwhile.

There's no secret chats, no video or GIF **playback** (MP4/WebP/Lottie, which Python for S60 1.4.5 can't decode) in the app. Their files can still be downloaded with *Save file*, and photos at full size with *Save picture (original)*; the downloaded files are shown with their full path, since the phone has no generic "open with" API for the app to call.

### Keys

| Where | Key | Does |
|---|---|---|
| Chat list | Up/down | Move |
| Chat list | Left/right | Switch tab |
| Chat list | Centre | Open chat |
| Chat | Up/down | Scroll a long message, then select the next one (scrolling up loads older ones) |
| Chat | Left/right | Skip to the previous/next message |
| Chat | Centre | On a message: reply / read in full. On the input bar: write |
| Chat | Any number key | Write a message |
| Chat | Right softkey | Back to chats |

## Install

**Requirements: Python for S60 1.4.5. Install it first:** [PythonForS60_1_4_5_3rdEd.sis](https://github.com/manojanasuri16/RetroArchive-files/releases/download/pys60-1.4.5-runtime/PythonForS60_1_4_5_3rdEd.sis) (details: [RetroArchive](https://retrosym.github.io/RetroArchive/sdks/pys60-runtime/)). From 0.19.4 `RetroTele.sis` no longer contains Python.

**Upgrading from 0.19.3 or older:** those packages embedded Python. If the installer refuses the new `RetroTele.sis` (error -30478 / "Update error"), uninstall RetroTele first (your data in `E:\RetroTele\` is kept), install Python for S60 1.4.5 if it is gone, then install the new package.

0. Make sure the phone is hacked and **Open4All rp+** is on (see [Requirements](#requirements-a-hacked-unlocked-phone)).
1. Install `RetroTele.sis`. It holds the app and Nokia's **VoIP Audio Services** (see [What's in RetroTele.sis](#whats-in-retrotelesis)); Python for S60 1.4.5 must already be installed (the installer warns if it is missing). If VoIP Audio Services is already on the phone, the installer keeps it. Choose **phone memory or memory card**: either works, wherever Python for S60 is installed, on a hacked phone (Open4All on, see Requirements). A Python for S60 1.4.5 app on a different drive from Python normally closes at once, because Python's `appuifw` looks for its resource file `appuifwmodule.rsc` on the app's drive. The package includes that file and a tiny native program that the installer runs once to put it in place (see [pys60/rscfix/README.md](pys60/rscfix/README.md)). Tested on a Nokia N79 with RetroTele on the memory card and Python in phone memory. On a phone that isn't unlocked, install RetroTele on the same drive as Python.
2. Open RetroTele and choose an access point (Wi-Fi or packet data), then a backup if you want one. RetroTele has its own built-in Telegram API key, so there is nothing to register. To use your own key instead, create one at <https://my.telegram.org> (API development tools) and enter it in Settings > Telegram API key.
3. Log in with **QR code** (the default): on another device open Telegram > Settings > Devices > Link Desktop Device and scan the code on the phone. Or choose **Log in with phone number**: the code goes to your Telegram app, and if it doesn't arrive, cancel the prompt and pick SMS or a phone call, or switch to QR.

The first connection creates a secure key with Telegram, which takes a few seconds of 2048-bit math on the phone. After that, start-up is quick. Data lives in `E:\RetroTele\` (session, settings). The log is `E:\retrotele_log.txt`.

### Two-step verification

If your account has a cloud password, Telegram wants a hash made with 100,000 rounds of PBKDF2-SHA512. In pure Python on the phone, that takes roughly an hour. You have two options:

- **Enter password (phone)**: keep RetroTele open on the charger and watch the progress in the title bar.
- **Use hash from PC helper**: RetroTele writes `RetroTele\2fa_salts.txt` to the memory card. Connect the phone as mass storage and run `python3 tools/tg2fa.py /path/to/card/RetroTele`, then type the password. Back on the phone, select **Continue**.

This is needed only once, at login.

## Native crypto module

`native/tgnative/tgnative.c` is a small compiled extension (AES-256-IGE, SHA-1, SHA-256, PBKDF2-SHA512) that replaces the pure-Python crypto when it's installed. It's hundreds of times faster: chats, pictures and music download quickly, the integrity check stays on, and two-step login takes seconds. The `.sis` installs it as `C:\sys\bin\tgnative.pyd`. If it's missing or fails its self-test, RetroTele falls back to Python automatically. **About** shows which one is in use.

A prebuilt `pys60/native/tgnative.pyd` is in the repo. To rebuild it, set up a GnuPoc toolchain for S60 3rd Edition FP2 (CodeSourcery GCCE 3.4.3, the S60 3.2 SDK and the PyS60 1.4.5 SDK plugin), then run `SYMBIAN_SDK=/path/to/it sh native/build_native.sh`. With `GCC14` set to the `gcc` folder of [GCC 14.2 for Symbian](https://github.com/klaxons1/gcc-symbian), Opus is built with it and runs about twice as fast.

## Build and test (Linux)

```sh
tools/setup.sh                 # private Python 2.7 + Ensymble (once)
sh pys60/tests/run.sh          # Python 2.2 checks + PC tests (LIVE=1 also talks to Telegram)
sh pys60/tests/preview/preview.sh out/   # PNG screenshots of every screen (python3 + Pillow)
sh pys60/build_sis.sh          # -> pys60/dist/RetroTele.sis
```

`schema/make_schema.py` regenerates `pys60/schema.txt` from Telegram Desktop's `api.tl` and `mtproto.tl` (currently layer 233).

The PyS60 networking pitfalls (main-thread sockets, never `close()`) are the same as in [RetroSend](https://github.com/RetroSym/RetroSend/blob/main/docs/PYS60-NOTES.md). Crypto code follows the Python 2.2 integer rules described at the top of `pys60/tgcrypto.py`, which `tools/check_ints.py` enforces.

## More apps for S60v3 phones

- **[RetroTorch](https://github.com/RetroSym/RetroTorch)**: a torch app: the camera's LED flash as a steady light, plus the screen, keypad and extra lights.
- **[RetroSend](https://github.com/RetroSym/RetroSend)**: send and receive files and text with the LocalSend app on phones and computers, over Wi-Fi.

Like this app, both are Python for S60 1.4.5 apps that install to phone memory or the memory card.

## What's in RetroTele.sis

One file, `RetroTele.sis`, installs everything except the Python for S60 1.4.5 runtime, which you install once yourself ([download](https://github.com/manojanasuri16/RetroArchive-files/releases/download/pys60-1.4.5-runtime/PythonForS60_1_4_5_3rdEd.sis)):

- the app, the native crypto module, the call audio helper (Opus, full-duplex VoIP audio, Telegram call protocols 7.0.0 and 2.7.7), the video helpers (camera/H.264 encoder, the software H.264 decoder for the other person's video), the Bluetooth routing helper and the memory-card fix;
- Nokia's **VoIP Audio Services** system component (needed for two-way call audio; (c) Nokia, from the S60 3rd Edition FP2 API Plug-In Pack), embedded unmodified (UID 0x10207b9e).

The Nokia component belongs to its owner and is included only for convenience; if a rights holder asks, it will be removed from the package. An already-installed copy in the same version is kept by the installer. The phone hack (Open4All, see Requirements) is still needed: bundling cannot grant the helpers' capabilities. Not bundled: the Python script shell (not needed). `pys60/build_sis.sh` builds it with `ensymble mergesis` (it also makes `RetroTele-app-only.sis`, for debugging only) and lists the embedded packages with `tools/sisinfo.py`.

`RetroTele-app-only.sis` leaves both Nokia components out, so it has no call audio unless they are already on the phone: the call audio helper needs Nokia's **VoIP Audio Services on its own drive** (that package puts `VoIPAudioSession.dll`, `VoIPAudioIntfc.dll` and `VoIPAudioServer.exe` into `\sys\bin`, next to the helper). Without them `e32.start_exe` fails with `KErrNotFound`, the call still connects and the video helper still starts, so the call is just silent: check for the audio service before looking at the call code.

## Credits

Emoji images: [Twemoji](https://github.com/twitter/twemoji) by Twitter, Inc and other contributors, licensed under [CC-BY 4.0](https://creativecommons.org/licenses/by/4.0/). The sprite sheets in `pys60/assets/` are built by `tools/emoji/make_emoji.py`.

Touch icons: [Material icons](https://github.com/google/material-design-icons) by Google, licensed under the [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0). The ones used are in `tools/touch/svg/`; `tools/touch/make_touch.py` builds `pys60/assets/touch.png` from them.

Letters on touch phones: [Roboto](https://github.com/googlefonts/roboto) by Google; its licence is in `tools/font/LICENSE.Roboto.txt`.

Sound on the 808: the decoders of [RetroYTM](https://github.com/RetroSym/RetroYTM), published as [audio-decoders-cpp](https://github.com/RetroSym/audio-decoders-cpp). They include [minimp3](https://github.com/lieff/minimp3) (CC0), [stb_vorbis](https://github.com/nothings/stb) by Sean Barrett (public domain / MIT) and [Opus](https://opus-codec.org/) (BSD). `native/tgplay/build.sh` copies them from a RetroYTM checkout next to this one.

Stickers on Symbian^3 (`native/tgstick`, also published as [sticker-decoder-cpp](https://github.com/RetroSym/sticker-decoder-cpp)): [rlottie](https://github.com/Samsung/rlottie) by Samsung (MIT, with parts under other licences), [libvpx](https://chromium.googlesource.com/webm/libvpx) and [libwebp](https://chromium.googlesource.com/webm/libwebp) by the WebM project (BSD). Their licences are in `native/tgstick/licenses/` and `native/tgstick/webp/COPYING`. `native/tgstick/build.sh` fetches the first two.

RetroTele is an independent client. It is not made or endorsed by Telegram.

## Source code of components

The reusable parts of RetroTele live in their own open-source repos (all MIT unless noted):

- [telegram-call-engine-c](https://github.com/RetroSym/telegram-call-engine-c): the Telegram call engine (library 2.7.7) in portable C, with tests and the protocol notes.
- [telegram-call7-c](https://github.com/RetroSym/telegram-call7-c): the Telegram call library 7.0.0 media plane (DTLS 1.2, SRTP, JSON signalling, call session) in portable C, built on the 2.7.7 engine's session and ICE code.
- [mtproto-py22](https://github.com/RetroSym/mtproto-py22): MTProto 2.0, TL, 2FA SRP and the native crypto module for Python 2.2 / PyS60.
- [opus-symbian-s60](https://github.com/RetroSym/opus-symbian-s60): Opus built for Symbian S60 3rd Edition, with the porting notes.
- [symbian-s60v3-media-notes](https://github.com/RetroSym/symbian-s60v3-media-notes): N79 camera, H.264 and audio findings with the helper sources (needs a hacked phone).
- [pys60-toolbox](https://github.com/RetroSym/pys60-toolbox): the memory-card fix (rscfix), packaging tools and Python 2.2 checkers.

The full list is on the [RetroArchive Open source page](https://retrosym.github.io/RetroArchive/opensource/).

## Support

RetroTele is free. If it is useful to you, you can support its development.

[![Support on Patreon](https://img.shields.io/badge/Support%20on-Patreon-F96854?style=for-the-badge&logo=patreon&logoColor=white)](https://www.patreon.com/c/manojanasuri)

## Credit

If you build on this, a link back to this repository is appreciated.

## License

MIT, see [LICENSE](LICENSE). Third-party components keep their own licences (for example Opus: BSD; Python for S60: Apache 2.0, not bundled; Nokia's VoIP Audio Services: Nokia's terms, bundled in RetroTele.sis for convenience and are removed on a rights holder's request). The H.264 decoder in `native/third_party/ffmpeg-0.6.7/` (FFmpeg's, used to show the other person's video) is LGPL 2.1; see its NOTICE for the source and how to rebuild with a changed copy.
