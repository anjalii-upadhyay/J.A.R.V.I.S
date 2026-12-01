# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L31-39 def _run
# L42-52 def _session: The media session to control: one matching `prefer` (e.g. "chrome"), el…
# L55-60 def _describe
# L63-114 def _control
# L117-122 def control: play, pause, play_pause, next, previous, rewind, forward, restart, seek…
# L128-135 def press_volume
# L138-156 def _now_playing
# L159-163 def now_playing
# L166-175 def _endpoint
# L178-186 def get_volume: The system volume as a percentage.
# L189-199 def set_volume: Set the system volume to an exact percentage (0 to 100) and return what…
# ==== END FILE MAP ====
"""Control whatever is playing through Windows' own media controls (the media panel on the taskbar), D78.

Chrome reports a YouTube video (and Spotify, VLC and others report theirs) to Windows, so Jarvis can play, pause,
skip and seek it directly, whichever window is in front. Key presses could not do that: they go to the window in
front, which was Jarvis's own window. Volume uses the real volume keys through the Windows API.
"""

from __future__ import annotations

import asyncio
from datetime import timedelta

TICKS_PER_SECOND = 10_000_000  # Windows media positions are in 100-nanosecond ticks
PLAYING, PAUSED = 4, 5
_last_jump: list = []  # [position, monotonic time] of Jarvis's last jump


def _run(coroutine):
    try:
        return asyncio.run(coroutine)
    except RuntimeError:  # already inside an event loop (should not happen in a tool thread)
        loop = asyncio.new_event_loop()
        try:
            return loop.run_until_complete(coroutine)
        finally:
            loop.close()


async def _session(prefer: str = ""):
    """The media session to control: one matching `prefer` (e.g. "chrome"), else the one Windows calls current."""
    from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as Manager

    manager = await Manager.request_async()
    sessions = list(manager.get_sessions())
    if prefer:
        for session in sessions:
            if prefer.lower() in (session.source_app_user_model_id or "").lower():
                return session
    return manager.get_current_session() or (sessions[0] if sessions else None)


async def _describe(session) -> str:
    try:
        props = await session.try_get_media_properties_async()
        return props.title or "the media"
    except Exception:
        return "the media"


async def _control(command: str, seconds: float, prefer: str) -> str:
    session = await _session(prefer)
    if session is None:
        return "Nothing is playing that I can control."
    title = await _describe(session)
    status = session.get_playback_info().playback_status
    if command in {"play", "resume"}:
        ok = await session.try_play_async()
        return f"Playing {title}." if ok else f"Couldn't play {title}."
    if command == "pause":
        ok = await session.try_pause_async()
        return f"Paused {title}." if ok else f"Couldn't pause {title}."
    if command in {"play_pause", "toggle"}:
        ok = await session.try_toggle_play_pause_async()
        now = "Paused" if status == PLAYING else "Playing"
        return f"{now} {title}." if ok else f"Couldn't toggle {title}."
    if command == "next":
        return "Next track." if await session.try_skip_next_async() else "That player has no next track."
    if command == "previous":
        return "Previous track." if await session.try_skip_previous_async() else "That player has no previous track."
    if command in {"rewind", "forward", "restart", "seek"}:
        timeline = session.get_timeline_properties()
        position, end = timeline.position, timeline.end_time
        # Chrome reports the position only now and then: after Jarvis's own jump, use where it put the video, and
        # while playing, add the time that passed since.
        import time

        playing = status == PLAYING
        if _last_jump and time.monotonic() - _last_jump[1] < 30:
            position = _last_jump[0] + (timedelta(seconds=time.monotonic() - _last_jump[1]) if playing else timedelta(0))
        elif playing:
            try:
                from datetime import datetime, timezone

                position += datetime.now(timezone.utc) - timeline.last_updated_time
            except Exception:
                pass
        if command == "restart":
            target = timedelta(0)
        elif command == "seek":
            target = timedelta(seconds=max(0.0, seconds))
        else:
            step = timedelta(seconds=seconds if command == "forward" else -seconds)
            target = max(timedelta(0), min(end, position + step)) if end else max(timedelta(0), position + step)
        ok = await session.try_change_playback_position_async(int(target.total_seconds() * TICKS_PER_SECOND))
        if ok:
            _last_jump[:] = [target, time.monotonic()]
        if command == "restart" and ok:
            await session.try_play_async()
        where = f"{int(target.total_seconds()) // 60}:{int(target.total_seconds()) % 60:02d}"
        return f"{title}: now at {where}." if ok else f"That player won't let me jump around in {title}."
    return "Unknown media command."


def control(command: str, seconds: float = 10, prefer: str = "") -> str:
    """play, pause, play_pause, next, previous, rewind, forward, restart, seek (seconds = absolute position)."""
    try:
        return _run(_control(command, seconds, prefer))
    except Exception as error:
        return f"Media control failed: {error}"


VK = {"up": 0xAF, "down": 0xAE, "mute": 0xAD}  # each up/down press is 2 % on Windows


def press_volume(command: str, count: int = 1) -> None:
    import win32api
    import win32con

    code = VK[command]
    for _ in range(1 if command == "mute" else count):
        win32api.keybd_event(code, 0, 0, 0)
        win32api.keybd_event(code, 0, win32con.KEYEVENTF_KEYUP, 0)


async def _now_playing() -> str:
    from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as Manager

    manager = await Manager.request_async()
    lines = []
    for session in manager.get_sessions():
        try:
            props = await session.try_get_media_properties_async()
        except Exception:
            continue
        status = session.get_playback_info().playback_status
        timeline = session.get_timeline_properties()
        state = {PLAYING: "playing", PAUSED: "paused"}.get(status, "stopped")
        app = (session.source_app_user_model_id or "an app").split("!")[0].replace(".exe", "")
        where = f"{int(timeline.position.total_seconds()) // 60}:{int(timeline.position.total_seconds()) % 60:02d}"
        length = f"{int(timeline.end_time.total_seconds()) // 60}:{int(timeline.end_time.total_seconds()) % 60:02d}"
        artist = f" by {props.artist}" if props.artist else ""
        lines.append(f"{props.title}{artist} in {app}: {state}, at {where} of {length}")
    return "\n".join(lines) or "Nothing is playing."


def now_playing() -> str:
    try:
        return _run(_now_playing())
    except Exception as error:
        return f"Couldn't check what is playing: {error}"


def _endpoint():
    from pycaw.pycaw import AudioUtilities

    speakers = AudioUtilities.GetSpeakers()
    if hasattr(speakers, "EndpointVolume"):  # current pycaw wraps the device
        return speakers.EndpointVolume
    from comtypes import CLSCTX_ALL
    from pycaw.pycaw import IAudioEndpointVolume

    return speakers.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None).QueryInterface(IAudioEndpointVolume)


def get_volume() -> int:
    """The system volume as a percentage."""
    import comtypes

    comtypes.CoInitialize()
    try:
        return round(_endpoint().GetMasterVolumeLevelScalar() * 100)
    finally:
        comtypes.CoUninitialize()


def set_volume(percent: float) -> int:
    """Set the system volume to an exact percentage (0 to 100) and return what it is now."""
    import comtypes

    comtypes.CoInitialize()
    try:
        endpoint = _endpoint()
        endpoint.SetMasterVolumeLevelScalar(max(0.0, min(100.0, float(percent))) / 100.0, None)
        return round(endpoint.GetMasterVolumeLevelScalar() * 100)
    finally:
        comtypes.CoUninitialize()
