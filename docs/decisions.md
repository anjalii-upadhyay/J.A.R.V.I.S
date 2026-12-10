<!-- FILE MAP (python tools/file_map.py refreshes it)
  L177 D1. Jarvis is a new, separate Python project
  L182 D2. Pipecat, self-hosted, for the voice pipeline
  L187 D3. No state machine; the LLM runs the conversation
  L192 D4. Interruption handling
  L197 D5. Speech and LLM stack
  L202 D6. End of turn = 0.6 seconds of silence
  L207 D7. Headphones, not hardware voice detection
  L212 D8. Laptop control through a short list of named tools
  L217 D9. Hand coding prompts to Claude Code through its link
  L222 D10. The prompt is pre-filled but never sent automatically
  L227 D11. Only folders inside one projects folder can be opened
  L232 D12. Intelligence comes from LLM tool-calling, in two layers
  L237 D13. Separate Playwright browser first, real Chrome later
  L242 D14. The browser is never hardcoded
  L247 D15. Every tool has a 60-second limit
  L252 D16. Build in Claude Code in VS Code; claude.ai chat is for design and…
  L257 D17. Three living project docs
  L262 D18. Run Jarvis from a Python 3.12 venv, with Pipecat pinned to 1.16.0
  L267 D19. `JARVIS_PROJECTS_DIR` is `D:\` for now
  L272 D20. Default LLM is `gemini-2.5-flash`, not Pipecat's default
  L277 D21. Lower the voice-detection loudness gate to 0.2
  L282 D22. Choose microphone and speaker explicitly in `.env`
  L287 D23. Play speech in 200 ms chunks
  L292 D24. Keep the speaker stream fed with silence between replies
  L297 D25. Use a local chat window to test Jarvis without speaking commands a…
  L302 D26. Add explicit actions for Claude Code and named Chrome profiles
  L307 D27. Plan before acting and require a second typed confirmation for des…
  L312 D28. Use a loopback web console for the assistant experience
  L317 D29. Do not write long Claude prompts into a project automatically
  L322 D30. Keep microphone timeouts independent of blocking audio reads
  L327 D31. The web console speaks its replies with the local Kokoro voice
  L332 D32. Voice mode listens continuously, but never while Jarvis is speaking
  L337 D33. Never send recordings without speech to Whisper
  L342 D34. A phone can be the microphone and speaker, through the web page
  L347 D35. Remote access is off by default and needs a PIN
  L352 D36. ngrok is the tunnel for phone testing; a private network is the be…
  L357 D37. Speak a reply as it is written, sentence by sentence, instead of a…
  L362 D38. Gemini: fastest model first, automatic fallback, no thinking
  L367 D39. One live WebSocket instead of polling and fetching
  L372 D40. A filler reaction and a sassy personality
  L377 D41. Choose earbuds or another microphone and speaker on the phone
  L383 D42. Human-style turn taking: wait for unfinished sentences, "go ahead"…
  L388 D43. Quiet "mm-hmm" while you talk, on the phone by default
  L393 D44. A longer pause is allowed in the middle of a long stretch of talki…
  L398 D45. Keep Gemini; a local model would be a fallback, not a speed-up
  L403 D46. A proper file structure
  L408 D47. Several model providers, Groq first, chosen in .env
  L413 D48. Talking over Jarvis (barge-in), on the phone
  L418 D49. Make the voice only one sentence ahead of what is playing
  L423 D50. Fixes from my laptop test: browser choice, mishearing, lone words,…
  L428 D51. Your own Chrome for sites you want to see; say what really happene…
  L433 D52. The page handles voice on the laptop too; Jarvis continues where y…
  L438 D53. Wake Jarvis by name in the console; it sleeps instead of switching…
  L443 D54. Voice print: Jarvis only listens to my voice
  L448 D55. Looser name matching, and Jarvis shows what it heard while asleep
  L453 D56. The newest open page owns voice mode
  L458 D57. While asleep the recognizer is told to expect "Jarvis", and setup…
  L463 D58. Transcription moves to Whisper large-v3-turbo on Groq, with the lo…
  L468 D59. Names said properly: a pronunciation list for the voice
  L473 D60. A series in the background must not reach Jarvis: no unjudged shor…
  L478 D61. Jarvis speaks with Orpheus "troy" on Groq and decides for itself w…
  L483 D62. For your verified voice: the "Jarvis" hint again, and "... wake up…
  L488 D63. Your voice is separated from background voices a second at a time;…
  L493 D64. Sleeping and waking are judged by a language model, not phrase lis…
  L505 D65. Three trust levels: instant, trusted after three approvals, always…
  L515 D66. What always needs my approval
  L533 D67. The roadmap and how it is ordered
  L545 D68. Every larger file starts with a generated map of what is where
  L555 D69. Wave 1 choices: meaning-based memory from day one, ntfy, the Jarvi…
  L570 D70. Wave 1 built: quick tools, trust levels, activity log, meaning-bas…
  L596 D71. Jarvis starts at logon, hidden, in its own window, with a tray icon
  L606 D72. Keep the sass: a personality reminder at the end of the instructio…
  L615 D73. Guest mode: friends get Jarvis's voice and personality, never my l…
  L632 D74. One troy request per reply; a backup Groq key
  L640 D75. Errors in their own log; passes survive restarts; guest language h…
  L650 D76. Play a channel's latest video, list apps, look at the screen, and…
  L668 D77. Short commands over a playing video; the calling judge no longer t…
  L677 D78. Media control through Windows' own media controls
  L687 D79. Talking over a playing video: other apps turn down, turns end by m…
  L696 D80. The Jarvis Chrome extension controls my own Chrome
  L704 D81. Smaller instructions by meaning, my own vocabulary for the recogni…
  L719 D82. Task mode: copy the design of Gemini Tasks and build it on the Gem…
  L729 D83. The voice print learns from use and compares against voices it has…
  L739 D84. Fewer fillers and murmurs: no more "Hmm. Right." on every reply
  L744 D85. Follow-up offers and short follow-ups (Roadmap 1.2)
  L749 D86. WhatsApp: reading in Wave 2, replying in Wave 3
  L757 D87. Cutting Jarvis off needs a clearer match of my voice
  L763 D88. Screen context: my window goes with every message (Roadmap 2.2)
  L768 D89. Gmail, Calendar and Drive, read only, through the gws CLI (Roadmap…
  L774 D90. WhatsApp Web, read only, through the Jarvis Chrome extension (Road…
  L780 D91. Two Google accounts (personal and college), a dedicated Jarvis Goo…
  L790 D92. College deadlines from Moodle's calendar export, with professors'…
  L799 D93. Moodle alerts: new assignment, one reminder before the deadline, o…
  L809 D94. Fixes from my first full test run
  L821 D95. Faster speech, and reading text aloud word for word
  L828 D96. "Read my screen" pictures my window, even when Jarvis's own window…
  L833 D97. The screen reader survives an overloaded Google, and leaked "</thi…
  L840 D98. Window tools start COM on their own thread; "read my screen" was t…
  L845 D99. Wave 2 reshaped; morning briefing and proactivity (2.6, 3.4)
  L856 D100. Everyday system settings by voice (Roadmap 3.6)
  L862 D101. Notes and to-dos (Roadmap 2.9)
  L867 D102. Test mode: the laptop voice during testing
  L872 D103. Jarvis reads the room, and learns how to behave
  L881 D104. The weak backup model is gone; current Gemini models are the back…
  L886 D105. Jarvis's character: Harvey Specter and Mike Ross
  L892 D106. Coding status (Roadmap 2.8), and planner fixes found while testin…
  L900 D107. Hand coding tasks to Claude Code, approved by voice (Roadmap 2.7)
  L908 D108. The project is in git, pushed to a private GitHub repository
  L913 D109. Files, paths and reports are spoken like a person
  L921 D110. Phone alerts: the short spoken version, an icon per kind, high pr…
  L927 D111. Phone actions through MacroDroid (before the coding planner)
  L932 D112. Voice training: Jarvis learns my loud, soft, fast and tired voice
  L945 D113. The coding planner: goal, questions, plan, Claude Code step by st…
  L954 D114. A hologram face on the console that reacts to what Jarvis says
  L964 D115. Task mode: skills, a background task runner, the permission gate,…
  L977 D115. The console is now the HUD from the approved preview
  L994 D116. Fixes from the evening of 2026-12-01: cut-offs, made-up results,…
  L1008 D117. The rest of the evening's list: long numbers, rate-limit rests, t…
  L1020 D118. The last of the evening's slips: stray tasks, losing the thread,…
  L1033 D119. Gemini's voice between Orpheus and the laptop voice (roadmap 2.11)
  L1047 D122. One brain everywhere (3.7): the phone gets the changing link by i…
  L1053 D120. WhatsApp replies through WhatsApp Web, approved every time (Roadm…
  L1064 D121. Browser computer use in Jarvis's own window (Roadmap 3.10 d), off…
  L1078 D123. Roadmap coach: Jarvis keeps me to my roadmap, strictly (Roadmap 2…
L1091 D124. Roadmap: only ticked blocks count; the Lease module gets 45 hours…
  L1099 D125. The Jarvis Android app, server side (Roadmap 3.14)
  L1110 D126. The skill forge: Jarvis teaches himself new skills (2026-12-04)
  L1129 D127. Hand gestures, the runtime (Roadmap 3.15)
  L1140 D128. Short units are said in full (2026-12-08)
  L1145 D129. Only my hand drives gestures (Roadmap 3.15, 2026-12-08)
  L1156 D130. The face follows what is heard; finished tasks reach the planner…
  L1162 D131. Workshop mode: the console reshapes while Jarvis learns a skill (…
  L1169 D132. Gesture mode never runs on battery, and runs lighter (2026-12-08)
  L1174 D133. Planning mode: a live, spoken, interruptible plan before anything…
  L1194 D134. A swipe across the face keeps me as the owner (2026-12-08)
  L1198 D135. Face check only at the start; swipes may leave the frame; a bigge…
  L1210 D136. "Switch on gesture mode" actually switches it on (2026-12-08)
  L1214 D137. A smaller prompt for the free model limits; the thinking face is…
  L1222 D138. Swipes reach the window behind Jarvis's console (2026-12-08)
  L1232 D139. My gesture scheme: tabs, windows, desktops, show desktop (2026-12…
  L1253 D140. A held pinch is never a finger count; counts and thumbs only answ…
  L1261 D141. Four fingers switch windows, pinch and throw switches desktops (2…
  L1273 D142. A wider camera view and shorter moves for a laptop that sits clos…
  L1291 D143. Pinch and throw is judged by the pinch as it starts, and may be s…
  L1305 D144. WhatsApp waits for the page to load, and can open a chat on reque…
  L1314 D145. Gemini may name a quick tool's arguments; "open the chat" never b…
  L1330 D146. Laughs without the cloud voices; Gemini's lines saved for them (2…
  L1337 D149. One voice per answer, and the full personality is back (2026-12-0…
  L1347 D147. Phone actions run inside the Jarvis app; MacroDroid is the option…
  L1357 D150. Window tools on one COM thread; "open WhatsApp" means WhatsApp We…
  L1372 D151. WhatsApp: switch to the open tab, click like a mouse, and keep th…
  L1383 D154. Telegram messages through Telegram Web, like WhatsApp (Roadmap 3.…
  L1395 D155. Knowledge base over my files and PDFs, with EmbeddingGemma 2 (Roa…
  L1415 D156. Focus mode (Roadmap 3.20, 2026-12-09)
  L1431 D157. Pointing at things on my screen (2026-12-09)
  L1436 D158. Making new documents: Google Docs, Sheets, Slides, PowerPoint and…
  L1441 D159. Summarising what I copied (2026-12-09)
  L1445 D160. Teaching mode: lessons as 3D scenes the model writes (Roadmap 3.2…
  L1457 D161. Jarvis improves itself through Claude Code (Roadmap 3.12, 2026-12…
  L1467 D162. Jarvis catches its own bugs and fixes them through Claude Code (2…
  L1477 D163. The phone link works for real; the torch timer, "where is my phon…
  L1486 D164. Command rights: disk, programs, ports, "restart yourself" and app…
  L1496 D165. The phone's screen: open apps, read and answer WhatsApp on the ph…
  L1512 D166. My Web Security study plan in learning mode, and Jarvis asks befo…
  L1535 D167. Learning mode draws its own visual for every lesson of any course…
  L1562 D168. Lessons are written one ahead, and what I found unclear is cleare…
  L1573 D169. Every lesson walks through one concrete scenario; the levels chan…
END FILE MAP -->
# Decisions

Every decision we make for Jarvis, and why. Newest at the bottom. Add an entry in the same session the decision is made.
Entries D1 to D16 were carried over on 2026-11-20 from my design chat on claude.ai that started the project. Where the chat did not state a reason, that is marked.

---

### D1. Jarvis is a new, separate Python project
- **Date:** 2026-11-20
- **Decision:** Jarvis lives in `d:\JARVIS` as its own Python project. It is not an upgrade to the LHS-Voice-Agent repo (Node.js).
- **Why:** Pipecat is a Python library, and Jarvis has a different goal from the LHS phone agent.

### D2. Pipecat, self-hosted, for the voice pipeline
- **Date:** 2026-11-20
- **Decision:** Build the voice loop on Pipecat (`pipecat-ai`), running on the laptop. Vapi stays for the LHS phone agent only.
- **Why:** Pipecat is free and open source (BSD 2-Clause), handles interruption out of the box, and self-hosting costs only the model APIs. LiveKit Agents is the equivalent alternative. The chat did not record why Pipecat was picked over LiveKit.

### D3. No state machine; the LLM runs the conversation
- **Date:** 2026-11-20
- **Decision:** A system prompt plus tools drives the conversation. Any state we keep is an optional guardrail, not the driver.
- **Why:** The LHS agent only returns hardcoded replies from `stateMachine.js`. The goal is for Jarvis to reply freely.

### D4. Interruption handling
- **Date:** 2026-11-20
- **Decision:** When voice detection fires while Jarvis is speaking, audio stops immediately, generation is cancelled, and only what was actually spoken stays in the history.
- **Why:** This is what makes it feel like a conversation. Pipecat provides this.

### D5. Speech and LLM stack
- **Date:** 2026-11-20
- **Decision:** Silero VAD, then Whisper for speech-to-text (local, `small.en`, CPU by default, `JARVIS_WHISPER_DEVICE=cuda` once the GPU works), then Gemini as the LLM (cloud), then Kokoro for text-to-speech (local).
- **Why:** The laptop has a 6GB GPU: fine for local speech-to-text, tight for heavy local text-to-speech, so the LLM stays in the cloud. The chat did not state a separate reason for Kokoro.

### D6. End of turn = 0.6 seconds of silence
- **Date:** 2026-11-20
- **Decision:** Use a simple silence timer (`SpeechTimeoutUserTurnStopStrategy`) instead of Pipecat's smart turn detection.
- **Why:** Smart turn detection pulls in torch. We can add it later.

### D7. Headphones, not hardware voice detection
- **Date:** 2026-11-20
- **Decision:** Use headphones or a headset/speakerphone with echo cancellation. Do not buy dedicated voice-detection hardware.
- **Why:** Voice detection already runs in milliseconds on a CPU. The delay comes from the LLM's first token, text-to-speech and the network. What hardware does fix is echo, which is what breaks interruption on a laptop.

### D8. Laptop control through a short list of named tools
- **Date:** 2026-11-20
- **Decision:** Jarvis acts through small, named, individually testable tools. No free shell access.
- **Why:** A misheard sentence must not be able to delete things. Screen control (clicking like a person) is a possible later option but is slower, more fragile and riskier.

### D9. Hand coding prompts to Claude Code through its link
- **Date:** 2026-11-20
- **Decision:** `laptop_tools.py` opens the project folder in VS Code, waits a few seconds, then fires the extension's `vscode://anthropic.claude-code/open?prompt=` link (added in extension v2.1.72). Prompts too long for a link are saved as `.jarvis-prompt.md` in the project and the link tells Claude Code to read it.
- **Why:** Much more reliable than clicking into VS Code's UI, which breaks whenever the UI changes.

### D10. The prompt is pre-filled but never sent automatically
- **Date:** 2026-11-20
- **Decision:** I read the prompt and press Enter.
- **Why:** Safety step for anything that writes or runs code. Easy to change later.

### D11. Only folders inside one projects folder can be opened
- **Date:** 2026-11-20
- **Decision:** Names are matched against the real folder list in `JARVIS_PROJECTS_DIR`. Nothing from the LLM is ever run as a shell command.
- **Why:** A spoken or typed path can never point anywhere else.

### D12. Intelligence comes from LLM tool-calling, in two layers
- **Date:** 2026-11-20
- **Decision:** The model chooses tools and their order. A fast layer (`youtube_search`, `open_website`) launches URLs instantly. A smart layer, `browse(goal)`, will let the model drive a browser, taking 10 to 60 seconds while Jarvis says "on it" and stays interruptible.
- **Why:** Named tools alone make it a voice remote. It should handle requests nobody scripted, and ask one question when a request is vague.

### D13. Separate Playwright browser first, real Chrome later
- **Date:** 2026-11-20
- **Decision:** Jarvis uses its own empty profile in `~/.jarvis/browser-profile`. Give it the real signed-in Chrome only if needed, after testing.
- **Why:** A mistake cannot touch my accounts.

### D14. The browser is never hardcoded
- **Date:** 2026-11-20
- **Decision:** On first use Jarvis finds the installed browsers and asks which to use, then saves the answer in `~/.jarvis/preferences.json`. It re-asks if the saved browser is uninstalled. "Switch to Edge" changes it. Any Chromium-based browser works (Brave, Edge, Chrome, Vivaldi, Chromium, or a full `.exe` path). Firefox and WebKit work only as Playwright's own builds (`playwright install firefox`).
- **Why:** I asked for this. Playwright cannot drive an installed Firefox or Safari.

### D15. Every tool has a 60-second limit
- **Date:** 2026-11-20
- **Decision:** No single tool may hold up the voice conversation for more than 60 seconds.
- **Why:** A test found a video player with no source waiting forever, which would freeze Jarvis mid-sentence. See troubleshooting.md, T2.

### D16. Build in Claude Code in VS Code; claude.ai chat is for design and research
- **Date:** 2026-11-20
- **Decision:** I moved development to Claude Code in `d:\JARVIS`.
- **Why:** Every change is visible as a diff, code runs and is tested on the real Windows laptop with its mic and browser, and there is no more downloading files from a chat.

### D17. Three living project docs
- **Date:** 2026-11-20
- **Decision:** Maintain `decisions.md` (decisions and why), `troubleshooting.md` (problems and solutions, or open) and `journey.md` (the plan and where we stand), updated every session.
- **Why:** I work across many sessions and chats and want nothing re-explained.

### D18. Run Jarvis from a Python 3.12 venv, with Pipecat pinned to 1.16.0
- **Date:** 2026-11-20
- **Decision:** Dependencies live in `D:\JARVIS\.venv` (Python 3.12.9), listed in `requirements.txt`. `pipecat-ai` is pinned to 1.16.0. `.env` and `.venv` are listed in `.gitignore`.
- **Why:** The default Python here is 3.14, and the design chat recommended 3.12 for the voice dependencies. The code was written against Pipecat 1.16's API, so the pin stops a later release from breaking it silently. The `.gitignore` keeps keys out of version control (see T5).

