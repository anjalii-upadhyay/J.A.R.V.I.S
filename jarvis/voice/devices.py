"""Choosing the microphone and speaker: JARVIS_INPUT_DEVICE / JARVIS_OUTPUT_DEVICE to PyAudio device numbers."""


def pick_audio_device(setting: str | None, *, output: bool) -> int | None:
    """Turn JARVIS_INPUT_DEVICE / JARVIS_OUTPUT_DEVICE into a PyAudio device index.

    Accepts a device number ("7") or part of a device name ("realme", "speaker"). Returns None when
    the setting is empty, which means "use the Windows default". Run `python bot.py --devices` to see the list.
    """
    import pyaudio

    if not setting:
        return None
    if setting.strip().isdigit():
        return int(setting)
    pa = pyaudio.PyAudio()
    try:
        for i in range(pa.get_device_count()):
            info = pa.get_device_info_by_index(i)
            channels = info["maxOutputChannels" if output else "maxInputChannels"]
            if channels > 0 and setting.lower() in info["name"].lower():
                return i
    finally:
        pa.terminate()
    raise RuntimeError(f"No {'output' if output else 'input'} audio device matches {setting!r}. Run: python bot.py --devices")


def list_audio_devices():
    import pyaudio

    pa = pyaudio.PyAudio()
    for i in range(pa.get_device_count()):
        info = pa.get_device_info_by_index(i)
        api = pa.get_host_api_info_by_index(info["hostApi"])["name"]
        if api == "MME":
            print(f"{i:3}  in={info['maxInputChannels']} out={info['maxOutputChannels']}  {info['name']}")
    pa.terminate()
