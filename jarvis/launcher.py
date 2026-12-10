# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L53-56 def jarvis_home
# L59-65 def log_file
# L68-74 def chrome_path
# L77-205 class Launcher
#   L78-81 __init__
# L83 --- the console process ---
#   L85-98 _start_child
#   L100-110 supervise: Keep the console running; restart it after a crash (10 s, growing to 2…
#   L112-114 restart
# L116 --- the console window ---
#   L118-126 wait_until_ready
#   L128-148 open_window: The console in its own small Chrome window. Its Jarvis-only profile all…
# L150 --- the tray icon ---
#   L152-165 _post: Call the console the way the page does (with its session token).
#   L167-182 tray
#   L184-189 quit
#   L191-197 run
#   L200-205 _already_running
# L208-214 def main
# ==== END FILE MAP ====
"""Start Jarvis the hands-free way: at Windows logon, with no terminal (Roadmap 1.10, D71).

Run with pythonw:  .venv\\Scripts\\pythonw.exe -m jarvis.launcher   (tools\\install_startup.py registers this at logon)

What it does:
- Runs the Jarvis console (chat_interface.py) as a child process, writes its output to daily log files in
  ~/.jarvis/logs, and restarts it if it crashes (waiting a little longer after each quick crash).
- Opens the console in its own small Chrome window with a Jarvis-only Chrome profile that may use the microphone and
  play sound without a click, so Jarvis is listening for its name right after you log in. Your normal Chrome is
  untouched.
- Shows a tray icon: Open Jarvis, Mic off / on, Restart, Quit.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PORT = int(os.getenv("JARVIS_WEB_PORT", "8765"))
URL = f"http://127.0.0.1:{PORT}/"


def jarvis_home() -> Path:
    path = Path(os.getenv("JARVIS_HOME") or Path.home() / ".jarvis")
    path.mkdir(parents=True, exist_ok=True)
    return path


def log_file() -> Path:
    folder = jarvis_home() / "logs"
    folder.mkdir(exist_ok=True)
    for old in folder.glob("jarvis-*.log"):  # keep two weeks
        if time.time() - old.stat().st_mtime > 14 * 86400:
            old.unlink(missing_ok=True)
    return folder / f"jarvis-{datetime.now():%Y-%m-%d}.log"


def chrome_path() -> str | None:
    candidates = [
        Path(os.environ.get("PROGRAMFILES", r"C:\Program Files")) / "Google/Chrome/Application/chrome.exe",
        Path(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)")) / "Google/Chrome/Application/chrome.exe",
        Path(os.environ.get("LOCALAPPDATA", "")) / "Google/Chrome/Application/chrome.exe",
    ]
    return next((str(path) for path in candidates if path.exists()), None)


class Launcher:
    def __init__(self):
        self.child: subprocess.Popen | None = None
        self.stopping = threading.Event()
        self.icon = None

    # --- the console process -----------------------------------------------------------------------------------

    def _start_child(self) -> None:
        python = ROOT / ".venv" / "Scripts" / "python.exe"
        env = {**os.environ, "JARVIS_NO_BROWSER": "1", "JARVIS_SUPERVISED": "1", "PYTHONUNBUFFERED": "1",
               "PYTHONIOENCODING": "utf-8"}  # supervised: "restart yourself" only has to exit (D164)
        log = open(log_file(), "a", encoding="utf-8", buffering=1)
        log.write(f"\n==== Jarvis started by the launcher at {datetime.now():%H:%M:%S} ====\n")
        self.child = subprocess.Popen(
            [str(python), "-u", "chat_interface.py"],
            cwd=ROOT,
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )

    def supervise(self) -> None:
        """Keep the console running; restart it after a crash (10 s, growing to 2 min after repeated quick crashes)."""
        wait = 10
        while not self.stopping.is_set():
            started = time.monotonic()
            self._start_child()
            self.child.wait()
            if self.stopping.is_set():
                break
            wait = 10 if time.monotonic() - started > 300 else min(wait * 2, 120)
            self.stopping.wait(wait)

    def restart(self) -> None:
        if self.child and self.child.poll() is None:
            self.child.terminate()  # the supervisor starts it again

    # --- the console window --------------------------------------------------------------------------------------

    def wait_until_ready(self, seconds: float = 90) -> bool:
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline and not self.stopping.is_set():
            try:
                urllib.request.urlopen(URL, timeout=2).read(100)
                return True
            except OSError:
                time.sleep(1)
        return False

    def open_window(self) -> None:
        """The console in its own small Chrome window. Its Jarvis-only profile allows the microphone and sound
        without a click, so voice starts listening for the name by itself."""
        chrome = chrome_path()
        if chrome is None:
            os.startfile(URL)  # no Chrome: the default browser (one click may be needed for sound)
            return
        profile = jarvis_home() / "chrome-console"
        subprocess.Popen(
            [
                chrome,
                f"--user-data-dir={profile}",
                f"--app={URL}",
                "--autoplay-policy=no-user-gesture-required",
                "--use-fake-ui-for-media-stream",  # answers the microphone prompt with "allow" (real devices are used)
                "--window-size=520,860",
                "--no-first-run",
                "--no-default-browser-check",
            ],
            creationflags=subprocess.CREATE_NO_WINDOW,
        )

    # --- the tray icon ---------------------------------------------------------------------------------------------

    def _post(self, path: str) -> None:
        """Call the console the way the page does (with its session token)."""
        try:
            page = urllib.request.urlopen(URL, timeout=3).read().decode("utf-8", "replace")
            token = re.search(r'name="jarvis-token" content="([^"]+)"', page).group(1)
            request = urllib.request.Request(
                URL.rstrip("/") + path,
                data=json.dumps({}).encode(),
                headers={"Content-Type": "application/json", "X-Jarvis-Token": token},
                method="POST",
            )
            urllib.request.urlopen(request, timeout=5).read()
        except Exception as error:
            print(f"launcher: {path} failed: {error}")

    def tray(self) -> None:
        import pystray
        from PIL import Image, ImageDraw

        image = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        draw.ellipse((4, 4, 60, 60), fill=(19, 41, 61, 255), outline=(84, 214, 255, 255), width=4)
        draw.text((25, 20), "J", fill=(220, 245, 255, 255))
        menu = pystray.Menu(
            pystray.MenuItem("Open Jarvis", lambda: self.open_window(), default=True),
            pystray.MenuItem("Mic off", lambda: self._post("/api/microphone/cancel")),
            pystray.MenuItem("Restart Jarvis", lambda: self.restart()),
            pystray.MenuItem("Quit Jarvis", lambda: self.quit()),
        )
        self.icon = pystray.Icon("Jarvis", image, "Jarvis", menu)
        self.icon.run()

    def quit(self) -> None:
        self.stopping.set()
        if self.child and self.child.poll() is None:
            self.child.terminate()
        if self.icon is not None:
            self.icon.stop()

    def run(self) -> None:
        if self._already_running():
            self.open_window()  # a second start just brings the window up
            return
        threading.Thread(target=self.supervise, name="Jarvis supervisor", daemon=True).start()
        threading.Thread(target=lambda: self.wait_until_ready() and self.open_window(), daemon=True).start()
        self.tray()  # runs until Quit

    @staticmethod
    def _already_running() -> bool:
        try:
            urllib.request.urlopen(URL, timeout=1).read(10)
            return True
        except OSError:
            return False


def main() -> None:
    os.chdir(ROOT)
    if sys.stdout is None:  # pythonw has no console: keep the launcher's own messages in a log file
        folder = jarvis_home() / "logs"
        folder.mkdir(exist_ok=True)
        sys.stdout = sys.stderr = open(folder / "launcher.log", "a", encoding="utf-8", buffering=1)
    Launcher().run()


if __name__ == "__main__":
    main()