### D19. `JARVIS_PROJECTS_DIR` is `D:\` for now
- **Date:** 2026-11-20
- **Decision:** Jarvis may open any folder directly inside `D:\`.
- **Why:** My projects (LHS Voice Agent, CardiacDigitalTwin and others) all sit directly on D:. The downside is that non-project folders such as Movies and Documents are also reachable, but only to open them in VS Code. Narrow it in `.env` if that bothers me. Not yet confirmed by me.

### D20. Default LLM is `gemini-2.5-flash`, not Pipecat's default
- **Date:** 2026-11-23
- **Decision:** `bot.py` uses `gemini-2.5-flash` unless `JARVIS_MODEL` is set in `.env`.
- **Why:** Pipecat's default `gemini-3.6-flash`, and the newer 3.5, 3.7 and 3.8 Flash models, returned 503 "high demand" during the first real run, while 2.5 Flash answered (see troubleshooting.md, T8). A voice assistant that is silent is worse than a slightly older model. Revisit when the newer models are reliable, or add a retry or fallback.

### D21. Lower the voice-detection loudness gate to 0.2
- **Date:** 2026-11-23
- **Decision:** `SileroVADAnalyzer` runs with `min_volume=0.2` (env `JARVIS_VAD_MIN_VOLUME`), instead of Pipecat's 0.6.
- **Why:** The laptop mic is quiet (peaks 0.005 to 0.02), and 0.6 is about -50 LUFS, so speech would be filtered out before it was ever detected. The Silero confidence check (0.7) still has to pass. Trade-off: more chance that background noise triggers it, which headphones or a higher value would fix. Confirmed working in the next run.

### D22. Choose microphone and speaker explicitly in `.env`
- **Date:** 2026-11-23
- **Decision:** `bot.py` reads `JARVIS_INPUT_DEVICE` and `JARVIS_OUTPUT_DEVICE` (a device number or part of a device name, empty means the Windows default). `python bot.py --devices` lists the choices.
- **Why:** This laptop's Windows default output is FxSound, a virtual audio enhancer, and replies were choppy through it (see troubleshooting.md, T9). I also have Bluetooth earbuds and a laptop mic with very different behaviour. Being able to pick the device without editing code lets us test and keep the one that works.

### D23. Play speech in 200 ms chunks
- **Date:** 2026-11-23
- **Decision:** `bot.py` sets `audio_out_10ms_chunks=20` (200 ms) by default, overridable with `JARVIS_OUT_CHUNKS`. Pipecat's default is 4 (40 ms).
- **Why:** Replies came out choppy through the default FxSound output. In beep tests 200 ms chunks played cleanly every time. 40 ms chunks failed once and passed once, so the cause is not proven. The cost is a slightly later start of speech (up to about 160 ms more). Revisit if latency matters or if the choppiness turns out to have another cause.

### D24. Keep the speaker stream fed with silence between replies
- **Date:** 2026-11-23
- **Decision:** `audio_io.py` adds `KeepAliveAudioTransport`, which writes 40 ms of silence to the speakers whenever nothing else is playing (`JARVIS_KEEPALIVE_MS`, 0 turns it off). `bot.py` uses it instead of Pipecat's `LocalAudioTransport`.
- **Why:** After the 200 ms chunk change (D23) I heard more of each reply, but the beginning was still clipped. Pipecat's local output writes nothing between replies, and the FxSound virtual device is a likely culprit for swallowing the start after sitting idle. Keeping the stream busy is a standard fix. Cost: a reply can start up to 40 ms later. This is a hypothesis until I confirm the start is clean.

### D25. Use a local chat window to test Jarvis without speaking commands aloud
- **Date:** 2026-11-24
- **Decision:** `chat_interface.py` provides a Tkinter conversation window using the configured Gemini model, with microphone input transcribed locally by Whisper and Silero VAD automatically detecting the end of each turn after 0.8 seconds of silence. Speech must start within 10 seconds, and a recording is capped at 60 seconds. Text and transcripts are sent to Gemini; raw audio stays local. App launches are limited to discovered Windows Start Menu shortcuts; projects continue to use `laptop_tools.py`'s configured-folder guard. No text from me is passed to a shell.
- **Why:** The voice loop needs testing in an office where speaking commands aloud is inconvenient. Text and optional microphone input exercise the conversation and safe opening actions without enabling arbitrary command execution.

### D26. Add explicit actions for Claude Code and named Chrome profiles
- **Date:** 2026-11-24
- **Decision:** The chat can open the installed Claude Code CLI in a new PowerShell window and launch a named Chrome profile from Chrome's local profile metadata. These actions use fixed executable paths and validated profile names; arbitrary chat text is never executed.
- **Why:** The office testing flow needs to reach Claude Code and select a specific Chrome profile without manual profile-picker interaction.

### D27. Plan before acting and require a second typed confirmation for destructive file actions
- **Date:** 2026-11-24
- **Decision:** Jarvis uses a local web console and a fixed action registry; the model proposes structured plans but cannot execute arbitrary shell commands. Every action waits for UI approval. The only destructive action enabled initially is moving one explicitly named absolute file path to the Windows Recycle Bin. The original request must directly name the path; Jarvis then displays that target, requires the exact `DELETE <path>` text, and waits for a separate confirmation button. Browsing-history deletion and arbitrary screen/shell control remain unavailable until separately designed and tested.
- **Why:** I want natural multi-step assistance while ensuring no destructive action can happen from a single possibly-misheard request or an LLM inference.

### D28. Use a loopback web console for the assistant experience
- **Date:** 2026-11-24
- **Decision:** `chat_interface.py` serves an animated, accessible web UI from `127.0.0.1`; Gemini text, user-approval state, and locally captured voice turns pass through the local Python process. The model receives chat text/transcripts through Google's Gemini API; raw microphone audio remains local.
- **Why:** I asked for a more alive, tech-oriented assistant UI and selected a local web UI over continuing with Tkinter.

### D29. Do not write long Claude prompts into a project automatically
- **Date:** 2026-11-24
- **Decision:** Overlong Claude Code prompts are rejected instead of being saved as `.jarvis-prompt.md`. Jarvis never creates or overwrites a project file as a side effect of pre-filling a prompt.
- **Why:** I require explicit safeguards around destructive file changes; a long prompt must not overwrite an existing workspace file without a separate, visible request and confirmation.

### D30. Keep microphone timeouts independent of blocking audio reads
- **Date:** 2026-11-24
- **Decision:** Chat microphone capture uses PyAudio's callback to enqueue frames; the recorder checks cancellation and start/maximum-duration deadlines while waiting for frames. Once capture stops, the UI reports local Whisper transcription separately from listening.
- **Why:** The live UI remained in `listening`; the previous blocking `stream.read()` could prevent its timeout checks from running, and Whisper work was mislabeled as continued listening.

### D31. The web console speaks its replies with the local Kokoro voice
- **Date:** 2026-11-24
- **Decision:** `speech.py` adds a `Speaker` that queues replies and plays them on its own thread through the speaker chosen by `JARVIS_OUTPUT_DEVICE`, using the same Kokoro model files and voice (`am_michael`, `JARVIS_VOICE`) as `bot.py`. It speaks plain replies, plans ("Approve it on screen when you're ready"), completion ("Done." plus a result only if it is short) and cancellations. Long results such as page text stay on screen. `JARVIS_SPEAK=0` turns it off. Playback reuses the T9 fixes: 200 ms chunks and 300 ms of silence before each reply. `JarvisState` is silent by default (`NullSpeaker`); only the real server turns the voice on, so tests never make noise.
- **Why:** The console showed text only, so Jarvis never talked back. Playing on a separate thread keeps the web server responsive while a reply is spoken, and the same voice keeps the console and `bot.py` sounding like one assistant.

### D32. Voice mode listens continuously, but never while Jarvis is speaking
- **Date:** 2026-11-24
- **Decision:** The Voice button now toggles voice mode instead of recording once. In a loop it waits until Jarvis has finished speaking and no plan is awaiting approval, listens for one sentence, answers aloud, and listens again. The button reads STOP and works at any moment, including while transcribing. After 3 minutes (`JARVIS_VOICE_IDLE_SECONDS`) with nothing heard it pauses itself. A microphone error ends voice mode with the reason shown. Plans still need an on-screen click, so listening pauses until the plan is approved or cancelled.
- **Why:** I had to click Voice before every sentence. Not listening while Jarvis talks stops it hearing itself (see T3). The cost is that speech during Jarvis's reply is not captured, so there is no talking over it yet; that needs a different design (echo cancellation or headphones plus a live pipeline) and belongs to the `bot.py` track.

### D33. Never send recordings without speech to Whisper
- **Date:** 2026-11-24
- **Decision:** `_record_until_silence` returns nothing unless the voice detector actually heard speech, and before speech it keeps only about one second of audio.
- **Why:** Whisper invents words for silence (a recording with no speech returned "Thank you." in testing). With always-on listening that would make Jarvis answer things nobody said.

### D34. A phone can be the microphone and speaker, through the web page
- **Date:** 2026-11-24
- **Decision:** When the page is not opened on the laptop itself (or with `?voice=browser`), it uses the device's own microphone and speaker. The phone captures audio with an AudioWorklet (`pcm-worklet.js`), averages it to 16 kHz 16-bit mono, and POSTs about 256 ms chunks to `/api/audio`, but only while Jarvis is in its listening state. The server cuts them into the same frames the laptop microphone produces and feeds the same voice detector and Whisper (`transcribe_microphone(frame_queue=...)`). Replies are synthesized as one WAV clip per reply (`ClipOutput`), announced in the state as `speech`, fetched and played by the phone, and the phone reports `/api/speech/done` so Jarvis stays "speaking" until playback ends and only then listens again. The Voice button asks for the screen to stay on (Wake Lock) because a locked phone stops the microphone. On the laptop the page behaves as before (laptop microphone and speaker).
- **Why:** I want to test the voice conversation from the phone while away from the laptop. Plain HTTP POSTs and polling reuse the existing server with no WebSocket library. The cost is latency (about 0.4 s polling plus whole-reply clips) and that Jarvis never listens while it speaks, which also prevents echo. Browsers only allow microphone access on https, so the phone must use the tunnel's https address.

### D35. Remote access is off by default and needs a PIN
- **Date:** 2026-11-24
- **Decision:** The server still listens only on 127.0.0.1. A request whose Host is not the laptop's own address is accepted only if `JARVIS_REMOTE_PIN` (at least 6 characters) is set, the address is in the allowed list (ngrok domains by default, plus `JARVIS_ALLOWED_HOSTS`), and the visitor has a session cookie from `/api/login` (`remote_access.py`). Visitors without a session only get a PIN page, never the page holding the API token. The cookie is HttpOnly, Secure and SameSite=Strict, lasts 12 hours, and logins are locked out for 10 minutes after 5 wrong PINs (global, because behind a tunnel every request looks local). Remote sessions cannot confirm destructive file actions unless `JARVIS_REMOTE_ALLOW_DELETE=1`. The Host check now applies to every route, not just the API.
- **Why:** The console can open apps and move files to the Recycle Bin, so reaching it from outside must be deliberate and authenticated. Keeping the loopback binding means the only way in is the tunnel I start. The global lockout trades some risk of someone else locking me out for much stronger protection against PIN guessing.

### D36. ngrok is the tunnel for phone testing; a private network is the better long-term answer
- **Date:** 2026-11-24
- **Decision:** For phone access from outside the home network, use the ngrok already installed and signed in on the laptop (`ngrok http 8765`). Nothing is exposed until I agree to start it. Tailscale or a similar private network would be safer long term, because it is not reachable from the public internet and gives a valid https address for the microphone.
- **Why:** I am away from the laptop on mobile data, so the phone cannot reach the local network. ngrok needs no installation or account step, gives an https address (required for the phone microphone), and works from anywhere. Its drawback is that the address is public (protected by the PIN), and on the free plan the first visit shows an ngrok notice page to click through. Tailscale is not installed; a NetBird service is running but has no https address for the microphone.

### D37. Speak a reply as it is written, sentence by sentence, instead of after it is finished
- **Date:** 2026-11-24
- **Decision:** `speech.py` plays a reply as a stream: each finished sentence is synthesized at once (short fragments are joined, abbreviations and numbers are not split, a long run-on is split at a comma) and playback starts with the first sentence. On a phone, each sentence becomes its own audio clip, pushed as soon as it exists and played back to back without gaps. `GeminiPlanner.plan_streaming` hands the "reply" part of the structured answer over while Gemini is still writing it. Whisper defaults to `base.en` instead of `small.en`, and the pause that ends a turn is 0.5 s instead of 0.8 s (`JARVIS_CHAT_VAD_STOP_SECS`). The recognizer and the voice are loaded when the console starts.
- **Why:** Measured on this laptop (AMD Ryzen 7, no NVIDIA GPU, so everything local runs on the CPU): Whisper `small.en` took 1.8 s for a 3 s sentence against 0.6 s for `base.en` with the same words, Kokoro needs about a third of a second of compute per second of speech, and the old design made the whole reply before playing any of it. A typical turn took 6 to 9 s before the first word. Now the first real sentence reaches the phone about 2.4 to 2.7 s after you stop talking. `JARVIS_WHISPER_MODEL=small.en` brings back the more accurate recognizer.

### D38. Gemini: fastest model first, automatic fallback, no thinking
- **Date:** 2026-11-24
- **Decision:** The console planner uses `gemini-2.5-flash-lite` first and falls back to `gemini-2.5-flash` and `gemini-3.1-flash-lite` (`JARVIS_MODEL`, `JARVIS_FALLBACK_MODELS`) when a model answers 429, 500, 502, 503 or 504, remembering the failure for a minute. Thinking is turned off for 2.5 models and the temperature is 0.7 (`JARVIS_TEMPERATURE`).
- **Why:** `gemini-2.5-flash` hit its free-tier quota (429) during testing and the newer Flash models were returning 503 earlier (T8), while the lite models kept answering, and faster (about 0.75 s against 1.1 to 1.5 s). A voice assistant must not go silent because one model is busy. Temperature 0.7 is needed for wit, and the response schema plus the action checks keep actions strict. The fallback only switches before anything has been spoken.

### D39. One live WebSocket instead of polling and fetching
- **Date:** 2026-11-24
- **Decision:** `jarvis_ws.py` implements the WebSocket protocol (RFC 6455) for the console server, and `/api/ws` carries everything between page and laptop: console state pushed when it changes, reply clips pushed as soon as they exist, phone microphone audio going up as binary messages, and small JSON messages (`hello`, `clip_done`). It needs the same Host, session cookie, Origin and token checks as any API call (the token rides in the address because a browser cannot add headers to a WebSocket). The old HTTP endpoints stay as the fallback: the page polls and fetches only while the live connection is down. Pure browser helpers live in `web_ui/voice-core.js` (tested in Node) and the phone and connection code in `web_ui/phone-voice.js`.
- **Why:** Polling several times a second added delay and each audio chunk and clip fetch was a separate request. A tunnel's free plan limits requests, and a voice session through plain polling would use thousands per minute (the exact ngrok limit was not checked). One long-lived connection is faster and counts as one request.

### D40. A filler reaction and a sassy personality
- **Date:** 2026-11-24
- **Decision:** If Jarvis has not started answering 0.5 s after you finish talking (`JARVIS_FILLER_SECONDS`, 0 turns it off), it plays a short reaction ("Hmm.", "Let me see.") made at startup, placed in front of the reply that is still being prepared so it is heard at once. The planner prompt gives Jarvis a quick-witted, dry, sassy personality that speaks to you directly, keeps replies to one or two spoken sentences, always adds a small quip, and answers general-knowledge questions itself instead of proposing a web search. Kokoro speaks 8 percent faster than its flat default (`JARVIS_VOICE_SPEED`).
- **Why:** I want it to feel like talking to a person, and people react before they have the full answer. The filler cuts the time to the first sound from about 2.5 s to about 1 s. Gemini's answer to a plain question used to be a web-search plan that needed an on-screen approval, which breaks a voice conversation.

### D41. Choose earbuds or another microphone and speaker on the phone
- **Date:** 2026-11-24
- **Decision:** When the phone offers more than one microphone, or lets a page choose its speaker, the page shows pickers (`MIC`, `SPEAKER`). The choice is remembered on the phone, applies to a running microphone at once, falls back to the phone's default if the earbuds are away, and the list refreshes when earbuds connect or disconnect. The PHONE MIC line shows the name of the microphone in use.
- **Why:** I want to talk and listen through earbuds. Android usually routes sound to connected Bluetooth earbuds by itself, but which microphone a browser uses is up to the phone, so the page shows the choice and the name of what is actually in use.
- **Not possible:** Taking priority over a phone call. Android gives a call exclusive use of the microphone, and a web page (or any normal app) cannot override that.

### D42. Human-style turn taking: wait for unfinished sentences, "go ahead", murmurs ignored
- **Date:** 2026-11-24
- **Decision:** `conversation.py` decides what each heard utterance is. **noise** ("hmm", "mm-hmm") is ignored. **invite** ("can I ask you something?") gets an instant spoken "Sure, go ahead." with no model call. **incomplete** (ends on a connecting word such as "and", "because" or "the", on a trailing comma or ellipsis, on an opener like "first of all", or the recognizer was unsure of the last word, which means it was cut off mid-word) is held and joined with what you say next. **complete** is answered. If you trail off and stay quiet for `JARVIS_CONTINUE_SECONDS` (3), Jarvis nudges once ("I'm listening, go ahead.", `JARVIS_MAX_NUDGES`) and then answers what it has. Murmurs at the very start or end of a sentence are stripped (Jarvis's own "mm-hmm" can leak back on a phone speaker). Whisper now returns the confidence of the last word. `JARVIS_TURN_TAKING=0` turns all of this off.
- **Why:** I want it to feel like talking to a person, who waits when you pause mid-thought. Measured on real recognition of 32 cut-off and finished sentences in two voices: the rules judged 31 like a person would (96 percent), up from 75 percent without the confidence signal. Finished sentences never had a last-word confidence below 0.87, while cut-off words were often below 0.6, which became the threshold. Text rules are instant; asking a model whether a sentence is finished would add about a second to every turn.

### D43. Quiet "mm-hmm" while you talk, on the phone by default
- **Date:** 2026-11-24
- **Decision:** When you pause briefly (0.35 s) after at least 3.5 s of talking, Jarvis plays a prepared, half-volume backchannel ("Mm-hmm.", "Yeah.", "Right.", "I see.") at most about every 8 s (`JARVIS_BACKCHANNEL_GAP_SECONDS`), never over its own speech. On by default only for phone voice (`JARVIS_BACKCHANNEL=phone`; `always` or `off` change it), because the phone's browser cancels echo while the laptop's plain microphone would hear the murmur.
- **Why:** This is what makes a long explanation feel listened to. Prepared audio plays instantly, and half volume keeps it in the background.

### D44. A longer pause is allowed in the middle of a long stretch of talking
- **Date:** 2026-11-24
- **Decision:** A turn ends after 0.5 s of quiet (`JARVIS_CHAT_VAD_STOP_SECS`) for short remarks and commands, but after 0.9 s (`JARVIS_CHAT_LONG_PAUSE_SECS`) once you have talked for 4 s (`JARVIS_CHAT_LONG_SPEECH_SECONDS`). The recorder applies this itself; the voice detector's own end of speech is set just above the longer pause.
- **Why:** In a simulated conversation, a 0.45 s pause in the middle of a story ended the turn, and the rest of the story was lost while Jarvis was thinking. People pause longer mid-story than after a quick command, and a fixed short pause cannot serve both.

### D45. Keep Gemini; a local model would be a fallback, not a speed-up
- **Date:** 2026-11-24
- **Decision:** No local model for now. Ollama is not installed on this laptop (only an old `C:\Users\anjal\.ollama` folder with no models remains), and the laptop has an AMD CPU with no NVIDIA GPU and only about 2 GB of free memory while Jarvis, VS Code and the browser run.
- **Why:** A small local model on this CPU would answer no faster than Gemini (about 0.8 s from here) and less well. What it would bring is independence from Gemini's quota and outages: during testing on 2026-11-24, all three Gemini models answered 503 at once, and earlier 2.5 Flash and the lite model each hit 429. If that keeps happening, installing Ollama with a 1 to 3 B model as an offline fallback for plain chat is the right next step (my decision: it is a system install and a 1 to 2 GB download).

### D46. A proper file structure
- **Date:** 2026-11-24
- **Decision:** Code lives in the `jarvis` package: `jarvis/actions` (action engine, laptop and web tools, chat commands), `jarvis/brain` (the planner and model providers), `jarvis/voice` (microphone, speech, turn taking, devices, the Pipecat bot) and `jarvis/web` (server, live WebSocket, remote access, and the page files in `static/`). Tests are in `tests/` (`python -m unittest discover -s tests -t .`), and these docs are in `docs/`. The two things you run stay at the top: `chat_interface.py` (the console) and `bot.py` (the standalone voice bot, `--devices` lists audio devices). The audio device helpers moved from the bot into `jarvis/voice/devices.py`, so the microphone and speech code no longer import the whole bot. Tools run as modules now, for example `python -m jarvis.actions.laptop_tools list`.
- **Why:** I asked for it. Twenty-odd files in one folder had become hard to find things in. A full backup was taken before moving anything, every import was rewritten by one script, and all tests passed afterwards.

### D47. Several model providers, Groq first, chosen in .env
- **Date:** 2026-11-24
- **Decision:** `jarvis/brain/planner.py` replaces the Gemini-only planner. A list of providers is tried in order: by default Groq (`llama-3.3-70b-versatile`, then `llama-3.1-8b-instant`) if `GROQ_API_KEY` is set, then the three Gemini models. Cerebras and OpenRouter work too, through `JARVIS_MODELS` (for example `groq:llama-3.3-70b-versatile,gemini:gemini-2.5-flash-lite`). Groq and the others use the OpenAI chat format through the `openai` package that was already installed, asked for the same JSON plan in words; Gemini keeps its schema. A provider that fails is skipped for 60 s (10 minutes for a bad key or unknown model), each attempt is capped at 10 s (`JARVIS_MODEL_TIMEOUT_SECONDS`), and a model that answers in plain text instead of JSON still counts as a reply. Every proposed action still goes through the same checks. The chat shows a short "every model is busy" line; the technical error goes to the console.
- **Why:** On 2026-11-24 Gemini returned 503 on every model and later 429 (free quota used up) on two of them; one failed call took 27 s. I wanted a free, intelligent alternative. Groq has a free tier (third-party sources disagree on exact limits, roughly 30 requests a minute and around 1,000 a day for the big models; the real numbers are on the Groq console) and is one of the fastest services, which matters for voice. It needs a key from https://console.groq.com/keys, which I have not added yet.

### D48. Talking over Jarvis (barge-in), on the phone
- **Date:** 2026-11-24
- **Decision:** During phone voice mode the microphone keeps streaming over the live connection while Jarvis thinks or speaks. A separate, stricter detector (`barge_in_vad`: confidence 0.8, at least 0.3 s of speech, louder than normal; `JARVIS_BARGE_IN_*` settings) watches it. When you start talking it stops Jarvis at once (the phone is told to stop playing), keeps the last second of audio so your first words are not lost, and your speech becomes the next turn. An answer you talked over is never spoken, and a plan you cut in on is dropped (nothing had run). `JARVIS_BARGE_IN=off` turns it off. Not on the laptop: its microphone is closed while Jarvis speaks and it has no echo cancellation.
- **Why:** My chat log showed words lost while Jarvis spoke or thought ("Can you hear me?"). A simulated phone on the live pipeline confirmed it: you start talking over a story, Jarvis stops about 0.3 s later, and the whole interrupting sentence is heard and answered. Real speech triggers the detector and quiet room noise does not (tested). The stricter settings are there so leftover echo of Jarvis's own voice on a phone speaker does not make it cut itself off; earbuds remove that risk entirely.

### D49. Make the voice only one sentence ahead of what is playing
- **Date:** 2026-11-24
- **Decision:** A reply's sentences are turned into audio just before they are needed, one ahead of playback, instead of all at once.
- **Why:** In the interruption test, Jarvis kept making the voice for the rest of a story you had already cut off. That took 3.5 s of CPU and slowed down hearing what you said and the next answer (6.7 s to the first sound). Now at most one sentence is wasted.

### D50. Fixes from my laptop test: browser choice, mishearing, lone words, nudges, laptop interruption
- **Date:** 2026-11-25
- **Decision:** (1) A `set_browser` action lets Jarvis record which browser its web and YouTube actions use, and the planner is told to propose it, then retry, when a result says no browser is chosen. (2) Whisper gets hotwords (Jarvis, Claude, Claude Code, YouTube, Chrome, Edge, VS Code, Gemini, Groq; more via `JARVIS_HOTWORDS`), and the planner is told it is reading a speech transcript that may be misheard, so it never says I "typed" something. (3) A lone opening word ("I", "so", "and") is the start of a sentence; if nothing follows it is dropped quietly instead of answered. (4) "Go ahead" nudges only after at least three words, at most one per 20 s (`JARVIS_NUDGE_GAP_SECONDS`). (5) Talking over Jarvis now works on the laptop too: in voice mode the laptop microphone stays open (`JARVIS_LAPTOP_BARGE_IN`, on by default; `JARVIS_BARGE_IN=off` disables it everywhere) and its audio goes through the same routing and interruption watcher as the phone. If the microphone cannot be kept open, voice mode falls back to the old way.
- **Why:** My log: YouTube never opened because there was no way to set the browser preference and Jarvis looped asking for it; "Claude" was heard as "blood" and "YouTube" as "you Duke"; Jarvis said "You typed 'I'"; three nudges in a row; and I reported that interruption did not work on the laptop. The laptop has no echo cancellation, so interruption there needs earbuds or headphones, or Jarvis may hear itself and stop.

### D51. Your own Chrome for sites you want to see; say what really happened; stop hearing itself
- **Date:** 2026-11-25
- **Decision:** (1) `open_chrome_profile` takes an optional `url` and opens it in your real, signed-in Chrome profile; with no name it uses the profile chosen last time (saved in `~/.jarvis/preferences.json`). Profile names are matched by closeness, so "Anjali Upathya" finds "Anjali Upadhyay" rather than "Anjali". The planner uses this for anything you want to open or watch yourself, and keeps Jarvis's own signed-out browser for searching and reading pages. (2) After a plan runs, Jarvis reads the short results aloud instead of saying "Done", so a result like "I couldn't..." is never called done. (3) Word priming for the recognizer is off by default (`JARVIS_HOTWORDS` to turn it on): its words leaked into transcripts. (4) Laptop interruption is automatic only when Jarvis plays through something named like headphones or earbuds (`JARVIS_LAPTOP_BARGE_IN=auto`, or 1/0); with FxSound in between, set `JARVIS_OUTPUT_DEVICE=realme` (or 1). (5) After Jarvis speaks, the always-open microphone waits 0.4 s before listening (`JARVIS_AFTER_SPEECH_PAUSE_SECONDS`).
- **Why:** My test: YouTube opened in Jarvis's signed-out window instead of my profile; "Anjali Upathya" opened the wrong profile; Jarvis said "Done" after a result that said it could not; and transcripts contained Jarvis's own words ("Apologies...", "...Go on!") plus the priming words ("VS Code Gemini Groq"), because the laptop microphone, newly kept open for interruption, was hearing the laptop speakers.

### D52. The page handles voice on the laptop too; Jarvis continues where you are
- **Date:** 2026-11-25
- **Decision:** (1) The console page now uses its own microphone and speaker by default on the laptop as well as the phone (`?voice=server` brings back the old Python audio path). Chrome cancels Jarvis's own voice from the microphone, so you can talk over Jarvis through the laptop speakers, with the same interruption watcher as the phone. (2) The planner keeps track of where you are: after something opens in your Chrome, follow-ups such as "search for X" continue there (YouTube search as `open_chrome_profile` with a `youtube.com/results?search_query=` address, web search as a Google search address). Jarvis's own signed-out browser is only for when Jarvis has to read results or a page itself, to play a named song automatically, or on request.
- **Why:** I found transcription and speed good and YouTube opening correctly, but a follow-up search ran in Jarvis's separate browser instead of my open YouTube, and interruption was off on the laptop (D51 turned it off because FxSound hides whether earbuds are used). Python's microphone has no echo cancellation; the browser's does. Checked live: "open YouTube" then "search for AI material" now produces a search in my Chrome.

### D53. Wake Jarvis by name in the console; it sleeps instead of switching off
- **Date:** 2026-11-25
- **Decision:** When the console page opens, voice mode starts by itself in a sleeping state: Jarvis listens only for "Hey Jarvis", "Wake up Jarvis" or a sentence starting with "Jarvis". The name alone gets an instant "Yes?" from a clip made in advance. A request after the name ("Hey Jarvis, open YouTube") wakes Jarvis and is answered straight away. "Go to sleep", "that's all" or "goodbye", or three quiet minutes, put it back to sleep rather than ending voice mode. Buttons: Wake or Sleep (one button), Mic off (stops listening entirely until Voice is pressed), Voice (start awake, as before). The recognizer's usual mishearings ("Jervis", "Javis") count as the name; "Travis" counts only after "hey" or "wake up". While asleep, nothing heard is shown on screen and Jarvis never murmurs. Typing now works while voice mode is listening. On a laptop the page no longer keeps the screen awake (phones still do, or their microphone stops). `JARVIS_WAKE_WORD=off` brings back the old behaviour.
- **Why:** I do not want to press Voice every time and asked to wake Jarvis by name. A separate wake-word model (openWakeWord, Porcupine) would need another download and, for Porcupine, an account key. Whisper already runs locally and catches the name well, and it only runs when the voice detector hears speech. Browsers allow sound and the microphone only after one click on the page, so if Chrome blocks the automatic start, the page asks for one click anywhere and starts listening then. That is once per page load, not once per question.

### D54. Voice print: Jarvis only listens to my voice
- **Date:** 2026-11-25
- **Decision:** Speaker verification with WeSpeaker CAM++ (the voxceleb CAM++ LM ONNX model, 29 MB, Apache-2.0, in `~/.jarvis/models/campplus_lm.onnx`) plus `kaldi-native-fbank` for the audio features (`jarvis/voice/voiceprint.py`). Setup: the My voice button shows 7 lines to read out loud. Each line is kept if it holds at least 1.2 s of actual speech. The average becomes the voice print, saved as `~/.jarvis/voiceprint.json` (512 numbers, no audio). Every recording is checked before Whisper runs (about 0.03 s), so other voices cost no transcription time and are never answered. The match is a cosine score; the threshold starts at 0.5 and is lowered at setup (never below 0.35) if my own lines matched each other weakly. Short recordings are judged more leniently: under 0.5 s of speech is let through unjudged, so a quick "yes" is never lost, and up to 1.5 s gets a threshold 0.1 lower. If the model fails to load, Jarvis lets everything through rather than going deaf. Settings: `JARVIS_VOICE_PRINT=off`, `JARVIS_VOICE_PRINT_THRESHOLD`, `JARVIS_VOICE_PRINT_MIN_SECONDS` (0.5), `JARVIS_VOICE_PRINT_LONG_SECONDS` (1.5), `JARVIS_VOICE_MODEL`.
- **Why:** I asked for a voice fingerprint. CAM++ was the research pick: small, fast on CPU, with a permissive licence. Using onnxruntime and kaldi-native-fbank directly avoids sherpa-onnx's risk of a DLL clash. Not done yet: interrupting Jarvis is still allowed for any voice, because a 0.3 s interruption is too short to judge the voice. The threshold still needs calibrating on my real voice; the page shows the last match score for this.

### D55. Looser name matching, and Jarvis shows what it heard while asleep
- **Date:** 2026-11-25
- **Decision:** After a greeting ("hey", "hi", "hello", "ok", "yo") or "wake up", any word within about 0.6 similarity of "jarvis" counts as the name ("Jaris", "Jervis", "Davis", "Travis", "Jar vis" split in two). After the weaker greetings ("a", "oh", "eh"), only the usual spellings count. Without a greeting, the name must open the sentence ("Jarvis, ..."). The greeting may come after a word or two ("okay, hey Jarvis"). While asleep, every recording that does not call Jarvis is printed in the console (`Jarvis (asleep) heard: '...'`) and shown on the page's mic line ("asleep, last heard: ..."), never in the chat. `JARVIS_LOG_HEARD=off` stops the console lines.
- **Why:** My first live try recorded several times while asleep and never woke. Synthetic voices and a full simulation of the page streaming to a sleeping Jarvis both worked ("Hey Jarvis" was recognised exactly and matched), so the likely cause is the recognizer spelling my "Jarvis" differently. There was no way to see what it heard, so the next try shows it.

### D56. The newest open page owns voice mode
- **Date:** 2026-11-25
- **Decision:** Each page load gets its own random ID. Voice mode remembers which page started it; only that page's microphone audio is used and only it is sent Jarvis's voice. A newer page (refresh, new tab) that finds voice mode on takes it over instead of being refused, and the older page stops its microphone and shows "Jarvis is listening through another tab. Reload this page to move it here." A page using `?voice=server` never takes over. Also, from now on the console runs in its own terminal and its log is watched directly, instead of me copying it.
- **Why:** A refresh left voice mode owned by a page that no longer existed, so Jarvis heard nothing (T22). "Newest wins" matches what a refresh means, and it also fixes two pages (laptop and phone) mixing their microphones and both playing replies (the open item in T20).

### D57. While asleep the recognizer is told to expect "Jarvis", and setup learns how it hears the name in your voice
- **Date:** 2026-11-25
- **Decision:** (1) While asleep, Whisper gets `hotwords="Jarvis"` (`JARVIS_WAKE_HOTWORDS`), never while awake. (2) The voice print setup has two lines containing the name. If the recognizer writes my "Jarvis" as another word ("darling"), and the words around it match the line, that word is learned. It is saved to `~/.jarvis/wake_names.json` and counts as the name from then on. Forgetting the voice print also forgets the learned words, because a word like "darling" is only safe while the voice print keeps other people out.
- **Why:** In the live test (21:30 to 21:31) I said "Hey Jarvis, can you hear me?" and it was transcribed as "Hey, darling, can you hear me?" (earlier "K's out of us!"). With synthetic speech the hint caused no false "Jarvis" in noise, hum or other sentences. "Hey Jarvis" as the hint duplicated the words, so the single word is used. Whether the hint alone is enough for my accent is unknown, which is why the learned spellings were added.

### D58. Transcription moves to Whisper large-v3-turbo on Groq, with the local model as backup
- **Date:** 2026-11-25
- **Decision:** When `GROQ_API_KEY` is set, every recording that passes the voice print goes to Groq's `whisper-large-v3-turbo` (language `en`, temperature 0, 4 s timeout, no retries). Segments Whisper doubts were speech are dropped. While asleep the prompt is "Jarvis". On any failure the local `base.en` answers, and Groq is skipped for 20 s (60 s after a 429). The connection is opened at start-up so the first request is not slow. `JARVIS_STT=local` keeps everything on the laptop; `JARVIS_STT_MODEL` and `JARVIS_STT_LANGUAGE` adjust it. Tests force local transcription in `tests/__init__.py`. The page's privacy note now says this.
- **Why:** I said "the transcription is so bad. Use Whisper... latest tech". The local `base.en` turned my "Jarvis" into "darling", "it's Artemis", "Dad" and "Diderus". The turbo model on Groq is the current top Whisper, and Groq returns in 0.25 to 0.4 s (about 2 s for the very first request), faster than the local model. Privacy: audio now leaves the laptop. With the voice print set, only my voice is sent; other voices are dropped locally first. I chose this over a local wake-word detector (openWakeWord).

### D59. Names said properly: a pronunciation list for the voice
- **Date:** 2026-11-25
- **Decision:** Before Kokoro speaks, listed words are replaced by exact sounds: "Anjali" becomes /ˈʌndʒəli/ (UN-juh-lee) instead of Kokoro's "an-JAH-lee". The rest of the sentence is read normally, and the whole sentence is passed as phonemes. I can add words in `~/.jarvis/pronunciations.json`: "/.../" for exact sounds, or a plain respelling such as "Nuh-chee-ket". The voice stays `am_michael`: I compared six voices (two plays) and picked it.
- **Why:** I asked for my name to be said "an-j-ly, not an-jo-ly". Kokoro follows English spelling rules. Kokoro itself has no emotion control, so I still find it flat; the expressive Orpheus voice on Groq is the next step, waiting for me to accept its terms in the Groq console.

### D60. A series in the background must not reach Jarvis: no unjudged short clips, no name hint on Groq, interruptions checked
- **Date:** 2026-11-25
- **Decision:** With a voice print, (1) every recording is judged; only blips under 0.25 s are dropped, unjudged. The short-clip threshold (under 1.5 s) is the base minus 0.05 (was minus 0.1), never below 0.3. (2) Groq transcription gets no "Jarvis" prompt; only the local fallback keeps the asleep hint. (3) Before the interruption watcher stops Jarvis, it listens about 0.5 s more (`JARVIS_BARGE_IN_VERIFY_SECONDS`) and checks the voice; someone else is logged ("someone else talked while I spoke") and Jarvis carries on. The console logs the match of every accepted recording. `JARVIS_LOG_IGNORED=on` additionally transcribes ignored voices locally into the console, for tuning only; it is off by default since it costs CPU while a series plays.
- **Why:** I said "I haven't said a word and a series is going on in the background and it is still responding". The chat showed "Jarvis" (a short snippet, probably the name made up from the hint) waking it, then "I'm not good." (under 0.5 s, unjudged) being answered. Longer series audio was always rejected (match about -0.1 to 0.2 against my 0.68 to 0.84). With ignored-voice logging on, the console showed that every rejected recording was series dialogue.

### D61. Jarvis speaks with Orpheus "troy" on Groq and decides for itself when to laugh or change tone
- **Date:** 2026-11-25
- **Decision:** `GroqVoice` (`canopylabs/orpheus-v1-english`, voice `troy`; `JARVIS_TTS`, `JARVIS_GROQ_VOICE`). Text over 200 characters is cut at natural breaks. The padding Orpheus adds around each clip (up to a second) is trimmed. Short phrases (fillers, "Yes?") are cached on disk in `~/.jarvis/voice_cache`. The HTTP connections to Groq (voice and transcription) are kept open for 5 minutes. On failure Kokoro `am_michael` speaks, with the directions stripped, and Groq rests for 20 s (60 s after a 429). Directions: Groq's Orpheus takes free-form square-bracket directions (`[deadpan]`, `[dark chuckle]`, `[exasperated sigh]`, with no fixed list, per Groq's docs). The planner's system prompt (`VOICE_DIRECTIONS`, only when this voice is on) asks the model to use them only where a person would really sound that way; there are no hand-written rules. They are stripped from the screen. To cut latency, the first words of a reply up to the first comma or question mark (`opening_piece`) are spoken as soon as they are written.
- **Why:** I picked troy from samples, asked that Jarvis "know when to laugh and when not", to "use the latest tech wherever possible" without hardcoding, and "I don't want latency, it should feel human". Live check of the model's judgement: no direction for "15 times 4", `[warm]` for "I'm feeling low", `[dry chuckle]` before a joke, `[dramatic gasp]` for a three-day bug. Measured from a question to the first sound: 1.0 to 1.2 s with troy, about the same as the laptop voice. Orpheus takes 0.36 to 0.5 s for a short opening and about 0.7 s for a normal sentence, roughly 5x faster than it plays.

### D62. For your verified voice: the "Jarvis" hint again, and "... wake up" wakes it
- **Date:** 2026-11-25
- **Decision:** While asleep, the Groq transcription gets the "Jarvis" prompt again, but only for recordings the voice print positively confirmed as mine (a score at or above the threshold), never for unjudged or rejected audio. Also, while asleep, a confirmed recording of at most five words containing "wake up" wakes Jarvis even if the name came out garbled.
- **Why:** Even Whisper large-v3-turbo wrote my "Jarvis, wake up" as "He's always wake up." and "Dyrus wake up." (voice matches 0.54 and 0.48, so these were me). The hint had been removed (D60) only because it made the name up from short, unchecked series snippets. With every recording judged first, that risk is gone for confirmed audio. Groq Orpheus free tier: 100 requests a day and a per-minute cap, hit once by the start-up burst of prepared phrases (now cached). I was asked whether to upgrade.

### D63. Your voice is separated from background voices a second at a time; replies with quotes inside are read correctly
- **Date:** 2026-11-25
- **Decision:** (1) A recording that does not match as a whole, but shows a trace of me (score at least 0.15, at least 1.5 s long), is examined in one-second windows half a second apart. If at least a second of it is clearly me (window score at or above the short threshold, best window 0.05 above it), only those parts are kept and transcribed. (2) An accepted recording of 2.5 s or more has windows that are clearly someone else (below the threshold minus 0.2) cut out before transcription, so a series' lines before or after mine are not transcribed as mine. (3) `parse_plan_text` tolerates an unescaped double quote inside "reply" (the reply is taken up to the quote before "actions"), and the model is asked not to use double quotes there.
- **Why:** I asked that Jarvis "distinguish between my talking and background noise". Two recordings right after waking scored 0.25 and 0.37, likely me speaking over the series. Checked with real models (a synthetic owner and a different voice as the series): owner alone 0.85, series alone 0.08 (rejected), series then owner kept 4.4 s of 7.2 s (owner part 3.8 s), owner then series kept 4.2 s, owner over series kept 3.2 of 3.8 s. Separately, the reply "...a stray "jarvis" from the couch..." had been shown as raw JSON. My normal speech was transcribed well; the name was the weak point (D62).

### D64. Sleeping and waking are judged by a language model, not phrase lists; Whisper large-v3; Jarvis knows the time
- **Date:** 2026-11-26
- **Decision:**
  - (1) *Sleep.* The plan JSON may carry `"sleep": true` when the model understands I am done for now (any wording: "good night Jarvis", "that's all", "bye"). Its reply is the goodbye, and the server then sets `asleep`. The phrase matcher (`is_sleep_request`) is no longer used by the server.
  - (2) *Wake.* While asleep, a voice-print-verified recording whose name did not match is judged by a fast model (`jarvis/brain/intent.py`, `qwen/qwen3.8-27b` with reasoning off and JSON output, about 0.1 s; `JARVIS_INTENT_MODEL`). The result: calling, request, or neither. The quick name match stays as the instant path, and the hard-coded "... wake up" rule is gone. The connection is opened at start-up (the first call took 5 s).
  - (3) Transcription now uses `whisper-large-v3` rather than turbo: about 0.05 s slower on Groq, and better on accented speech.
  - (4) The system prompt now includes the current local date and time.
- **Why:** I said "Jarvis go to sleep" did not work the first time, and "good night Jarvis" should also work: it "should understand the meaning behind the sentence". My "Jarvis" is still misheard ("... you will do Jarvis makeup", Norwegian once). I prefer models to hand-written rules.
- **Checked live:**
  - Wake judgement: correct on "Dyrus wake up", "He's always wake up", "... Jarvis makeup" and "Hey, darling, can you hear me?". It ignored "What is this?", "I told my mom I'd call her back later" and "Can you pass me the charger?".
  - Sleep judgement: on for "Good night Jarvis", "That's all for now, thanks", "Bye, talk later" and "Jarvis go to sleep". Off for "I'm going to sleep soon, can you set the mood with some music?" and for "What time is it?" (which Jarvis then could not answer; hence the clock).

### D65. Three trust levels: instant, trusted after three approvals, always ask
- **Date:** 2026-11-26 (decided, not built yet; Roadmap 1.1)
- **Decision:**
  - **Level 0, instant:** no lasting effect, nothing leaves the laptop. Examples: answers, media keys, volume, timers and reminders, reading the screen when asked.
  - **Level 1, trusted after three:** asks the first three times. From the fourth approval of the same action on the same target (the app, project or website domain; for searches, the action itself), it runs automatically, says what it is doing and logs it.
  - **Level 2, always ask, every time:** the destructive list (D66).
  - A plan runs automatically only if every action in it is trusted. Trust is stored in `~/.jarvis/trust.json` and shown on screen. "Always ask before …" or "stop auto-approving" resets it.
  - Requests not clearly from my voice never auto-run.
- **Why:** I asked that an action approved three times stop asking from the fourth, with only destructive things asking every time. Counting per target (not per action type) means a new app or site still asks at first.

### D66. What always needs my approval
- **Date:** 2026-11-26
- **Decision:** These never become automatic:
  1. Deleting anything: files, emails, events, Drive files, bulk notes or reminders, the Recycle Bin, browser history, cookies or passwords.
  2. Overwriting or changing existing content: saving over, editing, renaming or moving, bulk edits.
  3. Installing, updating or removing software, extensions, drivers or startup items.
  4. Access and security: sharing, permissions, OAuth grants, passwords, 2-factor settings, firewall, antivirus, and Jarvis's own trust list, voice print and PIN.
  5. System configuration beyond everyday toggles.
  6. Running any command, script or code, including letting an AI agent edit or execute. Writing the prompt is level 1; pressing go is level 2.
  7. Sending or publishing on my behalf: email, messages, posts, invites to others, forms, sign-ups.
  8. Money.
  9. Git push, merges, branch deletion, deploys.
  10. Shutdown, restart or sign-out; closing work that is not saved; killing processes.
  11. Requests not clearly from me, or with an unclear target.

  The full wording is in `vision.md`, "Trust rules".
- **Why:** I asked for a list of destructive actions that should always need a human. The list covers data loss, acting outside the laptop for me, security and money.

### D67. The roadmap and how it is ordered
- **Date:** 2026-11-26
- **Decision:** The end product is described in `docs/vision.md`. Tasks are in `docs/journey.md` under "Roadmap", each scored for effort (S/M/L), risk (L/M/H), impact (L/M/H) and time. They are done in waves: Wave 1 (quick wins: trust levels, follow-up offers, playing a YouTube video, media and volume, YouTube controls, reminders with laptop and phone notifications, memory v1, activity log, start with Windows, quick info, system status, files, windows, clipboard), then Wave 2 (screen awareness, full Chrome control, Gmail/Drive/Calendar read-only, morning briefing, agents, coding status, notes, Hindi, a free emotional voice), then Wave 3 (email sending, calendar and Drive changes, proactivity, the coding planner, settings, one brain everywhere, computer use, web forms).
- **Why:** I asked to list everything first and start with what is easy, high-impact and low-risk. Nothing is built in this step.
- **Technical directions (proposed, to confirm when each task starts):**
  - (a) Play a video by taking the search result's link and opening it in my Chrome (no extension needed).
  - (b) Pause, rewind and replay through Windows media keys and YouTube's keyboard shortcuts.
  - (c) Full page control through a small Jarvis Chrome extension. Since Chrome 136, remote debugging is ignored for the default profile, so an extension is the reliable way to control the signed-in browser.
  - (d) Notifications through Windows toasts on the laptop and the free ntfy app on the phone.
  - (e) Screenshots taken only on request, read by a vision model.
  - (f) Google Workspace through the gws CLI, starting read-only.

### D68. Every larger file starts with a generated map of what is where
- **Date:** 2026-11-26
- **Decision:** `tools/file_map.py` writes a FILE MAP block at the top of every Python, JavaScript and Markdown file of 60 or more lines:
  - *Python:* classes, methods and functions with their line ranges and the first line of their docstring, plus `# --- section ---` markers.
  - *JavaScript:* functions and sections.
  - *Markdown:* headings.

  Only the marked block is rewritten, so running it twice changes nothing (checked). Run `.venv\Scripts\python.exe tools/file_map.py` after editing. Line numbers are generated rather than hand-written, because hand-written ones go stale with every edit.
