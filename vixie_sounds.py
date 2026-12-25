# vixie. Copyright (C) 2026 Vivek Chandarana <https://vivekchandarana.in>
# SPDX-License-Identifier: GPL-3.0-only
# This notice must be preserved in all copies and modified versions. Additional terms: see NOTICE.
"""The small sounds of the character and of the buttons, the same as on the website. Made here from numbers, no files.

Nothing is opened until the first sound, and the speaker is let go again a few seconds after the last one.
"""
import threading
import time

import numpy as np

RATE = 32000
STEPS = (262, 294, 330, 392, 440, 523, 587, 659)
REST = 4.0  # seconds without a sound before the speaker is let go

on = True            # the switch in Settings
busy_until = 0.0     # the music partner listens to the speakers and must not take these for music
_rng = np.random.default_rng()
audio_lock = threading.Lock()  # the sound library must not open or close two devices at the same time


# --------------------------------------------------------------------------- building blocks
def _time(length):
    return np.arange(int(length * RATE)) / RATE


def _glide(a, b, t, length):
    """Pitch at every moment, and the angle of a wave that follows it."""
    f = a * (b / a) ** (t / length)
    return f, 2 * np.pi * np.cumsum(f) / RATE


def _hit(t, peak, length):
    """Loud at once, then fading."""
    return peak * np.minimum(1.0, t / 0.003) * np.exp(-t / length * 6.0)


def _swell(t, peak, length, top=0.45):
    return peak * np.interp(t / length, (0.0, top, 1.0), (0.0, 1.0, 0.0))


def _tone(a, b, length, peak, kind="sine"):
    t = _time(length)
    _f, w = _glide(a, b, t, length)
    if kind == "sine":
        x = np.sin(w)
    elif kind == "triangle":
        x = 0.8 * (np.sin(w) - np.sin(3 * w) / 9 + np.sin(5 * w) / 25)
    else:  # square and saw, without the harsh top
        ks = (1, 3, 5, 7) if kind == "square" else range(1, 9)
        x = 0.7 * sum(np.sin(k * w) / k for k in ks)
    return x * _hit(t, peak, length)


def _noise(a, b, length, q):
    """Noise around one pitch that glides from a to b."""
    t = _time(length)
    n = len(t)
    f, w = _glide(a, min(b, RATE * 0.45), t, length)
    width = max(60.0, (a + b) / 2 / q / 2)
    lows = np.fft.rfftfreq(n, 1 / RATE)
    shape = 1.0 / (1.0 + (lows / width) ** 4)
    x, y = (np.fft.irfft(np.fft.rfft(_rng.standard_normal(n)) * shape, n) for _ in range(2))
    z = x * np.cos(w) - y * np.sin(w)
    return t, z / (np.std(z) + 1e-9) * 0.35


def _air(a, b, length, peak, q=1.4):
    t, z = _noise(a, b, length, q)
    return z * _hit(t, peak, length)


def _breath(a, b, length, peak, q=1.0):
    t, z = _noise(a, b, length, q)
    return z * _swell(t, peak, length)


def _voice(a, b, length, peak, mouth=900):
    """A humming tone through a mouth that opens and closes."""
    t = _time(length)
    f, w = _glide(a, b, t, length)
    centre = np.interp(t / length, (0.0, 0.35, 1.0), (0.6 * mouth, mouth, 0.55 * mouth))
    x = np.zeros(len(t))
    for k in range(1, 15):
        r = k * f / centre
        x += np.sin(k * w) / k / np.sqrt(1.0 + (3.0 * (r - 1.0 / r)) ** 2)
    return x * _swell(t, peak * 1.6, length, 0.25)


def _mix(*parts):
    """parts: (sound, start in seconds) or just a sound."""
    parts = [p if isinstance(p, tuple) else (p, 0.0) for p in parts]
    out = np.zeros(max(len(s) + int(at * RATE) for s, at in parts))
    for s, at in parts:
        i = int(at * RATE)
        out[i:i + len(s)] += s
    return out


# --------------------------------------------------------------------------- the sounds; v: a little variation, n: which note
def _snore(v, n):
    rattle = [(_tone(88 + i, 70, 0.07, 0.10 * np.sin(np.pi * (i + 1) / 14), "saw"), i * 0.085) for i in range(13)]
    return _mix(_breath(350, 700, 1.15, 0.10, 1.5), *rattle)


