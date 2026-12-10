<!-- FILE MAP (python tools/file_map.py refreshes it)
L19 The vision
L37 First focus
L41 The plan
L57 Roadmap (from 2026-11-26)
  L68 Done so far
  L80 Wave 1: quick wins (high impact, low risk, small effort)
  L100 Wave 2: bigger wins (medium effort, high impact)
  L132 Wave 3: harder or riskier
  L152 Later, maybe
L157 Where I stand (2026-12-01)
L220 Next up
L235 Handy reference
END FILE MAP -->
# Jarvis journey

The features and plan I am following, and where I stand right now. Update the "Where I stand" section every session.

## The vision

The full end product, including the trust rules, is in `vision.md` (since 2026-11-26). The original nine points:

To earn the name Jarvis, it needs these nine things:

1. **Natural voice:** wake word or always listening, fast replies, and you can interrupt it mid-sentence.
2. **Persistent memory:** knows you, your projects and preferences, and what you said last week.
3. **Real actions:** email, calendar, code, files, browser, smart home. It does things instead of talking about them.
4. **Multi-step autonomy:** give it a goal, and it plans, executes and reports back.
5. **Proactivity:** it speaks up on its own ("your 3pm moved", "that build failed"). This is the biggest gap between a chatbot and a Jarvis.
6. **Context awareness:** sees the screen, hears the room, knows what you are working on now.
7. **One brain everywhere:** phone, laptop and home share the same memory and context.
8. **Personality and judgment:** consistent voice with dry wit, and it pushes back on bad plans.
9. **Trust controls:** asks before risky actions (money, deleting things) and keeps data private.

A voice chatbot with memory is a good v1. It only becomes a Jarvis once it has proactivity and autonomous action.

## First focus

Voice and intelligence first, then coding: tell Jarvis what you are building and what resources you have, and it comes back with an action plan, then opens VS Code and Claude Code and puts the prompt in for you.

## The plan

The first plan (2026-11-23), kept for history. The roadmap below replaces it from 2026-11-26.

| # | Step | Status |
|---|------|--------|
| 1 | Wake-word voice loop with interruption (`bot.py`) | Wake phrases, three-minute check-in/sleep, and male Kokoro voice implemented; needs a real mic/speaker test. |
| 2 | Laptop tools: list/open a project, drop a prompt into Claude Code (`laptop_tools.py`) | Written. Not yet run on this laptop. |
| 3 | Browser tools: web search, YouTube, open site, read page (`web_tools.py`) | Written. Not yet run on this laptop. |
| 3a | Jarvis web console with Gemini planning, spoken replies, hands-free voice mode, and guarded actions | Implemented; live UI/Gemini plan/cancel verified. Microphone crash fixed (T11); spoken replies and continuous voice mode added (T12) and awaiting a live test. No talking over Jarvis yet. |
| 4 | Wire the tools into the voice bot with Gemini tool-calling | Not started |
| 5 | Coding planner: goal and resources, then clarifying questions, then a structured plan. Speak a 20-second summary and show the full plan on screen. | Partial: action plans are shown in the web console; goal/resource intake and spoken summary remain. |
| 6 | Smart browsing: `browse(goal)` lets the model drive a browser | Partial: approved YouTube/web search and browser actions are wired; autonomous browse loops remain. |
| 7 | Real signed-in Chrome, only if the separate browser is not enough | Profile launch available; attached automation of signed-in Chrome remains deferred. |
| 8 | Vision items 2, 4, 5, 6, 7, 8, 9: memory, autonomy, proactivity, screen awareness, multi-device, personality, trust controls | Later |

## Roadmap (from 2026-11-26)

The end product is in `vision.md`. Each task below is scored, and I work wave by wave: high impact first, then
low risk, then low effort. Tick a task here when it is done, and record any choices in `decisions.md`.

**Scores**
- **Effort:** S is a day or less, M is 1 to 3 days, L is more than 3 days of focused work.
- **Risk:** what could go wrong if it misbehaves. L is harmless, M is privacy or annoyance, H means it can lose data
  or act for you outside the laptop.
- **Impact:** H means you would use it every day.

### Done so far
- [x] Wake by name; sleep and wake judged by a model; the page starts listening by itself
- [x] Voice print: only your voice is heard, the series in the background is ignored, only you can interrupt
- [x] Whisper large-v3 transcription (Groq) with a local backup
- [x] Expressive voice (Orpheus troy) with model-chosen emotion, a quick first word, and correct names
- [x] Human turn-taking: holds unfinished sentences, says "go ahead", murmurs "mm-hmm", accepts interruptions
- [x] Open apps; open projects in VS Code; open Claude Code and write a prompt into it
- [x] Open sites and searches in your own Chrome profile, with follow-ups continuing there
- [x] Jarvis's own browser: search, read results or a page, open a result, play a named song
- [x] Calculator; delete a file (typed confirmation, laptop only)
- [x] Use from the phone (secure link and PIN); plans with approval on screen

### Wave 1: quick wins (high impact, low risk, small effort)

