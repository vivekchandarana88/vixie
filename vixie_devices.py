# vixie. Copyright (C) 2026 Vivek Chandarana <https://vivekchandarana.in>
# SPDX-License-Identifier: GPL-3.0-only
# This notice must be preserved in all copies and modified versions. Additional terms: see NOTICE.
"""Which microphone vixie hears and which speaker it uses. "" means: whatever Windows uses right now.

The Windows default goes through the sound mapper, which follows the user when a headset is plugged in while vixie
runs. A chosen device is found by its name, because its number changes whenever something is plugged in or out.
"""
import sounddevice as sd

import vixie_sounds

MIC, SPEAKER = "microphone", "speaker"
chosen = {MIC: "", SPEAKER: ""}
_CHANNELS = {MIC: "max_input_channels", SPEAKER: "max_output_channels"}


def _kind_of_list(name):
    return next((i for i, h in enumerate(sd.query_hostapis()) if name in h["name"]), -1)


def names(kind):
    """All devices with their full names, each once."""
    api = _kind_of_list("WASAPI")
    return list(dict.fromkeys(d["name"] for d in sd.query_devices() if d["hostapi"] == api and d[_CHANNELS[kind]]))


def look_again():
    """Windows' list is only read once by the sound library. Only while holding audio_lock, and with nothing open."""
    vixie_sounds.let_go()
    sd._terminate()
    sd._initialize()


def how_to_open(kind, name=None):
    """What a stream needs for this device. LookupError when it is not there."""
    name = chosen[kind] if name is None else name
    devices = list(enumerate(sd.query_devices()))
    if name:
        api = _kind_of_list("WASAPI")
        for i, d in devices:
            if d["hostapi"] == api and d[_CHANNELS[kind]] and d["name"] == name:
                return {"device": i, "samplerate": int(d["default_samplerate"]), "extra_settings": sd.WasapiSettings(auto_convert=True)}
        raise LookupError(f"{name} is not connected")
    api = _kind_of_list("MME")
    for i, d in devices:
        if d["hostapi"] == api and d[_CHANNELS[kind]] and "mapper" in d["name"].lower():
            return {"device": i, "samplerate": 48000}
    return {"device": None, "samplerate": 48000}


def open_mic(callback, name=None, blocksize=1024):
    """A running stream of the microphone. Only while holding audio_lock. Tries again with a fresh list, a headset may
    be new, and then takes the Windows default: a headset left at home must not make vixie deaf."""
    name = chosen[MIC] if name is None else name
    last = None
    for wish, fresh in ((name, False), (name, True), ("", False)):
        try:
            if fresh:
                look_again()
            stream = sd.InputStream(channels=1, dtype="float32", blocksize=blocksize, callback=callback, **how_to_open(MIC, wish))
            stream.start()
            return stream
        except Exception as e:
            last = e
    raise last
