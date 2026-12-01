# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L40-45 def _wmi
# L48-53 def current_brightness
# L56-62 def _set_brightness
# L71-94 def brightness
# L97 --- Do Not Disturb ---
# L99-106 def notifications_on
# L109-113 def _set_notifications
# L123-138 def do_not_disturb
# L141 --- radios: Bluetooth and Wi-Fi ---
# L143-157 def _radio
# L160-164 def _run
# L168-170 def bluetooth
# L179-183 def wifi
# L186-188 def wifi_off: The approved action: turn Wi-Fi off (it always asks first; Jarvis goes…
# L192-197 def lock_screen
# ==== END FILE MAP ====
"""Everyday system settings by voice (Roadmap 3.6, D100): brightness, Do Not Disturb, Bluetooth, Wi-Fi, lock.

All of these are instant (level 0) except turning Wi-Fi off: Jarvis's brain, voice and recognition are online, so
with Wi-Fi off it could not hear "turn it back on". That is an action that always asks (`wifi_off`).
- Brightness: Windows' WMI brightness methods (the laptop's own screen; external monitors do not support it).
- Do Not Disturb: Windows' master switch for notification banners (NOC_GLOBAL_SETTING_TOASTS_ENABLED). Turning it on
  also pauses Jarvis's own spoken alerts for up to 8 hours; turning it off resumes them.
- Bluetooth and Wi-Fi: Windows' radio interface (winrt Windows.Devices.Radios), no administrator rights needed.
"""

from __future__ import annotations

import asyncio
import ctypes
import re

from jarvis.core.tools import quick_tool

_NOTIFICATIONS_KEY = r"Software\Microsoft\Windows\CurrentVersion\Notifications\Settings"
_TOASTS = "NOC_GLOBAL_SETTING_TOASTS_ENABLED"


def _wmi():
    import pythoncom
    import win32com.client

    pythoncom.CoInitialize()
    return win32com.client.Dispatch("WbemScripting.SWbemLocator").ConnectServer(".", "root\\WMI")


def current_brightness() -> int | None:
    try:
        values = [int(m.CurrentBrightness) for m in _wmi().ExecQuery("SELECT CurrentBrightness FROM WmiMonitorBrightness")]
        return values[0] if values else None
    except Exception:
        return None


def _set_brightness(level: int) -> None:
    for monitor in _wmi().ExecQuery("SELECT * FROM WmiMonitorBrightnessMethods"):
        # Through COM the arguments must be named (a plain call fails with "Invalid parameter").
        arguments = monitor.Methods_("WmiSetBrightness").InParameters.SpawnInstance_()
        arguments.Timeout = 1
        arguments.Brightness = level
        monitor.ExecMethod_("WmiSetBrightness", arguments)


@quick_tool(
    "brightness",
    "Set or change the laptop screen's brightness: a percentage, or up / down / max / min.",
    {"level": "0 to 100, or up, down, max, min"},
    final=True,
)
def brightness(level: str | int = "") -> str:
    now = current_brightness()
    if now is None:
        return "I couldn't reach the screen's brightness control (it works on the laptop's own screen only)."
    text = str(level).strip().lower()
    if text in {"up", "brighter", "higher"}:
        target = now + 20
    elif text in {"down", "dimmer", "lower"}:
        target = now - 20
    elif text in {"max", "full", "maximum"}:
        target = 100
    elif text in {"min", "minimum", "lowest"}:
        target = 10
    else:
        match = re.search(r"\d+", text)
        if not match:
            return f"The brightness is {now}%. Say a percentage, up or down."
        target = int(match.group())
    target = max(5, min(100, target))  # never fully black: the owner would not see Jarvis to undo it
    try:
        _set_brightness(target)
    except Exception as error:
        return f"I couldn't change the brightness: {error}"
    return f"Brightness set to {target}%."


# --- Do Not Disturb ---------------------------------------------------------------------------------------------

