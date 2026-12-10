# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L68 --- reading the laptop ---
# L70-71 def _gb
# L75-88 def disk_space
# L97-127 def running_programs
# L136-167 def open_ports
# L170 --- restarting Jarvis ---
# L172-186 def supervised: Started by the launcher (which starts the console again whenever it exi…
# L189-201 def _start_again_after: Not under the launcher: a hidden helper waits for this process to end,…
# L204-218 def _exit_soon
# L221-233 def restart_jarvis: The approved action: Jarvis ends this process after the reply; the laun…
# L236 --- running a command ---
# L238-243 def refusal: Why this command is never run, even approved; None when it may be offer…
# L246-262 def validate: run_command's arguments, cleaned. Raises RuntimeError with a speakable…
# L265-289 def run_command: The approved action: one PowerShell command, hidden, no input, with a t…
# ==== END FILE MAP ====
"""Jarvis looks after the laptop and itself (D164): disk space, running programs, open ports, "restart yourself", and
running a command or a file when I approve it.

Kept as one feature file (every feature is a skill): the tools, the actions' checks and their runners live here; the
shared files only list the names.

- `disk_space`, `running_programs`, `open_ports`: quick tools, read only, instant.
- `restart_jarvis` (action, level 1: asks the first three times): the console process exits once the reply has been
  spoken. Started by the launcher, the launcher starts it again; started by hand, a small helper waits for this
  process to end and starts a new one.
- `run_command` (action, level 2, never trusted, approved on the screen only, never by voice): one PowerShell command
  (which may run a file: `python D:\\x\\y.py`, `& "D:\\x\\setup.bat"`), no window, no input, a time limit. The output is
  read back with anything secret-looking hidden. A thin guard refuses commands that could wipe a disk or the system
  even with approval; the approval card showing the exact command is the real gate.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any, Callable

from jarvis.core.tools import quick_tool

ROOT = Path(__file__).resolve().parents[2]
is_speaking: Callable[[], bool] | None = None  # set by the server: wait for the reply before restarting
MAX_COMMAND = 2000
COMMAND_TIMEOUT = float(os.getenv("JARVIS_COMMAND_TIMEOUT", "120"))
MAX_OUTPUT = 3000
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

# Never, even approved: these can erase a disk, the system or every file, and cannot be undone.
_DRIVE_ROOT = r"(?:[a-z]:\\?|\\|/|~|\$env:(?:systemroot|windir|userprofile|homepath)|c:\\windows\S*|c:\\users\\?)"
_CATASTROPHIC = [
    (re.compile(r"\bformat-volume\b|(?:^|[;&|]\s*)format(?:\.com)?\s+[a-z]:", re.I), "formatting a drive"),
    (re.compile(r"\b(?:diskpart|bcdedit|clear-disk|initialize-disk|remove-partition|cipher\s+/w)\b", re.I),
     "changing disks or the boot setup"),
    (re.compile(r"\bvssadmin\b.*\bdelete\b|\bwbadmin\b.*\bdelete\b", re.I), "deleting backups"),
    (re.compile(r"\breg(?:\.exe)?\s+delete\s+hk(?:lm|ey_local_machine)|remove-item\s+.*hklm:", re.I),
     "deleting system registry keys"),
    (re.compile(r"\b(?:remove-item|rm|rmdir|rd|del|erase|ri)\b[^;|&]*\s[\"']?" + _DRIVE_ROOT + r"[\"']?(?:\s|$|;|\*)", re.I),
     "deleting a whole drive, Windows or the users folder"),
    (re.compile(r"\.jarvis[\\/](?:\S*token|\S*\.json|google)|(?:^|[\s\\/'\"])\.env\b", re.I), "touching Jarvis's own keys and sign-ins"),
]


# --- reading the laptop ------------------------------------------------------------------------------------------

def _gb(value: float) -> str:
    return f"{value / 2**30:.0f} GB" if value >= 2**30 * 10 else f"{value / 2**30:.1f} GB"


@quick_tool("disk_space", "Free and used space on every drive of the laptop (C:, D:, USB drives).")
def disk_space() -> str:
    import psutil

    lines = []
    for part in psutil.disk_partitions(all=False):
        if "cdrom" in part.opts.lower() or not part.fstype:
            continue
        try:
            usage = psutil.disk_usage(part.mountpoint)
        except (PermissionError, OSError):
            continue
        lines.append(f"{part.mountpoint.rstrip(chr(92))} {_gb(usage.free)} free of {_gb(usage.total)} "
                     f"({usage.percent:.0f}% used)")
    return "Drives: " + "; ".join(lines) + "." if lines else "I couldn't read any drive."


@quick_tool(
    "running_programs",
    "Programs running now, grouped by name, with memory, CPU and how many processes; optionally only those matching "
    "a name. For 'what's running', 'what's using my memory/CPU', 'is Chrome running'.",
    {"name": "optional: only programs whose name contains this", "sort": "memory (default) or cpu"},
)
def running_programs(name: str = "", sort: str = "memory") -> str:
    import psutil

    wanted = str(name or "").strip().lower().removesuffix(".exe")
    processes = list(psutil.process_iter(["name", "memory_info"]))
    for process in processes:  # CPU needs two looks; the first starts the clock
        try:
            process.cpu_percent(None)
        except (psutil.Error, OSError):
            pass
    time.sleep(0.5)
    groups: dict[str, dict[str, float]] = {}
    for process in processes:
        try:
            label = (process.info.get("name") or "").removesuffix(".exe").removesuffix(".EXE")
            if not label or label in {"System Idle Process", "Idle"} or (wanted and wanted not in label.lower()):
                continue
            group = groups.setdefault(label, {"memory": 0.0, "cpu": 0.0, "count": 0})
            info = process.info.get("memory_info")
            group["memory"] += (info.rss if info else 0) / 2**20
            group["cpu"] += process.cpu_percent(None) / max(1, psutil.cpu_count() or 1)
            group["count"] += 1
        except (psutil.Error, OSError):
            continue
    if not groups:
        return f"Nothing called {name} is running." if wanted else "I couldn't list the programs."
    key = "cpu" if str(sort).lower().startswith("c") else "memory"
    top = sorted(groups.items(), key=lambda item: item[1][key], reverse=True)[:15]
    rows = [f"{label} ({int(g['count'])}): {g['memory']:.0f} MB, CPU {g['cpu']:.0f}%" for label, g in top]
    head = f"{len(groups)} programs running" if not wanted else f"Running, matching {name}"
    return f"{head}, by {key}: " + "; ".join(rows) + "."


@quick_tool(
    "open_ports",
    "Network ports programs are listening on (which program, which port, local only or open to the network), and "
    "optionally who holds one port. For 'what's on port 3000', 'which ports are open', 'what servers are running'.",
    {"port": "optional: one port number to look up"},
)
def open_ports(port: str = "") -> str:
    import psutil

    wanted = int(port) if str(port or "").strip().isdigit() else None
    try:
        connections = psutil.net_connections(kind="inet")
    except (psutil.AccessDenied, OSError) as error:
        return f"I couldn't read the ports: {error}"
    names: dict[int, str] = {}
    found: dict[tuple, str] = {}
    for conn in connections:
        listening = conn.status == psutil.CONN_LISTEN or (conn.type == 2 and not conn.raddr)  # TCP listen, or UDP
        if not conn.laddr or not listening or (wanted is not None and conn.laddr.port != wanted):
            continue
        pid = conn.pid or 0
        if pid not in names:
            try:
                names[pid] = psutil.Process(pid).name().removesuffix(".exe") if pid else "system"
            except (psutil.Error, OSError):
                names[pid] = f"process {pid}"
        scope = "this laptop only" if conn.laddr.ip in {"127.0.0.1", "::1"} else "open to the network"
        kind = "TCP" if conn.type == 1 else "UDP"
        found[(conn.laddr.port, kind, names[pid])] = scope
    if not found:
        return f"Nothing is listening on port {wanted}." if wanted is not None else "No listening ports found."
    rows = sorted(found.items())
    shown = [f"{p} {kind} {name} ({scope})" for (p, kind, name), scope in rows if kind == "TCP"][:25]
    udp = sum(1 for (p, kind, _), _s in rows if kind == "UDP")
    tail = f" Plus {udp} UDP ports." if udp and wanted is None else ""
    if wanted is not None:
        shown = [f"{p} {kind} {name} ({scope})" for (p, kind, name), scope in rows]
    return "Listening: " + "; ".join(shown) + "." + tail


# --- restarting Jarvis -------------------------------------------------------------------------------------------

def supervised() -> bool:
    """Started by the launcher (which starts the console again whenever it exits)?"""
    if os.getenv("JARVIS_SUPERVISED") == "1":
        return True
    try:
        import psutil

        # The venv's python.exe is a small stub that starts the real interpreter, so the launcher is a grandparent or
        # further up (launcher -> stub -> python running chat_interface.py).
        for ancestor in psutil.Process(os.getpid()).parents()[:4]:
            if "jarvis.launcher" in " ".join(ancestor.cmdline()).lower():
                return True
    except Exception:
        pass
    return False


def _start_again_after(pid: int) -> None:
    """Not under the launcher: a hidden helper waits for this process to end, then starts the console again."""
    python = ROOT / ".venv" / "Scripts" / "python.exe"
    python = python if python.exists() else Path(sys.executable)
    logs = Path(os.getenv("JARVIS_HOME") or Path.home() / ".jarvis") / "logs"
    script = (f"Wait-Process -Id {int(pid)} -Timeout 60 -ErrorAction SilentlyContinue; "
              f"$env:JARVIS_NO_BROWSER='1'; "
              f"Start-Process -WindowStyle Hidden -FilePath '{python}' -ArgumentList '-u','chat_interface.py' "
              f"-WorkingDirectory '{ROOT}' -RedirectStandardOutput '{logs / 'restart-out.log'}' "
              f"-RedirectStandardError '{logs / 'restart-err.log'}'")
    subprocess.Popen(["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                     creationflags=_NO_WINDOW, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL)


def _exit_soon(exit: Callable[[int], Any] = os._exit) -> None:
    def later() -> None:
        time.sleep(1.5)  # the reply starts speaking
        deadline = time.monotonic() + 15
        while is_speaking is not None and time.monotonic() < deadline:
            try:
                if not is_speaking():
                    break
            except Exception:
                break
            time.sleep(0.2)
        print("Jarvis: restarting myself, as asked.")
        exit(0)

    threading.Thread(target=later, name="restart-jarvis", daemon=True).start()


def restart_jarvis(exit: Callable[[int], Any] = os._exit) -> str:
    """The approved action: Jarvis ends this process after the reply; the launcher (or a helper) starts it again."""
    if os.getenv("JARVIS_DRY_RUN") == "1":
        return "[dry run] would restart Jarvis."
    if supervised():
        _exit_soon(exit)
        return "Restarting now. I'll be back in about twenty seconds."
    try:
        _start_again_after(os.getpid())
    except OSError as error:
        return f"I couldn't arrange the restart: {error}"
    _exit_soon(exit)
    return "Restarting now. I'll be back in about twenty seconds."


# --- running a command -------------------------------------------------------------------------------------------

def refusal(command: str) -> str | None:
    """Why this command is never run, even approved; None when it may be offered."""
    for pattern, what in _CATASTROPHIC:
        if pattern.search(command):
            return f"I won't run that, even with approval: it looks like {what}."
    return None


def validate(arguments: dict) -> dict:
    """run_command's arguments, cleaned. Raises RuntimeError with a speakable reason."""
    command = str(arguments.get("command") or "").strip()
    if not command:
        raise RuntimeError("Which command should I run?")
    if len(command) > MAX_COMMAND:
        raise RuntimeError("That command is too long.")
    reason = refusal(command)
    if reason:
        raise RuntimeError(reason)
    folder = str(arguments.get("folder") or "").strip().strip('"')
    if folder:
        path = Path(os.path.expandvars(os.path.expanduser(folder)))
        if not path.is_dir():
            raise RuntimeError(f"The folder {folder} doesn't exist.")
        folder = str(path.resolve())
    return {"command": command, "folder": folder}


def run_command(command: str, folder: str = "") -> str:
    """The approved action: one PowerShell command, hidden, no input, with a time limit; its output, secrets hidden."""
    from jarvis.core.secrets import redact

    arguments = validate({"command": command, "folder": folder})
    cwd = arguments["folder"] or str(Path.home())
    try:
        done = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command",
             arguments["command"]],
            cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=COMMAND_TIMEOUT, stdin=subprocess.DEVNULL, creationflags=_NO_WINDOW,
        )
    except subprocess.TimeoutExpired as timeout:
        partial = redact(str(timeout.stdout or "")[-1000:]).strip()
        return (f"The command was still running after {COMMAND_TIMEOUT:.0f} seconds, so I stopped it."
                + (f" Output so far:\n{partial}" if partial else ""))
    except OSError as error:
        return f"I couldn't start PowerShell: {error}"
    output = (done.stdout or "") + (("\n" + done.stderr) if done.stderr.strip() else "")
    output = redact(output.strip())
    if len(output) > MAX_OUTPUT:
        output = "[... start cut ...]\n" + output[-MAX_OUTPUT:]
    status = "Done" if done.returncode == 0 else f"It ended with exit code {done.returncode}"
    return f"{status}." + (f" Output:\n{output}" if output else " No output.")