| ID | Task | Small steps | Effort | Risk | Impact | Time | Status |
|---|---|---|---|---|---|---|---|
| 1.1 | Trust levels: instant, trusted after 3, always ask | tag every action with a level; count approvals per action + target in `~/.jarvis/trust.json`; auto-run from the 4th and announce it; "always ask before â€¦" resets; show the trust list on screen | S | M | H | 1 day | Done 2026-11-26 |
| 1.2 | Follow-up offers and short follow-ups | prompt the model to offer the natural next step; keep the last results in context ("the second one", "yes, play it") | S | L | H | 0.5 day | Done 2026-12-01 (D85), live after restart |
| 1.3 | Play a YouTube video in your Chrome | search in Jarvis's browser; take the chosen result's link; open it in your profile so it plays | S | L | H | 0.5 day | Done (checked live) |
| 1.4 | Media and volume by voice | Windows media keys (play/pause, next, previous); volume up, down and mute; level 0 (instant) | S | L | H | 0.5 day | Done (media keys, volume) |
| 1.5 | YouTube controls in your Chrome | rewind or skip 10 s, replay from the start, speed, captions, full screen via YouTube's keyboard shortcuts sent to the YouTube window | S | L | M | 1 day | Done (media controls, D78) |
| 1.6 | Reminders and timers on the laptop | "remind me at 6 to â€¦"; saved so they survive restarts; a Windows notification plus Jarvis saying it when due | M | L | H | 1 day | Done 2026-11-26 |
| 1.7 | Notifications on the phone | push the same reminders to the phone (ntfy app, free; private random topic) | S | L | H | 0.5 day | Done 2026-11-26 |
| 1.8 | Memory v1 | "remember that â€¦" stored on the laptop and given to the model every turn; "what do you know about me", "forget that" | M | M | H | 1 to 2 days | Done 2026-11-26 |
| 1.9 | Activity log | every action with time, what was asked and who approved; "what did you do today?" | S | L | M | 0.5 day | Done 2026-11-26 |
| 1.10 | Start with Windows | start-up entry and tray icon; restart on crash; no terminal needed | S | L | H | 0.5 to 1 day | Done 2026-11-26 |
| 1.11 | Quick information | weather, headlines, time zones, conversions (uses the existing search) | S | L | M | 0.5 day | Done 2026-11-26 |
| 1.12 | System status | battery, Wi-Fi, disk space, what is running (read only) | S | L | M | 0.5 day | Done 2026-11-26 |
| 1.13 | Files and folders by name | "open my resume", "open Downloads", recent files | M | L | M | 1 day | Done 2026-11-26 |
| 1.14 | Windows | switch to, minimise, maximise, snap; closing with unsaved work is always ask | M | M | M | 1 day | Done 2026-11-26 |
| 1.15 | Clipboard | "read what I copied", summarise or translate it, copy an answer | S | L | M | 0.5 day | Done 2026-11-26 |

### Wave 2: bigger wins (medium effort, high impact)

On 2026-12-01 I moved 3.4, 3.5, 3.6, 3.7, 3.10 and 3.11 into Wave 2. Build order: 2.6 + 3.4 (one announcer), then 3.6 and 2.9, then 2.8 â†’ 2.7 â†’ 3.5 â†’ 3.10 (one task runner), then 3.11, then 2.10 and 2.11, then 3.7.

| ID | Task | Small steps | Effort | Risk | Impact | Time | Status |
|---|---|---|---|---|---|---|---|
| 2.1 | Screen awareness on request | screenshot only when asked; vision model; "what am I looking at", "explain this error" | M | M | H | 1 to 2 days | Done, checked live 2026-12-01 (reads text word for word, D95 to D97) |
| 2.2 | Screen context for "this" and "here" | active window title always; screenshot when a request points at the screen | M | M | H | 1 to 2 days | Done 2026-12-01 (D88), checked live |
| 2.3 | Full control of your Chrome | small Jarvis Chrome extension: read the page, scroll, click, choose results, tabs; YouTube player (seek to 2:30, replay, speed) | L | M | H | 3 to 4 days | Done, checked live 2026-12-01 (scroll, tabs, WhatsApp) |
| 2.4 | Gmail and Drive, read only | set up the gws CLI; inbox summary; "any email from X?"; search Drive; summarise a doc | M | M | H | 2 days | Done 2026-12-01, two accounts, checked live (D89, D91) |
| 2.5 | Calendar, read only | today's agenda; next meeting; free slots | S | L | H | 1 day | Done 2026-12-01, two accounts, checked live (D89, D91) |
| 2.6 | Morning briefing | agenda, important mail, reminders and weather, spoken and on the phone | M | L | H | 1 day | Done 2026-12-01 (D99) |
| 2.7 | Hand tasks to AI agents | write the prompt (level 1); run it after approval (level 2); report when done, with a summary | M | M | H | 2 days | Done 2026-12-01 (D107), approved by voice |
| 2.8 | Coding status | git status and diff in plain words; run tests and report; explain an error | M | M | M | 1 to 2 days | Done 2026-12-01 (D106) |
| 2.9 | Notes and to-dos | voice notes; a to-do list with priorities; read back; on the phone too | M | L | M | 1 day | Done 2026-12-01 (D101) |
| 2.10 | Hindi and Hinglish | understand mixed speech; reply in Hindi when asked | M | L | M | 1 to 2 days | Started 2026-12-02 (D117): Hindi heard, Hinglish replies in Latin letters; Hindi voice to do |
| 2.11 | Emotional voice without a daily cap | test Chatterbox Nano on the laptop, or Azure free tier with Ryan; keep troy where possible | M | L | M | 1 to 2 days | Done 2026-12-02 (D119): Orpheus troy → Gemini TTS (Charon, 3.8 Flash TTS, directions as style) → Kokoro |
| 2.12 | WhatsApp, read only (D86) | incoming messages from WhatsApp Desktop's Windows notifications; the open chat in WhatsApp Web through the extension; "any messages from X?", "read my unread" | M | M | H | 1 to 2 days | Done 2026-12-01, checked live (D90) |
| 2.13 | College deadlines (Moodle) | Moodle calendar and app login; "what's due?" with submitted / overdue; daily alerts: new assignment, 36 h reminder, overdue (D92, D93) | M | M | H | 1 day | Done 2026-12-01, checked live |
| 2.14 | Phone actions (D111) | find my phone (rings on silent and locked), alarms and timers, silent / vibrate / DND, volume, flashlight, battery and location, send links, notes and the clipboard to the phone; MacroDroid webhook + ntfy reply topic | M | L | H | 1 day | Built 2026-12-01; I set up MacroDroid (phone-setup.md) |
| 2.15 | Voice training (D112) | 20 lines read normal, loud, soft, fast, tired and in Hinglish; every clip kept and matched by its nearest clips; the bar measured from my clips and the voices turned away; raw audio kept for a better model later | M | M | H | half a day | Built 2026-12-01; I do the training (REDO VOICE) |
| 2.16 | Roadmap coach (D123) | my daily study schedule and route to June 2027 (from my claude.ai page): morning plan to the phone, a nudge at each block, the evening review, backlog and projected finish, strict about misses; the schedule in a "Roadmap" Google Calendar with ✓ / ✗ marks | M | M | H | 1 day | Built 2026-12-03, tested with fakes; only ticked blocks count and Lease module 45 h in December (D124); I grant calendar write and run the setup |
| 3.4 | Proactivity | speaks up on its own: due reminders, meeting soon, failed build, important mail; quiet hours; "not now" | L | M | H | 3 to 5 days | Done 2026-12-01 (D99, D106): briefing, meetings, important mail, Moodle, test results and failed builds |
| 3.5 | Coding planner | goal â†’ questions â†’ plan â†’ agents step by step â†’ report (vision item 4) | L | H | H | 1 week | Done 2026-12-01 (D113), not yet tried live |
| 3.6 | Everyday system settings | brightness, Do Not Disturb, Wi-Fi, Bluetooth (level 1); deeper settings always ask | M | M | M | 2 days | Done 2026-12-01 (D100): brightness, Do Not Disturb, Bluetooth, Wi-Fi, lock |
| 3.7 | One brain everywhere | phone app with the same memory, context and push; "send this to my phone" | L | M | H | 1 to 2 weeks | Done 2026-12-02 (D122): same server on phone and laptop; the changing ngrok link starts and reaches the phone by itself |
| 3.10 | Task mode (design from Gemini Tasks, D82) | skills as markdown files; task runner with plan, progress and cancel; permission gate and "your turn" hand-off; browser computer use in Jarvis's own profile; schedules, then event triggers. See `gemini-tasks-design.md` | L | H | H | 2 to 3 weeks | a, b, c, e built 2026-12-01 (D115); d built 2026-12-02 (D121), off until the Gemini key has billing (T44) |
| 3.11 | WhatsApp replies (D86) | draft by voice; read it back and show it; send only after approval, every time; through WhatsApp Web or Desktop, never an unofficial library | M | H | H | 1 to 2 days | Built 2026-12-02, tested with fakes; live check by me pending (D120) |
| 3.14 | Android app: hands-free Hey Jarvis on the phone (D125) | a native app listens for "Hey Jarvis" on the phone (openWakeWord, on-device), then talks to Jarvis over the live socket; long-lived device sign-in; "Open in app" on the link notification; "send me the Jarvis app". See `android-app.md` | L | M | H | 2 to 3 days | Built 2026-12-04, not yet installed |
| 3.15 | Hand gestures (D127) | camera only in gesture mode; open palm stops, swipes change tabs or windows, thumbs up / down and finger counts answer Jarvis (never a level-2 approval), wave wakes, finger on lips sleeps; hand skeleton on the console; off when unplugged. See `gestures.md` | L | M | M | 2 days | Built 2026-12-04, tested with fakes; only my hand since 2026-12-08 (D129: face print, "learn my face"); I try it live and record traces |
| 3.16 | Skill forge (D126, workshop mode D131) | "learn how to X": Jarvis designs, writes, sandboxes, tests, fixes and judges a new look-up skill, then asks to install it; answers in IST | L | M | H | 1 day | Built 2026-12-04, live since 2026-12-08; learned live in tests: ISS location, sunrise/sunset in IST |

