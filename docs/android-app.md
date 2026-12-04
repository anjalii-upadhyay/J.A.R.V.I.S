<!-- FILE MAP (python tools/file_map.py refreshes it)
L15 How it works
L43 Signing in and the changing address
L52 Getting the app onto the phone
L60 Android rules that shape it
L69 Limits
END FILE MAP -->
# Jarvis Android app: hands-free on the phone (roadmap 3.14, D125)

Written 2026-12-04. The owner wants to say "Hey Jarvis" with the phone in a pocket and talk to Jarvis, as on the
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
   the state shows `asleep: true` (the owner said "go to sleep"), `voice_mode: false`, `voice_page` is another page,
   or after 20 s of `status: "listening"` with nothing heard since Jarvis last finished talking.
5. **Requests** carry the headers the page sends: `X-Jarvis-Token`, `X-Jarvis-Voice: browser`, `X-Jarvis-Page`,
   `ngrok-skip-browser-warning: 1`.

## Signing in and the changing address

- First run: the owner enters the Jarvis address and the PIN once; the app signs in with `POST /api/login` and keeps a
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
  `INTERNET`, `RECEIVE_BOOT_COMPLETED`, `REQUEST_IGNORE_BATTERY_OPTIMIZATIONS`, `WAKE_LOCK`.

## Limits

- The wake phrase is "Hey Jarvis" (the openWakeWord model; the laptop accepts "Hey Jarvis" and "Wake up Jarvis"). A
  model for plain "Jarvis" would need training; not planned now.
- openWakeWord's pretrained models are licensed CC BY-NC-SA 4.0: fine for this personal, non-commercial use.
- With the laptop off there is no Jarvis to talk to until hosting (next step); the app then says so out loud
  ("Jarvis isn't reachable right now") with a short built-in sound, and goes back to listening.
- A phone in a pocket muffles the microphone; detection is less reliable there than in the open. Earbuds help.
