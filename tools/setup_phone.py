r"""Connect the owner's Android phone to Jarvis (D111). Run from D:\JARVIS after setting up MacroDroid
(docs/phone-setup.md):
    .venv\Scripts\python.exe tools\setup_phone.py "https://trigger.macrodroid.com/<device id>/jarvis"
It saves the webhook link in ~/.jarvis/profile.json (it is a secret: anyone with it could ring your phone), prints
the private reply topic to put in the macro, and asks the phone for its battery to check both directions.
"""

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from jarvis.reminders import notify  # noqa: E402
from jarvis.tools import phone  # noqa: E402


def main() -> int:
    if len(sys.argv) == 1:
        print("Reply topic for the macro's HTTP request:", phone.reply_topic())
        print(__doc__)
        return 0
    url = sys.argv[1].strip().rstrip("/")
    if not url.startswith("https://trigger.macrodroid.com/"):
        print("That is not a MacroDroid webhook link (it starts with https://trigger.macrodroid.com/).")
        return 2
    path = notify._profile_path()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    data["macrodroid_webhook"] = url
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print("Saved. Reply topic (put it in the macro's HTTP request):", phone.reply_topic())
    print("Asking your phone for its battery…")
    started = time.time() - 2
    problem = phone.send("status")
    if problem:
        print(problem)
        return 1
    answer = phone.wait_for_reply(started)
    print("Phone answered:", answer if answer else "nothing within 30 s (check the macro's HTTP request and the reply topic)")
    return 0 if answer else 1


if __name__ == "__main__":
    raise SystemExit(main())
