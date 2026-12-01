# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L28-39 def save_calendar
# L42-72 def login
# L75-81 def main
# ==== END FILE MAP ====
r"""Connect Moodle (college deadlines) to Jarvis (D92, D93). Run from D:\JARVIS.

1. The calendar link (deadlines, no password). In Moodle: Calendar, Export calendar, "Get calendar URL", then:
       .venv\Scripts\python.exe tools\setup_moodle.py "https://moodle.mitaoe.ac.in/calendar/export_execute.php?..."
   Put the link in double quotes: PowerShell does not accept a bare "&".
2. The app connection (submission status, for "not submitted" and "overdue" alerts):
       .venv\Scripts\python.exe tools\setup_moodle.py --login
   Type your Moodle username and password. They go only to moodle.mitaoe.ac.in, the same way the Moodle app signs
   in; Jarvis keeps only the token Moodle answers with (~/.jarvis/moodle_token.txt), never the password.
"""

import getpass
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from jarvis.tools import moodle  # noqa: E402


def save_calendar(url: str) -> int:
    path = moodle.url_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(url.strip(), encoding="utf-8")
    try:
        events = moodle.fetch_events()
    except Exception as error:
        print(f"Saved, but Moodle could not be read: {error}")
        return 1
    print(f"Moodle calendar connected: {len(events)} events. Next ones:")
    print(moodle.describe(moodle.deadlines(14, events=events)) or "  nothing in the next 14 days")
    return 0


def login() -> int:
    username = input("Moodle username: ").strip()
    password = getpass.getpass("Moodle password (not shown, not saved): ")
    try:
        answer = httpx.post(
            f"{moodle.SITE}/login/token.php",
            data={"username": username, "password": password, "service": "moodle_mobile_app"},
            timeout=30,
        ).json()
    except Exception as error:
        print(f"Could not reach Moodle: {error}")
        return 1
    finally:
        password = ""
    token = answer.get("token") if isinstance(answer, dict) else None
    if not token:
        print(f"Moodle refused the sign-in: {answer.get('error', answer) if isinstance(answer, dict) else answer}")
        return 1
    path = moodle.token_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(token, encoding="utf-8")
    try:
        site = moodle.call("core_webservice_get_site_info")
        found = [item for item in moodle.items() if item.get("submitted") is not None]
    except Exception as error:
        print(f"Saved, but Moodle could not be read: {error}")
        return 1
    print(f"Moodle app connection ready, signed in as {site.get('fullname', username)}.")
    print(f"Submission status known for {len(found)} recent or upcoming assignments.")
    print("Restart Jarvis (tray icon, Restart) to start the alerts.")
    return 0


def main() -> int:
    if sys.argv[1:] == ["--login"]:
        return login()
    if len(sys.argv) == 2 and sys.argv[1].startswith("https://") and "/calendar/export_execute.php" in sys.argv[1]:
        return save_calendar(sys.argv[1])
    print(__doc__)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
