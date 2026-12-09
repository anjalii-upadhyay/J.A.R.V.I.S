# J.A.R.V.I.S.

A personal voice assistant for a Windows laptop and an Android phone. You talk to it like a person: it wakes on its
name, answers only your voice, sees what is on your screen, acts across your apps, browser, code and Google account,
and speaks up when something needs you. Anything risky waits for your approval.

## What it can do

- **Talk naturally.** Wake word, about a second to the first word, interruptible mid-sentence, and it learns your voice
  so other people and background audio don't trigger it. A witty, warm personality that reads the room.
- **Act on the laptop.** Open apps, projects, files and websites; control windows, media, volume and system
  settings; read the screen ("what's this error?").
- **Work in your own Chrome** (through its extension): switch tabs, scroll, read pages, skip YouTube ads, and read,
  open and reply to WhatsApp Web chats (every message is read back and sent only after you say yes).
- **Your day:** Gmail, Google Calendar and Drive, college deadlines from Moodle, reminders, notes and to-dos, a
  morning briefing and nudges on the phone.
- **Code:** hands coding tasks to Claude Code in your project, plans larger features step by step, runs tests and
  reports back in plain speech.
- **Plan and learn:** a planning mode for multi-step goals, task mode for jobs that take several steps, and a
  "skill forge" that writes, tests and installs new skills after you approve them.
- **Gestures (optional):** with the camera on, swipe between tabs, windows and desktops, or raise a palm to stop it
  talking. Only hand points are used; no video is stored or sent.
- **Phone:** an Android app and a remote console, so the same Jarvis answers on the phone.

## Trust rules

- Harmless things (reading, searching, opening) just happen.
- Anything you approved three times for the same target becomes automatic, announced and logged.
- Sending, buying, deleting, submitting and signing in always ask. File deletions need a typed confirmation.
- Only allow-listed actions run; there are no free-form shell commands.

Details: [docs/vision.md](docs/vision.md).

## Requirements

- Windows 10 or 11, Python 3.12, Google Chrome.
- At least one language model key: `GROQ_API_KEY` (fast, free tier) and/or `GEMINI_API_KEY`.
- Optional: the Claude Code CLI (coding tasks), a Google account (Gmail, Calendar, Drive), Moodle, an Android phone,
  a webcam (gestures).

## Setup

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Create a `.env` file in the project folder:

```
GROQ_API_KEY=...
GEMINI_API_KEY=...
```

Then, as needed:

| Feature | Setup |
|---|---|
| Chrome extension | `.venv\Scripts\python.exe tools\setup_extension.py`, then load `extension\` unpacked in `chrome://extensions` ([extension/README.md](extension/README.md)) |
| Google (Gmail, Calendar, Drive) | `tools\setup_google.py` ([docs/google-setup.md](docs/google-setup.md)) |
| Moodle | `tools\setup_moodle.py` |
| Phone | `tools\setup_phone.py` ([docs/phone-setup.md](docs/phone-setup.md), [docs/android-app.md](docs/android-app.md)) |
| Start at logon | `tools\install_startup.py` (`--remove` to undo) |

## Run

```powershell
.venv\Scripts\python.exe chat_interface.py
```

This starts Jarvis and its console at http://127.0.0.1:8765. Say "Hey Jarvis", or type. A tray icon offers Open,
Mic off, Restart and Quit. Logs are in `~/.jarvis/logs`; Jarvis keeps its own data in `~/.jarvis`.

Tests:

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests
```

## Project layout

| Path | What is there |
|---|---|
| `chat_interface.py` | Starts Jarvis and the web console |
| `jarvis/brain` | The planner: models, prompt, tool and action choices |
| `jarvis/voice` | Listening, wake word, voice print, speech |
| `jarvis/actions` | Actions that need approval, and their checks |
| `jarvis/tools` | Quick tools: desktop, Chrome bridge, Google, coding, files, and more |
| `jarvis/vision` | Gesture recognition and the check that the face is yours |
| `jarvis/memory`, `jarvis/reminders` | Memory, reminders and alerts |
| `jarvis/web` | The console server and its page (`static/`) |
| `extension/` | The Chrome extension |
| `android/` | The Android app |
| `tools/` | Setup and maintenance scripts |
| `tests/` | Unit tests |
| `docs/` | Vision, plan, decisions and troubleshooting |

Larger source files start with a FILE MAP of what is on which lines; `tools/file_map.py` refreshes them.

## Docs

- [docs/vision.md](docs/vision.md): the end product and the trust rules
- [docs/journey.md](docs/journey.md): the roadmap and where things stand
- [docs/decisions.md](docs/decisions.md): every design decision and why it was made
- [docs/troubleshooting.md](docs/troubleshooting.md): problems seen and how they were fixed
- [docs/gestures.md](docs/gestures.md): the gesture scheme
