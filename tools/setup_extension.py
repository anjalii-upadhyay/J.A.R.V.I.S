# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L24-27 def token_file
# L30-38 def ensure_token
# L41-45 def write_config
# L48-59 def ignore_config: Add extension/config.js to .gitignore if there is one and it is not lis…
# L62-73 def main
# ==== END FILE MAP ====
"""One-time setup for the Jarvis Chrome extension (safe to run again).

Creates the secret token in ~/.jarvis/extension_token.txt if it is missing, writes extension/config.js with that
token, and keeps config.js out of git. Run:  .venv\\Scripts\\python.exe tools\\setup_extension.py
"""

from __future__ import annotations

import os
import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PORT = 8765


def token_file() -> Path:
    home = Path(os.getenv("JARVIS_HOME") or Path.home() / ".jarvis")
    home.mkdir(parents=True, exist_ok=True)
    return home / "extension_token.txt"


def ensure_token() -> str:
    path = token_file()
    if path.exists():
        existing = path.read_text(encoding="utf-8").strip()
        if existing:
            return existing
    token = secrets.token_urlsafe(24)
    path.write_text(token, encoding="utf-8")
    return token


def write_config(token: str) -> Path:
    config = ROOT / "extension" / "config.js"
    config.parent.mkdir(parents=True, exist_ok=True)
    config.write_text(f'self.JARVIS_TOKEN = "{token}";\nself.JARVIS_PORT = {PORT};\n', encoding="utf-8")
    return config


def ignore_config() -> bool:
    """Add extension/config.js to .gitignore if there is one and it is not listed. True when it changed."""
    ignore = ROOT / ".gitignore"
    if not ignore.exists():
        return False
    lines = ignore.read_text(encoding="utf-8").splitlines()
    if any(line.strip().lstrip("/") == "extension/config.js" for line in lines):
        return False
    text = ignore.read_text(encoding="utf-8")
    prefix = "" if not text or text.endswith("\n") else "\n"
    ignore.write_text(f"{text}{prefix}extension/config.js\n", encoding="utf-8")
    return True


def main() -> None:
    token = ensure_token()
    config = write_config(token)
    changed = ignore_config()
    print(f"Token file:  {token_file()}")
    print(f"Config file: {config}" + ("  (added to .gitignore)" if changed else ""))
    print()
    print("Next steps:")
    print("  1. Open chrome://extensions and switch on Developer mode.")
    print(f"  2. Click 'Load unpacked' and pick {ROOT / 'extension'}")
    print("     (already loaded? click the reload arrow on the Jarvis card).")
    print("  3. Start Jarvis; the extension connects to ws://127.0.0.1:%d/api/ext by itself." % PORT)


if __name__ == "__main__":
    main()
