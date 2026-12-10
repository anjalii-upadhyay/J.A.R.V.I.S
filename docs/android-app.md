<!-- FILE MAP (python tools/file_map.py refreshes it)
L17 How it works
L46 Signing in and the changing address
L55 Getting the app onto the phone
L63 Android rules that shape it
L75 Phone controls (torch, battery, place, sound, alarms, find my phone)
L104 Screen control (open apps, read the screen, tap, type, WhatsApp) (D165)
L132 Limits
END FILE MAP -->
# Jarvis Android app: hands-free on the phone (roadmap 3.14, D125)

Written 2026-12-04. I want to say "Hey Jarvis" with the phone in a pocket and talk to Jarvis, as on the
laptop. A browser page cannot keep the microphone open in the background, so this is a small native Android app.
Hosting Jarvis on Hugging Face (so it works with the laptop off) is the next step, after this app; the app only needs
the server address, so moving the server later changes nothing here.

## How it works

1. **Listening for the name, on the phone.** A foreground service (Android type `microphone`, with its permanent
   notification "Jarvis is listening for its name") reads the microphone at 16 kHz mono and runs the openWakeWord
   "hey jarvis" model on the device (ONNX Runtime: `melspectrogram.onnx` → `embedding_model.onnx` →
   `hey_jarvis_v0.1.onnx`). Nothing leaves the phone in this state: no network, no audio upload.