SOUNDS = {
    "hover": lambda v, n: _tone(1500 * v, 1900 * v, 0.035, 0.03),
    "press": lambda v, n: _mix(_tone(420 * v, 240 * v, 0.07, 0.13), _tone(1260 * v, 1180 * v, 0.05, 0.03)),
    "on": lambda v, n: _mix(_tone(520, 640, 0.09, 0.09), (_tone(780, 960, 0.14, 0.08), 0.06)),
    "off": lambda v, n: _mix(_tone(760, 640, 0.09, 0.09), (_tone(480, 360, 0.15, 0.08), 0.06)),
    "grab": lambda v, n: _mix(_tone(260, 330, 0.10, 0.10), _air(900, 1500, 0.05, 0.04)),
    "drop": lambda v, n: _mix(_tone(330, 190, 0.12, 0.11), _air(1500, 700, 0.06, 0.05)),
    "kick": lambda v, n: _tone(140, 46, 0.18, 0.22),
    "snare": lambda v, n: _mix(_air(2400 * v, 1500, 0.13, 0.16, 0.8), _tone(210, 150, 0.08, 0.09)),
    "hat": lambda v, n: _air(9000, 8000, 0.05, 0.06, 2),
    "strum": lambda v, n: _mix(*((_tone((196 if n else 165) * k, (196 if n else 165) * k * 0.998, 0.42, 0.055, "triangle"), i * 0.013)
                                 for i, k in enumerate((1, 1.5, 2, 2.52)))),
    "key": lambda v, n: _mix(_tone(STEPS[n % 8], STEPS[n % 8], 0.36, 0.09, "triangle"), _tone(STEPS[n % 8] * 2, STEPS[n % 8] * 2, 0.2, 0.02)),
    "boing": lambda v, n: _tone(190 * v, 480 * v, 0.22, 0.09),
    "land": lambda v, n: _tone(150, 70, 0.09, 0.13),
    "swish": lambda v, n: _breath(700 * v, 1700 * v, 0.2, 0.09),
    "yawn": lambda v, n: _mix(_voice(230, 340, 0.6, 0.11, 800), (_voice(340, 130, 0.95, 0.12, 1000), 0.55), (_breath(900, 400, 0.9, 0.04), 0.6)),
    "stretch": lambda v, n: _voice(170, 330, 1.0, 0.09, 600),
    "tap": lambda v, n: _mix(_tone(230 * v, 140, 0.05, 0.12), _air(1800, 900, 0.03, 0.04)),
    "crunch": lambda v, n: _mix(*((_air((1500 + 2600 * _rng.random()) * v, 900, 0.05, 0.17, 1.2), i * 0.035) for i in range(4))),
    "chew": lambda v, n: _air(800 * v, 420, 0.07, 0.12, 1.6),
    "sip": lambda v, n: _mix(_breath(1700, 3600, 0.75, 0.07, 5), (_breath(500, 900, 0.6, 0.03, 6), 0.1)),
    "ahh": lambda v, n: _mix(_voice(290, 200, 0.55, 0.09, 950), _breath(1200, 700, 0.5, 0.03)),
    "ha": lambda v, n: _mix(_voice(330 * v, 250 * v, 0.14, 0.15, 1100), _breath(1500, 900, 0.1, 0.03)),
    "pop": lambda v, n: _tone(420 * v, 900 * v, 0.08, 0.10),
    "stomp": lambda v, n: _mix(_tone(120 * v, 48, 0.15, 0.22), _air(600, 250, 0.06, 0.07)),
    "steam": lambda v, n: _breath(3600, 6800, 0.45, 0.07, 0.8),
    "whistle": lambda v, n: _mix(_tone(STEPS[n % 8] * 3.84, STEPS[n % 8] * 4, 0.3, 0.04), _breath(STEPS[n % 8] * 4, STEPS[n % 8] * 4, 0.2, 0.01, 8)),
    "hm": lambda v, n: _mix(_voice(170, 165, 0.2, 0.12, 420), (_voice(180, 300, 0.3, 0.12, 480), 0.24)),
    "catch": lambda v, n: _mix(_tone(520 * v, 300 * v, 0.06, 0.10), _air(1500, 800, 0.03, 0.04)),
    "snore": _snore,
    "breathe": lambda v, n: _mix(_breath(900, 420, 1.0, 0.06, 1.2), (_tone(1250, 820, 0.85, 0.02), 0.1)),
    "startle": lambda v, n: _mix(_tone(340, 1100, 0.14, 0.11), _air(2000, 5000, 0.06, 0.05)),
    "sniff": lambda v, n: _mix(_voice(260, 420, 0.5, 0.10, 900), (_voice(300, 520, 0.4, 0.11, 1000), 0.6)),
    "sneeze": lambda v, n: _mix(_air(3000, 1200, 0.28, 0.24, 0.7), _voice(420, 190, 0.3, 0.16, 1100)),
}


