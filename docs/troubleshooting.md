<!-- FILE MAP (python tools/file_map.py refreshes it)
  L69 T1. Python 3.14 may not work with the voice dependencies
  L75 T2. A tool hung forever on a video player with no source
  L82 T3. Jarvis hears itself and interrupts itself
  L88 T4. pyaudio may fail to install on Windows
  L94 T5. Bugs in the LHS Voice Agent (separate repo, not Jarvis)
  L103 T6. claude.ai share links cannot be read from here
  L109 T7. Jarvis does not pick up my voice (no microphone signal)
  L126 T8. Gemini returns "503 high demand" and Jarvis stays silent
  L135 T9. Jarvis's replies are choppy: only the first word and the last few w…
  L155 T10. Chat UI stays in "Listening"
  L163 T11. Web console: "Microphone processing failed unexpectedly; see the J…
  L173 T12. Web console never talks back, and the Voice button must be pressed…
  L186 T13. Testing the voice conversation from a phone while away from the la…
  L203 T14. Replies take far too long to start, and the voice should feel huma…
  L216 T15. Make it feel like a human conversation: understand mid-sentence pa…
  L229 T16. Gemini down (503 and 429), and words lost while Jarvis talks
  L238 T17. Laptop test (2026-11-25): YouTube never opened, mishearing, odd re…
  L244 T18. YouTube not in my profile, false "done", Jarvis hearing itself (20…
  L249 T19. Follow-up search in the wrong browser; no interruption on the lapt…
  L254 T20. Pressing Voice every time; wanting a voice fingerprint (2026-11-25)
  L261 T21. "Hey Jarvis" did not wake it on the first live try (2026-11-25, 21…
  L269 T22. After a refresh Jarvis listened to a page that no longer existed (…
  L275 T23. My "Hey Jarvis" is transcribed as "Hey, darling" (2026-11-25, 21:3…
  L280 T24. "Very robotic voice, no emotions"; name mispronounced (2026-11-25)
  L285 T25. A series playing in the background woke Jarvis and was answered (2…
  L290 T26. "Transcription very poor"; background must not interrupt; no money…
  L295 T27. A free voice with emotion (2026-11-25, 22:3x)
  L306 T28. Sleep and wake by meaning; the reply repair dropped the sleep flag…
  L312 T29. A friend's voice was not understood; Jarvis answered in Persian (2…
  L319 T30. Groq rate limits (429), the recurring error of 2026-11-26
  L326 Error digest 2026-11-26
  L334 T31. "Why is it dumb": the Rudraksham.in conversation (2026-11-27, 23:3…
  L342 Error digest 2026-11-27
  L349 T32. The voice print ignores me too often (2026-12-01)
  L355 T33. "Hmm. Right." on almost every reply (2026-12-01)
  L360 T34. "You talked over me, so I stopped" 11 times on 2026-11-27
  L365 T35. A holding line with no answer: "One sec, pulling the headlines." a…
  L371 T36. Full test run, 2026-12-01 13:00: what broke
  L376 T37. Wi-Fi was turned off during a live test (2026-12-01, 15:26)
  L381 T38. "No module named pytest" in the venv (2026-12-01)
  L386 T39. Task tests read the alerts before the task had told them (2026-12-…
  L392 T40. "Run project check" became a single run_tests question instead of…
  L398 T41. Task tests looked for the alert a moment too early (2026-12-01)
  L404 T42. Phone: only "find my phone" worked; torch, sound, alarm, timer and…
  L409 T44. Browser computer use: Google refuses every second turn (2026-12-02)
  L414 T45. The skill forge "fixed" working code and bent its tests to pass (2…
  L420 T46. Learned skills could not convert times to IST inside the sandbox (…
  L426 T47. Jarvis read "32 h" as "32 H" (2026-12-08)
  L432 T48. A faint dark box around Jarvis's face (2026-12-08)
  L438 T48. Gestures said "Not your hand" for my own hand (2026-12-08)
  L446 T49. The laptop switches off by itself on battery (2026-12-08)
  L451 T50. "Open X's WhatsApp chat" fails with "not signed in yet, or is stil…
  L456 T51. Phone app: very slow replies, "Hey Jarvis" needed again and again,…
  L461 T53. "Turn on gesture mode" failed with "cannot access local variable '…
  L467 T52. Jarvis's laugh has no sound (2026-12-08)
  L473 T51. Two different-sounding replies to one question (2026-12-08)
  L479 T54. The knowledge base's model refused to run: "asks for inputs I do n…
  L485 T55. A phone test failed only in the full run: "find my phone" answered…
  L491 T56. "Teach me using learning mode" got "Let's dive in" and then nothin…
END FILE MAP -->
# Troubleshooting

Every problem we hit and what fixed it. Mark each one `SOLVED` or `OPEN`. If a problem has no solution yet, keep it as OPEN and note what has been tried.
Entries T1 to T6 were carried over on 2026-11-20 from the design chat on claude.ai.

---

### T1. Python 3.14 may not work with the voice dependencies
- **Status:** SOLVED by avoiding it (3.14 itself was never tested)
- **Date:** 2026-11-20
- **Problem:** The laptop's default Python is 3.14.0. The design chat recommended Python 3.12 for Pipecat with Whisper and Kokoro. 3.14 may lack wheels for some of those dependencies.
- **Solution:** Python 3.12.9 is also installed (`py -3.12`). The venv in `D:\JARVIS\.venv` uses it, and the full install succeeded. Always run Jarvis through `.venv\Scripts\python.exe`, not the default `python`.

### T2. A tool hung forever on a video player with no source
- **Status:** SOLVED (in the claude.ai sandbox)
- **Date:** 2026-11-20
- **Problem:** While testing `web_tools.py` against a mock YouTube, a player with no source yet made the tool wait forever. In real use this would freeze Jarvis mid-sentence.
- **Solution:** The wait was fixed, and every tool now has a 60-second limit (`TOOL_TIMEOUT_S`).
- **Still to check:** That real YouTube pages behave on Windows.

### T3. Jarvis hears itself and interrupts itself
- **Status:** SOLVED by setup, not by code
- **Date:** 2026-11-20
- **Problem:** Laptop speakers leak Jarvis's own voice into the mic, which triggers interruption.
- **Solution:** Use headphones, or a headset or speakerphone with built-in echo cancellation.

### T4. pyaudio may fail to install on Windows
- **Status:** SOLVED for install; microphone and speakers still untested
- **Date:** 2026-11-20
- **Problem:** The design chat flagged `pip install "pipecat-ai[google,whisper,kokoro,local]"` as most likely to fail at pyaudio on Windows. It could not test this in its Linux sandbox.
- **Solution:** In the Python 3.12 venv, PyAudio 0.2.14 installed without trouble (prebuilt wheel) and `bot.py`, `laptop_tools.py` and `web_tools.py` all import. Whether it can open the real mic and speakers is only known once `bot.py` runs.

### T5. Bugs in the LHS Voice Agent (separate repo, not Jarvis)
- **Status:** OPEN
- **Date:** 2026-11-20
- **Problem:**
  1. Matching uses substring checks, so "I don't know" contains "no" and is read as "no" to the site visit.
  2. `server.js` shares one global conversation across all calls, so a second caller would probably start stuck in the END state.
  3. `.env` is committed with real Gemini and Vapi keys, and `.gitignore` doesn't cover it.
- **Next:** Rotate both keys urgently. Use a new Gemini key for Jarvis. Fix 1 and 2 in the LHS repo when we get to it.

### T6. claude.ai share links cannot be read from here
- **Status:** SOLVED (workaround)
- **Date:** 2026-11-20
- **Problem:** The share link to the design chat renders in the browser with JavaScript, so a fetch returns only an empty page.
- **Solution:** Paste the conversation text into the session.

### T7. Jarvis does not pick up my voice (no microphone signal)
- **Status:** SOLVED 2026-11-23 by lowering `min_volume` to 0.2. Confirmed in the next run: `User started speaking` fired, and Whisper transcribed correctly ("What's up?", "Okay, what do you do?", "So, are you able to hear me properly?").
- **Date:** 2026-11-23
- **Problem:** With `bot.py` running, Jarvis did not react to my voice.
- **Found:**
  - `bot.py` uses Windows' default input, "Microphone Array (AMD Audio Device)". PyAudio opens it without errors.
  - Not muted in Windows (AMD array: volume 88%), device active, and the microphone privacy settings are Allow for both apps and desktop apps.
  - **The first measurements (all silent) were invalid:** I was not speaking during them. Do not read anything into them.
  - Retest with me speaking, on the realme Buds T310 headset mic: one run peaked at 0.10 (a single blip), a second at 0.02, and both were mostly digital zeros with fewer reads than expected (49 of about 80). That suggests the Bluetooth hands-free mic delivers little, but it is not confirmed that I spoke continuously. A test that opened the buds mic three times at once was also flawed.
  - The laptop's AMD mic array peaked at only 0.012 in the same session, so it has not been properly tested with speech either.
  - 2026-11-23, after I confirmed the mic works in Windows: recording through PyAudio and Windows' own endpoint meter at the same time gave AMD array peaks of 0.005 (PyAudio) vs 0.023 (Windows), and buds peaks of 0.003 (PyAudio) vs 0.098 (Windows). Everything is very quiet, and PyAudio sees less than Windows does. The buds' 0.098 may be the pop when the Bluetooth hands-free link switches on (inference, not confirmed).
- **Not yet known:** whether the levels are simply too low (mic gain or boost, distance) or whether Python's capture path loses signal. The tests ran from Claude Code's shell, not from my terminal, which could differ.
- **Next:** Check Windows Settings, System, Sound, Input, select each mic in turn, talk, and see whether the input bar moves. Then retest here. The buds' Bluetooth hands-free mic is also a poor choice for Jarvis even if it works (low quality, and it drops the earbuds' playback quality). Preferred: laptop mic for input, buds for output only. A `JARVIS_INPUT_DEVICE` setting for `bot.py` would allow choosing explicitly.
- **Likely cause found 2026-11-23 (unconfirmed until retested):** Pipecat's voice detection only counts audio as speech if its loudness is at least `min_volume=0.6` (about -50 LUFS), and my log shows `min_volume=0.6`. Our mic peaks of 0.005 to 0.02 sit right at or below that gate, so quiet speech would never register even though Windows hears it.
- **Change made:** `bot.py` now sets `min_volume` to 0.2 (override with `JARVIS_VAD_MIN_VOLUME` in `.env`; raise it if background noise triggers Jarvis). The Silero voice model still decides what is speech.
- **To confirm:** run `bot.py`, talk, and look for `User started speaking` in the log. If it still never appears, the problem is below Python after all.

### T8. Gemini returns "503 high demand" and Jarvis stays silent
- **Status:** SOLVED for now by switching model; may recur
- **Date:** 2026-11-23
- **Problem:** On the first run, the greeting failed with `503 UNAVAILABLE: This model is currently experiencing high demand` from `gemini-3.6-flash` (Pipecat's default). The error is non-fatal, so the bot just sat there.
- **Found:** The same evening `gemini-3.5-flash`, `gemini-3.7-flash` and `gemini-3.8-flash` also returned 503. `gemini-2.5-flash`, `gemini-2.5-flash-lite`, `gemini-3.1-flash-lite` and `gemini-3.5-flash-lite` answered. Earlier in the day `gemini-3.6-flash` worked, so this is demand on Google's side, not the key.
- **Solution:** `bot.py` now defaults to `gemini-2.5-flash` (override with `JARVIS_MODEL` in `.env`).
- **Confirmed:** With `gemini-2.5-flash`, every turn in the next run got a reply within about 1 second.
- **Still open:** There is no automatic retry or fallback. Pipecat's failover switcher only acts on errors that mark a service unusable, which this 503 does not, so a transient 503 would still silence Jarvis. Worth adding a retry or a spoken "Gemini is busy, try again" message.

### T9. Jarvis's replies are choppy: only the first word and the last few words are heard
- **Status:** FIX APPLIED, awaiting confirmation in a real run
- **Date:** 2026-11-23
- **Problem:** In the first working run, every reply was generated correctly (text and Kokoro audio logged, "Bot started speaking" and "Bot stopped speaking" fired with plausible durations), but I heard only the first word and the last few words. Example: "Yes, I can hear you properly." was heard as "yeah ... you properly".
- **Found:**
  - The speech is produced, so Whisper, Gemini and Kokoro are working. The loss is in playback.
  - The default output is "FxSound Speakers (FxSound Audio Enhancer)", a virtual 8-channel audio enhancer, not a real device. Other outputs are the Realtek speaker (index 7) and the realme Buds T310 (index 8).
  - Playing test beeps through PyAudio the way Pipecat does (24 kHz mono, 40 ms blocking writes): the writes kept pace with real time on every device (2.75 s of audio written in 2.9 s, 3.2 s, 4.2 s and 2.9 s), so Python is not falling behind. What I heard in each set is not recorded yet.
- **Beep tests, as heard by me (I listened; the test session could not):**
  - Default output (FxSound), 40 ms chunks (what Pipecat did): not proper in one run.
  - Default output, 200 ms chunks with a big buffer: fine. Laptop speaker (Realtek): fine. Earbuds (realme): fine.
  - A later run on the default output: 200 ms chunks with the normal buffer fine, 40 ms chunks with a big buffer fine, and 40 ms chunks with the normal buffer (the same setup that was bad) also fine.
  - So the failure is intermittent and only the default (FxSound) output ever showed it. It was not reproduced a second time, so the exact cause is unproven. 200 ms chunks were fine every time they were tried (3 of 3).
- **Change made:** `bot.py` now writes speech in 200 ms chunks (`JARVIS_OUT_CHUNKS`, default 20, was Pipecat's 4). Also added `JARVIS_OUTPUT_DEVICE` and `JARVIS_INPUT_DEVICE` in `.env` (a device number or part of its name) and `python bot.py --devices` to list devices.
- **After the 200 ms chunk change (same day):** I heard much more of each reply, and the middle and end were fine, but the **start of each reply was still clipped or lagging**. Interruption was not tested. The logs showed nothing wrong (every reply generated, spoken and stopped normally).
- **Cause (hypothesis):** Pipecat's local output writes nothing between replies, so the stream sits idle and the FxSound output likely swallows the first moments when audio resumes. Confirmed in Pipecat's source: without an audio mixer, `base_output.py` only yields frames when audio arrives.
- **Second change:** `audio_io.py` (`KeepAliveAudioTransport`) writes 40 ms of silence whenever nothing else is playing, so the device never idles. A 25 second test run of `bot.py` started cleanly with no errors; whether the start is now clean is for me to say.
- **Next:** Rerun `bot.py` and listen to the start of replies. If the start is still clipped, set `JARVIS_OUTPUT_DEVICE` to the laptop speaker or earbuds (played cleanly in every test), or quit FxSound.
- **2026-11-24 review:** No saved runtime log files were found in the project. The run notes report normal speech generation and start/stop events, but do not confirm what was heard after the keep-alive change. Status remains awaiting a real listening test.

### T10. Chat UI stays in "Listening"
- **Status:** FIX APPLIED, awaiting a restarted real-microphone test
- **Date:** 2026-11-24
- **Problem:** The live UI on port 8765 remained in `listening`, with no backend error.
- **Found:** The chat recorder used blocking `stream.read()`. If the audio device stopped delivering frames, its 10-second speech-start timeout, 60-second recording cap, and cancellation check could not run. Whisper processing also kept the UI labeled as listening.
- **Change made:** Capture now reads callback-delivered frames from a queue and checks its timeouts while the queue is empty. The UI shows a separate transcription state, and unexpected microphone-thread failures no longer leave the state marked as listening.
- **Next:** Restart the current `chat_interface.py` process to load the fix, then test a spoken request and a no-speech timeout. The old process was left running during this investigation.

### T11. Web console: "Microphone processing failed unexpectedly; see the Jarvis console."
- **Status:** SOLVED 2026-11-24 (crash fixed and verified by running the capture directly; the restarted web console not yet tried by me)
- **Date:** 2026-11-24
- **Problem:** After pressing the microphone in the web console, it showed "Listening", then that error message.
- **Found:** The console traceback (my terminal) and a direct reproduction both showed `AttributeError: 'SileroVADAnalyzer' object has no attribute '_vad_frames_num_bytes'` in `microphone.py`, from `vad.analyze_audio(frame)`. `_chat_vad()` created the Pipecat voice detector with a sample rate but never called `set_sample_rate()`. Pipecat's transports normally make that call when a pipeline starts, and the console has no pipeline, so the detector had no frame size when the first audio arrived. The unit tests all used a fake detector, which is why they passed.
- **Fix:** `_chat_vad()` now calls `set_sample_rate(SAMPLE_RATE)`. Added `RealVADTests` in `test_microphone.py`, which runs the real Silero detector on a silent frame (it fails without the fix). All 29 tests pass.
- **Check run:** `transcribe_microphone()` run directly now records, moves to transcribing and returns text without an error (it returned "Thank you." in one run, which may be what was said or Whisper hearing something in near-silence; not confirmed).
- **Also seen, harmless:** `GET /api/state` returning 403 in the console is the session-token check rejecting an old browser tab from a previous run. Refreshing the page gets a new token.
- **Next:** Stop and restart `chat_interface.py` (Ctrl+C, then run it again), refresh the browser tab, press the microphone and speak.

### T12. Web console never talks back, and the Voice button must be pressed for every sentence
- **Status:** FIX BUILT AND TESTED WITH FAKES; spoken output checked on the real speaker; the full voice conversation in the browser is awaiting my test
- **Date:** 2026-11-24
- **Problem:** After the microphone crash was fixed (T11), I reported that Jarvis did not speak its replies and that listening stopped after every sentence.
- **Found:** Not a bug in the audio path. The web console had no speech output at all (replies were text only), and the microphone code was single-shot by design: one recording per button press. `bot.py` has speech, but the console does not use it.
- **Change made:**
  - `speech.py`: a `Speaker` that speaks replies through the local Kokoro voice (see D31).
  - `jarvis_web.py` and `web_ui/app.js`: the Voice button now toggles hands-free voice mode that loops listen, answer, speak, listen (see D32). New status `speaking`; the button shows STOP while voice mode is on.
  - `microphone.py`: recordings with no detected speech are dropped before Whisper (see D33). The earlier "Thank you." result was probably Whisper hearing silence.
- **Checked:** 53 unit tests pass (new `test_speech.py` and `test_voice_mode.py` use fake audio and a fake microphone; two older tests were changed on purpose: voice mode can now be stopped while transcribing, and silence is no longer returned). Real Kokoro speech through the real speaker ran without errors. The server starts and reports `voice_mode` and the `speaking` status. A live spoken conversation in the browser has not been tried.
- **Limits:** Half-duplex: while Jarvis is thinking or speaking the microphone is closed, so speech then is lost and talking over Jarvis does not work yet. If the start of a spoken reply is still clipped on the FxSound output, raise `JARVIS_SPEECH_LEAD_MS` (default 300) or set `JARVIS_OUTPUT_DEVICE` (see T9).
- **Next:** Restart `chat_interface.py`, refresh the tab, press Voice, say a sentence, listen to the reply, then say another without clicking.

### T13. Testing the voice conversation from a phone while away from the laptop
- **Status:** TUNNEL RUNNING since 2026-11-24 evening (I approved "until I say stop"); built and tested with a simulated phone and through the public ngrok address from the laptop; not yet tried on a real phone
- **Date:** 2026-11-24
- **Problem:** I was out on a walk and could not test voice on the laptop. The console only listened on the laptop and used the laptop's microphone and speaker.
- **Built:** Phone microphone and speaker through the web page (D34), PIN-gated remote access (D35), tunnel choice (D36). New files: `remote_access.py`, `web_ui/login.html`, `web_ui/login.js`, `web_ui/pcm-worklet.js`; changes in `jarvis_web.py`, `microphone.py`, `speech.py`, `web_ui/app.js`, `web_ui/style.css`.
- **Checked:** 89 unit tests pass, including real HTTP requests that pretend to come through a tunnel (login, lockout, cookie, token, Host and Origin checks, audio endpoint, clip download). A script acting as a phone ran the whole path against a real server with real models: wrong PIN refused, right PIN accepted, a spoken question streamed as 16 kHz audio was transcribed exactly ("What is the capital of France?"), Gemini answered, the reply clip downloaded as a valid 4.5 s WAV, cancelling the plan produced "Okay, cancelled.", and Jarvis went back to listening. The browser code (JavaScript) passes a syntax check but has never run in a real browser: microphone permission, the AudioWorklet, the wake lock and clip playback on a phone are untested.
- **Known limits:** The phone screen has to stay on and the browser in the foreground, because a locked phone stops the microphone. The microphone needs an https address, so the tunnel link has to be used and not a plain local address. The first tap on the page unlocks sound. Jarvis does not listen while it speaks, so talking over it does not work. The laptop has to stay awake (its idle sleep is already off; closing the lid may still sleep it) and the tunnel only runs while the process that started it runs.
- **Also noticed:** A plain question ("What is the capital of France?") made Gemini propose a `web_search` plan, so Jarvis said "I can find that for you" and waited for an on-screen approval instead of just answering. That is how the planner prompt is written and is awkward for a voice conversation. Worth changing so simple questions are answered directly.
- **Tunnel started:** The old console was stopped and the new one started in the background (`JARVIS_NO_BROWSER=1`), a PIN was added to `.env` (`JARVIS_REMOTE_PIN`, never copy it into these docs), and `ngrok http 8765` was started. The free ngrok address changes every time ngrok starts. Checked through the public address: the PIN page appears without leaking the token, the state is refused without a session (403), login with the PIN gives a cookie, then the console page, state and scripts load. Both processes run as background tasks of the Claude Code session that started them, so they stop when that session ends or the laptop restarts. To stop the tunnel: stop the ngrok task (or end the `ngrok` process).
- **First real phone test (2026-11-24 22:08):** Login, page load, microphone permission and voice-mode start all worked on the phone (Chrome on Android, screenshot showed "Listening for a natural pause" and MIC ACTIVE). But Jarvis never heard anything for over a minute. The tunnel's request log showed `POST /api/microphone/start` at 22:08:35, ONE `POST /api/audio` at 22:08:36, then no more audio uploads. So the phone stopped producing audio chunks about a second after starting. The screenshot's status bar showed an **active phone call** (timer 19:46) and a Bluetooth device; Android gives the microphone to a call and silences or pauses other apps' audio, so this is the leading suspect (unconfirmed).
- **Added to diagnose it:** a live "PHONE MIC" line on the page (audio engine state, whether the phone muted the microphone, chunk counts, level, last upload error), a visible warning when the phone mutes the microphone, automatic attempts to resume a paused audio engine, and a 5 second limit on each upload so one stuck upload cannot block the rest. Static files only, so a page refresh loads them.
- **Second phone test (22:12), call over:** The new PHONE MIC line read `engine running · mic live · chunks 1 · sent 1 · failed 0 · level 0% · PROBLEM: no audio arriving`. So the call was NOT the cause: the engine was running and the microphone was live and not muted, but only one chunk had ever been produced.
- **Root cause (our bug, `web_ui/pcm-worklet.js`):** After sending a chunk the code did `new Int16Array(this.chunk.length)` right after transferring `this.chunk.buffer` to the page. A transferred buffer is emptied, so its length reads 0. The next chunk was therefore zero length and the "chunk is full" check could never be true again, so only the first chunk was ever sent.
- **Fix:** The chunk size is now kept in `this.chunkSamples` and the buffer is transferred last. `test_pcm_worklet.py` runs the worklet in Node with a faithful buffer transfer: the old code produced 1 chunk in 3 seconds of audio, the fixed code produces 11 (also correct for 44.1 kHz). 92 unit tests pass. The earlier simulated phone never ran this browser script, which is why it was not caught.
- **Next:** Refresh the phone page, press Voice, speak, and watch the PHONE MIC line (chunks and sent should keep counting up and the level should move). Record the result here.
- **Result (2026-11-24 evening):** I confirmed it works on the phone after the worklet fix.

### T14. Replies take far too long to start, and the voice should feel human, witty and sassy
- **Status:** IMPROVED AND MEASURED WITH A SIMULATED PHONE; not yet heard on a real phone
- **Date:** 2026-11-24
- **Problem:** After a sentence, I waited many seconds for Jarvis to start talking. It should feel like a conversation, with a witty, sassy personality and a voice that is not robotic. I also asked for earbuds and Bluetooth support, and for priority over phone calls.
- **Where the time went (measured on this laptop):** waiting for you to stop 0.8 s, Whisper `small.en` 1.8 s for a 3 s sentence (this laptop has an AMD Ryzen 7 and no NVIDIA GPU, so all local models run on the CPU; the earlier "6GB GPU" assumption from the design chat was wrong), Gemini 1.1 to 1.5 s, Kokoro about 0.33 s of compute per second of speech and the whole reply was made before any of it played (2 to 4 s), plus phone polling, downloading and decoding each clip (about 0.5 s). Total 6 to 9 s before the first word.
- **Changes (D37 to D41):** sentence-by-sentence speech with playback after the first sentence; Gemini streams the reply while writing it; Whisper `base.en` (0.6 s, same words); turn ends after 0.5 s of quiet; models and voice loaded at start; Gemini lite model first with automatic fallback, no thinking; one live WebSocket instead of polling; reply clips pushed and played gaplessly; a "Hmm." filler that jumps in front of a slow reply; new persona prompt; Kokoro 8 percent faster; microphone and speaker pickers for earbuds.
- **Result (simulated phone on the live connection, real Whisper, Gemini and Kokoro):** the first sound reaches the phone about 1.0 s after you stop talking (the filler) and the first real sentence about 2.4 to 2.7 s. Before: 6 to 9 s. Most of what is left is Whisper 0.6 s, Gemini about 1 s and the first sentence of speech 0.5 s.
- **Found on the way:** `gemini-2.5-flash` returned 429 (free-tier quota) while testing; the lite models still answered. Without a fallback Jarvis would have gone silent. The Gemini key lists no voice, audio or live models, so Gemini's own text-to-speech and real-time voice cannot be used with it.
- **Not possible: priority over phone calls.** Android gives a call exclusive use of the microphone; a web page cannot override that. Use voice mode when no call is active, or type.
- **Limits:** The voice is Kokoro, the most natural free local voice, but still synthetic. A truly human voice needs a cloud voice service (for example ElevenLabs, Cartesia or OpenAI voices) with its own account, key and cost. Instant, sub-second answers need a real-time speech-to-speech service, which is a bigger change. Jarvis still does not listen while it speaks, so you cannot talk over it. Whether Android picks the earbuds' microphone is up to the phone; the PHONE MIC line shows which one it chose, and the MIC and SPEAKER pickers appear when the phone offers a choice.
- **Time to first token (measured later the same day, `gemini-2.5-flash-lite`):** The first token arrived at the same moment as the whole short reply, about 0.8 s, with the current 2400-character prompt and JSON format (0.79 s), with plain text instead of JSON (0.79 s) and with a 94-character prompt (0.97 s, which is noise). So neither the JSON format nor the prompt length costs anything, and Gemini sends a short reply in one piece after a floor of about 0.8 s from this machine. Streaming helps long replies only. Further cuts have to come from elsewhere: streaming speech recognition (saves most of Whisper's 0.6 s), a shorter end-of-turn pause, or a real-time speech service. The lite model also hit its own 429 quota during these runs, so free-tier limits are tight for heavy testing; the fallback models cover it.
- **Next:** I try it on the phone, refresh the page, enter the PIN again (the console was restarted), and report the delay and the voice. Then decide on a cloud voice or a real-time service if it still does not feel human.

### T15. Make it feel like a human conversation: understand mid-sentence pauses, "go ahead", "mm-hmm"
- **Status:** BUILT AND TESTED (unit tests, real-recognizer accuracy check, simulated phone on the live pipeline); not yet tried by me
- **Date:** 2026-11-24
- **Asked:** Use my Ollama instead of an intelligent cloud model if it is not too slow, and behave like the Claude and ChatGPT voice modes: understand when you are mid-sentence, say "yes, I'm listening, go ahead" when you pause, and murmur "mm-hmm", "yeah", "right" while you talk.
- **Found:** Ollama is not installed (only an old empty `.ollama` folder), the CPU has no NVIDIA GPU, and about 2 GB of memory is free, so a local model would not be faster than Gemini (D45).
- **Built:** D42 (turn taking), D43 (backchannels), D44 (adaptive end of turn), plus a human-sounding line when Gemini is overloaded ("My brain's overloaded right now...").
- **Measured on real recognition (two voices, 32 sentences):** unfinished versus finished judged right 31 of 32 times. The one miss: "I went to the shop and" was heard as "...shop end." with a confident last word.
- **Simulated phone, real models, real time:** (A) "So I was thinking that we could" ... 1.5 s pause ... "build a small app that tells jokes": held, then answered once to the joined sentence. (B) "Can I ask you something?": "Okay, shoot." spoken about 0.1 s after the recognizer finished, without Gemini, then listening again. (C) a long story with a 0.45 s pause: "mm-hmm" played in the pause, and after the adaptive-pause fix the whole story arrived as one turn (before the fix the second half was lost). (D) "I was thinking about the" was heard as "...about that." and answered at once, a recognizer miss. A second run of C with a 0.7 s pause could not be judged because Gemini was overloaded.
- **Gemini outage during testing:** all three models (2.5 Flash Lite, 2.5 Flash, 3.1 Flash Lite) answered 503 for several minutes, and the fallback chain then took about 5 s before giving up. That is the strongest argument for a local fallback model (D45).
- **Limits:** Jarvis still drops what you say while it is thinking or speaking (half-duplex), so you cannot interrupt it and words spoken over it are lost. Backchannels on the laptop speaker are off by default (no echo cancellation). The rules are English-only. Recognizer mistakes on cut-off words can still slip through.
- **Next:** I try it on the phone: trail off mid-sentence, pause, say "can I ask you something?", tell a longer story. Decide about a local fallback model and talking over Jarvis (barge-in).
- **My test (2026-11-24 night):** "Hi" was answered, then two nudges ("Mm-hmm, go on.", "I'm listening, go ahead.") came in a row, then "Are you able to open cloud? I said can you open the floor? Can you hear me?" (meant "open Claude") failed with Gemini 503. Words said while Jarvis spoke or thought were lost, and Gemini was down. Both are addressed in T16.

### T16. Gemini down (503 and 429), and words lost while Jarvis talks
- **Status:** FIXED IN CODE AND TESTED; Groq not yet live (needs my key); interruption not yet tried by me
- **Date:** 2026-11-24
- **Problem:** Every Gemini model answered 503, later two answered 429 (free quota used up), and one failed call took 27 s. The chat showed the raw error. Separately, anything said while Jarvis was speaking or thinking was dropped.
- **Changes:** Provider-agnostic planner with Groq first and Gemini as fallback, 10 s cap per attempt, short friendly error in the chat (D47). Talking over Jarvis on the phone (D48). Only one sentence of voice made ahead (D49). Before this, the files were reorganised into a package (D46).
- **Checked:** 225 tests pass, including a real detector on real speech and on room noise, the provider order, fallbacks and the OpenAI-format and Gemini clients with fakes. A dead provider is now skipped in about 2 s. Simulated phone on the live pipeline: you talk over a story, Jarvis stops 0.3 s later, your whole sentence is heard and answered. The restructured console runs behind the tunnel and the live connection works through it.
- **Not yet checked:** Groq live (no key yet). Interruption on a real phone, especially with the phone speaker rather than earbuds, where echo could still make Jarvis stop itself.
- **Next:** Add `GROQ_API_KEY` to `.env` (from https://console.groq.com/keys), restart the console, test a few turns. Try interrupting on the phone with earbuds and with the speaker.

### T17. Laptop test (2026-11-25): YouTube never opened, mishearing, odd replies, no interruption
- **Status:** FIXED IN CODE (D50); 112 affected tests pass; not yet retried by me
- **Problem:** "Can you open YouTube?" led to a loop of "which browser?" even after I said Chrome (no action existed to save the choice; opening a Chrome profile does not set it). "Claude" heard as "blood", "YouTube" as "you tube"/"you Duke", "Chrome" as "grown". A lone "I" was answered as if typed. Several "go ahead" nudges in a row. Talking over Jarvis did nothing on the laptop (only the phone had it).
- **Also:** the laptop went blank and restarted a third time, this time while on the charger, during a full test run. The earlier "battery" explanation does not cover this one; not yet investigated (I asked to continue). Full test runs are now avoided; only affected tests are run.
- **Next:** I retry YouTube ("open YouTube", answer "Chrome"), Claude Code, and interrupting with earbuds on the laptop.

### T18. YouTube not in my profile, false "done", Jarvis hearing itself (2026-11-25)
- **Status:** FIXED IN CODE (D51); 133 affected tests pass; console restarted; not yet retried by me
- **Found:** The web and YouTube actions use Jarvis's own signed-out Playwright browser by design (D13); nothing opened sites in my Chrome profile. Profile matching took the first name contained in what was heard. "Done" was said regardless of the result text. With the laptop microphone kept open (D50) and output through the laptop speakers (FxSound), Jarvis's own voice was transcribed as mine, and Whisper hotwords leaked into transcripts.
- **Now:** laptop interruption is OFF at startup because the output is "FxSound Speakers"; it switches on when Jarvis plays through earbuds (`JARVIS_OUTPUT_DEVICE=realme`) or with `JARVIS_LAPTOP_BARGE_IN=1`.

### T19. Follow-up search in the wrong browser; no interruption on the laptop (2026-11-25)
- **Status:** FIXED IN CODE (D52); live planner check passed; console restarted; I still need to refresh the page and retry
- **My verdict before the fix:** response time and transcription "top notch", YouTube opened correctly in my profile.
- **Next:** Refresh the console page, allow the microphone once, then try: talk over Jarvis through the speakers, and "open YouTube" followed by "search for ...".

### T20. Pressing Voice every time; wanting a voice fingerprint (2026-11-25)
- **Status:** BUILT (D53, D54); tests written; awaiting my live try
- **Request:** "I don't want to click on Voice when I want it to listen. It should wake up hearing its name." Also add a voice fingerprint.
- **Done:** The page starts listening for the name by itself. Sleeping and waking work by voice and by button. The voice print has setup, storage and filtering. 98 existing voice, conversation, microphone and websocket tests still pass. Model check: it loads and makes a 512-number voice description in 0.034 s for 3 s of audio.
- **Not yet checked:** How well the threshold works on my real voice. No calibration with synthetic voices was run, because the laptop was on battery (39%).
- **Open (known limit):** With the console open on the laptop and on the phone at once, both pages play Jarvis's replies, and whichever page started listening first owns the microphone. When using the phone, close the laptop tab (or press Mic off there). A proper fix would tie voice mode to one page.

### T21. "Hey Jarvis" did not wake it on the first live try (2026-11-25, 21:17)
- **Status:** PARTLY FIXED (D55); waiting on my next try
- **Seen:** The page started asleep on its own ("Listening for my name"), and the mic line showed audio flowing (325 chunks sent, none failed). The console log shows the recorder ending turns every 3.5 to 7.5 s from 21:17:03 to 21:17:34, which means speech was heard and transcribed. Jarvis never woke, and nothing showed what was transcribed.
- **Checked:** Whisper `base.en` writes synthetic "Hey Jarvis" and "Wake up, Jarvis" correctly in 4 voices, and they match. A full simulation (page audio streamed in real time, the real Silero recorder and Whisper) ignores other talk, wakes on "Hey Jarvis", and answers the next question.
- **Likely cause:** My voice is transcribed with a different spelling of the name.
- **Fix:** Looser matching, plus the console and the mic line now show what was heard.
- **Next:** Restart, refresh, say "Hey Jarvis"; if it stays asleep, read the "last heard" text.

### T22. After a refresh Jarvis listened to a page that no longer existed (2026-11-25, 21:24)
- **Status:** FIXED (D56); 208 related tests pass; console restarted
- **Seen:** The recorder gave up exactly every 10 s (nothing arriving), and the page had no mic line. The log shows the page loading twice (an old tab reloading itself, then a refresh): `POST /api/microphone/start` 200, then 409.
- **Cause:** The first load switched voice mode on and then vanished. The second was refused ("already on") and, after a fix earlier the same day, switched its own microphone off. So nobody was streaming.
- **Fix:** The newest page takes over voice mode (D56). Also, a `ConnectionAbortedError` traceback when a closed page's request was refused is now silenced.

### T23. My "Hey Jarvis" is transcribed as "Hey, darling" (2026-11-25, 21:31)
- **Status:** FIX BUILT (D57); 192 voice tests pass; awaiting my try and voice print setup
- **Seen (from watching the log):** "I think we're about to...", "K's out of us!", "Can you hear me?", "Hey, darling, can you hear me?". All were correctly ignored as not the name, but the last (and probably the second) were me calling Jarvis. I saw no reply and nothing in the chat, because heard-while-asleep text only shows on the mic line.
- **Voice print setup (21:3x, live):** Done on the laptop microphone. Clip matches 0.77, 0.80, 0.68, 0.84, 0.81, 0.80, 0.82 (each line against the others), so the threshold stays at 0.50, well clear of the 0.0 to 0.3 typical for other people. Line 1 taught the name spelling "itsartemis" (the recognizer heard "Hey, it's Artemis, open YouTube..."). Line 7 taught nothing.

### T24. "Very robotic voice, no emotions"; name mispronounced (2026-11-25)
- **Status:** Pronunciation FIXED (D59). Emotion OPEN.
- **Emotion:** Kokoro cannot do emotion. Groq's `canopylabs/orpheus-v1-english` (laughs, sighs, tone) is on the key's model list, but it answers 400 "requires terms acceptance" until the org admin accepts at console.groq.com (playground for that model). I agreed to accept. Next: samples, then a Groq voice with Kokoro as fallback, and the planner allowed to use emotion tags.
- **Also seen:** All six voice samples played through the speakers were rejected by the voice print (match -0.10 to 0.16), so the gate keeps Jarvis's own voice and other voices out.

### T25. A series playing in the background woke Jarvis and was answered (2026-11-25, 21:50)
- **Status:** FIXED (D60); 198 tests pass; restarted at 21:52 and watched. Series dialogue is now all ignored.
- **Orpheus (T24):** I accepted the terms. Voices: autumn, diana, hannah, austin, daniel, troy. `<chuckle>` and `[cheerful]` / `[sarcastic]` are not read out as words. Generating took 1.0 to 2.1 s for 6 to 10 s of audio. Samples of troy, austin and daniel were played; my choice is pending.
- **Update (22:0x):** Emotion BUILT (D61). Orpheus troy is live with model-chosen directions. 270 voice tests pass. Watch for Groq TTS rate limits; the laptop voice takes over automatically if they are hit.

### T26. "Transcription very poor"; background must not interrupt; no money for the voice (2026-11-25, 22:15)
- **Status:** FIXED where possible (D62, D63), restarted at 22:2x. The free voice options were given to me.
- **Found:** Normal speech was transcribed word for word; my "Jarvis" was the problem ("He's always wake up", "Dyrus wake up"). There were no interruptions by the series since D60 (interruptions now need my voice). A raw-JSON reply was shown (fixed).
- **Free voice options:** stay on Groq Orpheus's free 100 clips a day (fewer clips per reply possible); Azure Speech free tier (500k characters a month, real emotion styles, needs an Azure account); Edge's online voices (free, natural, no emotion control, unofficial); local expressive models need a GPU.

### T27. A free voice with emotion (2026-11-25, 22:3x)
- **Status:** OPEN; research running
- **Tried:** Microsoft Edge online voices (`edge-tts` 7.3.1 installed; MP3 decoded with soundfile). Samples: Andrew and Brian Multilingual, Christopher, Prabhat (en-IN), Ryan (en-GB). I found them too robotic but liked Ryan (voice 5). There is no emotion control (custom SSML styles are blocked on that service). Each request takes 0.8 to 1.0 s before its first audio, since every request opens a new connection; three in parallel took 1.44 s. I said "we need emotions".
- **Constraint:** I do not want to pay yet. Groq Orpheus (troy, real emotion) is limited to 100 clips a day on the free tier.
- **Next:** I am surveying papers and GitHub projects: local CPU models with emotion (NeuTTS Air, Kyutai, Chatterbox, Orpheus GGUF, Kani-TTS and others) and free hosted APIs (Gemini TTS, Cloudflare, Azure F0 and others). Jarvis still runs with troy, and Kokoro takes over when the quota runs out.
- **Research result (with sources):**
  - *Fully local:* Chatterbox Nano (110M, MIT, `[laugh]`/`[chuckle]` tags, cloned reference voice; Resemble claims 3x real time on 8 cores, unverified on a laptop; no longer maintained; tags reported unreliable on the larger Turbo). Fast but flat: Kyutai Pocket TTS (0.37x core-hour), Supertonic, Piper, Kokoro. Too slow on this CPU: Orpheus GGUF (about 30x), Chatterbox Turbo, Qwen3-TTS 0.6B, Kani; GPU only: Maya1, Kyutai 1.6B/Unmute and most others.
  - *Free hosted:* Azure Speech F0 (0.5M characters a month, 20 requests a minute; en-GB-RyanNeural styles chat, cheerful, sad, whispering; `<phoneme>` for names). Gemini TTS (about 10 a day, reported). Cloudflare Workers AI (about 3,600 characters a day of Aura-2). Small monthly allowances at Cartesia, Hume and ElevenLabs.
  - CPU benchmark source: picovoice.ai/docs/benchmark/tts (Ryzen 7 5700X).
- **Proposed:** First test Chatterbox Nano on this laptop (I must accept its Hugging Face terms; plugged in only). Otherwise Azure F0 with Ryan styles. Waiting for my choice.

### T28. Sleep and wake by meaning; the reply repair dropped the sleep flag (2026-11-26)
- **Status:** FIXED (D64). 209 related tests pass; 17 tests were added and 3 fixed.
- **Bug found by the tests:** With a stray double quote in the reply, the repair (`_LENIENT_PLANS`) only matched plans ending right after "actions" or "reply". When "sleep" was present, the raw JSON was shown and the goodbye did not put Jarvis to sleep.
- **Fix:** `_lenient_plan` takes the reply up to its own closing quote (before the next field or the closing brace), wherever it sits, and reads the remaining fields as JSON. Checked on all three key orders and on a plan with actions.
- **Leftover:** `conversation.is_sleep_request` and `SLEEP_REPLIES` are no longer used by the server (only their own tests remain); remove them in a cleanup.

### T29. A friend's voice was not understood; Jarvis answered in Persian (2026-11-26, 13:48 to 13:55)
- **Status:** FIXED in code (D75), live after the next restart.
- **Seen:**
  - A friend on Android said their voice was not picked up. Their recordings arrived (40 to 120 KB, HTTP 200) but returned nothing, because the guest recogniser was forced to English and they spoke Hindi.
  - After switching to auto-detect, Hindi/Urdu came back in Arabic script, and Jarvis (told to answer in the same style) replied in Persian.
- **Also:** restarts signed guests out (403). The friend's login also got a 401 (a wrong PIN). Clear English audio in the same format works.

### T30. Groq rate limits (429), the recurring error of 2026-11-26
- **Status:** MANAGED (D74, D75); not a bug.
- **Seen (see the error digest below):** `qwen/qwen3.8-27b` 429 ("trying the next model") and Orpheus `canopylabs/orpheus-v1-english` 429 ("using the laptop voice for now").
- **Cause:** Groq's free tier allows 8,000 tokens a minute per model and 100 troy requests a day. Tool questions use two model calls, and the start-up burst of stock phrases used about 16 troy requests.
- **What handles it:** the backup models and the backup key, one troy request per reply, cached stock phrases, and a fallback to the laptop voice.
- **Open:** The backup key cannot use troy until its organisation's Orpheus terms are accepted.

### Error digest 2026-11-26
- 23 error lines, 5 distinct. Cause and fix: add by hand.
  - x12 19:58:15 to 20:14:27: `19:58:15 Jarvis: the Groq voice failed (Error code: 400 - The model `canopylabs/orpheus-v1-english` requires terms acceptance. Please have the org admin accept the terms at https://console.groq.com/pl); using the laptop voice for now.`
  - x4 19:58:13 to 20:09:31: `19:58:13 Jarvis brain: groq:qwen/qwen3.8-27b failed, trying the next model. (RateLimitError: Error code: 429 - Rate limit reached for model `qwen/qwen3.8-27b` in organization `org_01kmhzegbbe99a92ya0hgmca0g` service tier `on_demand` on i)`
  - x4 20:06:59 to 20:08:13: `20:06:59 Jarvis: you talked over me, so I stopped.`
  - x2 19:58:46 to 20:07:37: `19:58:46 Jarvis brain: groq2:qwen/qwen3.8-27b failed, trying the next model. (RateLimitError: Error code: 429 - Rate limit reached for model `qwen/qwen3.8-27b` in organization `org_01kb1q1q82f75sksy799y398t9` service tier `on_demand` on i)`
  - x1 19:51:49: `19:51:49 Jarvis: could not judge whether I was called (Error code: 400 - Failed to validate JSON. Please adjust your prompt. See 'failed_generation' for more details.).`

### T31. "Why is it dumb": the Rudraksham.in conversation (2026-11-27, 23:30)
- **Status:** FIXED in code (D81), live after the next restart.
- **Seen:**
  - I said "Rudraksham.in" repeatedly. The transcript came out as "Redirection website", "rudraksham", "Raksim.com", "drakshim.in Claudia", "RU-DUM" and "dot sum dot n". Jarvis opened a Google search for "rudraksham" (right) and then drakshim.in (wrong), contradicted itself, and said "Glad you found it".
  - The log shows rate limits on both Qwen keys and gpt-oss-120b during this time, so a weaker model was answering.
- **Cause and fix:** See D81: vocabulary hint for the recogniser, smaller instructions so the best model answers more often, and a rule to search or ask instead of guessing.
- **Open:** I can teach a name by saying "Rudraksham.in is a website I use" (it goes into memory, and from there into the recogniser's vocabulary).

### Error digest 2026-11-27
- 24 error lines, 4 distinct. Cause and fix: add by hand.
  - x11 19:41:47 to 23:32:17: `19:41:47 Jarvis: you talked over me, so I stopped.`
  - x5 19:40:19 to 23:31:38: `19:40:19 Jarvis brain: groq:qwen/qwen3.8-27b failed, trying the next model. (RateLimitError: Error code: 429 - Rate limit reached for model `qwen/qwen3.8-27b` in organization `org_01kmhzegbbe99a92ya0hgmca0g` service tier `on_demand` on i)`
  - x4 19:40:53 to 23:31:50: `19:40:53 Jarvis brain: groq2:qwen/qwen3.8-27b failed, trying the next model. (RateLimitError: Error code: 429 - Rate limit reached for model `qwen/qwen3.8-27b` in organization `org_01kb1q1q82f75sksy799y398t9` service tier `on_demand` on i)`
  - x4 19:41:18 to 23:32:09: `19:41:18 Jarvis brain: groq:openai/gpt-oss-120b failed, trying the next model. (RateLimitError: Error code: 429 - Rate limit reached for model `openai/gpt-oss-120b` in organization `org_01kmhzegbbe99a92ya0hgmca0g` service tier `on_demand` o)`

### T32. The voice print ignores me too often (2026-12-01)
- **Status:** FIXED in code (D83), live after the next restart; needs a few days of use to show.
- **Seen:** In the logs of 2026-11-26 to 11-30 my voice scored 0.35 to 0.65 and was ignored at 0.41, 0.42, 0.47 and 0.48 with a bar of 0.5. The enrollment clips had matched each other at 0.67 to 0.85. Background voices (a series, other people) scored -0.21 to 0.31.
- **Cause:** One fixed average from one enrollment session, on another microphone and room than the ones in use (earbuds, the laptop's speaker microphone).
- **Fix:** The print learns from confident recordings and keeps examples of other voices; borderline recordings count as me when clearly closer to me than to those voices (D83). Re-enrolling on the microphone used most is also worth doing once.

### T33. "Hmm. Right." on almost every reply (2026-12-01)
- **Status:** FIXED in code (D84), live after the next restart.
- **Cause:** The filler fired whenever the answer had not started 0.35 s after I stopped, and the first word normally takes about a second. The phrases were "Hmm.", "Right.", "Okay." and similar.
- **Fix:** 1.2 s, once a minute at most, other phrases; fewer "mm-hmm" murmurs as well.

### T34. "You talked over me, so I stopped" 11 times on 2026-11-27
- **Status:** IMPROVED (D87), live after the next restart.
- **Found:** 8 of the 11 were real interruptions by me, 2 false, 1 unclear. On 2026-11-26, 5 of 7 were real. So most were not a bug; the false ones passed the low 0.33 short-clip bar and happened while Jarvis was thinking (one during a Groq 429 retry).
- **Also found:** a clip with under 0.25 s of voice made the watcher crash silently (`None` formatted as a number). Fixed, with a test.

### T35. A holding line with no answer: "One sec, pulling the headlines." and then nothing (2026-12-01, 11:25)
- **Status:** OPEN
- **Seen:** In a typed live test after the restart, the first answer was only the holding line; no tool was called, so the follow-up "the second one" had nothing to point at. The same question a minute later (and in a direct replay) called `news`, answered with an offer ("I could dig deeper into any of those") and "The second one, tell me more" picked the right story.
- **Likely cause:** Groq rate limits (429 on `qwen/qwen3.8-27b`, partly from the tests themselves) put a backup model on the first turn, and it wrote a holding line without asking for the tool.
- **Idea:** when a reply announces work ("one sec", "pulling", "let me check") but asks for no tool or action, retry once on the next model.

### T36. Full test run, 2026-12-01 13:00: what broke
- **Status:** FIXED (D94), live after the restart at the end of the session.
- "Bring VS Code to the front" claimed success though `focus_window("")` found nothing; "open ChatGPT app" said not installed (Store app); "files downloaded today" had no tool; scrolling the AWS console did nothing (inner panel) and could not target the EC2 tab; "remaining on Moodle" was answered "no access" at first; the OpsRabbit reply asked "want me to?" while the trusted action ran.
- **Also seen:** Groq's Orpheus voice failed with "requires terms acceptance" for one key's organisation, so the laptop voice was used. Fix: the org admin accepts the Orpheus terms at console.groq.com (still OPEN, see T30). Many "someone else talked while I spoke" lines: background audio correctly ignored.

### T37. Wi-Fi was turned off during a live test (2026-12-01, 15:26)
- **Status:** SOLVED (Wi-Fi back on within a minute; internet checked).
- **What happened:** The test sent "turn off the wifi". Jarvis correctly proposed the `wifi_off` plan for approval; the APPROVE & RUN button on the Jarvis page was clicked 18 s later (POST /api/approve from the page; the page sends it only on a click), so Wi-Fi went off. The test's cancel came after that and lacked the plan id (409).
- **Lesson:** live tests never include actions with real effects outside Jarvis (Wi-Fi, deleting, sending); those are tested with unit tests only.

### T38. "No module named pytest" in the venv (2026-12-01)
- **Status:** WORKAROUND.
- **Seen:** `.venv\Scripts\python.exe -m pytest tests\test_coding_plan.py -q` failed: pytest is not installed in the venv.
- **Workaround:** the tests are unittest classes, so `.venv\Scripts\python.exe -m unittest tests.test_coding_plan` (or `-m unittest discover -s tests -t .` for all) runs them. Installing pytest into the venv is my call.

### T39. Task tests read the alerts before the task had told them (2026-12-01)
- **Status:** FIXED (in the tests).
- **Seen:** `test_a_failed_step_stops_and_tells_the_phone` found no alert, and the temporary folder could not be deleted ("being used by another process").
- **Cause:** `run_steps` sets the plan's status to failed or done first, then the task thread announces and saves the markdown copy. A test waiting only for the status raced the thread.
- **Fix:** the tests wait until the status is final and no "Jarvis task" thread is alive (`settled` in `tests/test_tasks.py`).

### T40. "Run project check" became a single run_tests question instead of a task (2026-12-01)
- **Status:** FIXED.
- **Seen (live, test mode):** "Run project check on the jarvis-agent-sandbox project." showed a pending run_tests plan and no task; "how's the task going?" then said no task had started. After the fix, step 2 handed me a "your turn" just to ask about an optional fresh test run.
- **Cause:** start_task was always offered, but the model did not know "project check" is a saved skill, so it picked the nearest action. The step instructions allowed your_turn for any "choice".
- **Fix:** the saved skills (name and description) go into the background note the model reads with every message (`tasks._context`); the step instructions say never to use your_turn for something optional I did not ask for (skip it and say so). Checked live: the task started, step 1 reported, "stop the task" stopped it; a schedule was made, listed and deleted by voice-style messages.

### T41. Task tests looked for the alert a moment too early (2026-12-01)
- **Status:** FIXED (in the tests).
- **Seen:** three tests in `test_tasks.py` failed with "list index out of range" on `self.told[-1]` after other changes made the suite slower.
- **Cause:** the task pauses (or offers its question) first and announces right after; the tests waited only for the pause.
- **Fix:** they wait for the announcement too.

### T42. Phone: only "find my phone" worked; torch, sound, alarm, timer and status did not (2026-12-01)
- **Status:** PARTLY FIXED (Jarvis side done; I edit the MacroDroid macro).
- **Seen (MacroDroid system log):** every `cmd = sound and mode = …` and `cmd = torch and state = …` If failed although the webhook set `mode`/`state` correctly (the macro listed them as "Not used": the second condition pointed at another variable). Alarm: "No app on this device can handle this intent", action typed `Android.intent…` (capital A). Timer: the intent ran without error but no timer appeared (background activity start). Status: the body had no `key=` labels, and Force location update timed out once.
- **Fix:** one value in `cmd` per action (`torch_on`, `sound_vibrate`, …) so every If has a single condition (`jarvis/tools/phone.py`, tests, `docs/phone-setup.md`). I fix the alarm action's case, allow "Display over other apps", and fix the status body.

### T44. Browser computer use: Google refuses every second turn (2026-12-02)
- **Status:** OPEN (needs billing on the Gemini key, probably).
- **Seen:** `POST v1beta/interactions` with the computer_use tool: the first turn answers (a `navigate` call), the next turn with the `function_result` gets HTTP 400 "Request blocked due to safety violations (harmful content)". Same on gemini-3.5-flash-lite and gemini-3-flash-preview, with text-only, image-only, string results and full history instead of `previous_interaction_id`. A plain function call's result on the same key works. `v1/interactions` refuses images in input ("available in v1beta").
- **Fix:** none on our side; browse is off by default (D121) and says "Browser control needs billing on your Gemini key" with Google's answer. Try again with `JARVIS_BROWSE=on` once billing is on.

### T45. The skill forge "fixed" working code and bent its tests to pass (2026-12-04)
- **Status:** FIXED (D126).
- **Seen:** in live runs, (1) a crypto-price skill failed every attempt in 0.1 s: CoinGecko was answering 429, but the code caught the error and only said "Sorry, I could not retrieve data", so the model kept rewriting correct code. (2) A sunrise skill used a geocoding domain the design hadn't declared; the sandbox refused it, the code hid the refusal, and the model then "corrected" the tests to expect "a service error". Those tests passed.
- **Cause:** the model saw only the skill's own answer, never what happened on the network; and nothing checked whether passing tests meant a working skill.
- **Fix:** the sandbox records every fetch (refused ones too) and the fix prompt shows it; services that turn the skill away are retried once and then reported, without blaming the code; the model may add a needed domain (I see it on the approval card); an independent judge reads the real answers before anything is offered, and a "no" undoes test corrections.

### T46. Learned skills could not convert times to IST inside the sandbox (2026-12-04)
- **Status:** FIXED (D126).
- **Seen:** `ImportError: the sandbox does not allow importing _strptime`, then `ZoneInfoNotFoundError: 'No time zone found with key Asia/Kolkata'`, though both work outside the sandbox.
- **Cause:** the standard library imports some modules by itself on first use (`datetime.strptime` imports `_strptime`), and on Windows `zoneinfo` finds `Asia/Kolkata` in the `tzdata` package through `importlib.resources`, which lists the package's folders. The sandbox blocked those imports, `importlib` as a whole, and all folder listing.
- **Fix:** those internal modules (`_strptime`, `encodings.idna`, `importlib.resources`, `tzdata`...) are loaded before the walls go up and allowed afterwards (a skill still cannot name them: wall 1); `importlib` is no longer blocked as a whole, since the dangerous modules are blocked by name however they are reached; listing folders is allowed only inside Python's own library. Test: `test_times_convert_to_ist_inside_the_sandbox`.

### T47. Jarvis read "32 h" as "32 H" (2026-12-08)
- **Status:** FIXED (D128), live since the restart on 2026-12-08.
- **Seen:** in `jarvis-2026-12-08.log`, the morning briefing: "You're 32 h behind on DSA, 15 h on RHYS build, 14.5 h on CS fundamentals..."; the voice said the letter H.
- **Cause:** `roadmap._hours` writes "h" for the screen, and nothing turned it back into a word before speaking.
- **Fix (D128):** `speech.spoken_units` in `speakable` says hours, minutes and km/h in full.

### T48. A faint dark box around Jarvis's face (2026-12-08)
- **Status:** FIXED (D131).
- **Seen:** a slightly darker rectangle behind the hologram face on the console.
- **Cause:** the face is screened onto the stage (`mix-blend-mode: screen`), which only works over what is behind it. The core panel was 90% opaque, and `.face::after` laid scanlines over the face itself, so the face's rectangle came out darker than the stage around it. Found while building the Forge Flow preview: a probe showed the blend itself works.
- **Fix:** the core panel's inner background is solid (`#040f18`), and the `.face::after` scanlines are gone (the page-wide scanlines still cover everything evenly). Never add `will-change: transform` to `.face` either (D114).

### T48. Gestures said "Not your hand" for my own hand (2026-12-08)
- **Seen:** after "learn my face" (face print fine: my shots scored 0.85-0.98, bar 0.363), the Gestures chip showed "Not your hand" and no gesture fired.
- **Measured** with a 10-second camera check (hand and pose models on the same mirrored frames, numbers only):
  1. MediaPipe 1.3 already labels hands as seen in a mirror, so on our flipped frame the raised right hand came back "Left" (0.98). The pose wrist (landmark 15, correctly my right) then disagreed on the side, and the hand was judged someone else's.
  2. When the pose saw the wrist, the hand's wrist was 0.76-1.02 hand sizes from it; the limit was 0.6.
  3. With a hand raised at chest height in a laptop-camera view, the pose model mostly could not see the wrist (visibility 0.01-0.28), so it gave no judgement at all.
- **Fix:** swap MediaPipe's label back (`_true_side`, `JARVIS_HANDEDNESS=asis` keeps it); `WRIST_HAND_SIZES` 1.2; and when no pose wrist judged a hand, decide from faces: the owner's if within 3.5 face widths of the owner's face and nearer it than any other face, not the owner's if another face is nearer.

### T49. The laptop switches off by itself on battery (2026-12-08)
- **Symptom:** an instant power-off with no blue screen, then Kernel-Power 41 (BugcheckCode 0) and EventLog 6008 after the reboot. It happened only on battery, under sudden heavy load (gesture mode, the test suite).
- **Check:** `Get-WinEvent -FilterHashtable @{LogName='System';Id=6008}`. For the power source at each boot, read Kernel-Power 105 AcOnline; for the battery, `powercfg /batteryreport`. HP reported full capacity equal to the design capacity, which is not a trustworthy health reading.
- **Fix:** gesture mode refuses to start on battery and runs at 15 fps (D132). Run HP PC Hardware Diagnostics → Battery Test. Keep heavy work on the charger until the battery is checked or replaced.

### T50. "Open X's WhatsApp chat" fails with "not signed in yet, or is still loading" (2026-12-08)
- **Symptom:** right after Jarvis opened WhatsApp Web, asking for a chat failed with "WhatsApp Web is not signed in yet, or is still loading."
- **Cause:** a fresh WhatsApp Web page takes 20 to 60 s to sync, and the extension checked once. Also, before D144 Jarvis had no way to open a chat at all, only to read the chat list.
- **Fix (D144):** the extension opens WhatsApp Web if needed and waits up to 45 s for the chat list. If the QR code shows, it says the account is signed out. The new `whatsapp_open_chat` tool opens a chat by name. After pulling extension changes, reload the extension once in chrome://extensions.

### T51. Phone app: very slow replies, "Hey Jarvis" needed again and again, phone actions dead (2026-12-08)
- **Symptom:** replies reached the phone late; the app went back to deaf after each answer; torch, battery and the like did nothing, also when asked from the laptop.
- **Causes:** (1) the app slept after 20 s of quiet (`SessionRules.idleMs`). (2) Orpheus (Groq voice) ran out of its daily tokens, and the Gemini fallback model `gemini-3.1-flash-tts-preview` answered 400 "Speech metadata is not supported", so voice dropped to the slow laptop voice; the other Gemini models are often 429 on the free tier. The chat model on Groq is also out of daily tokens, so each answer walks down the fallback list. (3) Phone actions: the webhook call is accepted (HTTP 200) but the MacroDroid macro never posts the status to the ntfy reply topic, and the torch/sound Ifs still have the two-condition form (see the phone-setup list). Nothing on the laptop side is wrong.
- **Fix:** idle window is now 5 minutes (needs a rebuilt APK); `GeminiVoice` retries a 400 about metadata with the style said in the text (`jarvis/voice/speech.py`); the MacroDroid edits are mine to do on the phone.

### T53. "Turn on gesture mode" failed with "cannot access local variable 'enrolling'" (2026-12-08)
- **Status:** FIXED the same day by Claude Code (approved `run_agent_task`); the error kept showing until Jarvis restarted with the new code.
- **Seen:** at 15:26 every "turn on gesture mode" failed; the activity log shows `gesture_mode failed: cannot access local variable 'enrolling' where it is not associated with a value`, and `jarvis-2026-12-08.log` has the traceback (`gestures.py` line 459, in `start`).
- **Cause:** in `GestureMode.start`, `enrolling` was set on only one path and read on every path (an UnboundLocalError). Jarvis first blamed the wrong file ("a bug in the backend dot py file"), then read the screen and named the right one.
- **Fix:** `enrolling` is now read under the lock on every path. Since D162, a crash like this is recorded with its exact file and line, so Jarvis names it without guessing and can offer the fix itself.

### T52. Jarvis's laugh has no sound (2026-12-08)
- **Status:** FIXED (D146). All 8 clips (laugh, chuckle, sigh, gasp; two each) were recorded on 9 Dec.
- **Seen:** the laugh face showed, but no laugh was heard. `jarvis-2026-12-08.log`: "the Groq voice failed (Error code: 429 - Rate limit reached for model canopylabs/orpheus-v1-english...)", then "the Gemini voice failed (every Gemini voice model is resting); using the laptop voice for now" (34 times). A direct check got "Rate limit exceeded for model gemini-3.8-flash-tts (limit: 10 requests per day on Free Tier)" for all three Gemini voice models.
- **Cause:** both expressive voices were out of quota, and the laptop voice (Kokoro) cannot laugh, so the [laughs] direction was removed before speaking. Gemini's 30 daily lines were spent early on plain sentences.
- **Fix (D146):** recorded laugh, chuckle, sigh and gasp clips played by the laptop voice; Gemini only voices lines with a sound while Orpheus is out; a refusing Gemini model no longer stops the others.

### T51. Two different-sounding replies to one question (2026-12-08)
- **Symptom:** a natural, witty reply is spoken, then a second, stiffer one, which is what the console shows.
- **Cause:** the question used a quick tool. The first answer is spoken while it streams; after the tools, a second request writes the shown answer. While Groq is rate-limited, that second request often goes to another model, which didn't know what had been said.
- **Check:** in the log, look for "answered by the backup X" followed by "X failed ... answered by the backup Y" for one question.
- **Fix (D149):** the second request is given the line already spoken. For steadier answers, use one provider with enough quota.

### T54. The knowledge base's model refused to run: "asks for inputs I do not know" (2026-12-10)
- **Status:** FIXED (D155).
- **Seen:** the first real run of EmbeddingGemma 2 failed with `EmbeddingGemma 2's model asks for inputs I do not know: ['audio_features', 'image_features', 'video_features']`.
- **Cause:** the community ONNX build is the multimodal graph, so besides `input_ids` and `attention_mask` it also declares those three inputs (each `[N, 512]`). The wrapper fed only the text inputs. I had written it without ever reading the graph (the tests used a fake session).
- **Fix:** for text only, every declared input ending in `_features` is fed an empty `[0, 512]` array. The output `sentence_embedding` (768 numbers, already pooled) is used. A test with those three inputs guards it. To look at a graph yourself: `onnxruntime.InferenceSession(path).get_inputs()` and `.get_outputs()`.

### T55. A phone test failed only in the full run: "find my phone" answered with the location (2026-12-10)
- **What I saw:** `test_each_command_goes_to_the_app_with_its_arguments` failed in the full suite (`('status', {}) != ('ring', {'seconds': 20})`) and passed alone.
- **Cause:** since D163 `find_my_phone` reads what I just said from `tool_registry.current_message`. A planner thread left over from another test can write that text at any moment, so the test sometimes saw a message such as "what's the weather" and the guard (rightly) did not ring.
- **Fix:** the tool reads it through one small function, `phone._said()`, and the phone tests pin that function instead of the shared variable. Nothing changed in how Jarvis behaves.


### T56. "Teach me using learning mode" got "Let's dive in" and then nothing; the guide read as a Word lock file (2026-12-10)
- **What I saw:**
  - I asked "teach me topic 6 from this plan" with the path to my Web Security guide. Jarvis said the file was a temp lock and it couldn't read it.
  - When I said "no, teach me using learning mode", it answered "Let's dive into learning mode for Topic 6" and went back to sleep. Nothing opened.
  - Trying again opened lesson 1, not topic 6.
- **Cause:**
  - The guide was open in Word, so a `~$b_Security_Learning_Guide.docx` lock file sat next to it, and the file search returned that file first.
  - Groq was rate-limited, so a small fallback model answered. It replied in words without calling `teach_me`.
  - `teach_me` had no way to start at a chosen lesson: a saved course always reopened at the first unfinished one.
- **Fix:**
  - The file search skips `~$` lock files.
  - Saying "learning mode" outright (not as a question, and not "don't use learning mode") now opens my saved course directly, like "back to the console" closes it. It no longer depends on the model calling the tool.
  - `teach_me` takes a lesson number, and the topic number is also read from what I said ("topic 6", "lesson six"), in this or my last few messages.
