# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L48-56 def find_client
# L59-118 def main
# ==== END FILE MAP ====
"""Connect one Google account to Jarvis, read only (D91).

Run from D:\\JARVIS, once per account:
    .venv\\Scripts\\python.exe tools\\setup_google.py personal --client C:\\path\\to\\client_secret.json
    .venv\\Scripts\\python.exe tools\\setup_google.py college
    .venv\\Scripts\\python.exe tools\\setup_google.py personal --calendar-write   (Roadmap calendar, D123)

Each account gets its own gws folder, ~/.jarvis/google/<name>, holding a copy of the Jarvis project's OAuth client
(client_secret.json) and that account's own sign-in. The first run needs --client; later accounts reuse the copy.
A browser opens: sign in with the account you named and approve. Only read-only permissions are requested, except
with --calendar-write (personal account only, D123): it adds calendar.app.created, which lets Jarvis make its own
"Roadmap" calendar and change events only on calendars it made. Gmail, Drive and the primary calendar stay read-only.
The personal account also gets drive.file (D158, turn off with --no-documents): Jarvis may create new Google Docs,
Sheets and Slides, and see only the files it made itself.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from jarvis.tools.google import accounts_dir  # noqa: E402

BASE_SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/calendar.readonly",
    "https://www.googleapis.com/auth/drive.readonly",
]
CALENDAR_WRITE_SCOPE = "https://www.googleapis.com/auth/calendar.app.created"  # only calendars Jarvis made (D123)
DOCUMENTS_SCOPE = "https://www.googleapis.com/auth/drive.file"  # only files Jarvis creates (D158)
CLASSROOM_SCOPES = [
    "https://www.googleapis.com/auth/classroom.courses.readonly",
    "https://www.googleapis.com/auth/classroom.coursework.me.readonly",
]


def find_client(given: str | None) -> Path | None:
    if given:
        path = Path(given).expanduser()
        return path if path.exists() else None
    for folder in accounts_dir().glob("*"):
        candidate = folder / "client_secret.json"
        if candidate.exists():
            return candidate
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description="Connect a Google account to Jarvis (read only).")
    parser.add_argument("account", help="a short name: personal, college, ...")
    parser.add_argument("--client", help="the client_secret JSON downloaded from the Jarvis Google Cloud project")
    parser.add_argument("--classroom", action=argparse.BooleanOptionalAction, default=None,
                        help="also read Google Classroom (on by default for an account called college)")
    parser.add_argument("--calendar-write", action="store_true",
                        help="personal account only: let Jarvis make and mark its own Roadmap calendar (D123)")
    parser.add_argument("--documents", action=argparse.BooleanOptionalAction, default=None,
                        help="let Jarvis create new Google Docs, Sheets and Slides (on by default for personal, D158)")
    args = parser.parse_args()

    name = args.account.strip().lower()
    if not name.isidentifier():
        print("Use a short name of letters only, such as personal or college.")
        return 2
    client = find_client(args.client)
    if client is None:
        print("I need the Jarvis project's client secret first: add --client C:\\path\\to\\client_secret.json")
        return 2
    try:
        data = json.loads(client.read_text(encoding="utf-8"))
        if "installed" not in data:
            print("That client secret is not for a Desktop app. Create an OAuth client of type 'Desktop app'.")
            return 2
    except (OSError, ValueError):
        print("That file is not a client secret JSON.")
        return 2

    folder = accounts_dir() / name
    folder.mkdir(parents=True, exist_ok=True)
    if client.resolve() != (folder / "client_secret.json").resolve():
        shutil.copyfile(client, folder / "client_secret.json")

    classroom = args.classroom if args.classroom is not None else name == "college"
    scopes = BASE_SCOPES + (CLASSROOM_SCOPES if classroom else [])
    documents = args.documents if args.documents is not None else name == "personal"
    if documents:
        scopes.append(DOCUMENTS_SCOPE)
    if args.calendar_write:
        if name != "personal":
            print("Calendar write access is only for the personal account.")
            return 2
        scopes.append(CALENDAR_WRITE_SCOPE)
    gws = shutil.which("gws") or shutil.which("gws.cmd")
    if not gws:
        print("The Google Workspace CLI is missing: npm install -g @googleworkspace/cli")
        return 2
    env = {**os.environ, "GOOGLE_WORKSPACE_CLI_CONFIG_DIR": str(folder)}
    extras = (["its own Roadmap calendar"] if args.calendar_write else []) + (["new files it creates"] if documents else [])
    access = "read-only access" + (", plus " + " and ".join(extras) if extras else "")
    print(f"A browser will open. Sign in with your {name} Google account and approve {access}.")
    login = subprocess.run([gws, "auth", "login", "--scopes", ",".join(scopes)], env=env)
    if login.returncode != 0:
        print("The sign-in did not finish. If Google said the app is blocked, see docs/google-setup.md.")
        return 1
    status = subprocess.run([gws, "auth", "status"], env=env, capture_output=True, text=True)
    print(status.stdout.strip())
    print(f"Done: Jarvis can now read the {name} account. Restart Jarvis (tray icon, Restart) to use it.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