2. **Woken.** On a detection the app:
   - connects the live socket `wss://<server>/api/ws?t=<token>` and sends `{"type": "hello", "voice": "browser",
     "page": "<app page id>"}` (page id: `android-` plus a random id kept in the app's settings);
   - calls `POST /api/microphone/start` with `{"source": "browser", "asleep": false, "page": "<app page id>"}`; when
     Jarvis answers that voice mode is already on and asleep (state `asleep: true`), it calls
     `POST /api/microphone/wake` instead;
   - streams the microphone as binary frames over the socket: 16-bit little-endian PCM, 16 kHz mono, 2048 samples
     (128 ms) per frame, starting with the last 1.5 s before the detection (so "Hey Jarvis, what's the time" in one
     breath keeps the question);
   - keeps the microphone flowing while Jarvis talks, exactly like `jarvis/web/static/phone-voice.js`, so the server's
     barge-in (D112) works.
3. **Jarvis's voice.** Clips arrive as binary socket messages in the format `JarvisVoice.parseClipMessage` reads
   (`jarvis/web/static/voice.js` or wherever that is defined); each is a WAV, played one after another without gaps.
   After a clip finishes (or fails), the app sends `{"type": "clip_done", "id": "<clip id>"}`. State messages
   (`{"type": "state", "state": {...}}`) say when a reply was cut off (`speech` no longer lists a clip: stop it).
   Audio plays through the current output (earbuds when connected), with audio focus "transient may duck".
4. **Back to sleep.** The app returns to on-device listening (closes the socket, `POST /api/microphone/cancel`) when
   the state shows `asleep: true` (I said "go to sleep"), `voice_mode: false`, `voice_page` is another page,
   or after 5 minutes of `status: "listening"` with nothing heard since Jarvis last finished talking (it was 20 s,
   which made me say "Hey Jarvis" again between every answer, T51).
5. **Requests** carry the headers the page sends: `X-Jarvis-Token`, `X-Jarvis-Voice: browser`, `X-Jarvis-Page`,
   `ngrok-skip-browser-warning: 1`.

## Signing in and the changing address

- First run: I enter the Jarvis address and the PIN once; the app signs in with `POST /api/login` and keeps a
  long-lived **device token** (Jarvis side: a token for a named device that does not expire with the browser session,
  can be listed and revoked; stored in the app's private storage).
- The ngrok address changes on restart (D122). The "Jarvis is ready" phone notification gets a second button
  "Open in app" with the link `jarvisapp://connect?url=<https address>`; the app registers that scheme, saves the new
  address and reconnects. With Hugging Face hosting the address becomes fixed and this stops mattering.

## Getting the app onto the phone

- Built with the Android Studio already on the laptop (JDK `C:\Program Files\Android\Android Studio\jbr`, SDK
  `%LOCALAPPDATA%\Android\Sdk`, platforms 34 and 36). Debug-signed APK, installed by tapping it (allow "install
  unknown apps" once).
- Jarvis serves the newest built APK at `GET /api/app/download?t=<token>` and "send me the Jarvis app" sends that link
  to the phone.

## Android rules that shape it

- Android 14+: a microphone foreground service can only start while the app is visible, not at boot. After a phone
  restart a notification "Tap to start listening for Jarvis" opens the app, which starts the service.
- The app asks once to be left out of battery optimisation, so the service is not killed.
- During a phone call, or while another app records, Android silences the microphone; the service waits and resumes.
- Permissions: `RECORD_AUDIO`, `FOREGROUND_SERVICE`, `FOREGROUND_SERVICE_MICROPHONE`, `POST_NOTIFICATIONS`,
  `INTERNET`, `RECEIVE_BOOT_COMPLETED`, `REQUEST_IGNORE_BATTERY_OPTIMIZATIONS`, `WAKE_LOCK`, and for phone controls
  `ACCESS_FINE_LOCATION`, `ACCESS_COARSE_LOCATION`, `ACCESS_BACKGROUND_LOCATION`, `ACCESS_NOTIFICATION_POLICY`,
  `MODIFY_AUDIO_SETTINGS`, `SET_ALARM`, `SYSTEM_ALERT_WINDOW`. The Accessibility service is not a permission
  in this list: Android asks for it separately (see Screen control).

## Phone controls (torch, battery, place, sound, alarms, find my phone)

The MacroDroid trial ended, so phone actions run inside this app. Jarvis queues a command and the app picks it up over
a long poll; the code is `PhoneLink.kt` (the loop), `PhoneCommands.kt` (the actions) and `PhoneProtocol.kt` (parsing,
argument limits, retry delays; unit-tested in `PhoneProtocolTest`).

- **Channel.** While the listening service runs (asleep or woken), one thread calls `GET /api/phone/poll?wait=25` with
  the usual headers (read timeout 45 s). Jarvis answers at once when a command is queued, else after ~25 s with
  `{"commands": []}`. Each command `{"id", "cmd", "args"}` runs one at a time and is answered with
  `POST /api/phone/result {"id", "ok", "data", "error"}`; `error` is one short sentence Jarvis reads aloud. Network
  errors retry after 2 s, doubling to 30 s. A changed address (the "Open in app" link or a new sign-in) cancels the
  poll in flight and the next one uses the new address; signed out, the loop just waits.
- **Commands.** `torch_on` / `torch_off` (optional `seconds` auto-off), `status` (`battery`, `charging`, and `lat`,
  `lon`, `acc` only when a fix is available), `ring {seconds 5..60, default 20}` (ringer normal, Do Not Disturb off if
  allowed, alarm/ring/media volume to maximum, the default alarm sound looped on the alarm stream, torch blinking, then
  everything restored), `alarm {hour, minute, label}`, `timer {seconds 1..86400}`, `volume {level 0..100}` (media and
  ring), `sound_silent`, `sound_vibrate`, `sound_normal`, `sound_dnd_on`, `sound_dnd_off`.
- **Permissions I grant once** (the "Phone controls" section of the app shows each and opens the right
  screen): *Do Not Disturb access* (silent mode, Do Not Disturb, ring overriding it), *Display over other apps*
  (Android 10+ blocks a background service from opening the clock app unless this is on, so alarms and timers need it),
  and *Location, Allow all the time* (fine location first, then the second step in the app's settings on Android 11+).
  The torch, volume, vibrate/normal modes and battery need nothing. Without a permission the command answers with a
  sentence saying which one is missing.
- **Limits.** The app must be running: the foreground service is the only thing that keeps the poll alive, so a phone
  where Android killed it, or where listening was stopped, ignores commands. The foreground service type stays
  `microphone` only: adding `location` would make Android 14+ refuse to start the service until location is granted;
  "Allow all the time" is what lets a background service read the place. This channel is text only (command names and
  numbers); the wake-word audio never leaves the phone.

## Screen control (open apps, read the screen, tap, type, WhatsApp) (D165)

An Android **Accessibility service** (`JarvisAccessibilityService.kt`) gives the same command loop hands and eyes. I
switch it on once: the app's "Screen control (Accessibility)" button opens Android's Accessibility settings; choose
Jarvis and switch it on. On Android 13+ a sideloaded app is blocked until I open Jarvis's app info, tap the three dots
and choose **Allow restricted settings**. Funtouch OS may also stop the service in the background; the battery
setting for Jarvis should be "no restrictions".

- **Commands** (`ScreenCommands.kt`, one step each, answered like the others): `screen` (package, size and a JSON list
  of the visible nodes: `t` text, `d` description, `i` view id, `c` clickable, `e` editable, `f` focused, `h` empty box
  showing its hint, `b` bounds), `screenshot` (base64 JPEG, long edge at most 1600 px, Android 11+, one every few
  seconds), `open_app {name}` (the installed app that fits the spoken name best), `back`, `home`, `recents`,
  `tap {text | id | x,y, index}` (a click on the nearest clickable parent, else a finger tap at the centre),
  `type {text}` (replaces what is in the box with the cursor, else the first box; refuses a password box),
  `scroll {direction}` ("down" shows what is lower).
- **What it refuses, on the phone, whatever Jarvis asks** (`ScreenRules.isSensitive`): `screen`, `screenshot`, `tap`,
  `type` and `scroll` in banking, UPI, wallet, password-manager or authenticator apps, the system settings and the
  package installer (decided by package name); everything while the phone is locked. `open_app` and the buttons still
  work, so I can ask Jarvis to open one, but it will not look at it or touch it.
- **Android's own limits.** A screenshot of an app that marks itself secure (banking, some video apps) comes back
  empty or refused; Android allows one screenshot every few seconds; the command that opens an app needs either the
  service to be on or "Display over other apps".
- **The laptop side** is `jarvis/tools/phone_screen.py`: it reads and sends WhatsApp by driving these steps, so a
  wrong label there needs a restart of Jarvis and no new APK. `phone_read_screen` shows what the phone really
  displays. Sending asks me every time (D165) and never becomes automatic.
- **Not checked on a real phone yet.** The WhatsApp ids and labels used (`conversation_contact_name`,
  `message_text`, `entry`, `send`, the "Search" button) are the usual ones from memory.

## Limits

- The wake phrase is "Hey Jarvis" (the openWakeWord model; the laptop accepts "Hey Jarvis" and "Wake up Jarvis"). A
  model for plain "Jarvis" would need training; not planned now.
- openWakeWord's pretrained models are licensed CC BY-NC-SA 4.0: fine for this personal, non-commercial use.
- With the laptop off there is no Jarvis to talk to until hosting (next step); the app then says so out loud
  ("Jarvis isn't reachable right now") with a short built-in sound, and goes back to listening.
- A phone in a pocket muffles the microphone; detection is less reliable there than in the open. Earbuds help.