### Wave 3: harder or riskier

| ID | Task | Small steps | Effort | Risk | Impact | Time | Status |
|---|---|---|---|---|---|---|---|
| 3.1 | Email drafts and sending | draft into Gmail Drafts; read the draft aloud; send only after approval, every time | M | H | H | 1 to 2 days | To do |
| 3.2 | Calendar changes | create or move your own events (level 1); invites to others always ask | M | M | M | 1 day | To do |
| 3.3 | Drive and Docs changes | create docs and sheets; organise; sharing always asks | M | H | M | 2 days | To do |
| 3.8 | Computer use | control any app by looking at the screen and clicking or typing | L | H | H | 1 to 2 weeks | To do |
| 3.9 | Web tasks and forms | fill forms and bookings; submitting always asks; never pays on its own | L | H | M | 1 week | To do |
| 3.12 | Jarvis improves itself through Claude Code | "change this feature", "change your voice": Jarvis writes the request as a prompt and opens Claude Code on its own project (D:\JARVIS) with it; I press Enter | M | M | H | 1 day | Built 2026-12-09 (D161); tests pass; live check pending |
| 3.17 | Android control over ADB (added 2026-12-09) | Jarvis works my phone the way it works the laptop: tap, swipe, type, open apps, screenshots and screen mirroring over ADB ("open Instagram on my phone", "reply on my phone"). Goes beyond the Jarvis app's own actions (torch, alarms, find my phone). Needs developer mode and USB debugging on the phone, and a cable or same-Wi-Fi pairing; sending, buying and deleting on the phone always ask | L | H | M | 1 week | To do |
| 3.13 | Jarvis edits its own code | later: direct access to its codebase to fix itself, with tests run and every change shown and approved first | L | H | H | 1 to 2 weeks | To do |
| 3.18 | Telegram messages (moved from "Later", 2026-12-09) | read my unread Telegram messages and a named chat; draft a reply by voice, read it back and show it; send only after approval, every time; through Telegram Web in my own Chrome by the extension, the same way as WhatsApp (3.11), never an unofficial library. WhatsApp itself is already done (2.12, 3.11) | M | H | M | 1 to 2 days | Built 2026-12-09 (D154), tested with fakes; Telegram Web's selectors unchecked, live check by me pending |
| 3.19 | Personal knowledge base (moved from "Later", 2026-12-09; built with EmbeddingGemma 2, D155) | "what did my notes say about X?" over the folders I choose and my PDFs: indexed on the laptop only, answers with the file and page it came from; re-indexes changed files; nothing leaves the laptop except the few passages sent to the model for the answer | L | M | H | 3 to 5 days | Built and tested 2026-12-10 (D155): tests pass and the real model (downloaded) answered five questions over text, Word and PDF files correctly; still to try through Jarvis on my real folders; no console screen yet |
| 3.20 | Focus mode (moved from "Later", 2026-12-09) | "focus for 45 minutes": a timer, quiet hours for Jarvis (only urgent alerts), Do Not Disturb on the laptop and phone, and distracting sites blocked in my own Chrome by the extension; a short summary when it ends | M | M | M | 1 to 2 days | Built and tested 2026-12-10 (D156): 80 tests pass, but only against a stubbed Chrome; Chrome's redirect rules, the extension's reload with the new permission and the phone's Do Not Disturb are unchecked; no console screen |
| 3.21 | Meeting notes (moved from "Later", 2026-12-09) | "take notes on this meeting": only after I say everyone knows, it listens, writes a summary, decisions and action items, and saves them to my notes and the phone; raw audio is deleted afterwards unless I say keep | L | H | M | 3 to 4 days | To do |
| 3.22 | Teaching mode (added 2026-12-09, D160) | "teach me X": a course planned in planning mode, then lessons as 3D scenes the model writes for that topic, spoken by Jarvis at my level; pause, skip and ask questions by voice or keys at any moment; a quiz after each lesson | L | M | H | 1 week | Built 2026-12-09 (D160); tests pass; live check pending |
| 3.23 | Command rights (added 2026-12-09, D164) | disk space, running programs and open ports at once; "restart yourself" (asks the first three times); run a command or a file only after I approve the exact command on screen; disk-wiping commands are never run | M | H | H | 1 day | Built 2026-12-09 (D164) |
| 3.24 | The phone's screen (added 2026-12-10, D165) | open apps on my phone, read what is on its screen, take a screenshot of it, and read my WhatsApp messages there and send replies, through an Accessibility service in the Jarvis app; sending, tapping and typing ask me every time; money, password and settings apps are refused on the phone itself |