def notifications_on() -> bool:
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _NOTIFICATIONS_KEY) as key:
            return int(winreg.QueryValueEx(key, _TOASTS)[0]) != 0
    except FileNotFoundError:
        return True


def _set_notifications(on: bool) -> None:
    import winreg

    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, _NOTIFICATIONS_KEY) as key:
        winreg.SetValueEx(key, _TOASTS, 0, winreg.REG_DWORD, 1 if on else 0)


@quick_tool(
    "do_not_disturb",
    "Turn Do Not Disturb on or off (Windows notification banners, and Jarvis's own spoken alerts), or say whether "
    "it is on.",
    {"state": "on, off, or status"},
    final=True,
)
def do_not_disturb(state: str = "status") -> str:
    from jarvis.tools import proactive

    wanted = str(state or "status").strip().lower()
    try:
        if wanted in {"on", "enable", "true", "yes"}:
            _set_notifications(False)
            proactive.pause_alerts(8 * 60)
            return "Do Not Disturb is on: no notification banners, and I'll keep quiet for up to 8 hours."
        if wanted in {"off", "disable", "false", "no"}:
            _set_notifications(True)
            proactive.pause_alerts(0)
            return "Do Not Disturb is off: notifications and my alerts are back."
    except OSError as error:
        return f"I couldn't change Do Not Disturb: {error}"
    return "Do Not Disturb is " + ("off." if notifications_on() else "on.")


# --- radios: Bluetooth and Wi-Fi --------------------------------------------------------------------------------

async def _radio(kind_name: str, turn: str | None) -> str:
    from winrt.windows.devices.radios import Radio, RadioAccessStatus, RadioKind, RadioState

    if await Radio.request_access_async() != RadioAccessStatus.ALLOWED:
        return f"Windows didn't let me control {kind_name}. Allow it under Settings, Privacy, Radios."
    kind = RadioKind.BLUETOOTH if kind_name == "Bluetooth" else RadioKind.WI_FI
    radios = [radio for radio in await Radio.get_radios_async() if radio.kind == kind]
    if not radios:
        return f"This laptop has no {kind_name} radio."
    if turn is None:
        return f"{kind_name} is {'on' if radios[0].state == RadioState.ON else 'off'}."
    target = RadioState.ON if turn == "on" else RadioState.OFF
    for radio in radios:
        await radio.set_state_async(target)
    return f"{kind_name} is {turn}."


def _run(coroutine) -> str:
    try:
        return asyncio.run(coroutine)
    except Exception as error:
        return f"I couldn't reach the radio settings: {error}"


@quick_tool("bluetooth", "Turn Bluetooth on or off, or say whether it is on.", {"state": "on, off, or status"}, final=True)
def bluetooth(state: str = "status") -> str:
    wanted = str(state or "status").strip().lower()
    return _run(_radio("Bluetooth", wanted if wanted in {"on", "off"} else None))


@quick_tool(
    "wifi",
    "Turn Wi-Fi on, or say whether it is on. Turning it off is the wifi_off action, which always asks.",
    {"state": "on or status"},
    final=True,
)
def wifi(state: str = "status") -> str:
    wanted = str(state or "status").strip().lower()
    if wanted == "off":
        return "Turning Wi-Fi off needs your approval (it would cut me off): propose the wifi_off action."
    return _run(_radio("Wi-Fi", "on" if wanted == "on" else None))


def wifi_off() -> str:
    """The approved action: turn Wi-Fi off (it always asks first; Jarvis goes deaf until it is back on)."""
    return _run(_radio("Wi-Fi", "off")) + " I'm offline now, so turn it back on from the taskbar when you're done."


@quick_tool("lock_screen", "Lock the laptop (Windows+L).", final=True)
def lock_screen() -> str:
    try:
        ctypes.windll.user32.LockWorkStation()
    except Exception as error:
        return f"I couldn't lock the screen: {error}"
    return "Locked."