# --------------------------------------------------------------------------- playing
class _Speaker:
    """Mixes what sounds at the same time into one stream."""

    def __init__(self):
        self.lock = threading.Lock()
        self.wake = threading.Event()
        self.voices = []   # [samples, position]
        self.waiting = []  # wishes for the worker: (name, n, loud, when, always)
        self.used = 0.0
        self.thread = None
        self.stream = None
        self.change = False  # another speaker was chosen

    def add(self, name, n, loud, always=False):
        with self.lock:
            self.waiting = self.waiting[-6:] + [(name, n, loud, time.monotonic(), always)]
            if self.thread is None:
                self.thread = threading.Thread(target=self._work, daemon=True)
                self.thread.start()
        self.wake.set()

    def hush(self):
        with self.lock:
            self.voices, self.waiting = [], []

    def _fill(self, out, frames, _time_info, _status):
        mixed = np.zeros(frames)
        with self.lock:
            for v in self.voices:
                part = v[0][v[1]:v[1] + frames]
                mixed[:len(part)] += part
                v[1] += frames
            self.voices = [v for v in self.voices if v[1] < len(v[0])]
            if self.voices:
                self.used = time.monotonic()
        out[:, 0] = np.tanh(mixed)

    def _open(self, sd):
        import vixie_devices
        for name in dict.fromkeys((vixie_devices.chosen[vixie_devices.SPEAKER], "")):  # a speaker that is gone: the Windows default
            try:
                how = {**vixie_devices.how_to_open(vixie_devices.SPEAKER, name), "samplerate": RATE}
                stream = sd.OutputStream(channels=1, dtype="float32", latency=0.06, callback=self._fill, **how)
                stream.start()
                return stream
            except Exception as e:
                problem = e
        raise problem

    def _work(self):
        """Opening the speaker takes a moment, so it never happens on the UI thread."""
        global busy_until
        import sounddevice as sd
        while True:
            self.wake.wait(1.0 if self.stream is not None else None)
            self.wake.clear()
            with self.lock:
                wishes, self.waiting = self.waiting, []
            if self.change:
                self.change = False
                with audio_lock:
                    let_go()
            for name, n, loud, when, always in wishes:
                if not (on or always) or time.monotonic() - when > 0.5:
                    continue  # too late to fit the movement
                try:
                    x = SOUNDS[name](0.96 + 0.08 * _rng.random(), n) * loud
                    if self.stream is None:
                        with audio_lock:
                            self.stream = self._open(sd)
                except Exception as e:  # no speaker: stay quiet
                    print(f"[Sound] {e}")
                    self.stream = None
                    continue
                self.used = time.monotonic()
                busy_until = max(busy_until, self.used + len(x) / RATE + 0.45)  # it comes back a little late
                with self.lock:
                    self.voices = self.voices[-7:] + [[x, 0]]
            if self.stream is not None and time.monotonic() - self.used > REST:
                with audio_lock:
                    let_go()


def let_go():
    """Close the speaker. Only while holding audio_lock."""
    stream, _speaker.stream = _speaker.stream, None
    if stream is not None:
        try:
            stream.close()
        except Exception:
            pass


_speaker = _Speaker()
_last_hover = 0.0


def play(name, n=0, loud=1.0, always=False):
    """always: also when the sounds are switched off, for trying a speaker."""
    global _last_hover
    if not (on or always) or loud <= 0.0:
        return
    if name == "hover":
        now = time.monotonic()
        if now - _last_hover < 0.06:
            return
        _last_hover = now
    _speaker.add(name, n, loud, always)


def use_other_speaker():
    """The next sound comes from the speaker chosen in Settings."""
    _speaker.change = True


def set_on(value):
    global on
    on = bool(value)
    if not on:
        _speaker.hush()


_call = (0.0, False)


def in_a_call():
    """Is another program using the microphone right now? Then the character keeps quiet: it would be heard in the
    meeting. Windows notes this for its own microphone sign in the taskbar."""
    global _call
    now = time.monotonic()
    if now - _call[0] < 3.0:
        return _call[1]
    import winreg
    root = r"Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\microphone"
    busy = False

    def look(path):
        nonlocal busy
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as key:
                for i in range(winreg.QueryInfoKey(key)[0]):
                    name = winreg.EnumKey(key, i)
                    if name == "NonPackaged":
                        look(path + "\\" + name)
                        continue
                    try:
                        with winreg.OpenKey(key, name) as app:
                            started = winreg.QueryValueEx(app, "LastUsedTimeStart")[0]
                            if started and winreg.QueryValueEx(app, "LastUsedTimeStop")[0] == 0:
                                busy = True
                    except OSError:
                        pass
        except OSError:
            pass

    look(root)
    _call = (now, busy)
    return busy
