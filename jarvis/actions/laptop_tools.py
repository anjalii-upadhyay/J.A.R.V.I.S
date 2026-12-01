# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L53-54 def _dry_run
# L57-59 def _norm: 'LHS Voice-Agent' and 'lhs voice agent' both become 'lhsvoiceagent'.
# L62-63 def projects_root
# L66-77 def _project_folders
# L80-86 def list_projects: Names of the projects Jarvis is allowed to open.
# L89-106 def _find_project: Match a spoken name to one real project folder. Returns (path, error_me…
# L109-116 def _open_in_vscode
# L119-124 def open_project: Open a project folder in VS Code.
# L127-147 def open_claude_code: Start the installed Claude Code CLI in a separate PowerShell window.
# L150-156 def _open_link
# L159-185 def prefill_claude_code: Put a prompt in Claude Code's input box. It is not sent; the user press…
# L188-201 def _main
# ==== END FILE MAP ====
"""Jarvis step 3a: laptop tools (open a project in VS Code, drop a prompt into Claude Code).

Test these from the keyboard first, before wiring them into the voice bot:

    python laptop_tools.py list
    python laptop_tools.py open my-project
    python laptop_tools.py prompt my-project "Add a login page with email and password"

Safety rules built in:
  * Only folders directly inside JARVIS_PROJECTS_DIR can be opened. Names are matched against
    the real folder list, so a spoken or typed path can never point anywhere else.
  * Nothing from the LLM is ever run as a shell command. The only things launched are VS Code
    and one vscode:// link.
  * The prompt is placed in Claude Code's input box but NOT sent. You read it and press Enter.

Settings (environment variables or your .env file):
  JARVIS_PROJECTS_DIR   folder that contains your projects (default: ~/Projects)
  JARVIS_VSCODE_WAIT    seconds to wait after opening VS Code before sending the link (default: 4)
  JARVIS_DRY_RUN=1      print what would be launched instead of launching it
"""

import os
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

CLAUDE_CODE_LINK = "vscode://anthropic.claude-code/open?prompt="
MAX_LINK_LENGTH = 1800  # Windows can refuse very long links.


def _dry_run() -> bool:
    return os.getenv("JARVIS_DRY_RUN") == "1"


def _norm(text: str) -> str:
    """'LHS Voice-Agent' and 'lhs voice agent' both become 'lhsvoiceagent'."""
    return re.sub(r"[^a-z0-9]", "", text.lower())


def projects_root() -> Path:
    return Path(os.getenv("JARVIS_PROJECTS_DIR", str(Path.home() / "Projects"))).expanduser()


def _project_folders() -> list[Path]:
    root = projects_root()
    if not root.is_dir():
        return []
    real_root = root.resolve()
    folders = []
    for entry in sorted(root.iterdir()):
        if entry.name.startswith(".") or not entry.is_dir():
            continue
        if entry.resolve().is_relative_to(real_root):  # skip shortcuts that point outside the root
            folders.append(entry)
    return folders


def list_projects() -> str:
    """Names of the projects Jarvis is allowed to open."""
    root = projects_root()
    if not root.is_dir():
        return f"The projects folder {root} does not exist. Set JARVIS_PROJECTS_DIR to the folder that holds your projects."
    names = [p.name for p in _project_folders()]
    return "Projects: " + ", ".join(names) if names else f"No project folders found in {root}."


def _find_project(name: str) -> tuple[Path | None, str]:
    """Match a spoken name to one real project folder. Returns (path, error_message)."""
    root = projects_root()
    if not root.is_dir():
        return None, f"The projects folder {root} does not exist. Set JARVIS_PROJECTS_DIR."
    wanted = _norm(name)
    if not wanted:
        return None, "No project name given."
    folders = _project_folders()
    exact = [f for f in folders if _norm(f.name) == wanted]
    if len(exact) == 1:
        return exact[0], ""
    partial = [f for f in folders if wanted in _norm(f.name) or _norm(f.name) in wanted]
    if len(partial) == 1:
        return partial[0], ""
    if len(partial) > 1:
        return None, "That matches more than one project: " + ", ".join(f.name for f in partial) + ". Which one?"
    return None, f"I could not find a project called '{name}'. " + list_projects()


def _open_in_vscode(path: Path) -> str:
    code = shutil.which("code")
    if code is None:
        return "VS Code's 'code' command is not on the PATH. In VS Code, run 'Shell Command: Install code command in PATH' (on Windows the installer's PATH option does this)."
    if _dry_run():
        return f"[dry run] would run: {code} {path}"
    subprocess.Popen([code, str(path)])
    return f"Opened {path.name} in VS Code."


def open_project(name: str) -> str:
    """Open a project folder in VS Code."""
    path, error = _find_project(name)
    if path is None:
        return error
    return _open_in_vscode(path)


def open_claude_code() -> str:
    """Start the installed Claude Code CLI in a separate PowerShell window."""
    claude = shutil.which("claude")
    if claude is None:
        return "Claude Code CLI is not on PATH. Install it or make the 'claude' command available."
    if os.name == "nt":
        powershell = shutil.which("powershell.exe")
        if powershell is None:
            return "PowerShell was not found, so I couldn't open Claude Code."
        if _dry_run():
            return f"[dry run] would open Claude Code from {Path.cwd()}."
        subprocess.Popen(
            [powershell, "-NoExit", "-File", claude],
            cwd=str(Path.cwd()),
            creationflags=subprocess.CREATE_NEW_CONSOLE,
        )
    else:
        if _dry_run():
            return f"[dry run] would open Claude Code from {Path.cwd()}."
        subprocess.Popen([claude], cwd=str(Path.cwd()), start_new_session=True)
    return f"Opened Claude Code in a new terminal at {Path.cwd()}."


def _open_link(link: str) -> None:
    if sys.platform.startswith("win"):
        os.startfile(link)  # noqa: S606 - the link is always our own vscode:// link
    elif sys.platform == "darwin":
        subprocess.Popen(["open", link])
    else:
        subprocess.Popen(["xdg-open", link])


def prefill_claude_code(prompt: str, project: str | None = None) -> str:
    """Put a prompt in Claude Code's input box. It is not sent; the user presses Enter."""
    prompt = (prompt or "").strip()
    if not prompt:
        return "There is no prompt to send."

    link = CLAUDE_CODE_LINK + urllib.parse.quote(prompt, safe="")
    if len(link) > MAX_LINK_LENGTH:
        return "That prompt is too long for the VS Code link. Shorten it and try again; Jarvis won't write it to a project file."

    project_path = None
    if project:
        project_path, error = _find_project(project)
        if project_path is None:
            return error
        opened = _open_in_vscode(project_path)
        if opened.startswith("VS Code's 'code' command"):
            return opened
        if not _dry_run():
            time.sleep(float(os.getenv("JARVIS_VSCODE_WAIT", "4")))  # let the window and extension wake up
    else:
        opened = "Used the VS Code window that is open now."

    if _dry_run():
        return f"[dry run] {opened} would open: {link}"
    _open_link(link)
    return f"{opened} The prompt is in Claude Code's box. Press Enter to send it."


def _main(argv: list[str]) -> None:
    usage = __doc__.split("Safety rules")[0]
    if len(argv) < 2:
        print(usage)
        return
    command = argv[1]
    if command == "list":
        print(list_projects())
    elif command == "open" and len(argv) >= 3:
        print(open_project(" ".join(argv[2:])))
    elif command == "prompt" and len(argv) >= 4:
        print(prefill_claude_code(" ".join(argv[3:]), project=argv[2]))
    else:
        print(usage)


if __name__ == "__main__":
    _main(sys.argv)