- **Why:** I asked for a brief summary at the top of each file, so I (and any coding tool) can see which lines hold what and read less (fewer tokens).

### D69. Wave 1 choices: meaning-based memory from day one, ntfy, the Jarvis Chrome window
- **Date:** 2026-11-26
- **Decision:**
  - **Memory:**
    - Stored only on the laptop, in one SQLite file, `~/.jarvis/jarvis.db`. The same file holds reminders and the activity log.
    - Remembered automatically: the model decides and says "Noted".
    - Looked up by meaning from the start. Each memory gets an embedding from a small local embedding model (proposed: bge-small via `fastembed`, about 70 MB, CPU, a few ms each). Each request includes only the closest matches, plus a few always-on core facts.
  - **Clipboard and screen:** contents may be remembered when they are important and keep coming up. Secrets (API keys, passwords, tokens, one-time codes, card numbers) never are: the model is told so, and a pattern check blocks anything that looks like a key or token as a safety guard.
  - **Phone notifications:** via ntfy, as a test first.
  - **Start with Windows:** a separate Jarvis-only Chrome window that is allowed to use the mic and sound. Accepted.
  - **Packages installed:** windows-toasts, psutil, pystray, pywinauto, pyperclip.
  - **Home location:** given by me for "near me" questions. It is kept only in Jarvis's private memory and settings on the laptop, not in these docs.
  - **Maps:** Google Maps access comes later, together with Google services.
- **Why:** I want retrieval by meaning from the start as good practice, and asked that important recurring content be remembered unless it is a secret.

### D70. Wave 1 built: quick tools, trust levels, activity log, meaning-based memory, reminders, files and windows
- **Date:** 2026-11-26
- **Decision:**
  - **Modules** (built by five subagents in parallel; the wiring was done after):
    - `jarvis/core/` holds `store` (SQLite `~/.jarvis/jarvis.db`), `secrets` (guard), `tools` (quick-tool registry) and `activity` (log, trust levels, trusted after 3).
    - `jarvis/tools/info.py`: home, weather (Open-Meteo), news (Google News RSS), currency (Frankfurter), system status, clipboard.
    - `jarvis/tools/desktop.py`: find files (Windows index, with developer clutter filtered out), recent files, windows, media keys, volume, YouTube keys.
    - `jarvis/memory/store.py`: bge-small embeddings via fastembed in `~/.jarvis/models/fastembed`, brute-force cosine, recall at 0.6 or above, core facts, conversation turns kept on disk.
    - `jarvis/reminders/`: store, Windows toasts with Snooze/Done, ntfy push, a scheduler that delivers missed reminders on start.
  - **How the model uses them:**
    - It asks for quick tools inside its JSON ("tools"), with a short holding line. Results go back and a second call gives the real answer, so a tool question takes two model calls.
    - It marks "remember" and "forget" facts. Before each request, the relevant memories are attached.
    - `open_path` became a planned action (trusted per exact path). Unknown or misfiled actions are dropped or moved to the tools instead of failing.
    - A plan whose actions are all trusted runs automatically (`JARVIS_AUTO_APPROVE`).
  - **Tests:** `tests/__init__.py` gives tests a temporary `JARVIS_HOME` and turns memory and auto-approval off. Test leftovers that had reached the real database were removed.
  - **History:** each request sends the last 10 turns, 500 characters each (`JARVIS_HISTORY_TURNS`).
- **Why:**
  - These are Wave 1 items 1.1, 1.6, 1.7, 1.8, 1.9, 1.11 to 1.15 and parts of 1.4 and 1.5.
  - Groq's free tier allows 8,000 tokens a minute and 1,000 requests a day per model. The system prompt is about 2,200 tokens, and tool questions take two calls. 429s were seen in fast tests; the fallback models cover them.
- **Live check (real model):** weather at home, battery, a reminder in 2 minutes, remembering "vegetarian" and the brother's name, finding and proposing to open the resume, volume down. All were correct after fixing "home" being geocoded to Homyel, open_app being used for files, and set_browser being used for volume.
- **Open:**
  - A changed fact can be kept twice (cosine 0.86 is below the 0.92 cutoff); the model is now asked to "forget" the old one.
  - Monthly reminders drift after short months.
  - Snooze/Done buttons only work while Jarvis runs.
  - Start with Windows (1.10) is not built yet.

### D71. Jarvis starts at logon, hidden, in its own window, with a tray icon
- **Date:** 2026-11-26
- **Decision:** `jarvis/launcher.py` runs under `pythonw`:
  - It runs `chat_interface.py` as a child process with no console. Output goes to `~/.jarvis/logs/jarvis-YYYY-MM-DD.log` (kept 14 days), and the console is restarted after a crash (10 s, growing to 2 minutes after repeated quick crashes).
  - It opens the console in a Chrome app window using a Jarvis-only profile (`~/.jarvis/chrome-console`) with `--autoplay-policy=no-user-gesture-required` and `--use-fake-ui-for-media-stream`, so the microphone and sound work with no click. My normal Chrome is untouched.
  - It shows a tray icon: Open, Mic off, Restart, Quit.

  `tools/install_startup.py` registers the per-user logon task "Jarvis" (normal rights; runs and keeps running on battery); `--remove` undoes it. It is not a Windows service, because services cannot use the microphone or speakers.
- **Why:** This is Roadmap 1.10; I approved the Jarvis-only Chrome window. Checked: the launcher brought up the console, the app window opened, and voice mode started on its own (`/api/microphone/start` 200 with no click). The task is registered, `DisallowStartIfOnBatteries` is False.

### D72. Keep the sass: a personality reminder at the end of the instructions
- **Date:** 2026-11-26
- **Decision:**
  - `PERSONA_REMINDER` comes last in the system instructions for both providers: stay witty, dry and a little sassy in every reply, including answers built from tool results, and never sound like a plain report.
  - The second call after quick tools asks for the answer "in your usual witty, sassy Jarvis voice".
  - The "were you calling me?" judge moved to `openai/gpt-oss-20b`, so it does not use up the main model's per-minute tokens.
- **Why:** I said the sass from yesterday was gone. The Wave 1 rules (tools, memory, files: about 1,500 words) had pushed the persona far from the answer, and the follow-up call had no tone instruction. Groq 429s also moved many replies to the blander backup models, and Orpheus 429s to the flat Kokoro voice.
- **Checked:** "Open YouTube" went from "Coming right up." to "Opening YouTube in your Chrome now. Try not to get lost in the algorithm."; "I finished my workout!" now gets "...go hydrate before your muscles file a complaint with HR." The backup model is sassier too.

### D73. Guest mode: friends get Jarvis's voice and personality, never my laptop
- **Date:** 2026-11-26
- **Decision:**
  - **Access:** a separate `JARVIS_GUEST_PIN` (in `.env`) gives a separate `jarvis_guest` cookie and a per-session page token. Guest sessions are never accepted by owner checks (tested: `/api/state` and `/api/chat` return 403 with a guest pass).
  - **Guest brain** (`jarvis/web/guest.py`): its own persona prompt with no laptop features; conversations kept in memory only, per guest; tools are weather, news and currency.
  - **Page-only actions:** open a link in the guest's browser; play YouTube in an embedded youtube-nocookie player controlled by postMessage; player commands (pause, rewind and so on).
  - **Limits:** 30 messages an hour and 120 a day per guest, 400 a day for all guests.
  - **Voice:** Whisper for guests' speech (no voice print); troy for replies, one request per reply, 25 clips a day for all guests, then Kokoro.
  - **Page:** `guest.html`, `guest.js`, `guest.css` (mic with auto-stop, hands-free toggle, chips, transcript).
  - **CSP:** now allows `frame-src https://www.youtube-nocookie.com` and `img-src i.ytimg.com`.
  - **Preview:** `/guest` on the laptop itself shows the guest page.
- **Why:** I want to share Jarvis with friends, with the voice and not chat only. A link can never control the guest's own computer (the browser sandbox), so actions run on their page. Owner-mode sharing would have exposed the laptop, memory and clipboard, and taken over my voice.
- **Checked through ngrok:**
  - The guest PIN gives the guest page with no owner token on it, and the owner APIs return 403.
  - A roast came back in the troy voice; "play lofi beats" returned a YouTube video.
  - "Open notepad on my laptop" was refused; "where does Anjali live" revealed nothing; a bad token returned 403.

### D74. One troy request per reply; a backup Groq key
- **Date:** 2026-11-26
- **Decision:**
  - **Batching:** for the Orpheus voice (`batch_chars` 195), a reply is held until it ends or nears 200 characters and is sent as one request. A line break (`chr(10)`, sent by the planner after a holding line) speaks the holding line at once. This replaces the quick-first-piece split for Orpheus: roughly 70 to 90 replies a day instead of 25 to 30 on the free tier, at about half a second more before the first word on longer replies.
  - **Backup key:** `GROQ_API_KEY_2` adds `groq2` providers interleaved after each main-key model. The troy voice and Whisper try it when the main key is limited, and guests use the backup key first, so friends do not use up my limits.
  - **Tests:** `tests/__init__.py` blanks `GROQ_API_KEY_2`.
- **Why:** I want the troy voice consistently and added a second key. Using several free accounts to stretch free limits may go against Groq's terms; I chose to add it. The key was pasted in chat and is best rotated later. Orpheus on the backup key still needs that account's terms accepted.

### D75. Errors in their own log; passes survive restarts; guest language handling
- **Date:** 2026-11-26
- **Decision:**
  - `jarvis/core/logs.py` copies error lines (tracebacks, failed calls, 429s, "unavailable") into `~/.jarvis/logs/errors-YYYY-MM-DD.log` and guest conversations into `guests-YYYY-MM-DD.log`. The full output stays in `jarvis-YYYY-MM-DD.log`, and files older than 14 days are deleted.
  - Owner and guest passes are saved in `~/.jarvis/sessions.json` (expiry as clock time), so a restart no longer signs anyone out.
  - Jarvis is restarted rarely: batched changes, and on request.
  - **Guest speech:** auto-detect language; Arabic-script results are re-read as Hindi; replies only in English or Roman-letter Hinglish.
- **Why:** I said "don't continuously restart jarvis, log the errors somewhere". Each restart had signed friends out mid-conversation. Friends speaking Hindi were transcribed as Urdu and answered in Persian (T29).
- **Errors in the docs (added later, D75):** `tools/errors_to_docs.py` writes a dated "Error digest" (grouped errors with counts and times) into `troubleshooting.md`. Run it each session. Causes and fixes go in numbered T entries, not in the digest, which is regenerated.

### D76. Play a channel's latest video, list apps, look at the screen, and stop guessing my name
- **Date:** 2026-11-26
- **Decision:**
  - `find_youtube` (`jarvis/tools/youtube.py`): the top video for a search, or a channel's newest upload from its public feed (no key). The model then proposes `open_chrome_profile` with the watch address, so the video opens in my own signed-in Chrome (asks until trusted).
  - `list_apps`: the Start-menu app names Jarvis can open.
  - `look_at_screen` (`jarvis/tools/screen.py`): one screenshot taken only when asked, sent with the question to Gemini 2.5 Flash, answered in words. Neither the picture nor the answer is stored or logged. The planner is told that no browser of its own is needed for this.
  - My name ("Anjali") is a core memory, and the model is told never to guess names from what is said.
- **Why:** My chat showed:
  - "play his latest video" failed with a tool that does not exist.
  - "list apps" had no tool.
  - "which section of the AWS course am I on?" ended in a confusing request to choose Jarvis's own browser.
  - Jarvis called me "Surya", which the model invented from the channel name "AI with Surya". The memory held only my home, so it was not a bad memory.
- **Checked live:**
  - "AI with Surya": the newest upload "Antigravity + Gemini 4 Neon Built My Entire Product Launch (6 Levels)".
  - The app list worked.
  - A screenshot question about the front window was answered.
  - Active after the next restart (not done, per my request).

### D77. Short commands over a playing video; the calling judge no longer truncates
- **Date:** 2026-11-26
- **Decision:**
  - While Jarvis is awake (in conversation), recordings under 1.5 s need a voice match of only 0.33 (`JARVIS_VOICE_PRINT_AWAKE_SHORT`). While asleep, the stricter base minus 0.05 (0.45) stays.
  - The "were you calling me?" judge uses Qwen first and gpt-oss-20b as a fallback, with `max_tokens` raised to 300.
- **Why:**
  - After my video started playing, "pause" and "lower the volume" were rejected at matches of 0.35, 0.40 and 0.41: short words mixed with loud video audio. The video alone scored 0.02 to 0.20, so awake-only leniency lets my commands through without letting the video wake Jarvis.
  - The judge on gpt-oss-20b with 40 tokens cut its JSON off while reasoning (Groq 400 "Failed to validate JSON" on "Dhar Pado"). gpt-oss-20b also judged less accurately than Qwen.

### D78. Media control through Windows' own media controls
- **Date:** 2026-11-26
- **Decision:**
  - The `media` quick tool uses Windows' system media controls (`winrt-Windows.Media.Control`, `jarvis/tools/media_session.py`): play, pause, toggle, next, previous, rewind or forward by N seconds, restart, and seek. It works on the session Chrome reports for a YouTube video, whichever window is in front.
  - Jarvis remembers its own last jump for 30 s, because Chrome reports the position only now and then.
  - `volume` presses the real volume keys through the Windows API (2 % a step).
  - `youtube_key` keeps only speed, captions and full screen; pause, rewind and the like go to `media`.