### Later, maybe
Smart home; Spotify account control (playlists). WhatsApp or Telegram messages, the personal knowledge base, focus
mode and meeting notes moved to Wave 3 as 3.18 to 3.21 on 2026-12-09, to be built one at a time in that order.
Ideas I have collected but not decided on are in `ideas-from-videos.md`.

## Where I stand (2026-12-01)

- 2026-12-10 (D167): learning mode now draws its own visual for every lesson of any course: animated storybook scenes for beginners, colourful moving diagrams for intermediate, plain technical diagrams for pro, flowcharts and text cards where those are enough. Lessons are written while I read the course outline and then ahead. Tested with a CNN lesson Jarvis wrote by itself.
- 2026-12-10 (D168): lessons are now written only one ahead, to save model calls. Anything I found unclear in a lesson (questions, "not quite", quiz misses) is cleared up before the next one: inside it if it is written later, otherwise in a short spoken recap.
- 2026-12-10 (D169): I checked whether lessons should teach differently per level. A test lesson with level-only steps came out the same at every level, so I kept one lesson with one quiz for all levels, and added one concrete scenario to every lesson instead.
- 2026-12-10 (D166): I started studying web security in Jarvis. My guide's module 1 is a ready lesson (data centre, the server opened up, five things to break, a checkpoint quiz), and "let's start studying" makes Jarvis ask "Shall I switch to learning mode?" before the console steps back.
- 2026-12-10 (D165): the phone's screen (3.24) is written: an Accessibility service in the Jarvis app (open an app, read the screen, tap, type, scroll, screenshot), and on the laptop "check my WhatsApp on my phone" and replies sent from the phone. Sending asks every time and says "sent" only when the message shows. Python tests with a scripted fake WhatsApp pass; the app is built, but nothing has run on the real phone yet.
- 2026-12-09 (D154): Telegram messages (3.18). "Any Telegram messages?", "open Rishi's chat on Telegram" and replies by voice are built on Telegram Web in my own Chrome, with the same checks and the same always-ask rule as WhatsApp. Tested with fakes (the shared chat logic, the wiring and every outcome message); Telegram Web's own selectors have not run against my signed-in page. 3.19 (knowledge base) is next.
- 2026-12-09 (D163): the phone app is installed and connected for the first time; battery, location, torch, Do Not Disturb and sound modes work from the laptop. Fixed: a timed torch, "where is my phone" never rings it, and a tool name proposed as an app opens as the tool. Next: phone screenshots and opening apps (Accessibility Service in the app).
- 2026-12-09 (D156): focus mode (3.20) is written: "focus for 45 minutes" turns the laptop's banners and the phone's sound off, holds Jarvis's alerts except a meeting about to start or work overdue, and blocks distracting sites in my Chrome until it ends, then says what waited. YouTube is not blocked unless I ask. 80 tests pass (2026-12-10) against a stubbed Chrome. Next: try a 2-minute session with Reddit open.
- 2026-12-09 (D155): the knowledge base (3.19) is written: add a folder, and "what did my notes say about X?" answers from my own files and PDFs, naming the file and page, with EmbeddingGemma 2 on the laptop. 62 tests pass and the model is downloaded (2026-12-10). On a small folder of text, Word and PDF files it answered five questions in my own words correctly and named the right page. The first real run found that the ONNX build wants empty image, video and audio inputs (T54); fixed. Still to try: adding one of my real folders by voice.
- 2026-12-08 (D147, T51): MacroDroid's trial ended, so phone actions moved into the Jarvis Android app (torch, battery, location, sound modes, volume, alarms, timers, ring) over a long-poll channel; MacroDroid stays an optional fallback. The app now stays awake 5 minutes instead of 20 s, and the Gemini voice no longer drops to the laptop voice on a 400. Built and unit-tested; I still have to install it and grant the phone permissions, and real-phone behaviour is unverified.
- 2026-12-08 (D130, D132-D139): a day of live testing. The face now changes with what is being spoken, not the background work, and failed requests are kept. The laptop switched itself off four times on battery under heavy load, so gesture mode now refuses to run on battery and the camera runs at 15 fps. Swipes were made to work for real: the face is checked once at the start, swipes may leave the frame, fast hands stay tracked, and a swipe reaches the window behind Jarvis's console. I then chose a new scheme: open palm stops Jarvis mid-sentence, two fingers switch tabs, pinch and throw switches windows, four fingers switch desktops, and a hand drop shows the desktop. "Switch on gesture mode" now really switches it on, the prompt is about a third smaller for Groq's free limits, and the thinking face is in use. 1,036 tests pass.
- 2026-12-08 (D140-D143): pinch and throw now works every time (a held pinch was being read as "2 fingers"). The scheme was revised once more: four fingers switch windows, pinch and throw switches desktops, four fingers down shows the desktop. For a laptop that sits close, the camera now asks for a widescreen picture and shorter, smaller moves count. Pinch and throw is now judged by the pinch as the throw starts, since the fingers open on the release, and may take up to about a second.
- 2026-12-08 (D144): WhatsApp now waits for the page to finish loading instead of giving up, and "open Om's chat" opens the chat by name. The first real reply is to be sent with me watching.
- 2026-12-08 (D145): when Groq ran out and Gemini answered, every tool lost its details (a web search came with no search words), because Gemini's answer format allowed only one unnamed detail. Fixed; and "open X's chat" can no longer turn into a message nobody asked for. Jarvis's own guess at the cause (a "hexdigest" typo) was wrong: it had read another project's file.
- 2026-12-08 (D149): I heard two voices for one answer (a witty one, then a stiff one) and missed the sass. The second half of an answer now knows what the first half said, and the full personality from before the prompt shrink is back.
- 2026-12-08 (D150): "bring WhatsApp to the front" failed on a Windows COM error while the reply claimed success; window tools now run on their own thread, "open WhatsApp" means WhatsApp Web, and a reply with an extra brace is no longer read out as code.
- 2026-12-09 (D151): WhatsApp found "Om Kolte" but its click opened nothing, and one try opened a second WhatsApp login. Jarvis now always switches to the WhatsApp tab already open, clicks the visible result like a mouse, and reloads its own Chrome extension when its files change.
- 2026-12-08 (D133): Planning mode. Give Jarvis a goal that needs several steps ("I want to build a voice agent", "help me get ready for Friday's exam") and the console zones out behind a full-screen road map. He thinks the plan out loud, one stop at a time: each sentence is spoken and shown as a caption, and the next stop appears only after it. You can cut in at any moment (type, Talk over Jarvis, or talk over him on the phone or in earbuds): he stops mid-sentence and changes the plan (drop, add, reword). Nothing runs until you say "confirm" or press Confirm & run; then the Task view shows the steps as cards, and steps that change something still ask first. Not yet tried by me in the live console.
- 2026-12-08 (D146): Jarvis laughs even when the cloud voices are out of quota: recorded laughs, chuckles, sighs and gasps (made once with Gemini's voice, checked by Whisper) play inside the laptop voice, and Gemini's 30 free lines a day are kept for lines with a sound (T52).
- 2026-12-08 (D131): workshop mode. While Jarvis learns a skill, the console reshapes itself: the forge opens in the centre (stage rail, the code as written, sandbox walls, real test answers, every fetch, the judge), the core shrinks into the left column with the protocols, and it all moves back after the install. Learned skills appear as new protocols. The console is now edge to edge, and the dark box around the face is fixed (T48).
- 2026-12-08 (D129): only my hand drives gestures (3.15). "Learn my face" walks me through 8 poses and keeps about 24 face embeddings (numbers, never pictures, only on the laptop; "forget my face" deletes them). In gesture mode my face is found with OpenCV's YuNet + SFace, my body with MediaPipe's pose model, and only hands whose wrist sits at my wrist reach the recogniser; a chip on the console says "You ✓", "Not your hand", "I don't see you" or "Face not learned". Hands stay at 30 fps. Tested with fakes; not yet tried with the camera.
- 2026-12-04 (D127): hand gestures (3.15). "Gesture mode on" (or the console button) opens the laptop camera; MediaPipe 1.3 finds the hands and the mouth, the recogniser turns them into gestures, and Jarvis acts: stop, next / previous tab or window, yes / no / option N to its own question (never a level-2 approval), wake and sleep, all in the activity log. Hand points (no video) go to the console skeleton. Unplugging turns it off. Tested with fakes; not yet tried with the camera.
- 2026-12-04 (D126): the skill forge. "Learn how to X" makes Jarvis design a skill, write its code, check it, test it in a locked-down sandbox (its own process, an audit hook, no secrets, only its own web domains), fix it from the errors and the network trace, have a second model judge the real answers, and then ask to install it. It works at once, with no restart. Learned live: ISS location (first attempt) and sunrise/sunset for any city (second attempt, the judge caught times left in UTC). Next: the Iron Man hand gestures (idea 2) and a forge panel on the console.
- 2026-12-04 (D125): Android app (3.14), server side: `POST /api/login` with a device name gives the app a long-lived token (hashed in ~/.jarvis/devices.json, revoked by "sign out the Jarvis app"); the link notification gets an "Open in app" button; `/api/app/download` and "send me the Jarvis app" (a 30-minute download link); the app's voice page takes over from the laptop's listening and hands it back. Tested with fakes; the app itself is not installed yet.
- 2026-12-03 (D123): roadmap coach (2.16): Jarvis tracks my roadmap itself (done / missed with reasons, backlog in hours, pace, finish vs 31 March, the next decision), pushes the day's plan at wake time, nudges at each block, runs the review after the last block, and is told to be strict. Personal data in ~/.jarvis/roadmap; optional "Roadmap" Google Calendar (calendar.app.created scope only).
- 2026-12-01 (D115): the whole console is now the approved HUD: telemetry, Moodle deadlines and reminders on the left, the face and conversation in the middle, and approvals, a live system log, one-tap protocols and Halt all on the right. Everything shows real data. 704 tests pass; checked in a preview with fake data (desktop, plan waiting, phone). The old console is in assets/console-v1.
- 2026-12-01 (D115): task mode (3.10) a, b, c and e built: skills as markdown (morning catch-up, project check, the coding plan), "do X as a task" runs in the background (3 at once) with status, stop and "also check X", level-2 steps ask through the usual approval, "your turn" waits for "go on", and skills run on schedules. 698 tests pass (22 new, fake model); not tried live. Next: d, browser computer use.
- 2026-12-01 (D114): the console's "J" core is now Jarvis's hologram face. The model picks a look for every answer (laugh or a sassy comeback for jokes, smile, wink, dry wit, flirty, surprised, sad); the mouth moves while Jarvis talks and it blinks while idle. 676 tests pass. Next: a better "thinking" portrait, and the rest of the HUD layout.
- 2026-12-01 (D113): coding planner (3.5) built: "plan a feature for X" â†’ up to 3 questions â†’ a saved step plan â†’ approved (voice OK) â†’ Claude Code runs the steps one by one with progress, stop and status. Unit tests with a fake Claude pass; not yet tried live. Its plan object is the base for task mode (3.10).
- 2026-12-01 (D99 to D103): morning briefing and proactivity, system settings, notes and to-dos, test mode for testing, and a personality that reads the room and learns lessons. Added 3.12 and 3.13 (Jarvis improving itself). Next: 2.8 coding status, 2.7 hand tasks to agents, 3.5 coding planner, 3.10 task mode.
- 2026-12-01 (D92): both Google accounts signed in and read live (mail and calendars). The college uses Moodle, not Classroom: deadlines come from Moodle's calendar link once I add it (`tools/setup_moodle.py`), with the college email as backup (checked live: tasks found, dates missing).
- 2026-12-01 (D91): Google for two accounts (personal and college) with a dedicated Jarvis Google project, and Classroom assignments (due, overdue, turned in). Waiting on me: create the project and connect both accounts (`google-setup.md`). Next: morning briefing (2.6) with a reminder the day before each due date.
- 2026-12-01, Wave 2 started (D88 to D90): screen context (2.2) works live; Gmail, Calendar and Drive read-only (2.4, 2.5) are built and wait for `gws auth login --readonly -s gmail,calendar,drive`; WhatsApp Web read-only (2.12) is built and waits for an extension reload. Next: the morning briefing (2.6).
- 2026-12-01 later (D83 to D86): the voice print now learns my voice on the microphones in use and settles borderline recordings by comparing with voices it has turned away; fillers are rare (no more "Hmm. Right."); follow-up offers and short follow-ups (1.2, which finishes Wave 1's list); WhatsApp placed in the roadmap (read 2.12, reply 3.11). 164 tests in the affected files pass. Live after the next restart.
- 2026-12-01 (D82): task mode designed, not built. Gemini Tasks has no developer access, so I copy its design (task mode, skills, schedules, permission rule, hand-off) and build it on the Gemini computer-use API. It is roadmap 3.10, and the note is `gemini-tasks-design.md`. Steps a to c of it need no computer use. The code is unchanged since 2026-11-27. The launcher restarted Jarvis on 2026-11-30 (10:42 and 19:53) and the Chrome extension connected each time, so D76 to D81 are live; no live results have been written up yet, and the error log has no entries after 2026-11-27.

- 2026-11-25/26 (D53 to D64):
  - *Waking and the voice print.* Jarvis sleeps until called by name; the page starts listening by itself. Sleeping and waking are judged by a language model. The voice print (CAM++) means only my voice is heard, a series in the background is ignored, and only I can interrupt.
  - *Hearing.* Speech is transcribed by Whisper large-v3 on Groq, with a local backup.
  - *Speaking.* The voice is Orpheus "troy" on Groq. The model picks emotional directions itself; I say "the emotions are really good" and love the sass. The free tier is 100 clips a day, then Kokoro takes over. Free alternatives were researched (Chatterbox Nano locally, or Azure F0 with Ryan); I have not chosen yet.
  - *Ongoing.* Jarvis runs in my development sessions with its log watched live.

- On 2026-11-25 (T17 to T19, D50 to D52): Groq is the brain (about 0.4 s per answer with `qwen/qwen3.8-27b`), and I rated response time and transcription "top notch". Chrome profile names now match by closeness, the profile is remembered, and websites like YouTube open in my own signed-in Chrome. Jarvis reads out short results instead of a bare "Done". Follow-ups such as "search for X" now continue in my Chrome (checked live). On the laptop, the console page now uses its own microphone and speaker with Chrome's echo cancellation, so you can talk over Jarvis through the laptop speakers; I haven't tested this yet. Voice fingerprint: the research is done (WeSpeaker CAM++ ONNX with kaldi-native-fbank); the install is waiting for my approval. Three unexplained power cuts happened on 2026-11-24 during heavy test runs, so only the affected tests are run now.
- My design chat on claude.ai produced three files, now in `d:\JARVIS`: `bot.py`, `laptop_tools.py` and `web_tools.py`.
- Their test results (19 checks for `laptop_tools.py`, 50 for `web_tools.py`) were run in the chat's Linux sandbox against stand-in launchers and a mock YouTube. Local unit tests for voice check-in handling and chat commands pass; real VS Code, real YouTube and real Brave or Edge on Windows are still untested.
- Environment is set up: a Python 3.12.9 venv in `D:\JARVIS\.venv` with Pipecat 1.16.0, Playwright and the rest installed from `requirements.txt`. All three modules import. Always run Jarvis with `.venv\Scripts\python.exe`, because the laptop's default Python is 3.14.
- `.env` has `JARVIS_PROJECTS_DIR=D:\` and a `GEMINI_API_KEY`. On 2026-11-23 the voice loop ran end to end: the mic/VAD and Whisper recognized speech, Gemini 2.5 Flash replied, and Kokoro generated speech. The remaining audio question is whether the latest speaker keep-alive fix prevents clipped starts; interruption has not been tested.
- Still missing: a `CLAUDE.md`.
- `chat_interface.py` now launches a loopback-only web console with an animated Jarvis core, voice controls, action plan previews, and approvals. Gemini may propose only registered actions; all proposed actions require a button approval. File deletion is limited to one explicitly requested absolute file path, must be typed exactly into the confirmation field and confirmed with a separate button, and moves the file to the Recycle Bin. Browser-history deletion and arbitrary shell/keyboard execution are not enabled.
- The console can plan app/project/profile launches, Claude Code prompt prefill, YouTube/web searches and playback, page navigation/reading, and safe arithmetic. Long Claude prompts are rejected instead of being written into a project file. Persistent memory, proactive/context-aware features, email/calendar/smart-home providers, and cross-device access remain future work; no account provider or credential access has been configured.
- The loopback UI smoke test submitted a calculator request to Gemini, displayed the structured plan, and cancelled it from the UI; a unit test verified approved arithmetic execution. No desktop app was launched and no file was moved during validation. Focused action/chat/microphone/voice tests pass.
- The live app on port 8765 was confirmed stuck in its `listening` state. Capture used a blocking PyAudio read, so its 10-second no-speech and 60-second hard limits could not run if the read stalled; transcription also appeared as listening. Capture now uses a callback queue and shows a separate local-transcription state. Restart the running app before testing this fix; live microphone behavior remains unverified.
- Late on 2026-11-24 (T16, D46 to D49): files reorganised into a `jarvis` package with `tests` and `docs` folders; the brain now tries several providers (Groq first once `GROQ_API_KEY` is added, then Gemini) because Gemini was down with 503 and 429; you can talk over Jarvis on the phone and it stops about 0.3 s later and hears what you said; the voice is made only one sentence ahead. 225 tests pass. Waiting on: a Groq key from me, and a real-phone test of interrupting.
- Later on 2026-11-24 I asked for human-style conversation (T15, D42 to D45). Jarvis now holds an unfinished sentence and waits for the rest, nudges "I'm listening, go ahead" if you trail off, answers "can I ask you something?" with "go ahead" instantly, ignores murmurs, plays a quiet "mm-hmm" during pauses in long talking (phone only by default), and allows a longer pause mid-story. On real recognition it judged unfinished versus finished correctly 31 of 32 times. Ollama turned out not to be installed and would not be faster on this CPU; it remains an option as an offline fallback because Gemini went fully overloaded (503 on all models) during testing. 203 tests pass.
- On 2026-11-24 evening I confirmed phone voice works, then asked for instant, witty replies with a less robotic voice, earbuds support and call priority (T14, D37 to D41). Time from the end of my sentence to the first sound fell from 6 to 9 s to about 1 s (a filler "Hmm.") with the first real sentence at about 2.4 to 2.7 s, measured with a simulated phone against real models. Done: streaming replies sentence by sentence, Gemini streaming with fallback (lite model first), faster Whisper (`base.en`), a live WebSocket instead of polling, gapless clip playback, a sassy personality, microphone and speaker pickers. Not possible: priority over calls (Android). Not done: a truly human voice (needs a cloud voice service) and sub-second replies (needs a real-time speech service). 156 tests pass.
- On 2026-11-24 the console gained phone voice and PIN-gated remote access (T13, D34 to D36): a phone can be the microphone and speaker through the web page, reached through a tunnel (ngrok, already installed and signed in on the laptop). 89 unit tests pass and a simulated phone completed the whole round trip against real models; a real phone has not been tried yet. The tunnel was started with my approval (until told to stop) and checked through its public address. Remote access is off unless `JARVIS_REMOTE_PIN` is set in `.env`.
- On 2026-11-24 the web console gained spoken replies and hands-free voice mode (T12, D31 to D33). `speech.py` speaks through the local Kokoro voice; the Voice button now toggles a loop of listen, answer aloud, listen again, and reads STOP. Listening pauses while Jarvis speaks and while a plan awaits approval, so talking over Jarvis is not possible there yet. 53 unit tests pass and speech was checked on the real speaker; a live voice conversation in the browser is awaiting me. Recordings with no speech are no longer sent to Whisper.
- On 2026-11-24 the web console's microphone crashed with `AttributeError ... _vad_frames_num_bytes` (T11). Cause: the voice detector was never given its sample rate. Fixed in `microphone.py` with a regression test using the real detector; all 29 tests pass. I must restart `chat_interface.py` and refresh the tab to load it.
- The latest playback fix (200 ms chunks and speaker keep-alive) is still awaiting confirmation from listening to a real reply. There are no saved runtime log files in the project; `troubleshooting.md`, T9 records that the bot emitted normal speech events, but those logs did not establish whether the audio sounded correct.
- `bot.py` now starts asleep, listens locally for "Hey Jarvis" or "Wake up Jarvis," asks about further work after three minutes without activity, and sleeps after a clear "no." The default Kokoro voice is `am_michael`; `JARVIS_VOICE` can override it.

## Next up

From 2026-11-26, see the Roadmap (Wave 1 first). The list below is the older to-do list.

**Tests run (2026-12-10, on AC).** The six new test files (teaching, screen marks/documents/clipboard, knowledge, improve, self-fix, command rights) all pass. The full suite: 1349 of 1350 pass. The one failure is the new "find my phone" test (`test_phone`, the other D163): it passes alone but not after other tests, because earlier tests leave `tools.current_message` set; its setUp should reset it.
Still to check live: the teaching stage in the real console and one lesson; screen marks on my screen; one Drive upload after `setup_google.py personal`; one prompt into Claude Code's box; one bug announced and fixed; a real "restart yourself" and one approved command. Not committed yet.

0. **Voice loop works end to end (2026-11-23).** In the second run Jarvis heard me (voice detection and Whisper), answered through Gemini 2.5 Flash within about a second, and spoke through Kokoro. Problems found on the way: the Gemini 503 (T8) and the voice-detection loudness gate (T7), both fixed. **Open: playback (T9).** Replies were choppy; 200 ms playback chunks fixed the middle and end, and a silence keep-alive (`audio_io.py`) is the attempt to fix the clipped start, awaiting my confirmation. Runtime logs are not saved to the project, so this cannot be confirmed from logs alone.
1. Rotate the old Gemini and Vapi keys in the LHS repo (T5). Still open.
2. Restart `.venv\Scripts\python.exe chat_interface.py`; test the web console, a Gemini reply, automatic microphone stop after a pause, and approved app/Chrome/YouTube/VS Code/Claude/calculator plans. Test file deletion only with a disposable test file and confirm the exact target in the UI.
3. Run `.venv\Scripts\python.exe bot.py` with headphones on. Say "Hey Jarvis," test the three-minute check-in and say "no," then wake it with "Wake up Jarvis." The first run downloads the Whisper and Kokoro models (a few hundred MB).
4. Run `laptop_tools.py list`, then `open`, then `prompt`. Record results.
5. Run `web_tools.py`: `yt lofi`, `use brave` (or edge), `yt lofi hip hop`, `play 1`. Record results.
6. Then step 4 of the plan: wire the tools into the voice bot.

## Handy reference

- Jarvis starts at logon (tray icon "J": Open, Mic off, Restart, Quit). Logs: `~/.jarvis/logs`. Turn off auto-start: `.venv\Scripts\python.exe tools/install_startup.py --remove`.
- File maps: every larger file starts with a FILE MAP (what is on which lines). After editing run `.venv\Scripts\python.exe tools/file_map.py` to refresh them.
- Run the voice bot: `.venv\Scripts\python.exe bot.py`. Use headphones.
- Run the chat window: `.venv\Scripts\python.exe chat_interface.py`.
- Remote (phone) settings: `JARVIS_REMOTE_PIN` (at least 6 characters; remote access stays off without it), `JARVIS_ALLOWED_HOSTS` (extra tunnel addresses, comma separated; ngrok domains are allowed by default), `JARVIS_REMOTE_ALLOW_DELETE=1` (lets a remote session confirm file deletions; off by default), `JARVIS_NO_BROWSER=1` (do not open a browser on the laptop at start). To use it: set the PIN, start `chat_interface.py`, run `ngrok http 8765`, open the https address on the phone and enter the PIN.
- Conversation settings: `JARVIS_TURN_TAKING` (1; 0 answers every pause), `JARVIS_CONTINUE_SECONDS` (3, how long to wait for the rest of an unfinished sentence), `JARVIS_MAX_NUDGES` (1), `JARVIS_BACKCHANNEL` (`phone`, `always` or `off`), `JARVIS_BACKCHANNEL_GAP_SECONDS` (8), `JARVIS_BACKCHANNEL_PAUSE_SECONDS` (0.35), `JARVIS_BACKCHANNEL_MIN_SPEECH_SECONDS` (3.5), `JARVIS_CHAT_LONG_PAUSE_SECS` (0.9), `JARVIS_CHAT_LONG_SPEECH_SECONDS` (4).
- Speed and personality settings: `JARVIS_MODEL` (default `gemini-2.5-flash-lite`), `JARVIS_FALLBACK_MODELS`, `JARVIS_TEMPERATURE` (0.7), `JARVIS_WHISPER_MODEL` (default `base.en`; `small.en` is slower and more accurate), `JARVIS_CHAT_VAD_STOP_SECS` (0.5, how long a pause means you are done), `JARVIS_FILLER_SECONDS` (0.5, 0 turns the "Hmm." off), `JARVIS_VOICE_SPEED` (1.08).
- Voice settings for the chat window: `JARVIS_SPEAK=0` (silent), `JARVIS_VOICE`, `JARVIS_VOICE_SPEED`, `JARVIS_OUTPUT_DEVICE`, `JARVIS_OUT_CHUNKS`, `JARVIS_SPEECH_LEAD_MS` (default 300), `JARVIS_VOICE_IDLE_SECONDS` (default 180, voice mode pauses after this much quiet).
- Chat microphone settings: `JARVIS_CHAT_VAD_STOP_SECS` (default `0.8`), `JARVIS_CHAT_SPEECH_START_TIMEOUT` (default `10` seconds), and `JARVIS_CHAT_MAX_RECORDING_SECONDS` (default `60`). Web UI port: `JARVIS_WEB_PORT` (default `8765`).
- Test tools from the keyboard: `.venv\Scripts\python.exe -m jarvis.actions.laptop_tools ...` and `.venv\Scripts\python.exe -m jarvis.actions.web_tools`.
- Run the tests: `.venv\Scripts\python.exe -m unittest discover -s tests -t .`
- Layout (since 2026-11-24, D46): `jarvis\actions`, `jarvis\brain`, `jarvis\voice`, `jarvis\web` (page files in `jarvis\web\static`), `tests\`, `docs\`; `chat_interface.py` and `bot.py` stay at the top.
- Brain settings: `GROQ_API_KEY` (Groq first when set), `GEMINI_API_KEY`, `JARVIS_MODELS` (exact order, e.g. `groq:llama-3.3-70b-versatile,gemini:gemini-2.5-flash-lite`), `JARVIS_MODEL_TIMEOUT_SECONDS` (10). Interruption: `JARVIS_BARGE_IN` (`phone` or `off`), `JARVIS_BARGE_IN_CONFIDENCE` (0.8), `JARVIS_BARGE_IN_MIN_VOLUME` (0.35), `JARVIS_BARGE_IN_START_SECS` (0.3).
- Settings live in `.env`: `GEMINI_API_KEY`, `JARVIS_PROJECTS_DIR`, `JARVIS_WHISPER_DEVICE`, `JARVIS_WHISPER_MODEL`, `JARVIS_VSCODE_WAIT`, `JARVIS_DRY_RUN`, `JARVIS_HEADLESS`, `JARVIS_BROWSER_ARGS`, `JARVIS_HOME`.
- Jarvis keeps its own files in `~/.jarvis` (browser preference and browser profile).
