"""Make Jarvis start when you log in to Windows (or stop that).

    .venv\\Scripts\\python.exe tools\\install_startup.py           # register (runs on battery too)
    .venv\\Scripts\\python.exe tools\\install_startup.py --remove  # unregister

It registers a Task Scheduler task "Jarvis" that runs `pythonw -m jarvis.launcher` at logon, for this user only,
with normal (not administrator) rights. A Windows service is not used: services cannot reach your microphone and
speakers.
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PYTHONW = ROOT / ".venv" / "Scripts" / "pythonw.exe"


def run_powershell(script: str) -> None:
    subprocess.run(["powershell", "-NoProfile", "-Command", script], check=True)


def install() -> None:
    script = f"""
$action = New-ScheduledTaskAction -Execute '{PYTHONW}' -Argument '-m jarvis.launcher' -WorkingDirectory '{ROOT}'
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit 0 -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)
Register-ScheduledTask -TaskName 'Jarvis' -Action $action -Trigger $trigger -Settings $settings -Description 'Jarvis voice assistant (D:\\JARVIS)' -Force | Out-Null
"""
    run_powershell(script)
    print("Jarvis will start when you log in. Remove with: tools\\install_startup.py --remove")


def remove() -> None:
    run_powershell("Unregister-ScheduledTask -TaskName 'Jarvis' -Confirm:$false")
    print("Jarvis will no longer start at logon.")


if __name__ == "__main__":
    remove() if "--remove" in sys.argv else install()