- **Why:** My "resume", "rewind" and "forward" failed. pywinauto's `send_keys` does not know the media key names ("Unknown code: VK_MEDIA_PLAY_PAUSE"), so nothing was sent. YouTube's j/l keys went to the window in front (Jarvis's own) and not the video, while Jarvis reported success.
- **Checked live** on my paused video: forward and back 10 s chained correctly (0:19 → 0:29 → 0:19 → 0:09), and volume up and down 2 %. Live after the next restart.

### D79. Talking over a playing video: other apps turn down, turns end by my voice, do-it tools answer first
- **Date:** 2026-11-26
- **Decision:**
  - **Ducking** (`jarvis/tools/ducking.py`, pycaw): when Jarvis wakes, and when my voice is detected while awake, every other app's volume drops to 25% (`JARVIS_DUCK_FACTOR`). It is restored 6 s after the talking stops, on sleep, on stopping voice mode and at exit, and in any case after 90 s. Jarvis's own window and FxSound are never ducked. COM is set up per thread. `JARVIS_DUCKING=off` disables it, and tests never touch the real mixer.
  - **Turn ends by my voice:** the recorder checks one-second windows against the voice print (`VoiceGate.window_score`, bar 0.30 = `owner_bar()`). Once I have been heard, the turn ends about 0.8 s after the last owner window, even if a video keeps the silence detector busy. If no owner window appears within 4 s, the turn is abandoned and the voice gate rejects it (so a video alone never holds Jarvis).
  - **Do-it tools** (`final=True`: media, volume, youtube_key, window tools): the model writes its final reply up front, the tool runs, and a second model call happens only if the tool failed.
- **Why:** I asked for the volume to go down, for my voice to be recognised over videos, for Jarvis not to wait for silence, and for it to understand when I am done. The earlier log showed turns never ending while a video played, and slow pause commands.
- **Risks / open:** A test run once left Chrome's mixer at 25% (tests had touched the real mixer); that is fixed. A long pause of mine over loud video may cut a turn short.

### D80. The Jarvis Chrome extension controls my own Chrome
- **Date:** 2026-11-26
- **Decision:**
  - **Extension and bridge:** a Manifest V3 extension in `extension/` talks to Jarvis over `ws://127.0.0.1:8765/api/ext?t=<token>`. The server accepts it only from the laptop (never through a tunnel), only from a `chrome-extension://` origin and only with the token in `~/.jarvis/extension_token.txt` (`tools/setup_extension.py` creates it and writes `extension/config.js`, which is git-ignored). `jarvis/tools/chrome_bridge.py` holds the connection and the quick tools.
  - **Tools:** `skip_ad`, `scroll_page`, `read_current_page`, `list_tabs`, `switch_tab`, `open_search_result`, `youtube_state`, `youtube_seek`, `find_on_page`.
  - **Not included, by design:** no clicking of arbitrary elements, no typing into fields, no form submits, no running of code sent from the server. Each of those would be a level-1 or level-2 action with approval.
- **Why:** I wanted ad skipping and to scroll and control Chrome ("build this right now"). Chrome no longer lets outside programs remote-control the signed-in default profile, so an extension is the reliable way. Not yet tried in a real browser.

### D81. Smaller instructions by meaning, my own vocabulary for the recogniser, and "don't guess names"
- **Date:** 2026-11-27
- **Decision:**
  - **Smaller instructions:**
    - The output-format rules were rewritten compactly (about 800 to 420 tokens).
    - Tool descriptions are cut to their first sentence.
    - For each message, only the 12 tools closest in meaning to what was said (embeddings, the same model as memory) go to the language model, plus any named in the last two turns. Tool list: about 1,600 to about 400 tokens. Total instructions: about 3,600 to about 2,000 tokens. Checked: the right tool was picked for 16 of 16 typical requests. `JARVIS_TOOL_SELECTION=off` shows every tool.
  - **My vocabulary:** while awake, the Groq recogniser gets a short prompt built from my name, sites and apps opened at least twice (never a one-off, which could be Jarvis's own wrong guess), and capitalised names in memory. Secret-looking text is filtered. `JARVIS_VOCAB_HINT=off` disables it.
  - **Never guess a name:** the model is told that transcripts mishear names, sites and Indian words, and that it must search for the words as heard or ask for the spelling, never invent a URL or claim it opened something it did not.
- **Why:** I asked why Jarvis was dumb in the "Rudraksham.in" conversation. Causes:
  - (1) Whisper never heard the word and wrote it as "Redirection", "Raksim", "drakshim", "Claudia", "RU-DUM".
  - (2) Both Qwen keys and gpt-oss-120b were rate-limited (the instructions took about 3,600 tokens of the free 8,000-per-minute allowance), so a weaker backup model answered, and contradicted itself.
  - (3) Jarvis guessed ("drakshim.in") and acted instead of asking, which put a wrong word into its own history.
- **Active after the next restart.**

### D82. Task mode: copy the design of Gemini Tasks and build it on the Gemini computer-use API
- **Date:** 2026-12-01 (design only, nothing built; Roadmap 3.10)
- **Decision:**
  - Jarvis does not try to use Gemini Tasks itself. We copy its ideas: a task mode with a plan and progress panel, skills as markdown files, schedules and triggers, a hand-off for passwords, and a rule that sending, buying, deleting, submitting and signing in always ask.
  - Jarvis's trust levels (D65, D66) decide first. Google's `safety_decision` is a second gate, never the only one. A task never pays.
  - Browser computer use runs in Jarvis's own browser profile first, not my signed-in Chrome. The desktop environment comes last.
  - Build order: skills and a task runner (no computer use needed), the permission gate, then the browser loop, then schedules, then event triggers. The full design is in `gemini-tasks-design.md`.
- **Why:** We found no API or MCP access for Gemini Tasks, and driving the Gemini app by controlling the laptop would be brittle and would hit Google's own confirmation prompts. The Gemini API has a computer-use tool (browser, mobile and desktop) that gives the same ability with our own rules, and its per-step confirmation matches our level 2. Checked against the Gemini docs on 2026-12-01.
- **Open:** Price and free quota of the computer-use model are not on the docs page. Model names differ between pages, so pick one when we build.

### D83. The voice print learns from use and compares against voices it has turned away
- **Date:** 2026-12-01
- **Decision:**
  - The print keeps two banks next to the enrollment average: up to 30 of my own recent recordings that matched confidently (score at least 0.5, at least 1.5 s, nobody else cut out, and still at least 0.42 against the enrollment so it cannot drift to someone else), and up to 60 recordings that were clearly someone else (score at most 0.22, at least 1 s).
  - A recording's score is the enrollment match or the average of its three closest learned recordings, whichever is higher.
  - **Borderline zone:** a recording up to 0.12 under the bar (never under 0.33) still counts as me when it is at least 0.15 closer to me than to the known other voices. The log says "closer to you than to other voices" when this happens.
  - Saved in `voiceprint.json` (version 2) every five changes. A new enrollment keeps the bank of other voices. Settings: `JARVIS_VOICE_PRINT_GRAY` (0.12), `JARVIS_VOICE_PRINT_MARGIN` (0.15).
- **Why:** I asked for a big improvement. Enrollment clips matched each other at 0.67 to 0.85, but my live voice scored 0.35 to 0.65 and was rejected at 0.41, 0.42, 0.47 and 0.48 (a different microphone and room from enrollment), while a series and other people scored at most 0.31. Learning my voice on the microphones actually in use closes that gap. Comparing with known other voices settles the borderline cases without lowering the bar for everyone.
- **Open:** It needs a few days of use to fill the banks; check the "voice print updated" lines in the log. A bigger speaker model (ERes2NetV2 or ResNet) is the next step if this is not enough.

### D84. Fewer fillers and murmurs: no more "Hmm. Right." on every reply
- **Date:** 2026-12-01
- **Decision:** The filler plays only when the answer has not started 1.2 s after I stop (was 0.35 s), at most once a minute (`JARVIS_FILLER_GAP_SECONDS`, 60), and the phrases are "One sec.", "Let me see." and "Just a moment." (no "Hmm", "Right", "Okay"). The quiet "mm-hmm" while I talk needs 6 s of talking (was 3.5) and 20 s between murmurs (was 8), and "Right." and "Okay." were dropped from it.
- **Why:** I said: "it keeps saying hmm right even when unnecessary." The first word takes about a second, so a 0.35 s filler fired on almost every reply.

### D85. Follow-up offers and short follow-ups (Roadmap 1.2)
- **Date:** 2026-12-01
- **Decision:** The instructions ask for one short offer of the obvious next step ("Want me to play it?"), none after small talk, and to act at once on "yes", "the second one", "that one", "again" using the last offer or results. The newest tool or action results stay up to 1,500 characters in the history (others 500), so the item can be found. About 80 more tokens per request.
- **Why:** Wave 1's only open task. Before, results were cut at 500 characters, so "the second one" often pointed at nothing.

### D86. WhatsApp: reading in Wave 2, replying in Wave 3
- **Date:** 2026-12-01 (planned, not built)
- **Decision:**
  - **Reading (2.12):** read incoming WhatsApp messages from the Windows notifications that WhatsApp Desktop already shows (Windows' notification listener; to verify: it may need Jarvis to have a package identity), and on request the open chat in WhatsApp Web through the Jarvis Chrome extension. Read only, nothing sent. "Any messages from Mom?", "read my unread WhatsApps".
  - **Replying (3.11):** Jarvis drafts the reply, reads it aloud and shows it, and sends only after approval, every time (level 2, "sending for you", D66). Sending goes through WhatsApp Web in my Chrome (the extension types into the open chat's box and presses send) or WhatsApp Desktop.
  - No unofficial WhatsApp libraries (whatsapp-web.js, Baileys): they break WhatsApp's terms and can get the number banned. The official WhatsApp Business API needs a business number, so it does not fit a personal account.
- **Why:** I asked for reading and replying on the laptop. Reading is private but harmless (risk M, like Gmail read-only), so it belongs with Wave 2. Replying acts for me outside the laptop (risk H), like email sending (3.1), so it belongs in Wave 3.

### D87. Cutting Jarvis off needs a clearer match of my voice
- **Date:** 2026-12-01
- **Decision:** With a voice print, an interruption is judged after 0.7 s of speech (was 0.5) and needs a match of at least 0.40 (`JARVIS_BARGE_IN_VOICE_BAR`); before, the short-command bar of 0.33 applied. Accepted interruptions are logged with their score ("you cut in (match …)"). A clip too short to score no longer stops the watcher (it formatted a missing score and crashed silently).
- **Why:** A subagent matched the 11 interruptions of 2026-11-27 with the following turns: 8 were me, 2 were false (a room sound during a rate-limit retry; the goodnight reply cut off by chatter) and 1 unclear. My own turns right after real interruptions scored 0.42 to 0.66; rejected other voices went up to 0.32. The learned voice print (D83) lifts my short clips too.
- **Open:** If real interruptions start being missed, lower the bar to 0.37 (the log now shows the scores). A "soft stop" that resumes speaking when the interruption turns out to be nothing is a possible next step.

### D88. Screen context: my window goes with every message (Roadmap 2.2)
- **Date:** 2026-12-01
- **Decision:** A background watcher notes the window in front once a second (title and program only; Jarvis's own window, nameless windows and the desktop are skipped). Each message to the model carries one line, "The window the owner is working in: …", when it was seen in the last 10 minutes, and `look_at_screen` is always offered. The line goes only into the request, not into the saved history. `look_at_screen` tells the vision model which window "this" means when Jarvis's window is in front. `JARVIS_SCREEN_CONTEXT=off` turns it off. Guests never get it (guest mode has its own brain).
- **Why:** "This", "here" and "that error" should mean what I am looking at, without a screenshot for every message (slow, and it would send the screen out each time). The title costs about 30 tokens. Checked live: "Which course am I looking at right now?" was answered correctly from the Udemy window title.

### D89. Gmail, Calendar and Drive, read only, through the gws CLI (Roadmap 2.4, 2.5)
- **Date:** 2026-12-01
- **Decision:** Seven read-only quick tools in `jarvis/tools/google.py`, level 0: `check_email` (unread inbox or any Gmail search), `read_email`, `agenda`, `free_time` (30-minute gaps, 9:00 to 21:00), `search_drive`, `read_drive_file` (Docs, Sheets and Slides as text, at most 4,000 characters; the temporary export is deleted). They call `gws` (0.22.5, already installed with a client secret in project outreach-sales). Email and document text is passed on marked as data, never instructions. Mail and files are never stored; they go to the language model for one answer, like other tool results.
- **Sign-in (me, once):** `gws auth login --readonly -s gmail,calendar,drive`. Read-only scopes, so nothing can be sent, changed or deleted through this sign-in. It is an OAuth grant, so I do it (D66).
- **Why:** The roadmap chose gws. The tool picker finds the right tool for 8 of 8 typical requests. Checked live: without the sign-in Jarvis explains what to run.

### D90. WhatsApp Web, read only, through the Jarvis Chrome extension (Roadmap 2.12)
- **Date:** 2026-12-01
- **Decision:** A new extension command `whatsapp_read` and the quick tool `whatsapp_messages`: from the web.whatsapp.com tab it reads the chats with unread messages (name, count, latest message) from the chat list, and the last messages of the chat that is already open. It never clicks, opens a chat or types: opening a chat would send read receipts (blue ticks) for me.
- **Why:** WhatsApp Desktop is not installed on the laptop, and Windows' notification store held no WhatsApp entries, so the notification route of D86 does not apply. WhatsApp Web's `#pane-side`, aria "unread message" labels and `data-pre-plain-text` attributes have been stable for years, but WhatsApp can change its page; if reading breaks, those selectors are the place to look (`pageWhatsApp` in `extension/background.js`).
- **My action:** reload the Jarvis extension once in chrome://extensions, and keep web.whatsapp.com open and signed in.

### D91. Two Google accounts (personal and college), a dedicated Jarvis Google project, and Classroom assignments
- **Date:** 2026-12-01
- **Decision:**
  - **Own project:** Jarvis gets its own Google Cloud project, "Jarvis", created in my personal account (External audience, both addresses as test users, a Desktop-app OAuth client). The gws setup found on the laptop belonged to my unrelated project "outreach-sales"; Jarvis no longer uses it. Steps: `google-setup.md`.
  - **One folder per account:** `~/.jarvis/google/<name>` holds a copy of the client secret and that account's own gws sign-in (`GOOGLE_WORKSPACE_CLI_CONFIG_DIR`). `tools/setup_google.py <name> [--client file]` makes it and runs the sign-in with exact read-only scopes (Gmail, Calendar, Drive; plus Classroom courses and my own coursework for `college`). Without any folder the default gws sign-in is used, as before.
  - **Tools take an `account`** ("personal", "college", or empty for all). Lists from several accounts come back under each account's name; free time merges all calendars; reading one email or file tries each account until one has it.
  - **`assignments`** (Google Classroom): work due in the next 14 days and overdue work not turned in (up to 30 days back), with its state, soonest first. Accounts without Classroom are skipped.
- **Why:** I want both accounts and to be told when college assignments are due. Classroom has the real due dates and turned-in state; email only announces them. A separate project keeps Jarvis's access apart from the sales work, shows "Jarvis" on the consent screen, and the project stays mine after college (a college-made project would not).
- **Open:** College IT may block unverified apps (then they can allow the client ID). Two sign-ins share one Windows keyring key in gws; not yet tried. Reminders the day before each due date come with the morning briefing (2.6).

### D92. College deadlines from Moodle's calendar export, with professors' emails as backup
- **Date:** 2026-12-01
- **Decision:**
  - My college (MIT Academy of Engineering) uses Moodle (moodle.mitaoe.ac.in), not Google Classroom; the college Google account has no Classroom courses at all.
  - **Moodle:** Jarvis reads Moodle's private calendar export link (Calendar, Export calendar, "Get calendar URL"), which lists every assignment, quiz and course event with its exact time. No Moodle password is needed and nothing can be changed. The link holds a token, so it is kept in `~/.jarvis/moodle_calendar_url.txt` (set with `tools/setup_moodle.py "<link>"`), never in the project; only `https://…/calendar/export_execute.php` links are accepted.
  - The `assignments` tool tries Classroom, then Moodle, then the college email (searching the last 3 weeks for assignment, deadline, submission, quiz and exam mails and letting the model pick out tasks and dates, saying when a date is unclear).
- **Why:** I want to be told what is due. Checked live: from email alone Jarvis found "Generative AI IA/CA submission" and "Computer Graphics practical exam" but no dates; Moodle has the dates.
- **Open:** whether the college allows calendar export (some Moodle sites turn it off; then a Moodle mobile-app token is the next option). Reminders the day before each deadline come with the morning briefing (2.6).

### D93. Moodle alerts: new assignment, one reminder before the deadline, overdue; checked once a day
- **Date:** 2026-12-01
- **Decision:**
  - `jarvis/tools/moodle_watch.py` reads Moodle once a day, the first time Jarvis is running after 8:00 (`JARVIS_MOODLE_CHECK_HOUR`). Alerts, each sent once (state in `~/.jarvis/moodle_state.json`): **new** assignment; **reminder** when due within 36 hours and not submitted (`JARVIS_MOODLE_REMIND_HOURS`); **overdue** at the next check after the deadline when not submitted (up to 7 days). The first check only learns what exists, so old work never floods.
  - Alerts go to the laptop (Windows notification) and the phone (ntfy) always, and are spoken outside quiet hours (`JARVIS_QUIET_HOURS`, default 22-8).
  - **Submission status** needs Moodle's app connection: `tools/setup_moodle.py --login` sends the username and password to moodle.mitaoe.ac.in once (as the Moodle app does) and keeps only the returned token (`~/.jarvis/moodle_token.txt`). Jarvis only calls three read-only functions (site info, assignments, submission status); anything else is refused in code. Without the token, reminders say "if you haven't submitted" and a passed deadline gets one gentle note instead of "overdue".
- **Why:** I asked for these alerts and for a daily check rather than every 30 minutes: assignments come once or twice a month. Email cannot be the trigger: neither inbox had a single Moodle email in 90 to 180 days (only a professor's own reminder). The site's mobile service is enabled with normal username/password login (checked).
- **Checked:** the rules on the real calendar: the first check sends nothing (the three items were due 28 to 30 Nov).
- **Update (2026-12-01, 12:55):** I connected the Moodle app login. Switching from the calendar to the app connection learns the existing assignments quietly (no "new" flood) but still sends real overdue alerts for unsubmitted work from the last 7 days. "What's due?" now shows submitted / NOT submitted / OVERDUE. Titles are HTML-unescaped. Found at once: Mid Sem Assessment (IP7Sem, due 28 Nov) and IA Activity 2 (Gen AI-MDM, due 30 Nov) not submitted.

### D94. Fixes from my first full test run
- **Date:** 2026-12-01
- **Decision:**
  - **Store apps:** the app finder also lists Microsoft Store apps from Windows' `Get-StartApps` (cached 10 minutes) and opens them through `shell:AppsFolder\<AppID>`. ChatGPT is a Store app (`OpenAI.Codex_…!App`) and was "not installed" before.
  - **`folder_contents`** (new quick tool): what is in Downloads, Documents, Desktop and so on, newest first, optionally only today, yesterday, this week or N days. "What did I download today?" had no tool.
  - **Scrolling:** when the page itself does not scroll (the AWS console, Udemy, Gmail scroll an inner panel), the extension scrolls the largest visible scrollable element. `scroll_page` takes optional words naming another tab ("the EC2 tab"), switches to it and scrolls it, and says honestly when nothing moved.
  - **Do-it tools that did nothing:** more failure words ("No open window matches", "not found", "Tell me …") trigger the second model call, so Jarvis no longer says it did something it did not.
  - **Instructions:** never ask "want me to?" about an action proposed in the same answer (the trusted OpsRabbit project opened while the reply asked for permission); read text aloud word for word when asked (up to about 150 words, then offer more). `look_at_screen` transcribes visible text when asked to read.
  - **`assignments`** now names Moodle in its description: "what's remaining on Moodle?" was first answered with "I don't have access to your Moodle".
  - **WhatsApp:** the tool result says Jarvis cannot open a chat, so it stops offering to.
- **Why:** I tested features 1 to 25 by typing. Working: wake, focus window (second try), opening projects, the Claude Code prompt, clipboard, screen, WhatsApp (after the extension reload), calendar, Drive search, Moodle (second try).

### D95. Faster speech, and reading text aloud word for word
- **Date:** 2026-12-01
- **Decision:**
  - **Speed:** `JARVIS_SPEECH_RATE` (default 1.2, kept between 0.8 and 1.6). Groq's Orpheus audio is sped up on the laptop with a small pitch-preserving overlap-add (WSOLA) in numpy, after the cache, so cached phrases speed up too; about 0.03 s of work per 3 s of speech. The laptop voice (Kokoro) uses its own speed setting, 1.08 × the rate (`JARVIS_VOICE_SPEED` still overrides).
  - **Reading aloud:** "read my screen" always takes a fresh look (the model once repeated its earlier summary from the history instead of looking; now the screen is read without a first model call). When the message asks to read something ("read my screen out loud", "read what I copied", "read my latest email"), the screen tool is told to copy the visible text word for word, and the answer must read the text itself (up to about 150 words, then offer more), not summarise. The personality reminder makes an exception for reading.
- **Why:** I said: "he talks very slowly", and "read my screen" still gave a summary (the vision model described the page, and the one-or-two-sentences rule shortened it). No time-stretch library was installed (librosa, audiotsm), and speeding up playback in the browser would raise the pitch.

### D96. "Read my screen" pictures my window, even when Jarvis's own window covers it
- **Date:** 2026-12-01
- **Decision:** The window watcher also keeps the handle of my last window. When Jarvis's own window is in front (I am typing or talking to it), or I ask for text to be read, `look_at_screen` pictures that window directly (Windows PrintWindow with full-content rendering, DPI-aware for this thread), so a covering window does not matter. If that fails (window closed, minimised, blank), it falls back to the whole screen.
- **Why:** I had the Gemini Apps Help page open, typed "read my screen" in Jarvis's window, and got Jarvis's own window plus Chrome's tab titles. Checked: the Chrome window was captured cleanly at full size while VS Code covered it.

### D97. The screen reader survives an overloaded Google, and leaked "</think>" is removed
- **Date:** 2026-12-01
- **Decision:**
  - `look_at_screen` tries a chain of Google vision models: gemini-3.5-flash-lite, gemini-flash-latest, gemini-3.8-flash, gemini-2.5-flash (`JARVIS_VISION_MODELS`). A 503, 429, 404 or timeout moves to the next model, and that model rests for two minutes; each gets 12 s at most (was one model, 25 s). If all fail, it says plainly that Google's vision models are busy.
  - Replies are cleaned of leaked reasoning: `<think>…</think>` is removed, and with a stray `</think>` only the text after it is kept (screen and history). Words already spoken before the tag cannot be taken back.
- **Why:** I got "I'm blind right now; the screen-reading service is throwing a 503 error … </think> …" repeated twice. Measured at 13:3x: gemini-flash-latest 503, gemini-3.1-flash-lite 503, gemini-2.5-flash 503, gemini-3.8-flash hung 25 s, gemini-3.5-flash-lite answered in 2.9 s. Groq has no vision model on this account; Tesseract is not installed.

### D98. Window tools start COM on their own thread; "read my screen" was tested live
- **Date:** 2026-12-01
- **Decision:** `_window_rows` (focus, minimise, maximise, snap, list windows) calls `pythoncom.CoInitialize()` first, because quick tools run on worker threads and pywinauto needs COM there. The do-it failure pattern is a named constant (`DO_IT_FAILED`) with its own test.
- **Why:** In a live test, "bring the Chrome window … to the front" failed with "CoInitialize has not been called" (it had worked earlier only because the tool happened to run on a thread that had COM). The same test showed "read my screen" reading my window word for word (a Google search for Pixel phones with prices). Switching a Chrome tab from the extension does not bring Chrome to the front; Windows blocks that.

### D99. Wave 2 reshaped; morning briefing and proactivity (2.6, 3.4)
- **Date:** 2026-12-01
- **Decision:**
  - I moved 3.4, 3.5, 3.6, 3.7, 3.10 and 3.11 into Wave 2. Build order: 2.6 + 3.4, then 3.6 and 2.9, then 2.8 → 2.7 → 3.5 → 3.10 (one task runner), then 3.11, then 2.10 and 2.11, then 3.7.
  - `jarvis/tools/proactive.py`, one announcer loop (every minute): **morning briefing** once a day at 8:30 (`JARVIS_BRIEFING_TIME`) or the first time Jarvis runs after it before noon (calendar of both accounts, important unread mail, Moodle work due within 3 days or overdue, today's reminders, weather; the five parts are read in parallel); **meeting soon** (checked every 5 minutes, events starting within 12 minutes, once each); **important mail** (every 30 minutes, unread mail Gmail marks important from the last 2 hours, at most three, once each; the first look only learns). State in `~/.jarvis/proactive_state.json`.
  - Quick tools: `morning_briefing` ("brief me", "what's my day like") and `pause_alerts` ("not now", "no alerts for an hour", 0 resumes). While paused, alerts only appear on screen.
  - Delivery is shared with Moodle alerts: laptop notification, phone push, and speech outside quiet hours (22 to 8).
  - Moodle reads are cached for 10 minutes and the submission-status calls run in parallel (the account has 373 assignments; 18.7 s became 9.1 s, then instant from the cache).
- **Why:** Proactivity is what turns a chatbot into a Jarvis (vision.md). Failed builds come with coding status (2.8).
- **Checked live:** the briefing on real data: no events, one important unread email, the two overdue Moodle items, Pune weather.

### D100. Everyday system settings by voice (Roadmap 3.6)
- **Date:** 2026-12-01
- **Decision:** `jarvis/tools/system_settings.py`: `brightness` (percent, up, down, max, min; never below 5 %; WMI through the SWbemLocator, with named arguments), `do_not_disturb` (Windows' master switch for notification banners, `NOC_GLOBAL_SETTING_TOASTS_ENABLED`; on also pauses Jarvis's spoken alerts for up to 8 hours), `bluetooth` and `wifi` on/status (Windows radio interface, `winrt-Windows.Devices.Radios`, installed; no admin rights), `lock_screen`. All instant, except **Wi-Fi off**, the `wifi_off` action, which always asks: with Wi-Fi off Jarvis's online brain, voice and recognition stop, so it could not hear "turn it back on".
- **Also fixed:** a do-it tool answer that says it needs approval now counts as not done ("Wi-Fi off" was said while nothing happened); a reply that only announces work ("One sec, checking") is never treated as the final answer (DO_IT_FAILED, HOLDING_LINE in planner.py).
- **Checked live:** brightness 80 % and back; Bluetooth and Wi-Fi status; Wi-Fi off was proposed as a plan and ran only when its Approve button was clicked (see T37).

### D101. Notes and to-dos (Roadmap 2.9)
- **Date:** 2026-12-01
- **Decision:** `jarvis/tools/notes.py`, table `notes` in jarvis.db: `add_todo` (high, normal, low), `list_todos` (open by priority, or done), `complete_todo` (by number or words), `add_note`, `read_notes` (latest or by words), `delete_note` (one at a time; nothing deletes in bulk, D66). Open to-dos are in the morning briefing. Works from the phone too (same brain).
- **Checked live:** add, list, mark done by words. "Add a to-do: test Jarvis notes" was first saved as a note; the descriptions now separate facts (notes) from tasks (to-dos).

### D102. Test mode: the laptop voice during testing
- **Date:** 2026-12-01
- **Decision:** `POST /api/test_mode {"minutes": 30}` makes Jarvis speak with the free laptop voice (Kokoro) for that long; `{"minutes": 0}` ends it. Cached phrases still play in troy (they cost nothing). Live tests switch it on first and off at the end.
- **Why:** I asked not to spend Groq's 100 voice clips a day on testing. The language model still runs on Groq during tests.

### D103. Jarvis reads the room, and learns how to behave
- **Date:** 2026-12-01
- **Decision:**
  - The personality instructions were rewritten: a gentleman first, warm and helpful by default, most replies with no joke; light moments may get one light touch of wit; serious moments (stress, bad news, health, money, grief, exams, deadlines or overdue work, focused work such as coding or studying, errors, calls) get no jokes, sarcasm or teasing; tense moments: help first, and only once things ease one gentle, kind line; a sweetheart when I am tired or low; when unsure, no joke, and it may ask once how I want it to be. Every "a quip in every reply" rule was removed (three places).
  - **Lessons:** a new answer field "learn" carries one general rule when I say how Jarvis should behave or answer its question about it. Lessons are stored as memory kind "manner" and every lesson goes into every request ("Lessons the user taught you about how to behave (always follow them)").
- **Why:** My view: constant sass is not appreciated in the real world; it should know when to joke, when to be serious, be a sweetheart and a gentleman, remember "don't do that in such situations", and ask when unsure.
- **Checked live (test mode):** stressed about an overdue IA: no joke, practical next step; "tell me something fun": playful; "never crack jokes when I'm coding": learned as a lesson (removed afterwards, it was only a test); "what's the time?": a plain answer.
- **Update (2026-12-01, 15:55):** I want a friend, not a butler: casual and naturally witty by default, not always polite, but serious when it counts. The default now asks for a witty or teasing touch in about half of everyday replies (examples show the tone and must never be reused), and wit returns once the topic moves on from something serious. Checked live: 2 of 5 everyday replies were witty, the rest plain; "my grandmother is in hospital" got a caring, joke-free answer.

### D104. The weak backup model is gone; current Gemini models are the backup
- **Date:** 2026-12-01
- **Decision:** The model chain is Qwen (both Groq keys), gpt-oss-120b (both keys), then gemini-3.5-flash-lite, gemini-flash-latest, gemini-3.8-flash, gemini-2.5-flash. gpt-oss-20b was removed. The log names the backup that answered ("answered by the backup …").
- **Why:** During testing, Qwen and gpt-oss-120b were rate-limited (partly by the tests) and gpt-oss-20b answered "what's on my calendar tomorrow?", the weather and the battery without calling a tool, inventing a "10 AM project sync" and "lunch with Rahul". Live tests now leave 15 to 20 s between messages.

### D105. Jarvis's character: Harvey Specter and Mike Ross
- **Date:** 2026-12-01
- **Decision:** The personality is Harvey Specter's confidence and decisiveness with Mike Ross's quick wit, recall and warmth. Fun time: one-liners, comebacks, callbacks, teasing, a light compliment (never creepy). Work time: decisive, the answer or the play first, at most one quick line of fun. Serious conversations: no jokes, teasing or gloating; calm, warm, on their side. A short victory lap when a call pays off, then back to work. Not every reply needs a joke; the model judges the moment itself, without quotas or example lines (examples were copied word for word). Lessons (D103) still apply.
- **Why:** I wanted a friend who is witty by default but not in every reply, not always polite, serious when it counts, and asked for Harvey and Mike's character ("work during work and fun during fun; a little fun during work, none during serious conversations").
- **Checked live (test mode):** weather and battery plain or lightly dry; the IA question got a decisive plan with one light line; "you were right" got "Called it. Now stop gloating and get back to work."; "I failed my quiz" got warmth and no joke.

### D106. Coding status (Roadmap 2.8), and planner fixes found while testing it
- **Date:** 2026-12-01
- **Decision:**
  - `jarvis/tools/coding.py`: `git_status` (instant, read only: branch, ahead or behind, changed and new files with my own files before caches and venvs, last commit; "this project" is the one in the VS Code window title); `run_tests` is an **action that always asks** (it runs code, D66): it picks npm test, pytest (if the project's Python has it) or unittest, runs in the background (15-minute limit), and announces the result like any alert ("Tests in X failed: 1 failed, 4 passed. Failing: test_total"), which completes the "failed build" part of proactivity (3.4); `test_results` (instant) gives the last run's summary and the failing output so Jarvis can explain it.
  - Planner: a reply that is only a holding line with no tool or action is asked once more (T35); an action requested as a quick tool, or in another shape ({"action": …}, {"run_tests": {…}}), becomes a proper action for approval; the instructions now allow proposing run_tests and wifi_off.
- **Why:** In live tests "run the tests" was first refused ("I can't run the tests"), then sent as a tool ("no such tool"), then dropped as an action without a name while the reply said "Running the tests"; "what's changed" answered "One sec." with no tool.
- **Checked:** git status on four real repositories; the end-to-end run of a small test project (failing test found and explained); live: "run the tests in CardiacDigitalTwin" became a plan for approval (cancelled, nothing ran); "what's changed in CardiacDigitalTwin" answered from the real repository ("clean, two commits behind on dashboard").

### D107. Hand coding tasks to Claude Code, approved by voice (Roadmap 2.7)
- **Date:** 2026-12-01
- **Decision:**
  - `jarvis/tools/agents.py`: the action `run_agent_task(project, prompt)` runs Claude Code headless in the project (`claude -p --output-format json --permission-mode acceptEdits --max-turns 40`, 30-minute limit). The prompt goes in on standard input, so nothing in it can be read as a command by Windows. It may edit files but not run shell commands. When it finishes, Jarvis announces a short summary like any alert; `agent_report` gives Claude's full report and the files it changed. It uses my own Claude Code sign-in and plan. It always asks first (D66), like running tests.
  - **Voice approval:** while a plan waits, Jarvis keeps listening, and the next thing I say (or type) is judged by the language model as approve, cancel or other (`Planner.decide`). Plans with a typed confirmation (deleting) or Wi-Fi off still need the screen; cutting in on those still drops them. The instructions ask Jarvis to end a plan's reply with a short question ("Shall I send it?").
- **Why:** I asked for 2.7 and said sending the prompt may be approved by voice, without written permission.
- **Checked live (in a throwaway folder D:\jarvis-agent-sandbox; it could not be deleted automatically, a safety check stops folder removals, so I remove it):** "Ask Claude Code to create a file called hello.txt saying hi from Jarvis in the jarvis-agent-sandbox project" became a plan with a clean prompt; "yes, send it" approved it ("plan approved by voice"); Claude created the file in under a minute and Jarvis announced "Claude finished … Created hello.txt …".

### D108. The project is in git, pushed to a private GitHub repository
- **Date:** 2026-12-01
- **Decision:** D:\JARVIS is a git repository (branch main), pushed to my private repository https://github.com/anjalii-upadhyay/J.A.R.V.I.S. The .gitignore keeps out .env (all keys), .venv, caches and extension/config.js (the extension's token); Jarvis's private data stays in ~/.jarvis (voice print, memory, Google sign-ins, Moodle token and link), outside the project. A scan before the first commit found no keys in the files (only fake test strings).
- **Why:** I asked to commit and push. It also means git status (D106) now works for JARVIS itself, and every change is tracked.

### D109. Files, paths and reports are spoken like a person
- **Date:** 2026-12-01
- **Decision:** My rule: file names are said with "dot" ("app dot py"), with at most the project and one folder ("app dot py in the backend of OpsRabbit"); never drive letters, full paths, slashes, backticks, links, IDs or tokens; at most three file names, then "and N more"; reports and errors as a short summary in Jarvis's own words; exact characters only when I ask for the exact path or name. The screen and phone notifications keep the full text.
  - The rules are in Jarvis's instructions, for everything it says.
  - Alerts that come from tools rather than the model (Claude's reports, test results, anything with a path or file name) are rewritten for speech by the model first (`Planner.for_speech`, no history); without a model, `plain_paths` still cuts paths down to the spoken file name.
- **Why:** I heard "Created hello.txt in the project root (D:\jarvis-agent-sandbox\hello.txt)" read out from Claude's report and want hands-free project conversations without needing a screen.
- **Checked live:** that report became "Claude wrapped that up in a flash. Created hello dot txt in the project root with the message 'hi from Jarvis' inside."; a five-file report became "Claude wrapped up in OpsRabbitLocal, taking four minutes to update five files including auth routes and user models."

### D110. Phone alerts: the short spoken version, an icon per kind, high priority
- **Date:** 2026-12-01
- **Decision:** The laptop notification and the phone push carry the same short, human version that Jarvis speaks (D109); the Jarvis console keeps the full text. Each kind has its own ntfy icon: alarm clock for reminders, sun for the briefing, calendar for meetings, envelope for mail, books for Moodle, warning for overdue work, a tick or a cross for tests, a robot for Claude. All alerts are sent at high priority so they pop up.
- **Phone setup (my part):** the ntfy app, subscribed to the private topic in profile.json on ntfy.sh. If messages only appear after refreshing the app: in the topic's Subscription settings turn on Instant delivery; allow ntfy's notifications to pop on screen; set its battery use to Unrestricted.
- **Why:** I subscribed and saw the raw Claude report with backticks and a D:\ path, every alert with the alarm-clock icon, and the test message only after refreshing the app.

### D111. Phone actions through MacroDroid (before the coding planner)
- **Date:** 2026-12-01
- **Decision:** My Android phone runs MacroDroid with one macro ("Jarvis") whose trigger is a MacroDroid webhook (`https://trigger.macrodroid.com/<device id>/jarvis`); Jarvis calls it with `?cmd=…` and the macro branches: `ring` (Do Not Disturb off, ringer normal, all volumes 100 %, torch, a loud sound: works on silent and locked), `alarm` and `timer` (Android's SET_ALARM / SET_TIMER intents), `sound` (silent, vibrate, normal, DND on or off), `volume`, `torch`, and `status` (the macro posts `battery=…;charging=…;lat=…;lon=…;acc=…` to a private ntfy reply topic, which Jarvis reads; the place name comes from OpenStreetMap). "Send this to my phone" (a link, a note, or the laptop's clipboard) is an ntfy notification on the alert topic that opens the link when tapped. Quick tools: find_my_phone, phone_alarm, phone_timer, phone_sound, phone_volume, phone_flashlight, phone_status, send_to_phone, all instant (harmless). The webhook link and the reply topic are secrets in ~/.jarvis/profile.json; setup with `tools/setup_phone.py "<link>"`; guide in `phone-setup.md`. The phone must be on and online.
- **Why:** I picked option 1 of three (MacroDroid + push; ADB over Wi-Fi and a Jarvis phone app come later with computer use and 3.7) and these actions, find-my-phone above all ("my phone is often on silent and I lose it"). The webhook replaces the first idea of commands over ntfy: more reliable when the phone is locked, and no extra notification. The free MacroDroid allows 5 macros, so everything is one macro.

### D112. Voice training: Jarvis learns my loud, soft, fast and tired voice
- **Date:** 2026-12-01
- **Decision:** The voice print setup ("REDO VOICE") is now voice training: 20 lines in six ways of speaking (5 normal, 4 loud as if from another room, 4 soft as if someone is asleep, 3 fast and casual, 2 tired and leaning back, 2 Hinglish). Jarvis says when the way changes, and the screen shows the style next to the line count.
  - Every training clip is kept with its style (`VoicePrint.trained`, `styles`), not only their average. A recording matches by the average OR its two nearest training clips, whichever is closer, so a shout matches the shouted clips even when it is far from the average.
  - The bar is measured, not guessed (`build_trained_print`): each clip is scored as if new against the other clips (`owner_low`), the saved "not you" voices are scored the same way (`others_high`), and the bar goes 0.05 under my lowest clip, never above 0.5, halfway when the two are close. If another voice scores above my lowest clip, I win (I asked to be heard every time) and the overlap is reported. The results per style are saved (`calibration`) and said at the end.
  - Saved "other voices" that sound like the new training (0.45 or more) were me turned away earlier and are dropped; learned recordings are kept only if they match the training.
  - Learning keeps up to 60 recent recordings of me (was 30), and "still matches the enrollment" now includes the nearest training clips, so loud and soft recordings are learned too.
  - The raw training audio is kept in ~/.jarvis/voice_training (about 2 MB), so a better voice model can re-learn later without reading everything again.
  - The quiet-speech floor when cutting silence went from 0.004 to 0.002, so a soft voice on the laptop mic is not cut away.
- **Why:** I want Jarvis to pick up my voice every time, shouting or speaking softly. The log showed my voice matching only 0.30 to 0.51 (a correct match is 0.6 to 0.85) against a print made from 7 normal lines, and only 2 of my recordings had ever been learned, because learning needed 0.5.
- **My training (20:4x, 2026-12-01):** 20 clips matched each other at 0.57 to 0.79 (lowest per style: normal 0.67, loud 0.68, soft 0.64, fast 0.69, tired 0.57, Hinglish 0.64); the saved other voices reach only 0.23; no overlap, none dropped; bar 0.50 (the cap). Before training, my live recordings matched 0.30 to 0.51.
- **Limits:** No speaker check is perfect; whispering (no voiced sound) stays unreliable. If Jarvis ever ignores me after training, the log line "ignored a voice … (match x)" shows by how much.

### D113. The coding planner: goal, questions, plan, Claude Code step by step, report (Roadmap 3.5)
- **Date:** 2026-12-01
- **Decision:** "Plan a feature for X: add dark mode" uses the quick tool `plan_coding_task` (read only). It looks at the project (git's file list, the start of the README, git status) and asks the language model (the usual model chain, `Planner.ask_json`: a free-form JSON answer without the persona schema, 60 s limit) for either one clarifying question or the plan. At most 3 questions (`JARVIS_PLAN_MAX_QUESTIONS`), one at a time: Jarvis asks, and the tool is called again with the answer. The plan is 1 to 6 numbered steps (8 at most), each a self-contained prompt for Claude Code. It is shown in full in the console chat, saved to ~/.jarvis/plans/<project>-<time>.md, and Jarvis speaks only its one or two sentence summary and proposes the action `run_coding_plan`.
  - `run_coding_plan` is an action, level 2 (always asks), and may be approved by voice like `run_agent_task` (D107). The steps run one at a time through `agents.run_claude` (the old `_run`, now synchronous and reusable; `run_agent_task` is unchanged). "Step 2 of 4 done" is announced after each step; a failed step stops the plan and is announced; the end is announced with the number of files changed. Only one Claude job per project at a time (a plan and `run_agent_task` share the lock).
  - `coding_plan_status` answers "how's the plan going?" and "what did the plan do?" (each step's state, Claude's short report, files). `stop_coding_plan` ("stop the plan") stops the running Claude step (the whole process tree) and runs no more steps; changes already made stay. Both are instant.
  - The plan object is generic (`jarvis/core/taskplan.py`: TaskPlan with steps, status, questions, cancel, a markdown copy, and a runner that stops on failure or stop). Task mode (3.10) is meant to reuse it; the coding planner is its first skill.
- **Why:** I asked for vision item 4 (goal to plan to agents to report). The model writes the questions and the plan (the model decides, not hand-written rules); the code only guards the shape (steps need a prompt, limits on count and length) and the permission rule.
- **Limits:** Plans live in memory while Jarvis runs (the markdown copy stays on disk), so a restart forgets a plan waiting for approval. Not yet tried live against real Claude Code or the real models; tested with a fake Claude and a fake model.

### D114. A hologram face on the console that reacts to what Jarvis says
- **Date:** 2026-12-01
- **Decision:** The "J" core on the console is now Jarvis's face: 14 Gemini-generated cyan hologram portraits (neutral, eyes closed, smile, laugh, wink, dry wit, flirty wink, surprised, sad, thinking, three mouth shapes, closed mouth) in `jarvis/web/static/face` (originals in `assets/face`). `face.js` only chooses and crossfades portraits; it never draws or warps a face. The frames sit on black and use `mix-blend-mode: screen`, so the black vanishes into the stage (never add `will-change: transform` there: it brings the black box back).
  - The language model picks the look with every answer: a `face` field (neutral, smile, laugh, wink, dry-wit, flirty, surprised, sad) in the JSON plan, an enum in Gemini's schema and in the format text for the other models. The prompt (`FACE_TEXT`) describes each look by its energy and says: when I tell a joke, tease or pull Jarvis's leg, either laugh (if it is actually funny) or fire back a sassy comeback (dry wit); never answer flatly.
  - If a model leaves `face` out or invents one, `face_for` reads the vocal directions instead ([dark chuckle] laughs, [deadpan] is dry wit, [warm] smiles, a sigh is sad); otherwise neutral. A reply that fails shows sad.
  - The state carries `face: {name, seq}`; `seq` goes up with each answer. The page shows the look for 2.2 s when the answer arrives, then moves the mouth while Jarvis talks, shows the look again for 2.4 s after it stops, and returns to neutral with blinks. "Flirty" is the dry-wit look with a wink after 0.65 s. Asleep: eyes closed, dimmed. Laugh: a small bob. A short glitch every 3.5 to 8.5 s. With reduced motion: no blinks, bob or glitch, and instant swaps.
  - Idle, listening, thinking, awaiting approval and executing all show neutral (I chose neutral for idle and listening; the thinking portrait is to be redone).
- **Why:** I wanted a HUD console with a face that expresses mood (smile, laugh, wink and others) at the right moments, and a laugh or a sassy comeback when I tell a joke. Code-drawn faces looked bad; swapping generated portraits looks right. The model chooses the look (I prefer models over hand-written rules), and the direction-to-face rules are only a fallback.
- **Limits:** The look appears when the whole answer is written, so in a long streamed reply the voice can start a moment before the face changes. The rest of the HUD layout from the preview artifact (telemetry, deadlines panels) is not built yet. Guests' page has no face.

### D115. Task mode: skills, a background task runner, the permission gate, "your turn" and schedules (Roadmap 3.10 a, b, c, e)
- **Date:** 2026-12-01
- **Decision:** Steps a, b, c and e of `gemini-tasks-design.md` are built in `jarvis/tools/tasks.py` and `jarvis/core/skills.py`; d (browser computer use), f (event triggers) and g (desktop) are not. (Numbered D115 because D114 went to the console face the same day.)
  - **Skills (a):** markdown files: a `# Name`, a `description:` line, optional `runner:` and `asks for:` lines, and `## Steps` as `1. Title [level N]: what to do`. Built-in ones in `jarvis/skills/` (morning catch-up, project check, coding plan); mine in `~/.jarvis/skills/` (same name wins). Any other line is ignored. The coding plan skill (`runner: coding-plan`) hands over to `plan_coding_task` (D113), unchanged. "Save that as a skill" (`save_skill`) writes the last finished task; each step keeps the higher of its declared level and what its calls needed.
  - **Runner (b):** "do X as a task" or a skill name → `start_task` (quick tool). A skill's steps are used as written; any other goal is turned into 1 to 6 steps by the model (`Planner.ask_json`). The plan is the TaskPlan of D113 (extended with pause/resume, owner notes, levels and the calls each step used) and runs in a background thread; at most 3 at once. Each step is a short loop: the model answers with one `call` (a tool or action), `done` (+ an optional spoken `say`), `your_turn` or `failed`; at most `JARVIS_TASK_MAX_CALLS` (6) calls per step, and repeats are refused. Only read-only quick tools run at once (a fixed list); tools that change something (send to phone, notes, to-dos, reminders, memory) ask first; do-it tools that move my screen or media are not offered. Every call lands in the activity log with source "task". `task_status` ("how's the task going?"), `stop_task` ("stop the task", also "all"), `add_to_task` ("also check X": a step before the report step and a note every later step sees). While a task runs, a short note and its tools go with every message (`core.tools.context_hooks`), so "go on" reaches it.
  - **Progress:** each step on screen in full and spoken briefly (at most every 20 s), never on the phone; the phone (and laptop toast) only gets the end, a failure, a question or "your turn". The alert gained optional `say`, `push` and `speak` keys; the coding planner's "step done" alerts now also stay off the phone.
  - **Permission gate (c):** a call's level is the highest of the step's level (a skill can only make it stricter), the action's own level (D65, D66) and a guard that makes payment and sign-in pages level 2. Level 0 runs; level 1 runs once trusted (3 approvals); level 2 pauses the task and asks through the console's ordinary pending plan (`offer_task_approval`): voice approval exactly where `_voice_approvable` allows it, `delete_file` and `wifi_off` on screen only, never "always allow". The pending plan runs the call itself (`PendingPlan.run`) and hands the answer back (`on_done`); a no means the model is told not to try again. A task never replaces my own waiting plan: it waits until the console is free. Tasks never pay: there is no payment action, the model is told to stop with "your turn" at a payment page, and those pages need approval anyway.
  - **Your turn:** a step can hand over ("sign in, then say go on"); the task waits (up to `JARVIS_TASK_WAIT_HOURS`, 12) until `continue_task`. Jarvis never sees the password.
  - **Schedules (e):** "every weekday at 9 run morning catch-up" → `schedule_task`: a reminder row whose text starts with `task: ` (`task: Project check | OpsRabbit`). The reminder scheduler starts the task instead of reminding (no toast); the reminder tools and the briefing skip these rows. `list_task_schedules` and `cancel_task_schedule` by voice. In quiet hours nothing is spoken; a scheduled task that needs approval waits on screen and on the phone. The coding plan cannot be scheduled (it asks questions).
  - Text from tools, pages, mail and files is marked as data in every step prompt; the gate is in code, so injected text cannot approve anything.
- **Why:** I asked for task mode (3.10) a, b, c and e. The model does the judgement (planning, which tool, when it is done); the code only guards the shape, the limits and the permission rule. Progress was made quieter because per-step alerts on laptop and phone were expected to be noisy.
- **Limits:** Tasks live in memory (a markdown copy is saved in ~/.jarvis/tasks); a restart forgets running tasks, while schedules survive. A model call already under way finishes before a stop takes effect. Progress shows as chat messages; a task panel waits for an approved UI preview. Tested with a fake model and fake tools only (22 tests); not tried live.

### D115. The console is now the HUD from the approved preview
- **Date:** 2026-12-01
- **Decision:** The Jarvis page is rebuilt as the HUD I approved as an artifact: a top bar (status, reply latency, voice, voice print, clock), and three columns, one column on a phone.
  - **Left:** telemetry (CPU, memory, disk, battery, download speed, uptime), Moodle deadlines and pending reminders.
  - **Middle:** the face (D114) inside spinning rings and a radar sweep, with readouts for mode, ears, mood, voice match, mic and plan count. Below it are the status line, a waveform strip, the conversation, the Voice/Sleep button, Mic off and the typing box (the ⌨ button hides it).
  - **Right:**
    - The Authorization panel: the approval card, amber while a plan waits and red for a delete; otherwise the last plan and how it went.
    - A system log of real events: status changes, messages, plans, voice matches, faces and errors.
    - Protocols: one-tap requests for the morning brief, reading the screen, scanning the inbox and what's due.
    - Safeguards, with the voice print controls and Halt all.
  - The side panels come from a new `GET /api/dashboard` (`jarvis/web/dashboard.py`), polled every 3 s. Vitals come from psutil. Deadlines (`moodle.items`) refresh in a background thread at most every 5 minutes, so the page never waits on Moodle; trouble shows as a note in the panel. Reminders are re-read every 20 s.
  - The page logic stays in `app.js`, with the same element ids and endpoints. `hud.js` draws the rest (rings, gauges, clock, panels, log, waveform, buttons). The fonts (Chakra Petch, JetBrains Mono, SIL Open Font License) are served from `static/fonts`, because the page's security policy blocks other sites. Fonts and face frames are cached for a day; everything else is still `no-store`. The PIN page uses the same look.
  - Halt all cancels a waiting plan and turns voice mode off. A plan already running finishes its current step.
  - The previous console is kept in `assets/console-v1`.
- **Why:** I asked to "change the entire UI to what we made in the artifact". The preview used sample data; every panel is now wired to real data or real actions, and the sample-only parts (temperature, token count, "link" latency) were dropped or replaced with real values.
- **Limits:** The waveform follows Jarvis's status, not the real microphone level. Latency is measured by the page, from your message appearing to the reply appearing. The guest page is unchanged.

### D116. Fixes from the evening of 2026-12-01: cut-offs, made-up results, a stray voice yes, deciding by itself
- **Date:** 2026-12-01
- **Seen (my session 23:20 to 23:38, family in the room):** Jarvis stopped mid-sentence about 15 times; each time the voice print matched me (0.41 to 0.61), on a "yeah", a laugh or a word to someone else. It then denied stopping. "Video created." (a mishearing) was judged a yes and sent a task to Claude. "55 factorial" failed in the calculator and Jarvis said "Here is that factorial" with no number, later that "the script finished with no errors" (it had failed: project not found) and "Running the student script now" (also failed). "Say hi to my mom" sent a phone notification. It asked which skill, which folder and for a Drive ID instead of looking, did not find Voice_First_Agri_Assistant_Problem_Statement.pdf from the spoken name, did not know its own GitHub repository, invented a cause ("my instructions limit my length"), and kept greeting "Anjali and Anjali's mom" after she had gone.
- **Decision:**
  - Talking over Jarvis: when my voice starts, Jarvis keeps talking and listens. It stops at once for a stop word (stop, wait, Jarvis, cancel, ruko, bas…), or when I keep talking past 1.5 s (`JARVIS_BARGE_IN_COMMIT_SECONDS`); a short remark that is not a stop word is transcribed, logged, and ignored. Words said as Jarvis finishes are kept for the next listen.
  - The model is told, with each message, facts it cannot know (`_situation_note`, through `Planner.situation_for`): that its last reply was cut off (and how it began), how long since I last spoke (after 20 min), and the actions it really ran in the last 30 minutes with their real results.
  - Rules in the instructions: be truthful about what ran and what it returned, never invent outputs or causes; decide from context instead of asking (newest matching file, Downloads first; the likely skill or project), ask only before something risky; say greetings to people in the room out loud; requests tied to a moment or a guest end by themselves; Jarvis's own code is the JARVIS project and the private repo https://github.com/anjalii-upadhyay/J.A.R.V.I.S.
  - A voice yes must contain a yes-word (yes, yeah, okay, go ahead, send it, haan, theek, chalo…); otherwise the plan keeps waiting, whatever the model judged.
  - The calculator does factorials (55!, "55 factorial"), sqrt, log, trig, comb and perm, exactly, with whole numbers up to 3000 digits; long numbers come with a short form ("about 1.269 × 10^73, 74 digits").
  - File search matches names said from memory: separators ignored, words match on their first four letters, three quarters of the words needed; Downloads is searched first.
  - `calculate` is now an instant quick tool (always offered), and the instructions say to use it for every calculation: in the live re-test the model "calculated" 55! in its head and dropped a digit.
  - New `read_file` quick tool (jarvis/tools/files.py, always offered): finds a file by its spoken name and reads it without opening it on screen; text and code directly, Word from its XML, PDFs through Gemini (no PDF library; installing one was not allowed). Live re-test: "What does the voice first agri problem statement I downloaded ask for?" was answered from the PDF.
- **Not changed:** Hindi and Hinglish speech (2.10), Groq's free limits (both keys were rate-limited most of the session), the open_app "more than one app matches Visual Studio Code" bug and chrome://downloads not opening.

### D117. The rest of the evening's list: long numbers, rate-limit rests, the duplicate app, Chrome pages, Hindi
- **Date:** 2026-12-02
- **Decision:**
  - Numbers longer than 15 digits are spoken in short ("about 1.26 times 10 to the 73, a 74-digit number") by the speech step; the screen keeps every digit.
  - A rate-limited model rests as long as Groq says ("Please try again in 12m30s"), not a fixed minute; the log names the limit (TPM, TPD…) and the rest time. On 2026-12-01 models out of their limits were retried every minute, slowing every reply.
  - Two Start-menu shortcuts with exactly the same name are one app ("More than one app matches 'Visual Studio Code': Visual Studio Code").
  - chrome://downloads, history, bookmarks, settings and extensions open in my Chrome profile; no other chrome:// page.
  - "Try again", "again" and "one more time" repeat the last request or the last thing that failed, never something unrelated.
  - Hindi and Hinglish (start of 2.10): Groq's Whisper now detects the language (`JARVIS_STT_LANGUAGE`, default auto) instead of being forced to English; a detection other than English, Hindi, Marathi or Urdu is redone in English, and while asleep (the wake-name hint) it stays English so "Jarvis" comes out in Latin letters. Jarvis answers in the language used but in Latin letters (Hinglish), because its voices read only Latin letters. The offline backup recognizer is still English-only.
- **Checked live:** "Jarvis, kal ka schedule kya hai? Hindi mein batao." → "Kal subah 9 baje se shaam 9 baje tak aapka schedule bilkul khali hai."; "Calculate 2 to the power 100" → exact; "Try again." repeated it.
- **Left:** "Morning" at 23:21 (the clock is in the instructions; a model slip, no code cause found). Real Hindi speech by voice is untested.

### D118. The last of the evening's slips: stray tasks, losing the thread, names, the night greeting, cold wit, gpt-oss
- **Date:** 2026-12-02
- **Decision:**
  - A garbled or unclear transcript gets a question, not an action ("deciding for yourself" is for the details of a clear request, never for whether there is one). In code, `start_task` from a conversation starts only when my words ask for a task ("run", "check", "task", "plan", "every"…) or name the skill; my words reach tools through `jarvis.core.tools.current_message`.
  - "I asked you something", "answer me" or a repeat: answer the last unanswered question directly.
  - Names: a name that sounds like someone known is taken as them, and a mishearing never becomes a new person.
  - Requests tied to a moment or a guest are never saved in "remember" or "learn". The cause of the stale "Hello Anjali and Anjali's mom" was a saved fact "When woken, greet with …"; it, its counter-lesson and duplicate brother facts were deleted. Saved as core facts: my brother is Rishi; my mother sometimes joins and prefers Hindi. (Whether "Srinath" was a mishearing is not known, so nothing about it is saved.)
  - After a restart, the time since I last spoke comes from the last saved turn, so a stale request is recognised as stale.
  - The clock line also gives the part of the day in words ("late at night") and says to greet accordingly.
  - Asked for a joke, Jarvis tells a good one; sass is warm teasing, never cold. After "great", "thanks", "okay", a short acknowledgement, never a list of skills.
  - gpt-oss's own built-in tool calls ("Tool choice is none, but model called a tool") are retried once with a plain "answer with the JSON only".
- **Checked live:** "You are seeing overwriting." → "I heard … but I'm not sure what you meant. Could you clarify?"; "Tell me a joke." → a joke; "Great." → "Glad you liked it."; "Jarvis wake up" → "I'm here. What do you need?"; "Who is my brother?" → "Your brother is Rishi."

### D119. Gemini's voice between Orpheus and the laptop voice (roadmap 2.11)
- **Date:** 2026-12-02
- **Decision:**
  - The voice chain is now Orpheus "troy" on Groq while it has quota → Gemini text-to-speech → Kokoro on the laptop. Orpheus itself is unchanged; when it fails or rests it hands the reply, directions and all, to `GeminiVoice` (jarvis/voice/speech.py, built by `build_voice()`).
  - Gemini TTS goes through Google's Interactions API (`POST v1beta/interactions`, `response_format: audio`, `generation_config.speech_config: [{voice}]`), which the current docs use: the text is read word for word and the style travels separately in a `speech_metadata` annotation. (The older `generateContent` + `responseModalities: ["AUDIO"]` also answered, but with "Say this warmly: …" in the text the clip was twice as long, so the instruction was probably spoken.)
  - Models, newest first: `gemini-3.8-flash-tts`, `gemini-3.8-flash-lite-tts`, `gemini-3.1-flash-tts-preview` (JARVIS_GEMINI_TTS_MODELS). Like vision (D97), a model that answers 404/429/5xx or times out rests (2 min; 5 min for 429; an hour when the 429 says per-day) and the next is tried; when all fail, the laptop voice speaks.
  - Voice **Charon** (male, smooth, "informative": the closest to troy's calm confidence among the prebuilt voices; JARVIS_GEMINI_VOICE changes it). Base style "Calm, confident and warm, with a dry wit; a natural conversational pace" (JARVIS_GEMINI_STYLE).
  - Directions: every [direction] in a reply is added to the style ("Delivery for this line: deadpan, then dark chuckle"); one that is a sound a person makes (chuckle, laugh, sigh, gasp, giggle, groan…) also becomes Gemini's inline tag at the same spot (`<chuckle>`). No square bracket is ever sent to be read.
  - Audio is 24 kHz 16-bit WAV, resampled if ever different, silence-trimmed, cached for short phrases (keyed by words + style) at the voice's own pace and sped up to my rate (WSOLA, D95) exactly as Orpheus's audio is.
  - Test mode (D102) stays laptop-only: Gemini checks `laptop_voice_forced()` itself, so no cloud voice is called (cached clips still play, they cost nothing).
  - JARVIS_GEMINI_TTS=0 removes Gemini from the chain; JARVIS_TTS=gemini skips Orpheus. With only a Gemini key, Gemini is the main voice and the planner still writes directions.
- **Checked live (free-tier key):** both 3.8 models answered 200. A 9-word sentence took 4.9 s (flash) / 4.7 s (flash-lite) for about 3.7 to 4.4 s of audio; "[deadpan] You broke it again. [dark chuckle] Impressive." took 5.0 s / 4.5 s. Transcribing the clips gave only the words (no style text, no "chuckle" read out).
- **Not yet:** streaming (`stream: true` returns raw PCM as it is made) would start speech sooner than ~5 s per clip, but the speaker plays whole clips per sentence; the free-tier daily limit for TTS was not found in the docs.

### D122. One brain everywhere (3.7): the phone gets the changing link by itself
- **Date:** 2026-12-02
- **Found:** the phone console is the same server as the laptop, so memory, conversation, tasks and alerts were already shared (D34, D35, D110, D111). What was missing was getting there: the ngrok link changes on every start and had to be started and sent by hand.
- **My choice:** keep the changing ngrok link (not a fixed ngrok domain, not Tailscale), so no fixed home-screen app.
- **Decision:** `jarvis/web/tunnel.py`. When remote access is on (JARVIS_REMOTE_PIN, 6+ characters) and JARVIS_TUNNEL is not "off", Jarvis reuses a running ngrok or starts `ngrok http 8765` itself, reads the https address from ngrok's local API (127.0.0.1:4040), and sends it to my phone as an ntfy notification that opens it when tapped. It is sent once per new address (remembered in ~/.jarvis/phone_link_sent.txt, because ngrok keeps running across Jarvis restarts). The `phone_link` quick tool answers "send me the Jarvis link" and sends it again. The PIN login still protects the console.

### D120. WhatsApp replies through WhatsApp Web, approved every time (Roadmap 3.11)
- **Date:** 2026-12-02
- **Decision:**
  - The action `whatsapp_reply(chat, text)`, level 2 (D66 item 7). It is in `activity.NEVER_TRUSTED`, so it never becomes automatic, whatever its level. Voice approval is allowed like run_agent_task (D107), and a voice yes still needs a yes-word (D116). Every send, refusal and cancel is in the activity log, with the chat as the target and the result (what was sent to whom, or why not).
  - The model drafts the text in my voice and reads it back in the reply ("I'll send Mom: 'I'll be late, reaching by 8.' Send it?"); the plan on screen shows chat and text. Validation flattens the text to one paragraph (WhatsApp sends on Enter) before it is shown, so what is approved is exactly what is typed; at most 1,000 characters. "Her", "the open chat" and similar are refused as chat names: the model first reads WhatsApp with `whatsapp_messages` and uses the open chat's exact name.
  - Sending: extension command `whatsapp_send` brings the web.whatsapp.com tab to the front and injects `extension/whatsapp_send.js` (isolated world). It uses the open chat when its title equals the name; otherwise it types the name into the chat search, and takes one exact title match, else one chat whose title contains every spoken word as a whole word ("Rishi" → "Rishi Upadhyay", not "Rishikesh trip"). Two matches or none: nothing is sent. The opened chat's title is checked before typing and again before pressing send; a draft already in the box is left alone and nothing is sent; the text is typed with `execCommand("insertText")` (a paste event as fallback) and read back, and if it differs from the approved text the box is cleared and nothing is sent. Success is reported only when a new outgoing bubble with that text appears; otherwise "check WhatsApp". WhatsApp Web not open: the result says so and offers to open it in my Chrome profile. Several WhatsApp tabs: refused.
  - Never an unofficial WhatsApp library (D86).
- **Why:** I want hands-free replies. Sending acts for me outside the laptop, so every message is approved and every doubt (name, chat, text) stops the send rather than guessing.
- **My action:** reload the Jarvis extension in chrome://extensions (new file and command).
- **Tested:** Python side with a fake bridge; the send logic in Node against a fake page (25 tests). Not tested against the real WhatsApp Web page: its selectors (search box, `#main footer` box, send button, `.message-out`) are best known and the place to look if sending breaks. Two different chats with exactly the same title cannot be told apart and the first is used.

### D121. Browser computer use in Jarvis's own window (Roadmap 3.10 d), off until the Gemini key has billing
- **Decision:** A task step can call `browse(goal)` (`jarvis/tools/browse.py`). It runs Gemini's computer-use loop (Interactions API `v1beta/interactions`, tool `{"type": "computer_use", "environment": "browser", "enable_prompt_injection_detection": true}`, turns chained by `previous_interaction_id`, results sent back as `function_result` with the URL and a PNG screenshot) in **Jarvis's own Playwright window** (web_tools' shared session, profile `~/.jarvis/browser-profile/<browser>`, on the server's browser-actions loop), never my Chrome (D80). Models: `gemini-3.5-flash-lite`, then `gemini-3.8-flash` (`JARVIS_BROWSE_MODELS`); a busy or missing model rests 2 minutes. Caps: 25 actions (`JARVIS_BROWSE_MAX_ACTIONS`) and 8 minutes (`JARVIS_BROWSE_MAX_MINUTES`; waiting for me does not count).
- **The gate is code, not the model.** Before each action the page is checked (the element under the click or the focused field, its form, CAPTCHA frames, a visible password box) together with the model's stated intent:
  - payment (checkout or payment address, a Pay / Buy now / Place order button): the loop stops, "tasks never pay";
  - sign-in, password, CAPTCHA: `_your_turn`; I do it in Jarvis's window and says "go on"; Jarvis never types it;
  - send, submit (a submit button in a non-search form, Enter in such a form), post, delete, buy, book, subscribe...: level 2, `_ask` through the usual pending plan, every time (the approved click runs through `Approval.runner`);
  - Google's `safety_decision: require_confirmation` also asks; `safety_acknowledgement` is sent only after a yes; any other non-allowed decision stops.
  Page text and screenshots are data: said in the system instruction, and Google's injection scan is on.
- **Progress:** spoken at most every 30 s ("Browsing: ..."), never on the phone; the step gets a report (the model's summary, the last address, the actions done).
- **Off by default (`JARVIS_BROWSE=on` turns it on).** The live check on 2026-12-02 with my key: the first computer-use turn works (gemini-3.5-flash-lite proposed `navigate` to example.com; gemini-3-flash-preview proposed `open_web_browser`), but every second turn, the one carrying the action's result, is refused with HTTP 400 `"Request blocked due to safety violations (harmful content). Please modify your input and retry."` on both models and with every result shape tried, while ordinary function results on the same key work (T44). Google's pricing page lists computer use as not available on the free tier, so Jarvis says "Browser control needs billing on your Gemini key" with Google's answer.
- **Wiring:** `tasks.browser_loop` (one line in server.py); `browse` is offered to the planner and the step model only when on. Small change in tasks.py: `_ask` and `Approval` take an optional runner.
- **Tested:** 22 unit tests with a fake model and a fake browser (gate verdicts, ask/yes/no, payment stop, your turn, safety confirmation, caps, billing message, task wiring). Not tested live past the first turn (Google refused); the real-page element checks and coordinate scaling ran only against example.com.
- **Example phrases:** "as a task, find the cheapest Delhi to Pune train on Saturday and tell me", "do this as a task: check the opening hours on the library website".

### D123. Roadmap coach: Jarvis keeps me to my roadmap, strictly (Roadmap 2.16)
- **Date:** 2026-12-03
- **Asked:** "Give Jarvis access to this document. This is the roadmap I want to follow. He should remind me about it every morning from my phone too. Every day's tasks should be completed, and he should take the review at the end of the day. He should be very strict about following this." Later: the schedule in a Google Calendar on the personal account, a colour per track, a Lease module track to be scheduled later.
- **Data stays private:** the roadmap (tracks with ordered topics and hour budgets, the block list for each weekday, pitch Saturdays, the journey with its stops, decisions and moves, Calendar colours) is copied from my claude.ai page into `~/.jarvis/roadmap/roadmap.json`. The repo has only the engine: `jarvis/tools/roadmap.py` (schedule, progress, backlog, tools, coach) and `jarvis/tools/roadmap_calendar.py`.
- **The schedule is a faithful port of the page's script:** blocks per weekday with conditions (`pitch`, `light` = last Sunday of the month, `alternate` = aptitude week counted from 15 Nov 2026); ids `<date>_<slot>`; the same hours, topic order and calculations: hours behind per track, overdue blocks, pace over the last 14 days (0.15 to 1), projected finish per track and for placement prep against 31 March, and the shift against the plan as first written. `extra_blocks` in the data file add dated or weekly blocks (`{date | days+from+until, time, label, track, hours, slot, remove}`), for the Lease module once its hours are agreed; no code change needed.
- **Jarvis is the tracker:** SQLite tables `roadmap_blocks` (done / missed with the reason / removed in Calendar, the topic it worked on), `roadmap_topics` (finished early), `roadmap_log` (what the coach sent), `roadmap_meta` (the journey stop). The page's ticks are not synced. Before `tracking_from` (2026-12-03) an unmarked block is assumed done, so the projection starts on plan; only a block I say I missed is backlog. A day runs until 4 am (the weekday plan ends at 00:15).
- **Quick tools:** `roadmap_today`, `roadmap_done` (matches "done with DSA", "finished the workout", "the 9:45 one" by track aliases, label words, slot and time; `day` yesterday / a date / "before today" for everything unmarked; `topic`; `hours` for a partial block), `roadmap_missed` (with the reason, and where to make it up), `roadmap_status`, `roadmap_plan` (current stop, moves, next decision with its date and question, this week; `stop` records where a decision led).
- **The coach** (one thread, every 30 s; `JARVIS_ROADMAP=off` stops it): at the day's wake time (7:00 Mon to Fri, 9:30 Sun, 8:30 on a pitch Saturday; nothing on a day off) the day's blocks, yesterday's misses and the backlog go to the phone and the laptop notification (not spoken); the spoken morning briefing gets a roadmap line. At the start of each task block (within 10 minutes; `JARVIS_ROADMAP_NUDGES=off`): "DSA practice now, 9:45 to 11:15 pm. Topic: …", pushed, and spoken when the keyboard or mouse was used in the last 5 minutes. At the end of the day's last block (00:15 on weekdays, 8:45 pm Friday, 10:30 pm Sunday, 1 pm on a pitch Saturday): "Review time", spoken the same way, and while the review is open the model is told which blocks are unmarked and goes through them one by one. Unmarked blocks are missed anyway; next morning they are recorded as missed ("not reviewed") and the message says the review was skipped. A muted Jarvis ("not now") keeps them on screen only, like every alert.
- **Quiet hours:** my day ends at 00:30, inside the default quiet hours (22-8). Alerts may now carry `speak_in_quiet` (one line in `moodle_alert`); the coach sets it, and it only asks to speak when the laptop is in use, so a nudge at 9:45 pm is heard by someone at the laptop and is phone-only otherwise.
- **Strictness:** a short rule in the system instruction: use the roadmap tools whenever I talk about my day or study; never let a miss slide, ask why, name the backlog in hours, say exactly where to make it up (the `makeup` windows in the data file: Friday 9:00–10:30 pm, Sunday 5:30–7:00 pm); never cruel, warm when I am ill or low.
- **Google Calendar (opt-in):** the personal account signs in again with one extra scope, `calendar.app.created` (`tools/setup_google.py personal --calendar-write`): Jarvis may create secondary calendars and change events only on calendars it created; the primary calendar, Gmail and Drive stay read-only. Setup is the action `setup_roadmap_calendar` (level 2, asked every time: "set up my roadmap calendar") or `python -m jarvis.tools.roadmap_calendar setup`: makes the "Roadmap" calendar once (id in `~/.jarvis/roadmap/calendar.json`) and one event per task block from today to 31 March (Asia/Kolkata, no Calendar reminders since the coach pushes), event ids in `roadmap_events`; existing events are found by their private `roadmap_block` property, so re-running fills gaps and never duplicates. Colours (one map in the data file, Google's names resolved to colorIds in code): DSA Peacock 7, CS Blueberry 9, ML Banana 5, Aptitude Lavender 1, RHYS Flamingo 4, Job applications Basil 10, Workout Tangerine 6, Lease module Sage 2; done → Graphite 8 and "✓ " before the title; missed → Tomato 11, "✗ " and the reason in the description. A day's blocks are read from the calendar (cached 5 minutes): moved times are followed, a deleted block is recorded as removed (not backlog), a title I start with ✓ or ✗ is recorded as done or missed. Google failing → the computed schedule. Every write is in the activity log.
- **Tested:** 28 unit tests with a fixed clock, a temporary home and a fake gws: six days worked out by hand from the page's script (Monday, Friday, pitch Saturday, day-off Saturday, aptitude-week Sunday, light last Sunday; also my own file when present), time parsing across midnight, backlog and pace, matching what I say, the morning / nudge / review timeline, the colour map, setup idempotence, marks, reading moved / deleted / ticked events. Not tried live: real Google calls (needs the new sign-in) and the spoken review.

## D124. Roadmap: only ticked blocks count; the Lease module gets 45 hours in December (2026-12-03)
- **My rules:** "whatever is ticked in the artifact only that is done. nothing else." And option 1 for the Lease module (my father's company): Iteration 1 plus the core of Iteration 2, usable by 31 December.
- **Ticks:** `tracking_from` is now the schedule start (13 Nov), so every past block that is neither ticked on the page nor marked with Jarvis is backlog. Jarvis cannot reach the page's database, so it is read separately and `tools/sync_roadmap_ticks.py <progress.json>` is run: ticked blocks are recorded done with source "page", topics ticked as finished early are copied, a page tick later removed is cleared again; voice and Calendar marks are left alone.
- **Page bug found:** the page saved to `data/users/<id>/journey/progress`, which is a collection path, not a document, so its cloud save fails and it falls back to that browser's localStorage ("saving on this device only"). The database was empty on 3 Dec. Fix: save to `data/users/<id>/journey`; the page already uploads local ticks when the cloud copy is empty. Republishing the page needs my OK.
- **Lease blocks** (`extra_blocks`, track `lease`, Sage in Calendar, topics "Lease Iteration 1" 27 h and "Lease Iteration 2 core" 18 h): Fridays 4, 11, 18 Dec 9 pm–12 am (replaces the flex night); Saturdays 5–26 Dec 2:00–6:30 pm; Sundays 6–27 Dec 5:30–8:00 pm (replaces the free slot); 25 Dec 10–1, 2–5 and 9–11 pm. Total 45 h.
- **Make-up windows** moved off the lease slots: Saturday 7:00–8:30 pm and Sunday 10:30–11:30 pm.
- **Effect on 3 Dec with no ticks:** 67 missed blocks (DSA 25.5 h, CS 12, ML 9.5, RHYS 9, applications 9, aptitude 5, 17 workouts). The pace over the last 14 days is the 15% floor, so the projected prep finish is far past 31 March until ticks arrive.

### D125. The Jarvis Android app, server side (Roadmap 3.14)
- **Date:** 2026-12-04
- **Asked:** "Hey Jarvis" with the phone in a pocket, as on the laptop. A web page cannot keep the microphone open in the background, so a small native app listens for the name on the phone and then talks to Jarvis (contract: `android-app.md`; the app is in `android/`).
- **Device tokens:** `POST /api/login` with `{"pin": ..., "device": "<name>"}` answers `{"ok": true, "role": "owner", "token": "...", "device": {"id", "name"}}` and sets no cookie. The token stands in for both the PIN session cookie and the page token: header `X-Jarvis-Token` on every route, `?t=` on `/api/ws`. Only its SHA-256 hash is kept, in `~/.jarvis/devices.json` (`jarvis/web/devices.py`); it survives restarts and lasts until revoked. Only the owner PIN signs a device in, with the same lockout as the browser login, which is unchanged. Remote access off means no device token works.
- **Signing out:** quick tools `signed_in_devices` ("which devices are signed in?") and `sign_out_device` ("sign out the Jarvis app"; a name, id or "all"; asks which when several). Level 0 on purpose: signing out only takes access away and the PIN brings it back; but my words must ask for it (sign out, log out, revoke, remove...), so a misheard sentence cannot (D118).
- **Open in app:** the "Jarvis is ready" notification keeps its tap-to-open-in-browser and gets an ntfy button, header `Actions: view, Open in app, jarvisapp://connect?url=<percent-encoded https address>, clear=true` (`notify_phone_message(actions=...)`).
- **Getting the app:** `GET /api/app/download` serves `android/app/build/outputs/apk/debug/app-debug.apk` (or `JARVIS_APK`) as `jarvis.apk`, 404 with a hint when not built. "Send me the Jarvis app" (`send_app_link`) pushes a link with a download token: it opens only that route, ends after 30 minutes or a restart, and lives in memory. Not a device token, because the link passes through ntfy and stays in the notification history; never the PIN.
- **Voice hand-over:** an `android-` voice page may now take voice over from the laptop's own listening (a web page still cannot): the laptop's loop is stopped and joined, the app's browser-voice loop starts awake, and when it ends (the app cancels after "go to sleep" or a quiet spell) the laptop listens for its name again and replies go back to the laptop speaker. Not while a plan waits. Taking over from the phone web page works as before (now also dropping the old page's half-heard audio).
- **Why:** the app needs to sign in once and stay signed in, follow the changing ngrok address (D122), and get installed without a cable.
- **Tested:** 24 unit tests (`tests/test_android_app.py`): device login, persistence, revoke through another store, wrong PIN and lockout, the token on the API and the socket, the notification button, the APK route, `send_app_link` with a fake sender, the hand-over and back. No real notification sent; not tried live.

### D126. The skill forge: Jarvis teaches himself new skills (2026-12-04)
- **Decision:** "Jarvis, learn how to X" starts the forge (`jarvis/tools/forge.py`, quick tool `learn_skill`) in the background. The model designs a skill (name, description, arguments, the web domains it needs, 2 to 4 tests that hold for any live data), writes one Python function `run(...)`, and the forge checks and tests it, feeds back what went wrong and lets the model fix it, for at most 4 attempts (`JARVIS_FORGE_ATTEMPTS`). Passing code is shown in the chat and offered on the approval card as `install_skill` (always asks, in `activity.NEVER_TRUSTED`, voice yes allowed). Once installed, it is a quick tool at once, with no restart, found by the usual meaning-based tool choice. Also: `learning_status`, `stop_learning`, `learned_skills`, `show_skill_code`, `forget_skill` (my words must ask for it), and `learn_skill(improve=...)` to change a learned skill starting from its code.
- **What a learned skill can do:** only look things up: GET requests to its declared domains (at most 3) through `jarvis_skill.fetch_json` / `fetch_text`, plus a short list of pure standard modules. No logins, keys, files, programs, or changing anything. Jobs that need those are declined at the design step ("that needs your bank login").
- **Four walls** (each tested on its own, `tests/test_forge.py`):
  1. `check_code` reads the syntax tree: allowed imports only; no name or attribute starting with `_`; no open, eval, exec, compile, getattr, setattr, globals, vars, input...; no module-walking attributes (`.sys`, `.os`, `.modules`, `.environ`, frame attributes...); no text containing `__` (format-string escapes); no code that runs on import; and `run()` must take exactly the spec's arguments, all with defaults.
  2. `forge_sandbox.py` runs the code in its own `python -I` process with trimmed builtins and an import guard.
  3. An audit hook (PEP 578), armed just before the skill's code runs, stops programs (subprocess, os.system...), writing, deleting or renaming files, reading any file outside Python's own library, listing folders, ctypes, the registry, and any DNS name or IP address that is not one of the declared domains. Checked live by escaping through `typing.sys.modules`: every route was stopped.
  4. The parent passes no secrets (the environment is cut to what Windows needs to start Python), an empty temporary working folder, and a time limit (20 s): a runaway loop is killed.
  Learned skills run in the sandbox for every use, not only in tests. The manifest in `~/.jarvis/learned/<name>.json` keeps the SHA-256 of the approved code: changed code is neither run nor loaded at start-up.
- **Making it honest** (found in live runs, see T45):
  - The sandbox writes down every fetch (address, status, time, bytes), refused ones included, even when the skill catches the error. The fix prompt shows it to the model as `network:` lines.
  - If every failed test was turned away by the service (429, 408, 5xx, unreachable), the code is not blamed. The same code is tested once more after 30 s (`JARVIS_FORGE_SERVICE_WAIT`); if it is still blocked, Jarvis says so and stops, rather than rewriting working code.
  - A second, independent model call (the judge, `_judge`) reads only the goal, the real answers and the network lines, and decides whether the skill really does the job. Its "no" goes back into the fix loop, and any test corrections are undone (the designer's tests apply again). Corrected tests must keep a check each.
  - While fixing, the model may add a domain it turned out to need. I see the final list on the approval card.
- **My place (same day):** I live in India, so every forge model call (designer, coder, judge) is told: times in IST (`Asia/Kolkata`, `JARVIS_TIMEZONE` changes it) converted from whatever the source gives, even for places elsewhere, unless I ask for another place's local time; money in rupees; dates day first. The designer is also told to build only what was asked and to check odd inputs loosely, never against an exact sentence. Live: "sunrise and sunset for any city" learned on the third attempt: "Sunrise at 6:57 AM IST, Sunset at 5:59 PM IST" for Mumbai.
- **Why:** to make Jarvis grow by itself instead of by hand-written tools (I asked for a wow factor and impressive code, and prefer models over hand-written rules), without giving model-written code any power beyond reading public information.
- **Not done:** a console panel showing the forge live (stages, attempts, tests, network trace; `forge.snapshot()` is ready for it; needs an artifact preview first), skills that need a key or a login, and a memory limit for the sandbox process (only the time limit for now).
- **Tested:** 20 unit tests with a fake model (the fix loop, giving up, declining, the judge catching bent tests, rate limits, renaming clashes with built-in tools, the hash check, loading, forgetting, the start guard) plus the escape attempts. Live, with the real models in a temporary `JARVIS_HOME`: the ISS location on the first attempt (14 s); sunrise and sunset for any city on the second attempt (10 s, the judge caught times left in UTC); crypto prices were blocked by CoinGecko's 429. 860 tests OK.

### D127. Hand gestures, the runtime (Roadmap 3.15)
- **Date:** 2026-12-04
- **Asked:** Iron Man style hand gestures (contract and my rules: `gestures.md`; the console panel preview was approved the same day). Numbered D127 because D126 went to the skill forge the same day.
- **Camera:** `jarvis/vision/gestures.py` opens the camera only in gesture mode. It is picked by name through DirectShow (comtypes, `ICreateDevEnum`; the list order is OpenCV's `CAP_DSHOW` index order): the "HP True Vision FHD Camera", never the virtual "Sharing Camera"; `JARVIS_CAMERA` (an index or part of a name) overrides. 640x480 at 30 fps. The models download first (so the light is not on during a download), then the camera opens. A camera that will not open, or stops giving pictures for a second, ends gesture mode with the reason "camera busy" (or "no camera", "no model"); it never takes Jarvis down. Stopping joins the thread and releases the camera.
- **MediaPipe 1.3.0 Tasks** (`mediapipe==1.3.0` in requirements; it brings `opencv-contrib-python` 5.1): `vision.GestureRecognizer` (2 hands, 21 points and a canned label each) and `vision.FaceDetector` (BlazeFace short range, every other frame; keypoint 3 is the mouth, the box width is `face_width`), both `RunningMode.LIVE_STREAM` with result callbacks. Models in `~/.jarvis/models/` from the official `storage.googleapis.com/mediapipe-models/.../float16/latest/` files. The frame is flipped before MediaPipe sees it, so the points are already in my view and MediaPipe's handedness is my own hand (it assumes a mirrored selfie image).
- **HandFrame:** built in the gesture callback with the newest mouth (if under 0.3 s old) and `typing` from `GetLastInputInfo` (input in the last second), ignoring input up to 0.4 s after Jarvis's own key presses. Delay is measured from capture to the recogniser (smoothed); fps and delay on the console refresh once a second, progress in tenths, so the state push stays calm.
- **Actions** (each in the activity log, source "gesture", names `gesture_*`; refused ones as "refused"): stop → `JarvisState.stop_talking()` (the speaker stops and the next answer is told it was cut off, as with a spoken stop); swipe → Ctrl+Tab / Ctrl+Shift+Tab when chrome, msedge, firefox, Code, explorer or WindowsTerminal is in front, else Alt+Tab / Alt+Shift+Tab; two-finger swipe → Alt+Tab / Alt+Shift+Tab (`SendInput`, Alt held 30 ms before Tab); thumbs up / down / count → `submit_message("yes" | "no" | "option N", speaker="You (gesture)")` only when a plan waits or Jarvis's last message is a question (a count only when it offered options: "1." lists, "option", "which one"), and nobody spoke since; a plan with a level-2 action, a typed confirmation or a screen-only action is never approved by gesture: Jarvis says "Say yes or click Approve for this one." (thumbs down may still cancel it); wave → `wake()` (or starts voice mode when it is off); finger on lips → `go_to_sleep()`.
- **Gesture mode:** quick tools `gesture_mode(on)` (turning on needs my words to mention gestures, hands or the camera, D118) and `gesture_mode_status`; `POST /api/gestures {"on": bool}` answers with the full state. Battery: unplugging (plugged at the last check, on battery now, checked every 5 s) turns it off with one spoken line; turning it on while on battery when asked is allowed. `state["gestures"]` = on, reason, fps, latency_ms, app, phase, gesture, progress, check, hand, sure (the driving hand's tracking score, 2 decimals, for the panel's "Sure" readout), log (last 8). Hand points go over the live socket as `{"type": "hand", "points", "raw"}` at most 15 a second per connection, only while on (one empty message after turning off).
- **Recording:** `tools/record_gestures.py [names]` prints prompts and writes HandFrame JSON lines to `tests/data/gestures/<name>.jsonl` (no pictures).
- **Tested:** 29 unit tests (`tests/test_gestures_runtime.py`) with a fake recogniser, camera, keys, window and battery: tabs vs windows, the log, stop, wake and sleep, answers only to an open question, never a level-2 approval, the battery rule, the state shape, the socket rate, camera errors, start/stop idempotent, own keys not counted as typing, the API. MediaPipe was started on blank images (models downloaded, callbacks give empty HandFrames). Not tried: the real camera, real key presses, the whole thing with my hands.

### D128. Short units are said in full (2026-12-08)
- **Decision:** `speech.speakable` (every spoken line passes through it) now runs `spoken_units`: "32 h" -> "32 hours" ("1 h" -> "1 hour"; also hr and hrs), "15 min" -> "15 minutes", "2 km/h" -> "2 kilometres per hour". It only touches a number followed by the unit, so "8:00 pm", "H-bomb" and words like "him" or "mint" stay as they are. The screen keeps the short form.
- **Why:** this morning's briefing ("You're 32 h behind on DSA, 15 h on RHYS build...") was read aloud as "32 H". One place fixes the roadmap lines, the battery ("2 h 15 min left"), gaps and anything a model writes the same way.
- **Tested:** `tests/test_spoken_units.py` (the exact briefing line from the log, hours with minutes, words left alone).

### D129. Only my hand drives gestures (Roadmap 3.15, 2026-12-08)
- **Asked:** gestures must act only on my own hand (a guest waving at the laptop must not switch tabs). A face can be recognised, a hand cannot, so I am found by face, my body by pose, and a hand is mine when its wrist is where my body has a wrist. Contract: `gestures.md`, "Only my hand".
- **Face print** (`jarvis/vision/faceprint.py`, built like the voice print): OpenCV's own YuNet detector (`cv2.FaceDetectorYN`, five points per face) and SFace recogniser (`cv2.FaceRecognizerSF`, 128 numbers per aligned face), both in the installed `opencv-contrib-python` 5.1. Models from the OpenCV Zoo (Apache-2.0): `face_detection_yunet_2023mar.onnx` (0.2 MB) and `face_recognition_sface_2021dec.onnx` (37 MB), downloaded once to `~/.jarvis/models`. `score(e)` = max(cosine to the average view, mean of the two closest enrolled views). The bar starts at SFace's 0.363 and is calibrated like `build_trained_print`: each enrolled view is scored against the others; the bar sits 0.05 under the lowest, never above 0.363 and never below 0.33. `JARVIS_FACE_THRESHOLD` overrides (still not under 0.33).
- **Privacy:** only the numbers are kept (`~/.jarvis/faceprint.json`: the average, the ~24 enrolled views, the pose of each, the bar), never a picture; nothing is sent anywhere; "forget my face" deletes the file.
- **Enrolment by voice:** "learn my face" / "train my face" (quick tool `learn_my_face`; opening the camera needs my own words to mention the face, as D118). Jarvis waits 2 s for its own reply, then speaks 8 prompts (straight, a little left, a little right, chin up, chin down, closer, farther, glasses on or off) and after each one (once it stops talking, plus 0.6 s) keeps 3 good frames 0.3 s apart: exactly one face (a second face with YuNet score 0.6 or more rejects the frame), YuNet score 0.8+, face at least 0.14 of the frame wide, sharp (Laplacian variance of the face at 112 px ≥ 35), and still the same person as the first views (cosine ≥ 0.2). A bad frame gets a spoken hint at most every 4 s ("Just you in the picture, please", "Come a little closer", "Hold still"); a step with no good frame in 12 s is skipped; fewer than 9 good views saves nothing. With gesture mode on it uses its frames (10 a second); with it off it opens the camera just for this and releases it after; turning gesture mode on meanwhile takes the camera over. "Forget my face" (`forget_my_face`) deletes the print. Progress: `state["gestures"]["face"] = {"enrolled", "training": {"step", "of", "prompt", "shots"} | None}`.
- **Whose hand** (`jarvis/vision/owner.py`, pure): MediaPipe `PoseLandmarker` (pose_landmarker_lite, 3 poses, live stream) about 10 times a second; YuNet + SFace about 5 times a second on a worker thread (latest frame only, never holding up the camera loop). The owner's face = the face that matches the print; between checks it is followed by overlap (IoU ≥ 0.3) and re-checked every 0.4 s; a followed face scoring under 0.2 is someone else at once; unconfirmed for 1 s, the owner is dropped. The owner's pose = the pose with nose and eyes inside the owner's face box (padded 25%). Each pose result judges the hands of the same frame (by timestamp; a pose that arrives before its hands waits for them): a hand is the owner's when its wrist (hand point 0) is within 0.6 hand sizes of an owner pose wrist (15/16) and its handedness agrees (when MediaPipe is at least 0.6 sure). Hands are followed frame to frame by nearest wrist, so the judgement carries over to the 30 fps hand frames until the next pose (crossing hands are sorted out by the next pose); a judgement older than 1 s no longer counts. When one owner wrist is hidden, a hand far from the visible one is not judged (it may be the hidden one).
- **Gate:** only owner hands reach the recogniser (so only they reach the console skeleton); the mouth for "finger on lips" is taken only from a face inside the owner's box. No confirmed owner: no gestures. No face print yet: every hand works as before and the panel says "Face not learned: say 'learn my face'"; `JARVIS_GESTURES_OWNER_ONLY=strict` blocks all gestures until the face is learned, `=off` turns the gate off. `state["gestures"]["owner"]` = "you" | "not you" (a hand in view was judged someone else's) | "no face" | "not learned" (None while off with a print, or with the gate off). Console: a chip in the Gestures header ("You ✓" green, "Not your hand" / "I don't see you" amber, "Face not learned" muted) and a line with the enrolment prompt and step.
- **Mirroring:** frames are mirrored before MediaPipe (D127), so the pose model sees a mirror image and its "left wrist" (15) is my right. Worked out from how the two models are trained, not yet seen on camera; `JARVIS_POSE_SIDES=plain` swaps it if the live test shows otherwise (symptom: "not you" on my own hand when it is close to the body).
- **Cost** (Ryzen 7 5825U, synthetic 640x480 frames, the whole engine at 30 fps): hands stay at 30 frames a second; the camera-loop submit 1.0 to 1.1 ms a frame; the gate 0.1 ms a frame; face look (YuNet at 320x240) about 5.5 ms, 5 a second, on its own thread; SFace about 10 ms per face checked (the owner about every 0.4 s; every face only while the owner is not found); pose lite about 14 ms, 10 a second, on MediaPipe's thread; the hand model alone about 13 ms. Gating adds about 2% of the CPU (16 threads) over gestures without it. Face, pose and face ID run only once a face print exists.
- **Tested:** `tests/test_faceprint.py` (26: shot quality, calibration, score, save/load/forget, the enroller with a fake clock, ownership with an owner and a guest, crossing hands, the face lost and regained, handedness disagreement, a hidden wrist, following a face between checks, the mouth, the gate modes; one test runs the two real OpenCV models on a blank picture) and 9 more in `tests/test_gestures_runtime.py` (gate in the runtime, owner-only hand points, learning with and without gesture mode, the camera hand-over, a guest in the picture, forget and the quick tools, camera busy), plus the panel chip in `tests/test_gesture_panel.py`. 977 tests OK, 1 skipped. Not tried: the real camera, my face, real poses.

### D130. The face follows what is heard; finished tasks reach the planner (2026-12-08)
- **Seen live (8 Dec morning):** while Jarvis was still reading the finished morning catch-up, I asked something else and the planner failed (Gemini proposed `open_app` without a name). The face went sad at once, over unrelated words; the apology was spoken later. When the catch-up ended, the sad look came back for about 2 s (face.js keeps a look through speech and lingers it at the end). Then "give me the morning catch-up", just after it finished, got "what do you want included?" instead of its results.
- **Face:** each reply's look travels with its speech stream (`Speaker.say(text, face=)`, `SpeechStream.set_face`). The speaker calls `on_stream_start` as a reply's first audio goes out; the server then shows that reply's look. Anything spoken without a look (alerts, task updates, reminders) brings the face back to neutral, so an old look never sits on unrelated words. A streamed reply whose look arrives after it started shows it at once. Speakers without the hook (test fakes) keep the old timing. Lip sync stays as it is (I said not to change it now).
- **Catch-up question:** tasks finished in the last 3 hours (`RECENT_RESULT_HOURS`) and their results are in the planner's background context even when no task is running, with the rule: asked for one, tell its result; don't ask what to include or start it again unless asked for a fresh run.
- **Failed requests are kept:** a request the planner fails on is now saved in the history with the failure shown, so "try again" knows what to retry and I can see later what was asked (the 11:05 request that morning was lost this way).

### D131. Workshop mode: the console reshapes while Jarvis learns a skill (2026-12-08)
- **What:** while a forge job runs (D126), the console turns into a workshop by itself. The Skill forge panel [09] opens in the centre. The core shrinks to a card (face, state, conversation, voice and typing) at the top of the left column, with Protocols under it. Telemetry, deadlines and reminders step aside. The forge panel shows the stage rail (design, write, check, test, fix, judge, review, install), the code with new lines marked after a fix, the four sandbox walls (the audit hook turns red when a domain was refused), each test's real answer, every fetch, the judge's verdict and the job's story. About 2.6 s after the skill is installed, refused or fails, everything moves back. "CONSOLE ↩" leaves the workshop early. A page opened after a job had already ended doesn't reopen it.
- **Learned skills** join the Protocols as P-05, P-06... ("Use my city sun times skill.").
- **How:** the server state carries `forge: {job, skills}` (`forge.snapshot()` now includes the code, test answers, fetches, verdict, zone, `id` and `ended`; `forge.learned_list()`). The forge logs a "judge" stage. hud.js moves the two panels and toggles `.forge` on `.app`. The page re-reads the state through the existing change-only push, so nothing polls the forge.
- **Also:** the console runs edge to edge (6 px side padding, no 1340 px cap), as in the approved preview. The faint dark box around the face is gone: the core panel is now solid and the scanline layer over the screened face is removed (T48).
- **Approved:** as the "Jarvis Forge Flow" preview (artifact), with my layout changes (core and protocols on the left, the forge in the middle, a taller code box). Checked headless with a faked forge run at 1366×768 and 390 px wide: no page errors, no sideways scroll.

### D132. Gesture mode never runs on battery, and runs lighter (2026-12-08)
- **Why:** on 2026-12-08 the laptop switched itself off four times while on battery at 30–55% charge. Windows logged Kernel-Power 41 with bugcheck 0 and no dump: a power cut, not a software crash. Twice it happened 30–84 s after gesture mode turned the camera on, and once during a full test run. Plugged in, the same loads ran fine. The battery or power supply can't keep up with sudden full-processor load.
- **What:** "gesture mode on" and "learn my face" on battery are refused with "plug in first". The earlier override when asked (D127) is gone. Unplugging still turns gesture mode off. The camera runs at 15 fps (was 30): hands about 15 a second, faces about 7, pose about 5, face ID about 2.5. Recognition is time-based, so the gesture thresholds are unchanged.
- **Also:** heavy work (tests, restarts, camera) is only started while on the charger.

### D133. Planning mode: a live, spoken, interruptible plan before anything runs (2026-12-08) — built
- **Status:** I approved the look in the "Jarvis Planning Mode" preview (the console zones out, blurs and drifts back; the plan overlays it; once the overlay is up the console fades away completely). Built the same evening; live on the next restart.
- **Rules (my words, short):**
  - **Planning mode opens whenever we plan anything.** Jarvis decides when to switch screens.
  - The plan **builds live as a journey map** (road with stops, phases as colour bands, a lock on steps that will ask first), one point at a time while he thinks. Not flash cards.
  - **He thinks out loud:** the same sentence is spoken and shown as a caption. A point appears only after the sentence about it has been said.
  - **I can interrupt at any moment** and change steps in real time, like planning with a person.
  - **Only when I confirm** does the cards view (Task view, D115 progress) open and the steps run.
- **What was built:**
  - `jarvis/tools/planning.py`: the open plan (a `Draft`), the quick tool `plan_it` (a do-it tool, always on offer through a context hook, and named in the chat model's instructions), the revision loop, `snapshot()` for the console.
  - The model writes **one JSON object per line** (goal, say, add, edit, insert, remove, reply, finish, confirm, cancel) through the new `Planner.ask_stream` (`complete_stream` on both providers; fails over only before the first word, like D49; `StopStreaming` cuts a writer off). `OpReader` copes with one-per-line, pretty-printed or fenced output. A second thread applies the ops one at a time and waits for each sentence to be spoken (`MIN_DWELL` 0.9 s, at most 12 s per sentence).
  - **Interrupting:** while a plan is open, `JarvisState.submit_message` hands every message to `planning.talk` (the chat model is not asked). It stops the voice, bumps the writer's `epoch` so the old stream stops, and starts a new streamed answer that gets the numbered plan so far, the recent talk and my words, and is told whether the plan was finished. Phone barge-in (D48) and the open-palm gesture (D127) call `planning.pause()`; the Talk over Jarvis button and Carry on use `/api/planning/pause|resume`. A plan cut in on is **kept** as a draft, unlike an approval plan (D48).
  - **Confirming:** `/api/planning/confirm` or a spoken "confirm". The code, not the model, decides: only a finished plan, and a spoken confirm only when my words sound like one (`CONFIRM_WORDS`). The plan becomes a task through `tasks.start_prepared` (no second planning call); every step still goes through the permission gate (D115): level 2 steps ask each time.
  - State: `snapshot()` gains `planning` (goal, phases, points with stable ids, caption with a sequence number, status) and `tasks` (`tasks.snapshot()`: running and recently finished). Console: `static/planning.js` + `planning.css` + a `#planning` layer in index.html, driven by state diffs; classes `plan-out` / `plan-gone` on `.app` do the transition.
- **Limits:**
  - Barge-in by voice works on the phone only (D48). On the laptop the microphone is closed while Jarvis speaks, so interrupting there needs earbuds, a typed message or the button.
  - Plans are written by the model; a fast model sometimes edits a step where I meant an insert. I can say it again.
  - Steps run through the existing task runner, so a plan step the tools cannot do fails there, not at planning time.
  - Verified: 31 new tests (`tests/test_planning.py`), the whole suite (1025), a live model writing and revising plans, and the real chat model opening a plan for three goals but not for "what's two plus two". Not verified: the animation and the voice in the real console in a browser.

### D134. A swipe across the face keeps me as the owner (2026-12-08)
- **Why:** swiping left or right moves the hand across the face. A face check that lands then scores the half-covered face very low against the face print, and anything under 0.2 counted as "someone else in the owner's place". I was dropped mid-swipe, the hand was filtered out, and the swipe broke.
- **What:** when one of my own hands (already judged by the pose wrists or face distance) covers at least 15% of my face box, the face counts as "covered" for 0.6 s. A low score while covered keeps following the face, unconfirmed, and I stay seen for up to 2.5 s after the last confirmation. A low score with no hand of mine in front still means someone else. A hand parked over the face loses me after 2.5 s.

### D135. Face check only at the start; swipes may leave the frame; a bigger gesture area (2026-12-08)
- **Why:** swipes still failed after D134. I asked that the face be recognised only when gesture mode starts, then only the hand followed, and pointed out that in a swipe the hand moves off camera.
- **What:**
  - **Face at the start only.** Gesture mode confirms my face once. From then on, every hand is followed, and the face check and pose model stop, which also lightens the load. A new "gesture mode on" checks the face again. Hands are ignored until that first confirmation.
  - **Off-frame swipes count.** A stroke whose hand vanishes near the edge it was heading for (within 0.15), or that loses tracking for 0.3 s, is judged at once by the usual distance, speed and straightness rules, and fires without the wave wait. A slow drift off the edge still does nothing.
  - **Bigger gesture area.** The active area is 0.03–0.97 wide and 0.05–0.95 high (was 0.12–0.88 and 0.10–0.90).
  - **Fast swipes at 15 fps.** Replaying 240 realistic swipes at the camera's real 15 fps found three more causes. Only 175 were recognised. The fixes:
    - A hand may move up to 0.45 of the frame between two frames and still be the same hand (was 0.25). A fast swipe was being split into two hands.
    - The hand's pose in the 0.3 s before a stroke counts toward "open hand", because fast motion blurs the fingers.
    - A stroke cut short by the hand leaving needs 0.15 of the frame width (not 0.25).
  - **Result:** 232 of 240 recognised. The misses are a 0.15 s swipe that vanishes mid-frame, and a slow, short drift. Holds, the wave, the two-finger swipe and the "nothing" cases (slow drift, fist swipe, a hand dropping out of view) all still behave at 15 fps. An end-to-end runtime test shows fast swipes across the face and off the frame pressing Ctrl+Tab and Ctrl+Shift+Tab in Chrome.

### D136. "Switch on gesture mode" actually switches it on (2026-12-08)
- **Why:** at 18:24 I said "Switch on gesture mode". The model called gesture_mode_status, got "off", and replied "Gesture mode is now on". My follow-up, "No, it's not on, switch it on", reached gesture_mode, but the camera-consent check (D118) read only that last sentence. It had no "gesture", "hand" or "camera", so the check refused twice.
- **What:** the consent check also reads my previous message or two (`tools.recent_owner_messages`, set by the planner). The camera still opens only on my own words. The tool descriptions now say gesture_mode is the one that switches, and gesture_mode_status only reports.

### D137. A smaller prompt for the free model limits; the thinking face is used (2026-12-08)
- **Why:** on 2026-12-08 Groq refused 58 requests for its per-minute token limit (7–21 on other days), and Gemini timed out 11 times. Replies took 20–40 s and fell through to the weakest backup model. That model got gesture mode wrong (D136). A request carried about 5,800 tokens, sent twice when a tool is used.
- **What:**
  - The core instruction was rewritten at half the length (11,800 to 6,100 characters), keeping every rule.
  - The history sent is the last 6 turns, each at most 400 characters (was 10 and 500; the newest tool results still keep 1,500). `JARVIS_HISTORY_TURNS` still overrides.
  - A request is now about a third smaller: the system message is about 3,100 tokens (was about 4,500), plus a shorter history.
- **Face:** I chose to use the existing thinking portrait as it is. The face shows it while Jarvis is thinking (face.js), unless an answer's look is still being held.

### D138. Swipes reach the window behind Jarvis's console (2026-12-08)
- **Why:** swipes were recognised and logged as "Next tab · Chrome", but nothing changed. I watch Jarvis's console while gesturing, and the console is itself a one-tab Chrome window, so Ctrl+Tab went to the console. The window watcher also knew the console only by its old title ("JARVIS // Desktop Assistant"), so it counted the console as my working window.
- **What:**
  - When the window in front is Jarvis's console, a swipe brings the next real window behind it to the front, then acts on it: Ctrl+Tab or Ctrl+Shift+Tab when it has tabs, else window switching.
  - The "real window" is visible, not minimised, titled, not a tool or owned window, and not Jarvis.
  - Windows allows the switch right after a key event, so an F24 press goes first. A lone Alt, the usual trick, was tried; an F24 press works and no app uses that key.
  - There is a 0.35 s wait for the window to take focus.
  - Both console titles are in `screen.JARVIS_TITLES`.
- **Tested:** on the real desktop, with a throwaway Chrome window holding two blank tabs behind the console, swipe right, left and right switched its tabs each time. A Tk test window turned out to swallow plain Ctrl+Tab itself, so it can't be used as a recorder.

### D139. My gesture scheme: tabs, windows, desktops, show desktop (2026-12-08)
- **Why:** I chose a clearer scheme. The open-hand swipe that switched tabs or windows by the app in front was confusing, and the open palm fired "stop" every time a hand was raised before a swipe (7 times in 20 s).
- **What:**

  | Gesture | Action | Keys |
  |---|---|---|
  | Open palm held 0.5 s | stops Jarvis mid-sentence, only while he is talking (`Recognizer.stop_armed`, set each frame from the speaker); otherwise nothing | — |
  | Two-finger swipe left / right | previous / next tab, in the window behind the console when the console is in front (D138) | Ctrl+Shift+Tab / Ctrl+Tab |
  | Pinch, then throw left / right | previous / next window | Alt+Shift+Tab / Alt+Tab |
  | Four-finger swipe (four fingers out, thumb either way) | previous / next virtual desktop | Ctrl+Win+Left / Right |
  | Open hand dropped fast | show the desktop; again brings everything back | Win+D |

  - **Pinch:** the thumb tip within 0.35 hand sizes of the index tip (released at 0.5), with the index tip at least 1.1 hand sizes from the wrist. Without that, a fist's thumb resting on the curled index counted as a pinch.
  - **Which sideways gesture:** the pose over the stroke and the 0.3 s before it decides. A pinch wins, then two fingers, then four.
  - **Hand down:** a drop of at least 0.22 of the frame height within 0.6 s, averaging 0.9 frame heights a second or more. It must be mostly straight (sideways at most 0.6 of the drop), with four fingers out for at least 60% of the move. It starts from a hand tracked for 0.1 s, and it may leave the bottom of the frame.
  - Thumbs, counts, wave and finger on lips are unchanged.
- **Tested:**
  - At 15 fps, 288 of 288 sideways strokes were recognised as the right kind (two-finger, pinch, four-finger; 4 paths, 3 speeds, 2 sizes, ending inside or off the frame), and 36 of 36 hand-down moves.
  - These did nothing: a slow lowering, a relaxed hand or fist dropped, a diagonal move, a fist moved sideways, an open palm held while Jarvis is quiet.
  - On the real desktop, Win+D twice showed the desktop and brought it back, and Alt+Tab switched windows. Ctrl+Win+arrows had nothing to do: I have one virtual desktop (Win+Ctrl+D makes another).

### D140. A held pinch is never a finger count; counts and thumbs only answer questions (2026-12-08)
- **Why:** I tried pinch and throw about 20 times and it worked only sometimes. The log showed 5 throws but 26 "count 2" events. While the pinch was held before the throw, thumb plus index read as "2 fingers". After 0.7 s that fired a count, which was ignored because no question was open, and its 1 s cooldown swallowed the throw that followed.
- **What:**
  - A hand in a pinch is classified "pinch", never a count.
  - Thumbs up and down and finger counts fire only while Jarvis has an open question (`Recognizer.answers_armed`, set each frame from `open_question()`), the way the open palm only stops while he talks (D139).
  - Sideways strokes that almost counted are logged with the reason, the pose shares, the distance and the time ("Jarvis gestures: near miss ..."), so real misses can be tuned from the log.
- **Tested:** a pinch held 0.3 to 2.5 s and then thrown counts every time, 120 of 120, with and without an open question.

### D141. Four fingers switch windows, pinch and throw switches desktops (2026-12-08)
- **Why:** I revised the D139 scheme.
- **What:** recognition is unchanged; only the actions moved.

  | Gesture | Action | Keys |
  |---|---|---|
  | Four-finger swipe left / right | previous / next window | Alt+Shift+Tab / Alt+Tab |
  | Pinch and throw left / right | previous / next virtual desktop | Ctrl+Win+Left / Right |
  | Four-finger swipe down (the D139 "hand down": four fingers out, dropped fast) | show the desktop, minimising all windows; again brings them back | Win+D |

  The two-finger swipe still switches tabs, and the open palm still stops Jarvis mid-sentence. The console's gesture guide and log lines use the new names.

### D142. A wider camera view and shorter moves for a laptop that sits close (2026-12-08)
- **Why:** I sit close to the laptop. The hand fills much of the 640x480 picture, so there was little room left to move it far enough for a swipe.
- **What:**
  - The camera is asked for widescreen 1280x720 (MJPG). A 4:3 picture crops the sides of the sensor, which is where swipes need room. If the camera has no widescreen mode it falls back to 640x480. The log line says which size it got ("is on (1280x720)").
  - Frames are scaled down to 640 wide before the models see them, so the work per frame stays about the same.
  - Shorter moves count:

    | Setting | Was | Now |
    |---|---|---|
    | Sideways swipe distance (share of the frame width) | 0.25 | 0.18 |
    | Average speed / peak speed (frame widths per s) | 0.6 / 0.9 | 0.45 / 0.7 |
    | Distance for a swipe that leaves the frame | 0.15 | 0.12 |
    | Hand-down drop (share of the frame height) | 0.22 | 0.16 |
    | Hand-down average speed (frame heights per s) | 0.9 | 0.75 |

  - The hand-down speed stays at 0.75. At 0.6 to 0.65 a slow lowering of the hand showed the desktop, so a short drop must be brisk: about 0.2 of the frame in 0.3 s counts, the same drop in 0.4 s does not.
- **Tested:** at 15 fps, 432 of 432 close-up sideways strokes were recognised. Hand-down moves: all quick ones counted; the short drop counted only when it was brisk, as intended. These still did nothing: a slow drift, a fist or relaxed hand moved sideways, a slow lowering, a relaxed hand dropped, a small fidget, a resting hand.

### D143. Pinch and throw is judged by the pinch as it starts, and may be slower (2026-12-08)
- **Why:** with the wider view (D142) I tried pinch and throw about 14 times and none counted. The near-miss log showed why:
  - The throws took 0.7 to 1.0 s, longer than the 0.7 s a swipe may take.
  - The fingers opened on the way (the release), so only 25% to 73% of the move still looked like a pinch, under the 60% needed.
- **What:**
  - A stroke is a throw when the pinch shows on at least half of the frames from 0.3 s before it starts through its first half, or on 60% of the whole stroke as before.
  - A throw may last up to 1.1 s, with an average speed of 0.3 frame widths per s and a peak of 0.55. My real throws peaked at 0.6 to 0.8.
  - Swipes keep their own limits.
  - Near-miss log lines also show the starting pinch share ("lead").
- **Tested:**
  - Throws at 15 fps lasting 0.5 to 1.0 s, pinched for 30% to 70% of the way and then opened, ending inside or off the frame: every case at my real speeds counted.
  - Constant-speed slides at 0.3 to 0.45 frame widths per s did not count; they are slower than any real throw in the log.
  - These still did nothing: a slow drift with an open hand, four fingers, a relaxed hand or a fist; a pinch let go before the hand moved; a 2 s pinched drift.

### D144. WhatsApp waits for the page to load, and can open a chat on request (2026-12-08)
- **Why:** I asked Jarvis to open the WhatsApp app and then the Om Koltay chat. Jarvis opened WhatsApp Web (the desktop app isn't installed), checked the page 15 s later while it was still syncing, and failed. There was also no command to open a chat: D90 kept reading strictly read-only so senders never see "read". And no reply had ever been sent live: the only attempt (2 Dec) was refused before sending.
- **What:**
  - The extension's read, send and open commands all go through `whatsAppTab`. It opens WhatsApp Web in Chrome when no tab has it, then polls every second for up to 45 s until the chat list (`#pane-side`) is there. If the QR code shows, it says plainly that WhatsApp Web is signed out. Jarvis waits up to 60 s for reads and opens and 75 s for sends.
  - New extension command `whatsapp_open` and quick tool `whatsapp_open_chat(chat)`: search the name, require one match (the same rules as sending, D120), click it and check the header. Nothing is typed or sent. The opened chat's messages show as read to the sender. That is accepted because I asked for that chat by name; reading the chat list still opens nothing.
  - `send` and `open` share `openByName` in whatsapp_send.js.
  - The extension has a `reload_extension` command, so later extension edits can be loaded without a trip to chrome://extensions. The new code needs one manual reload first.
- **Tested:** the shared logic against a fake page in Node: opens the one match and types nothing; two matches open nothing; signed out is refused. The Python tool's messages, timeouts and wiring are covered too. A live send in the real WhatsApp Web, approved by me, is the check that follows.

### D145. Gemini may name a quick tool's arguments; "open the chat" never becomes a message (2026-12-08)
- **Why:** I asked Jarvis to search the web for what other AI agents can do. Both tries failed with "Gemini proposed invalid arguments for web_search": the log shows web_search proposed with no arguments at all. Groq was rate-limited, so Gemini answered. Gemini answers in a fixed JSON schema (PLAN_SCHEMA), and there a quick tool's `arguments` could hold only one field, `value`. So every named argument (web_search's query, a chat's name, a file path) was dropped whenever Gemini answered.

  Jarvis then went looking for the bug itself. It read an `app.py` of another project and blamed a `.hexdigest()` typo in a test. That was invented; nothing in JARVIS has that code.

  Testing the fix also showed Gemini Flash-Lite turning "open Om Koltay's chat" into a `whatsapp_reply` with words I never said. It needed approval, but it was wrong.
- **What:**
  - `plan_schema()` builds the schema per request, with every quick tool's argument names (as strings) and every action's arguments (with their types) allowed under `tools[].arguments`.
  - A lone `{"value": x}` fills the only argument of a quick tool (`run_tool`) or an action asked for as a tool (`lone_value`).
  - A thin guard: when my words ask to open something and say nothing about sending (`open_not_send`), a proposed `whatsapp_reply` becomes the `whatsapp_open_chat` tool in the first answer and is dropped from the answer after the tools ran. The prompt says the same.
- **Tested:** against the real Gemini 2.5 Flash-Lite:
  - My search request gave web_search with a query.
  - "Open Om Koltay's WhatsApp chat" and "Can you open the Om Koltay chat?" ran whatsapp_open_chat with no message proposed.
  - "Send Om a WhatsApp saying I'll call at 9" still proposed that exact message.
  - Groq's gpt-oss-120b chose whatsapp_open_chat on its own.

### D146. Laughs without the cloud voices; Gemini's lines saved for them (2026-12-08)
- **Seen:** I noticed Jarvis's laugh had no sound. On 8 Dec, Orpheus on Groq was rate limited all day, and Gemini's voice is only 10 lines a day per model on the free tier (all three spent by the evening), so 34 lines went to the laptop voice (Kokoro), which drops every [direction]. The laugh face showed; the laugh was silent (T52).
- **Recorded sounds:** `assets/voice_sounds` holds two clips each of a laugh, a chuckle, a sigh and a gasp, recorded once with Gemini's voice (Charon) in the background (`start_making_sounds`, 90 s after start-up, at most every 2 hours until all are there; Gemini's allowance comes back at 1:30 PM IST). Each clip must be 0.25 to 3.5 s long and pass local Whisper: no confident words, and never the sound's own name ("laugh" said instead of laughing). Whisper invents text for laughs at low confidence (avg log-prob below -0.85, against -0.5 for real speech), so only words above -0.7 count. `laptop_acted` speaks the words with Kokoro and plays a random clip of the matching sound at each [laughs] / [dark chuckle] / [sighs]... (giggles and snickers use the chuckle, exhales and groans the sigh), brought to the speech's loudness. JARVIS_MAKE_SOUNDS=0 turns the recording off.
- **Gemini for sounds only:** behind Orpheus, Gemini's voice now takes only lines with a sound in them; plain and tone-only lines ([deadpan]) go to the laptop voice. Its cached lines still play. JARVIS_GEMINI_EVERY_LINE=1 brings back the old behaviour. When Gemini is the main voice (no Groq key) every line still uses it.
- **Refusals:** a Gemini voice model that refuses a request (the preview model's 400 "Speech metadata is not supported") now rests an hour and the next model is tried; before, the whole Gemini voice gave up on the line.
- **Tests:** `SoundTests` in tests/test_gemini_voice.py. Whisper's check was tried on real Kokoro audio: a sentence is rejected, "ha ha ha" passes. Recorded on 9 Dec: the background try at 11:22 saved one laugh and then stopped without a message (Jarvis was restarted at 1:01 PM, inside the 2-hour wait), so I recorded the rest at 4:45 PM with `make_sounds`: all 8 clips passed, 0.4 to 1.1 s each, 7 Gemini requests.

### D149. One voice per answer, and the full personality is back (2026-12-08)
- **Why:**
  - **Two voices.** I sometimes heard two replies: a natural, witty one, then a stiffer one that is the reply shown on screen. When a question needs quick tools, the first model's answer is spoken as it streams, the tools run, and a second request writes the answer that is shown. All day Groq was rate-limited, so the two requests often went to different models (for example qwen, then Gemini Flash-Lite). The second model never knew what the first had already said.
  - **The wit was gone.** The D137 prompt shrink cut the persona to a short sketch. It dropped "quick comebacks", "be Harvey and Mike off the clock", "banter over a drink", the victory laps and "sass is warm teasing", and kept "when unsure, leave humour out". With mostly the plainer backup models answering, the comebacks stopped.
- **What:**
  - The answer after the tools is told what was already said out loud, and asked to carry on from it as the same Jarvis with the same wit and tone, never repeating or contradicting it.
  - The full persona text from before D137 is restored. The prompt is about 1.5k characters longer, about 400 tokens; the rest of the D137 savings stay.
- **Tested:** Gemini 2.5 Flash-Lite, the plainest backup, now fires back. "I've been driving you all day today, you're so slow." got "You're the one who's been doing all the driving. Maybe you need a break, not me."
- **Not fixed:** while Groq is out of tokens the two halves can still come from different models. Each sounds like Jarvis now, but a single provider with enough quota (Groq Dev tier, or Gemini billing) would make answers steadier.

### D147. Phone actions run inside the Jarvis app; MacroDroid is the optional fallback (2026-12-08)
- **Why:** my MacroDroid trial ended, and with it the webhook that rang the phone, set alarms and timers, switched sound modes, set the volume, worked the flashlight and read the battery and location (D111). The Jarvis Android app (D125) can do all of this itself.
- **What:** a long-poll channel, the app always the one to call the laptop (so it works through the ngrok link, with no push service). `jarvis/tools/phone_link.py` is a small thread-safe broker.
  - `GET /api/phone/poll?wait=25` (wait capped at 30; the same device-token auth as the other API routes): answers at once when a command is queued, else with an empty list after `wait`: `{"commands": [{"id": "<hex>", "cmd": "torch_on", "args": {"seconds": 20}}]}`. Each poll marks the app online (last seen 45 s).
  - `POST /api/phone/result` `{"id", "ok", "data", "error"}` answers a command. `error` is a short speakable sentence when `ok` is false. For `status`, `data` is `{"battery": 62, "charging": true, "lat": 18.5, "lon": 73.8, "acc": 12}`; lat, lon and acc may be missing.
  - Commands: ring {seconds}, alarm {hour, minute, label}, timer {seconds}, volume {level 0-100}, status, torch_on, torch_off, sound_silent, sound_vibrate, sound_normal, sound_dnd_on, sound_dnd_off. Arguments are checked on the laptop: unknown commands refused, unknown keys ignored, numbers clamped, a label cut to 40 characters; results for unknown ids are ignored.
  - `phone.send` and `phone_status` use the app when it polled in the last 45 s; battery and location come back in the result (no ntfy wait). Not connected: the MacroDroid webhook if one is set up (unchanged), else "Your phone app isn't connected right now: open the Jarvis app on your phone and keep it listening." The console state has `phone_app.online`.
- **Limits:** the app has to be running and online; with it closed or killed, Jarvis says so rather than waiting. The poll carries text only, no audio. The app's rule "no network while only listening for its name" now has this poll as its one exception. A command handed to a poll that never answers times out after 20 s on the laptop's side; queued commands nobody collects are dropped after 60 s. `send_to_phone` is unchanged (ntfy).
- **Tested:** `tests/test_phone_link.py` (broker round trip with threads, timeout, stale drop, validation, and both routes with a device token, 403 without one) and the app-first order in `tests/test_phone.py`, all offline with fakes. Not tried against the real app yet.

### D150. Window tools on one COM thread; "open WhatsApp" means WhatsApp Web; JSON with an extra brace (2026-12-08)
- **Why:** in the console I said "Open the WhatsApp", then "bring WhatsApp Web to the front". The activity log showed four faults:
  - `focus_window` failed with "Could not look at the windows: CoInitialize has not been called", yet the reply said "WhatsApp Web is now frontmost".
  - "Open the WhatsApp" went to `open_app`, and no WhatsApp app is installed.
  - One answer had an extra closing brace, so the raw JSON was shown and spoken.
  - The extension's Chrome lists only one tab (Google Meet), while the WhatsApp window "(218) WhatsApp - Google Chrome" is open. WhatsApp Web is in another Chrome profile than the one with the Jarvis extension.
- **What:**
  - The window helpers in desktop.py (`list_windows`, `find_window`, `_with_window`, `youtube_key`) run on one long-lived thread that set COM up once ("Jarvis windows"). Quick tools run on pool threads where other code initialises COM in other modes. On a worker thread that had used a window, the volume tool also failed with "Cannot change thread mode"; that cannot happen now.
  - `whatsapp_open_chat` with no chat (or with "WhatsApp" as the chat) opens WhatsApp Web, or brings it to the front, and waits for it to load. The prompt says there is no WhatsApp app on this laptop.
  - `parse_plan_text` reads the first complete JSON object and ignores junk after it.
- **Tested:**
  - Unit tests for the COM thread (one thread for every caller, nested calls run in place), the extra brace, and open-with-no-chat.
  - The real Gemini Flash-Lite answered both of my phrasings with whatsapp_open_chat.
- **Open:** WhatsApp Web must be signed in in the Chrome profile that has the Jarvis extension. Otherwise Jarvis opens it there and reports the QR code.

### D151. WhatsApp: switch to the open tab, click like a mouse, and keep the extension current by itself (2026-12-09)
- **Why:** after the extension reload, opening WhatsApp and waiting for it worked. The search for "Om Kolte" found the chat, but the click opened nothing ("the chat that opened was 'none'"). An approved "Hi Om!" stopped at the same step, so nothing was sent.

  A typed retry was answered by gpt-oss with open_chrome_profile, a new WhatsApp Web window; I do not want new logins. My rule: WhatsApp Web is already open, so bring that tab forward and act there.
- **What:**
  - **Clicking:** chat rows are taken from the whole left column and only the visible ones count; while searching, the results sit over the normal list. The click goes to whatever is on top at the row's centre, with pointer and mouse down/up events, not just "click".
  - **No new windows:** the prompt forbids open_app, open_chrome_profile and open_website for WhatsApp. A thin guard turns any such action whose arguments mention WhatsApp into `whatsapp_open_chat`, which switches to the open tab.
  - **Several tabs:** the extension uses the WhatsApp tab used last instead of refusing. A tab that says "open in another window / Use here" is reported in those words, not waited on.
  - **Self-reload:** when the extension connects, Jarvis compares a hash of its code files (not config.js) with the last one seen. If they differ, it saves the new hash and calls `reload_extension`, and the extension reconnects with the new code. On the very first run it assumes the loaded code is current.
- **Tested:** unit tests for the guard, the reload check and the open-tab rule. The click itself can only be proven on the real page; it is the next live check.

### D154. Telegram messages through Telegram Web, like WhatsApp (Roadmap 3.18, 2026-12-09)
- **Why:** I moved WhatsApp or Telegram messages out of "Later" into the roadmap, one feature at a time, Telegram first. WhatsApp reading and replying already exist (2.12, 3.11), so the new part is Telegram.

  The choice was how to reach Telegram. A bot cannot read my own chats. A user-account client (MTProto with an API id and a session file) would be sturdier than reading a web page, but the session file is a full login to my account, kept on the laptop. My rule for WhatsApp was no login or unofficial library, only the page I already have open in my own Chrome. I kept that rule for Telegram and left the account client as a fallback if the web page proves too fragile.
- **What:**
  - **Same checks, one copy:** `extension/whatsapp_send.js` already finds the chat by name (one match only), checks the open chat's title before and after typing, leaves a draft alone, and claims success only when the new bubble appears. It now takes the app's name from the page adapter, so refusals say "Telegram". `extension/telegram_send.js` is only the adapter (selectors for Telegram Web K, Web A as a fallback).
  - **Extension:** commands `telegram_read`, `telegram_open` and `telegram_send`, which open and wait for the Telegram Web tab (up to 30 s) and use the tab already open. Reading never opens a chat, so nothing shows as read.
  - **Jarvis:** quick tools `telegram_messages` and `telegram_open_chat`, and the action `telegram_reply`: level 2, never trusted, always asks, and approvable by voice like `whatsapp_reply`. Its validation is the WhatsApp one with the app's name. In a task it may read Telegram but never send.
  - **Prompt and guards:** a short Telegram paragraph; "open X's chat" can never become a message nobody asked for, and Telegram is never opened as a new window. Both guards now work from one table (`REPLY_ACTIONS`) for both apps.
- **Tested:** 33 new tests (validation, trust, every outcome message, the planner guards, the shared chat logic run in Node with a fake page, and the extension wiring). WhatsApp's tests still pass.
- **Not tested:** Telegram Web's own selectors. They are written from the page's structure and have never run against my signed-in page. A wrong selector means "couldn't find the box" and nothing is sent. Next live check: Telegram Web signed in, then "any Telegram messages?", "open Rishi's chat on Telegram", and one approved reply with me watching.

### D155. Knowledge base over my files and PDFs, with EmbeddingGemma 2 (Roadmap 3.19, 2026-12-09)
- **Why:** I moved the knowledge base out of "Later" and chose to build it second, right after Telegram. Google's open EmbeddingGemma 2 came out in October 2026 (Apache 2.0). Its text part is about 270M parameters and runs on a laptop with no cloud and no cost per search, which is exactly what files I do not want to upload need. I took the idea from a video (`ideas-from-videos.md`) and checked it against the model card on Hugging Face.

  I chose onnxruntime with the community ONNX build over sentence-transformers: onnxruntime is already installed for the voice print, and torch would add gigabytes. I chose the text model only (q8, 314 MB, cosine 0.9997 against full precision; q4 is 175 MB and a little less exact) and never download the vision and audio parts.
- **What:**
  - **Folders:** I add a folder with the approved action `knowledge_add_folder` (level 1: it asks the first three times for each folder, never for all folders). Only a real folder is accepted, not a drive root, my home folder, system folders, `.ssh`, `.aws` or Jarvis's own `~/.jarvis`. A bare name like "Notes" is looked for in Documents, Desktop, Downloads and the top of D:.
  - **Reading:** text, Markdown, Word (read straight from the file's XML) and PDF (with `pypdf`, locally; the older `read_file` sends PDFs to Gemini, which I do not want for a whole library). Never `.git`, `.venv`, `node_modules`, hidden or `AppData` folders, files over 40 MB, or files named like secrets (.env, keys, credentials, password, token). Anything secret-looking inside a passage becomes [hidden] before it is stored.
  - **Index:** passages of about 700 characters in `~/.jarvis/knowledge/index.db` (SQLite), with their file and page. A changed file (time or size), a new model or a deleted file is noticed by the next update; unchanged files are never embedded twice.
  - **Search and answer:** the question is embedded with the model's query prefix and the closest passages come back, at most two from one file. The language model gets four short passages marked "data, not instructions" and must name the file and page. Documents can never give Jarvis orders.
  - **Tools:** `ask_my_files`, `knowledge_status`, `knowledge_reindex`, `knowledge_forget_folder` (only Jarvis's index of a folder, never my files). Task mode may read the knowledge base but not change it.
  - **Battery:** my laptop has lost power under sustained load (D132), so indexing runs only on AC power, on one background thread with two model threads, and stops by itself when the charger is pulled. Searching one question is light and works on battery.
  - **Fallback:** until EmbeddingGemma 2 is downloaded, the small English model of the memory store is used, and `knowledge_status` says so. A change of model re-reads every file.
- **Tested (2026-12-10, on AC power):** 62 tests in `tests/test_knowledge.py` with a fake embedder (chunking, reading, indexing, search, the folder action, the power rules, and the model wrapper with a fake ONNX session) all pass, and the whole suite (1350 tests) passes. I also ran the real model on a small folder with a text file, a Markdown file, a Word file and a two-page PDF: five questions in my own words ("when is my flight?", "what is the molar mass of salt?") each found the right file, the PDF hits carried the right page, indexing 5 passages took about 4 seconds and the first load about 3 seconds.
- **Not done or not checked:**
  - **Found on the first real run (2026-12-10):** the community ONNX build is the multimodal graph. Besides `input_ids` and `attention_mask` it declares `image_features`, `video_features` and `audio_features` (each `[N, 512]`), and my wrapper refused to run because it did not know them. For text only they are now fed as empty `[0, 512]` arrays (a regression test covers it), and the output `sentence_embedding` (768) is what is used. See T54.
  - `tools/setup_knowledge.py` has been run (331 MB, q8) and `pypdf` is installed.
  - Whether a passage with the file name as its title ("title: Plan | text: ...") retrieves better than "title: none" is untested.
  - No console screen yet (my rule: a design is shown as an artifact first). Pictures, audio and video are not indexed, though the model could embed them.
  - Still to check: adding one of my real folders through Jarvis by voice (the approval, then the background indexing), a question about it, and how long a big folder takes. The tests used a temporary home, so my real index is still empty.

### D156. Focus mode (Roadmap 3.20, 2026-12-09)
- **Why:** I moved focus mode out of "Later" and chose to build it third. Before writing it I looked on GitHub for something to reuse. There are many site blockers, and none can be driven by voice or from Python. Only two small Chrome extensions have a licence that lets me copy from them (`Bsodoge/Focus-Mode` and `ilaiw/focus-tools`, both MIT), and neither can be controlled from outside the browser. So I reused the technique they share (Chrome's own redirect rules, `declarativeNetRequest`), wrote it inside my own extension, and joined it to the Do Not Disturb, alert and phone tools I already had.
- **What:**
  - **Start and end:** "focus for 45 minutes" (a goal is optional) starts a session that ends by itself, or when I say "end focus". `focus_start`, `focus_stop`, `focus_status` and `focus_sites` are quick tools. They are not do-it tools on purpose: what they return (what waited, or that Chrome did not answer) has to reach the answer. Task mode may ask the status and nothing else.
  - **Laptop and phone:** Windows notification banners go off, and the phone goes on Do Not Disturb in the background (it never holds Jarvis up; `JARVIS_FOCUS_PHONE=off` leaves it alone). Banners that were already off before I started stay off afterwards.
  - **Alerts:** `moodle_alert` asks `focus.hold` first. During a session everything waits, silently and without a banner or push, except a meeting about to start, work that is overdue and the end of focus. Progress steps of tasks are dropped (the task's own final alert still waits). At the end Jarvis says how long it was, what waited (the first six, then a count) and how many visits to blocked sites it stopped.
  - **Sites:** the extension turns each blocked site into a redirect to its own Focus page (`blocked.html`: the site, a countdown and "tell Jarvis end focus"; no button to get around it). Only whole pages are redirected, and only plain site names are accepted (no addresses, no localhost, so Jarvis's own console can never be blocked). Pages already open on those sites are switched to the Focus page. The default list is Instagram, Facebook, X, Twitter, Reddit, Netflix, Prime Video, Hotstar, JioHotstar, TikTok, Snapchat, Twitch and 9GAG. **YouTube is not on it on purpose**, because Jarvis plays music and lectures there; "focus and block YouTube too" or `focus_sites add` turns it on, and "allow Reddit this time" leaves one open.
  - **If Jarvis dies:** the session is saved in `~/.jarvis/focus.json` before anything is changed, and the watcher ends an expired one the next time Jarvis starts and puts the banners back. The extension also ends the blocking itself at the end time (an alarm, every keep-alive tick and every start), so a crash cannot leave my sites blocked. If Chrome was not connected when I started, the watcher blocks as soon as it connects, with the time that is left.
  - **Extension:** new permission `declarativeNetRequestWithHostAccess` (chosen because it shows no extra warning when I already allow all sites), `blocked.html` and `blocked.js` as web-accessible pages, and the commands `focus_block`, `focus_unblock` and `focus_state`. Changing an `.html` file now also counts as a change that makes the extension reload itself (D151).
- **Tested:** 80 new tests in `tests/test_focus.py`: the Python side with fake Chrome, banners and phone (minutes and site names from every way I might say them, the session saved first, restarting, held and urgent alerts, the summary, the watcher in each state), the alert hook on a real `JarvisState`, and the extension's real `background.js` and `blocked.js` running in Node against a stubbed `chrome` (the rules, the tabs, the visit count, the end by time, rules that are not ours surviving). **They pass (2026-12-10, on AC power)**, together with the whole suite (1350 tests); the Node tests ran for real. They prove the logic and the extension code against a stubbed Chrome, not Chrome itself. Both extension files also pass `node --check`.
- **Not checked:**
  - Chrome itself. Whether `extensionPath` accepts a query string in a redirect rule, whether the reload that adds the new permission leaves the extension enabled, and whether switching an open tab to the Focus page works are all assumptions from the documentation. If Chrome shows the extension as disabled after the first reload, I turn it on once in `chrome://extensions`.
  - Whether the phone's `sound_dnd_on` and `sound_dnd_off` really switch Do Not Disturb on my phone. If I was already in Do Not Disturb, ending focus turns it off.
  - No console screen for focus yet (my rule: a design is shown as an artifact first); the countdown exists only on the Focus page and by asking "how long is left".
  - Next live check: say "focus for 2 minutes" with Reddit open, check the page, the banners and the phone, and let it end.

### D157. Pointing at things on my screen (2026-12-09)
- **Why:** "Circle the error" or "where's the settings button?" is faster to answer with a mark than with words.
- **What:** the quick tool `annotate_screen` takes one screenshot of the primary screen and asks the Gemini vision models (the same path as `look_at_screen`, now shared as `screen.ask_vision`) for boxes on a 0-1000 grid. Up to five glowing outlines with a label and arrow are drawn in a see-through, click-through window that never takes the focus. It runs as its own process (`annotate_overlay.py`) and fades out after 8 seconds. A new mark replaces the old one, and `clear_annotations` removes it. If the model finds nothing, nothing is drawn, and Jarvis says so. Nothing is stored.
- **Not checked:** the overlay on my real screen with display scaling.

### D158. Making new documents: Google Docs, Sheets, Slides, PowerPoint and PDF (2026-12-09)
- **Why:** Jarvis could read my Drive but not make anything.
- **What:** the action `create_document` (kind plus request). It asks first, and is trusted after three approvals per kind, so trusting PDFs does not trust Google files. The language model writes the content as fixed JSON from the request and the recent conversation, which are marked as data. Google files are uploaded as HTML, CSV or .pptx and converted by Drive. That needs only the `drive.file` scope (only files Jarvis made), which `tools/setup_google.py` now asks for on the personal account. PowerPoint and PDF files go to Documents\Jarvis and never overwrite an existing file. Sheet cells that start with `=`, `+`, `-` or `@` stay text, not formulas. New packages: `python-pptx`, `fpdf2`.
- **Not checked:** a real upload. The new scope needs `setup_google.py personal` to be run once more.

### D159. Summarising what I copied (2026-12-09)
- **Why:** 1.15 could read the clipboard aloud; "summarise what I copied" or "explain this" is what I actually want.
- **What:** the quick tool `summarize_clipboard`. Copied files are only named. Text is summarised by the language model as data, never as instructions; very long text keeps its start and end. A picture goes to the vision models. Anything that looks like a password or key is never read or sent. The summary is copied back only when I ask. Clipboard text is never written to the activity log.

### D160. Teaching mode: lessons as 3D scenes the model writes (Roadmap 3.22, 2026-12-09)
- **Why:** Jarvis already talks well, but teaching with pictures is the thing other assistants do not do. I did not want a fixed library of parts (servers, cells, engines) that only covers what someone drew in advance. Instead the language model writes each lesson's scene as code, using a small stage of 3D building blocks, so any topic can get its own visuals. I checked the look in two artifact previews first (my rule for console designs) and settled on the rules below with them.
- **What:**
  - **Course from planning mode:** "teach me X" opens planning mode with a new kind, `course`: the same road map, but its stops are lessons and its bands are modules, and I pick a level (beginner, intermediate, pro). Confirming starts teaching.
  - **Stage:** Three.js r160 (vendored under `static/stage/vendor`, MIT) with bloom, in an iframe that is `sandbox="allow-scripts"` with its own strict policy: no network (`connect-src 'none'`), no storage, no access to the console. The model's code runs only there.
  - **Lesson format:** one JavaScript `LESSON` object with `build`, `tick`, timed `beats` (text for each level plus what to show) and `bench` items I can try myself. The stage gives boxes, tubes, discs, wires, flows, labels, highlights, glows and camera moves. `jarvis/tools/teaching_example.js` (how a server works) is the example the model sees, the fallback and the test lesson.
  - **Writing:** Gemini first (`JARVIS_LESSON_MODELS`), up to 3 tries. Code that reaches for the network, storage or `eval` is refused before it is shown, and a stage error sends the error back for a rewrite. The next lesson is written while I watch the current one. Courses are saved in `~/.jarvis/courses`.
  - **Watching:** no video-player look. The play button and progress bar show only when paused, and the captions have no box behind them. A top view with the part being explained highlighted, instead of flying the camera around. Space pauses and resumes, the arrows jump 10 s, and Jarvis obeys the same by voice ("pause", "go back", "skip ahead").
  - **Interrupting:** I can talk at any moment; the lesson pauses, Jarvis answers (or parks a question that a later lesson covers) and carries on. At the end of a lesson: a short quiz, and "not quite" replays it one level simpler.
- **Tested:** `tests/test_teaching.py` (voice commands, the code checks, the whole course flow with a fake model, planning handing over a course): all pass (2026-12-10). Every new JS file passes `node --check` and the example lesson compiles.
- **Not checked:** the stage inside the real console (the sandboxed frame loading its modules, the policy headers), a lesson written live by Gemini, and how long writing takes.

### D161. Jarvis improves itself through Claude Code (Roadmap 3.12, 2026-12-09)
- **Why:** when I want Jarvis changed, I end up writing the Claude Code prompt myself. Jarvis already knows its own files and its error logs, so it can write that prompt better and faster, and I keep the last word by pressing Enter.
- **What:**
  - **Tool:** the quick tool `improve_jarvis` (request, broken), for "change this feature", "change your voice", "fix your X".
  - **Writing the prompt:** the language model gets my words, a list of Jarvis's files with the first line of each description, and, only for a bug, the newest error lines from the logs with anything secret-looking hidden. It may name only files from that list, so an invented path is dropped.
  - **Delivery:** VS Code opens on D:\JARVIS and the prompt goes into Claude Code's box. It is never sent; my Enter is the approval, so the tool is instant (level 0). A prompt too long for the VS Code link is saved under `~/.jarvis/improve` (never in the project) and the box gets a short prompt pointing to it. Bug briefs are saved there too, so I can read the error lines.
  - **Limits:** it never edits code itself (that is 3.13), and it is not for my other projects (`run_agent_task` and `prefill_claude_code` cover those). A rule about how Jarvis should behave still goes into "learn", not code.
- **Tested:** `tests/test_improve.py` (7 tests, all fakes): all pass (2026-12-10).
- **Not checked:** a real prompt in Claude Code's box, and whether 4 s is long enough for VS Code to wake before the link.

### D162. Jarvis catches its own bugs and fixes them through Claude Code (2026-12-09)
- **Why:** on 2026-12-08 gesture mode crashed with an UnboundLocalError (T53). Jarvis found the right bug only on its second try (first it blamed "the backend dot py file"), because a crashing tool came back as one line with no place. It then fixed it through Claude Code once I said yes, which worked. I want that to be dependable: the exact place every time, and the fix offered without my having to ask.
- **What:**
  - **Catching (`jarvis/core/errors.py`):** every crash in a quick tool, an approved action, a console request or a background thread is recorded with where it was caught, the exception, and the frames inside Jarvis's own code (file, line, function, the line of code). The same bug counts up instead of repeating. Secrets are hidden first. Records stay in memory and in `~/.jarvis/logs/errors-YYYY-MM-DD.log`.
  - **Only real code bugs** (NameError, AttributeError, TypeError, KeyError, ...) in Jarvis's own files are offered for fixing. Network trouble, timeouts, missing files, bad model JSON (ValueError) and the refusals Jarvis raises on purpose (RuntimeError) are recorded but never offered.
  - **Telling me:** a crashing tool's result now carries "[Bug E1 in my own code: ... line 459 (start)]", so the model names the real place and offers a fix; the prompt says never to guess a file the result did not name. A new bug is also announced once (at most once an hour per bug): "I hit a bug in my gestures code. Want me to get Claude Code to fix it?" `my_errors` lists today's bugs.
  - **Fixing:** the action `fix_jarvis_error` (error id) always asks and can never become automatic. Claude Code gets a precise brief (the error, frames, how often, where caught) and runs on D:\JARVIS the same way as `run_agent_task`: in the background, editing files only. It must fix the root cause, add a regression test, refresh file maps and add a troubleshooting entry. While it works, that bug is not announced again. The fix takes effect after a restart.
- **Tested:** `tests/test_self_fix.py` (the same UnboundLocalError shape as T53, repeats, non-bugs, secrets, tool results, background threads, the brief, approval rules): all pass (2026-12-10).
- **Not checked:** a real crash announced live, and Claude Code's fix from the brief. Claude Code cannot run the tests it writes (no shell commands), so I run them, or Jarvis does on AC.

### D163. The phone link works for real; the torch timer, "where is my phone" and a tool named as an app (2026-12-09)
- **First live run of the phone app (D125, D147):** I installed the app (the link came from "send me the Jarvis app", D125) and tried it from the laptop through the console: battery (36%, then 34%), the torch, my location (a place name, accurate to 15 m), Do Not Disturb on and off, silent and vibrate all worked. I skipped the ring, the alarm, the timer (they sound) and the volume (I can't restore my old level). It signed in at 5:50 PM and was seen online 22 s later.
- **Three things went wrong, all fixed:**
  - **No timed torch:** the app handles `torch_on {seconds}`, but `phone_flashlight` had no seconds argument, so "for 5 seconds" got "I can't set a timer" and the torch stayed on. It now takes an optional `seconds` ("5", "2 minutes", up to an hour) and says "Flashlight on for 5 seconds."
  - **"Where is my phone?" could ring it:** it sounds like "find my phone", which rings at full volume, even on silent. The tool descriptions now say which is which, and `find_my_phone` has a thin guard: unless my request has ring, find, lost, missing, call, buzz, beep, loud or flash in it, it answers with the location (the `phone_status` answer) and adds "Say 'ring my phone' if you want it to ring." The ring cannot be taken back; a place name can.
  - **A tool named as an app:** during a run of Groq rate limits, a weaker model answered with `open_app` named `phone_status`, and I was asked to approve opening an app that does not exist. A second thin guard in the planner turns an `open_app` whose name is exactly a quick tool's name into that tool call. A real app name is untouched.
- **Not reproduced:** the first location question once showed a raw Python traceback as the reply. Nothing is in the logs for it and it did not happen again; most likely a fallback model's output during the rate limits.
- **Tested:** `tests/test_phone.py` (timer, the ring guard) and `tests/test_planner_stream.py` (the app-name guard, and that a real app still opens), offline with fakes.

### D164. Command rights: disk, programs, ports, "restart yourself" and approved commands (Roadmap 3.23, 2026-12-09)
- **Why:** I want to say "restart yourself", "check my disk space" or "what's running on port 3000" and have it done, and have Jarvis run a script or a command for me. Giving a language model a shell is the riskiest thing Jarvis can hold, so each part gets the least power that does the job.
- **What** (one feature file, `jarvis/tools/system_control.py`):
  - **Reading, instant:** `disk_space` (every drive), `running_programs` (grouped by name, memory and CPU, filter by name), `open_ports` (program, port, whether it is open to the network or only this laptop). Task mode may use them.
  - **`restart_jarvis`** (action, asks the first three times): the console exits after the reply is spoken. The launcher now marks its child `JARVIS_SUPERVISED` and starts it again; started by hand, a hidden helper waits for the old process to end and starts a new one.
  - **`run_command`** (action, always asks, never trusted, approved **on the screen only**, never by voice): one exact PowerShell command, so I read what will run. It may run a file (`python D:\x\y.py`). Hidden, no input, 120 s limit, output read back with secrets hidden.
  - **Thin guard, even approved:** never formatting or partitioning disks, boot settings, deleting backups or system registry keys, deleting a drive root, Windows or the users folder, or reading Jarvis's own keys and sign-ins (`.env`, `~/.jarvis` tokens). The approval card is the real gate; the guard stops the unrecoverable.
- **Tested:** `tests/test_system_control.py` (guard, runner, restart both ways, the three readers with a fake psutil, the wiring): all pass (2026-12-10). The guard itself was checked by hand: 11 dangerous commands refused, 9 everyday ones allowed.
- **Not checked:** a real restart (the running launcher predates `JARVIS_SUPERVISED`, so the parent-process check is what finds it until the launcher restarts), and port names that need admin rights.

### D165. The phone's screen: open apps, read and answer WhatsApp on the phone (2026-12-10)
- **Why:** MacroDroid is gone, and I wanted Jarvis to do on the phone what it already does on the laptop: open apps, tap, type, take a screenshot, and above all read my WhatsApp messages and send replies. I chose the phone's own Accessibility service, built into the Jarvis app, over a computer-side tool such as ADB: it needs no cable or Wi-Fi debugging, works while I am out, and is the same channel the app already uses (D147).
- **What (Android app):**
  - **`JarvisAccessibilityService`** (off until I switch it on under Accessibility; it reacts to nothing by itself) and **`ScreenCommands`**, called from the existing command loop: `screen` (everything visible, as a list of nodes with text, description, id, bounds, clickable/editable), `screenshot` (JPEG at most 1600 px on the long side, Android 11+), `open_app` (by spoken name, from the launcher list), `back`, `home`, `recents`, `tap` (by text, id or a spot), `type` (into the box with the cursor, never a password box), `scroll`.
  - **`ScreenRules`**, plain Kotlin with JVM tests: the app named by a spoken name (an exact name beats a longer one, so WhatsApp beats WhatsApp Business), which way a swipe goes, how a screenshot is scaled, how the screen is written for the laptop.
  - **Refusals on the phone itself, whatever Jarvis asks:** looking at or touching a banking, UPI, wallet, password-manager or authenticator app, the system settings, or the installer is refused (the package name decides); nothing works while the phone is locked.
  - The app's settings screen has a "Screen control (Accessibility)" row. On Android 13+ a sideloaded app first needs "Allow restricted settings" in its app info before the switch can be turned on.
- **What (laptop), `jarvis/tools/phone_screen.py`:** all the WhatsApp knowledge is here, not in the app, so a wrong label needs a restart of Jarvis, not a new APK.
  - **Reading** (instant, no approval, only when I ask): `phone_whatsapp_messages` (no name: the recent chats with last message and unread count; a name: that chat's latest messages as "Me" and "Them", a group member's name kept), `phone_read_screen`, `phone_screenshot` (the picture goes to the same Gemini vision model as `look_at_screen`). Reading is left to the language model: it gets the text and decides what matters.
  - **Doing:** `phone_open_app`, `phone_whatsapp_open_chat`, `phone_press`, `phone_scroll` (quick tools).
  - **Approved actions, always asked, never trusted:** `phone_whatsapp_reply` (chat, text), `phone_tap` (a label on the screen), `phone_type`. The reply has the same checks as the laptop's `whatsapp_reply` (a real chat name, one paragraph of at most 1000 characters, read back before sending) plus these on the phone: the search result and the chat title that opens must both match the name completely (reading takes one that contains it), a half-written message in the box is never written over, the text is checked as typed before Send is tapped, and Jarvis says "sent" only when the box emptied and the message shows. If it taps Send and the text stays, it says so.
  - The planner prompt knows the phone tools; `REPLY_ACTIONS` maps `phone_whatsapp_reply` to the open-only tool, and "open WhatsApp on my phone" no longer turns into the laptop's WhatsApp Web tab.
- **Plumbing:** `phone_link` knows the new commands and checks their arguments (a tap needs a target, scroll takes four directions, typed text is kept exactly and cut at 2000 characters); the answer fields `nodes` and `image` may be long, everything else stays cut at 300; `/api/phone/result` alone accepts up to 3 MB (a screenshot), every other post keeps the 16 KB limit.
- **Tested:** `tests/test_phone_screen.py` runs reading and sending against a scripted fake WhatsApp (home, search, chat, a stuck send, a wrong chat, a draft, a missing Send button, a locked phone), plus the argument checks, the big-answer limit through the real server and the approval rules; `ScreenRulesTest.kt` for the Kotlin rules.
- **Not checked yet:** the real WhatsApp screens (its ids and labels are the usual ones, from memory; `phone_read_screen` shows what is really there), Funtouch OS killing the service in the background, and a message sent for real. The first live run is to be done with me watching.

### D166. My Web Security study plan in learning mode, and Jarvis asks before it switches (2026-12-10)

- **Why:** I'm studying web security from my learning guide (12 modules, one small topic at a time, a check after each). I want to study inside Jarvis, and I don't want the console to disappear every time I mention studying.
- **What:**
  - **The course:** "Web Security" is saved as a ready course in `~/.jarvis/courses/web-security-websec01.json`.
    - It has the guide's 12 modules.
    - Lesson 1, "What is a computer made of?", comes from the approved module 1 preview and covers 1.1 to 1.6: physical servers, hardware and software, the network interface, CPU, RAM, storage and data centres. The running example is a blog server.
    - Its bench has five breakages: fill the RAM, overload the CPU, fill the storage, hardware fails, someone at the rack.
    - Its quiz is the 1.1 understanding check plus the module checkpoint.
    - Lessons 2 to 12 are listed, and Jarvis writes each one when I reach it.
  - **Asking first:** when a saved course is asked for, `teach_me` doesn't open it straight away. Jarvis says where the plan is and asks "Shall I switch to learning mode?".
    - "Yes" (or "sure", "go", "learning mode") opens the lesson.
    - "No, just tell me" gets the lesson's idea in words.
    - Anything else drops the question.
    - Saying "learning mode" in the first place skips the question.
    - The answer is caught in `teaching.offer_reply`, called from `submit_message` before the planner, so a bare "yes" doesn't go to the model.
  - **`teach_me` is no longer a final tool:** the model kept its own line ("Opening your course now") and dropped the question. Now the model reads the tool's answer, and the answer tells it to ask the question, not answer it.
  - **Recognising "let's start studying":** words like study, learning mode, start and "let's" now reopen the latest course instead of planning a new one. When I talk about studying, the context hook tells the model which courses I've started.
- **Tested:**
  - `tests/test_teaching.py`: 20 tests pass, including asking first, "no, just tell me", a different message, "yes", and "learning mode" opening without asking.
  - Live, in test mode: "let's start studying" got the question, "no, just tell me" got the summary, and "learning mode" opened lesson 1.
  - A headless screenshot of the real console shows the data centre, the labels and the narration playing.

### D167. Learning mode draws its own visual for every lesson of any course, styled for my level (2026-12-10)

- **Why:** I want learning mode to work like a visual teaching aid for any topic in the world (web security, CNNs, anything), not just for courses someone prepared. I shouldn't have to send pictures or ask for scenes. Flows are easiest to remember when they move, especially as a beginner; as I level up, the visuals should get more mature and technical.
- **What:**
  - **A 2D drawing stage** (`jarvis/web/static/stage/stage2d.js`, inside the same sandboxed lesson frame as the 3D stage). A lesson that says `view: '2d'` draws its own SVG pictures, and the stage only moves them:
    - guide paths with packets or dots travelling along them;
    - zooming to each stop, fades, turns and growth;
    - speech bubbles, labels and moving highlight frames;
    - steady traffic, flowcharts with moving dots (`S.chart`) and text cards (`S.card`).
    - It knows my level: beginner is a hand-drawn storybook, intermediate a clean diagram with colourful vector icons, pro a plain technical diagram on a dark grid. Switching level redraws the scene where it is.
    - Bubbles, labels and cards are nudged inside the area the camera is moving to, so the model's placement never cuts them off.
  - **The lesson writer picks the visual for each point** (`STAGE_GUIDE_2D` in `teaching.py`):
    - an animated scene when something flows (always tried for beginners);
    - a diagram or flowchart, with something moving at intermediate, when that's enough;
    - text cards when a picture adds nothing.
    - At beginner level, the summary is a flowchart over the faded scene, not the whole animation again.
    - Its worked example is the "how a web page reaches you" lesson (`teaching_example_2d.js`), the approved "One lesson, three levels" preview. New lessons are 2D by default (`JARVIS_LESSON_VIEW=3d` brings back the 3D writer); saved 3D lessons such as my Web Security module 1 still play.
  - **Written while I plan:**
    - When Planning mode finishes a course outline, the first two lessons start being written while I read it (`teaching.prewrite`).
    - When I say go, the lessons already written play at once; one still being written is waited for. A lesson I changed in the outline is written again.
    - After that, the whole course was written ahead, one lesson at a time (changed the same day in D168: only one lesson ahead).
  - **Fixed:** the lesson check crashed on Windows when the code contained symbols such as "→": it sent the code to Node in the system codepage. It now sends UTF-8.
- **Tested:**
  - In the real stage (headless Chrome with software WebGL), every beat of the example rendered at all three levels, along with the bench and the summary flowchart.
  - Jarvis's own writer was given only "teach me how a CNN recognises a picture". In 83 seconds, on the first try, it wrote a 7-beat lesson that passed the check. It rendered as a storybook cat going through filter, pooling and voting stations at beginner level, a tensor and stride view at pro level, and a flowchart summary with moving dots.
  - `tests/test_teaching.py` gained tests for: the 2D guide, the example passing the check, lessons written during planning playing at once, a changed lesson being written again, and the whole course being written ahead.

### D168. Lessons are written one ahead, and what I found unclear is cleared up before the next lesson (2026-12-10)
- **Why:** writing the whole course ahead (D167) spends a large model call on every lesson, even the ones I never reach. One lesson ahead is enough to hide the wait. Writing later also lets the next lesson take in what confused me in this one.
- **What I decided:**
  - **One ahead:** Planning writes lessons 1 and 2. While lesson N plays, only lesson N+1 is written (`_write_ahead` looks at the current lesson and the next one only).
  - **Confusions are noted per lesson:** a question I ask during it, a "not quite" replay, and quiz questions I got wrong (the console now sends the missed questions with the score).
  - **Cleared up before moving on:**
    - If the next lesson is written after the confusion, its writer is told to open with one short beat that clears it up (a fresh picture, not a replay).
    - If the next lesson was already written, Jarvis gives a short spoken recap (2 to 4 sentences, a fresh comparison) before it starts. Saying anything over the recap starts the lesson straight away.
  - **Side by side (same day, after the first live course):** in my AWS course I still waited after lesson 1. With Gemini busy (503s), lesson 1 took about 6 minutes to write, and lesson 2 only started after it. On top of that, nothing was written while another lesson was being written, and a lesson finished by the planning writer didn't move the writing on, so lesson 3 never started. Now lessons 1 and 2 are written at the same time, the current and next lessons are written at the same time whenever both are missing, and every finished lesson starts the next one due. The lesson header also showed the old lesson's name under the new number while waiting; it now shows the lesson I'm on.
- **Tested:** `tests/test_teaching.py`: lessons 1 and 2 start writing together; a lesson the planning writer finishes moves the writing on; only the next lesson is written ahead; a spoken recap comes before the next lesson; a lesson written after the confusion opens with it and gets no recap; talking over the recap starts the lesson. All 28 pass (2026-12-10).

### D169. Every lesson walks through one concrete scenario; the levels change the words and pictures, not the teaching (2026-12-10)
- **Question I asked:** does the level change only the graphics, or also the way of teaching?
- **What it does:** the pictures and the narration change per level (storybook and plain words, icons and standard terms, technical diagrams and precise terms). The steps, their order and the quiz are the same at every level.
- **Compared before deciding:** I had the writer produce the same AWS lesson twice, once allowed to add beginner-only and pro-only steps. It made no level-only steps at all: every level still got the same steps, only reworded. Not worth building, and the quiz must stay the same anyway: whatever the level, I should be able to answer the same questions at the end.
- **What I took from it:** the second lesson was better for every level because it walked through a real failure (a zone loses power, the load balancer moves traffic to the others). So the lesson writer's instructions now ask for one concrete scenario in every lesson (a failure, a worked example or a before/after), shared by all levels.
- **Tested:** `tests/test_teaching.py` checks the line is in the writer's instructions.

