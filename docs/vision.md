<!-- FILE MAP (python tools/file_map.py refreshes it)
L16 How it should feel
L32 What it can do (the end state)
L87 Trust rules
END FILE MAP -->
# Jarvis: the end product

Jarvis is a personal assistant that lives on the laptop and the phone and that you talk to like a person. It
knows your voice and answers only you. It sees what you are looking at and remembers what matters to you. It acts
for you across your apps, browser, code and Google account, and it speaks up when something needs you. It does
all this with a witty, warm personality, and it never does anything risky without asking.

This file describes where we are going. `journey.md` breaks it into tasks and tracks progress, and `decisions.md`
records why we chose what we chose.

## How it should feel

- **Human conversation.** Fast replies (about a second to the first word) and a voice with real emotion: it laughs
  at what is funny, sighs at what is tedious, and is warm when you are low. Sass included. You can interrupt it,
  pause mid-sentence and think aloud.
- **Always there, never in the way.** It sleeps until you call its name and wakes from anything that means "Jarvis".
  It goes back to sleep when you mean you are done, in any wording.
- **Only you.** It answers your voice alone, so a series, guests or a call in the background never trigger it.
- **It keeps the conversation going.** It offers the natural next step ("Found it. Want me to play it?") and
  understands short follow-ups: "yes", "the second one", "pause", "go back a bit", "replay".
- **Context without explaining.** "This", "here" and "that error" mean what is on your screen right now.
- **Trust you can tune.** Harmless things just happen. Anything you have approved three times becomes automatic.
  Destructive or outward-facing things always ask (see "Trust rules").
- **Latest technology over hand-written rules.** Models judge meaning (wake, sleep, intent). Rules stay only as
  thin fallbacks and as hard safety limits.

## What it can do (the end state)

Built already: ✅. Everything else is planned, and `journey.md` holds the order.

1. **Conversation and personality.** Witty chat, jokes and tone ✅. Waits through half-finished sentences ✅.
   Follow-up offers and short follow-ups. Answers in Hindi or Hinglish when you speak them.
2. **Voice.**
   - Wake by name and sleep by meaning ✅.
   - Your voice print: background voices are ignored, and only you can interrupt ✅.
   - Whisper large-v3 transcription ✅.
   - An expressive voice with model-chosen emotion ✅.
   - Correct names ✅.
   - An emotional voice with no daily limit, still free.
3. **Memory.** Remembers facts, preferences, people and projects you tell it, and what you were doing yesterday.
   "What do you know about me?" and "forget that" work. Stored on the laptop.
4. **Screen awareness.** "What am I looking at?", "explain this error", "summarise this page". It sees the screen
   on request, and optionally keeps a light context of the active window.
5. **Laptop control.**
   - Open apps ✅ and projects ✅.
   - Open files and folders by name; recent files.
   - Switch, minimise, snap and close windows.
   - Media keys and volume; brightness, Do Not Disturb, Wi-Fi and Bluetooth.
   - Clipboard.
   - System status: battery, disk, what is running.
   - Lock the screen.
6. **Browser and YouTube in your own Chrome.**
   - Open sites ✅ and searches ✅ in your profile.
   - Play a video, not just search for it.
   - Pause, rewind, skip ahead, replay, speed, captions and full screen.
   - "Play the second one"; scroll, click and read the page; manage tabs.
7. **Coding and AI agents.**
   - Open VS Code and Claude Code ✅; write the prompt for you ✅.
   - Hand a task to an agent and report when it is done.
   - Git status and test results in plain words; explain errors.
   - Later, a coding planner: goal → questions → plan → agents run it step by step → report.
8. **Google Workspace (gws CLI).**
   - Gmail: summarise the inbox, find emails, draft replies, and send after approval.
   - Calendar: today's agenda, free slots, create or move events.
   - Drive and Docs: search, summarise, create; sharing only after approval.
9. **Reminders and notifications.** Reminders, timers and follow-ups by voice. Laptop notifications (Windows) and
   phone notifications (push), and they survive restarts.
10. **Information.** Quick answers, web research ✅, weather, news and conversions. A morning briefing: agenda,
    important mail, reminders and weather.
11. **Proactivity.** Speaks up on its own, with quiet hours: "your meeting starts in 10 minutes", "that reminder is
    due", "the build failed", "important email from …".
12. **Phone and one brain everywhere.** Use it from the phone ✅. Notifications on the phone. Later, the same memory
    and context on both, and "send this to my phone".
13. **Trust, safety and privacy.** Plans and approvals ✅. Typed confirmation for deletes ✅. The trust rules below.
    An activity log ("what did you do today?"). Undo where possible. Mic off and screen off switches.
14. **Reliability.** Starts with Windows and has a tray icon. Restarts itself. Falls back to offline when the
    internet or free quotas run out. A quota and cost monitor.
15. **Later, maybe.** Smart home, Spotify account control, WhatsApp or Telegram messages, a personal knowledge base
    over your files and PDFs, focus mode, meeting notes (with everyone's consent), and full computer use (any app,
    by looking and clicking).

## Trust rules

Every action has one of three trust levels.

| Level | When | Examples |
|---|---|---|
| **0: instant** | No lasting effect, nothing leaves the laptop, easy to undo | answering, media play/pause, volume, timers and reminders, reading the screen when asked |
| **1: trusted after 3** | Asks the first three times. From the fourth approval of the same action on the same target, it runs automatically, announced and logged | open an app, a project, a website or a search; play a video; write a prompt into Claude Code |
| **2: always ask** | Destructive, outward-facing, or hard to undo. Never becomes automatic | the list below |

**Always needs your approval, every time:**

1. **Deleting anything:** files, folders, emails, calendar events, Drive files, notes or reminders in bulk; emptying
   the Recycle Bin; clearing browser history, cookies or saved passwords.
2. **Overwriting or changing existing content:** saving over a file, editing documents, renaming or moving files,
   bulk edits.
3. **Installing, updating or removing software:** apps, packages, browser extensions, drivers, tools, startup items.
4. **Access and security:**
   - Sharing files or folders and changing permissions.
   - Granting app or account access (OAuth).
   - Passwords, 2-factor settings and accounts.
   - Firewall and antivirus.
   - Jarvis's own trust list, voice print and remote PIN.
5. **System configuration beyond everyday toggles:** network setup, power plans, registry, services, environment
   variables, default apps, drivers.
6. **Running commands or code:** any shell command, script or program run. Letting an AI agent edit files or run
   commands (writing the prompt is level 1; pressing go is level 2).
7. **Sending or publishing for you:** emails, messages, posts, comments, invites to other people, form submissions,
   sign-ups.
8. **Money:** purchases, payments, subscriptions, bookings.
9. **Code going out:** git push (especially force push), merging or closing pull requests, deleting branches,
   deploying.
10. **Ending things:** shutting down, restarting, signing out, closing apps or tabs with unsaved work, killing
    processes.
11. **Any request that is not clearly from you,** or where the target is unclear ("delete that").

Trust is stored on the laptop and shown on screen. "Always ask before …" or "stop auto-approving" resets it. A plan
with several actions runs automatically only if every action in it is trusted.
