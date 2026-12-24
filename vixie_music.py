"""Listens to what the computer is playing (never the microphone) so vixie can dance to it.

While nothing plays it only reads Windows' own volume meter twice a second. The sound itself is opened
only while the robot is on screen, is analysed in memory, and is never stored or sent anywhere.
"""
import ctypes
import ctypes.wintypes as wt
import math
import os
import threading
import time
import uuid

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np

from vixie_ears import USUAL, SoundTagger

_ole = ctypes.WinDLL("ole32")
_shell = ctypes.WinDLL("shell32")
_ole.CoCreateInstance.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wt.DWORD, ctypes.c_void_p, ctypes.c_void_p]
_ole.CoCreateInstance.restype = ctypes.HRESULT
_ole.CoTaskMemFree.argtypes = [ctypes.c_void_p]
_ole.CoInitializeEx.argtypes = [ctypes.c_void_p, wt.DWORD]


def _guid(text):
    return (ctypes.c_ubyte * 16).from_buffer_copy(uuid.UUID(text).bytes_le)


_ENUM_CLASS = _guid("BCDE0395-E52F-467C-8E3D-C4579291692E")
_ENUM = _guid("A95664D2-9614-4F35-A746-DE8DB63617E6")
_CLIENT = _guid("1CB9AD4C-DBFA-4C32-B178-C2F568A703B2")
_CAPTURE = _guid("C8ADBD64-E71E-48A0-A4DE-185C395CD317")
_METER = _guid("C02216F6-8C67-4B5B-9D00-D008E73E0064")
_P, _PP = ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)


class _WaveFormat(ctypes.Structure):
    _pack_ = 1
    _fields_ = [("tag", wt.WORD), ("channels", wt.WORD), ("rate", wt.DWORD), ("bytes_per_sec", wt.DWORD),
                ("block", wt.WORD), ("bits", wt.WORD), ("extra", wt.WORD)]


class _Com:
    """Minimal COM pointer: call a vtable slot, raise OSError on failure, release once."""

    def __init__(self, ptr):
        self.ptr = ptr

    def call(self, slot, types, *args):
        table = ctypes.cast(self.ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        return ctypes.WINFUNCTYPE(ctypes.HRESULT, _P, *types)(table[slot])(self.ptr, *args)

    def get(self, slot, types, *args):
        out = ctypes.c_void_p()
        self.call(slot, [*types, _PP], *args, ctypes.byref(out))
        return _Com(out)

    def release(self):
        if self.ptr:
            table = ctypes.cast(self.ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
            ctypes.WINFUNCTYPE(wt.ULONG, _P)(table[2])(self.ptr)
            self.ptr = None


def _enumerator():
    ptr = ctypes.c_void_p()
    _ole.CoCreateInstance(_ENUM_CLASS, None, 1, _ENUM, ctypes.byref(ptr))
    return _Com(ptr)


def _all_outputs():
    """Every speaker/headphone device in use, loudest first."""
    enum, found = _enumerator(), []
    try:
        many = enum.get(3, [ctypes.c_int, wt.DWORD], 0, 1)
        try:
            n = wt.UINT()
            many.call(3, [ctypes.POINTER(wt.UINT)], ctypes.byref(n))
            for i in range(n.value):
                try:
                    found.append(_Output(many.get(4, [wt.UINT], i)))
                except OSError:
                    pass
        finally:
            many.release()
    finally:
        enum.release()
    return sorted(found, key=lambda o: -o.peak())


class _Output:
    """One speaker/headphone device: its volume meter and, on demand, its sound. Default: the main one."""

    def __init__(self, device=None):
        self.client = self.capture = self.meter = None
        if device is None:
            enum = _enumerator()
            try:
                device = enum.get(4, [ctypes.c_int, ctypes.c_int], 0, 1)
            finally:
                enum.release()
        self.device = device
        self.id = self._id(device)
        self.meter = self._activate(_METER)

    @staticmethod
    def _id(device):
        s = ctypes.c_void_p()
        device.call(5, [_PP], ctypes.byref(s))
        text = ctypes.wstring_at(s.value)
        _ole.CoTaskMemFree(s)
        return text

    def _activate(self, iid):
        return self.device.get(3, [_P, wt.DWORD, _P], iid, 1, None)

    def peak(self):
        v = ctypes.c_float()
        self.meter.call(3, [ctypes.POINTER(ctypes.c_float)], ctypes.byref(v))
        return v.value

    def open(self):
        self.client = self._activate(_CLIENT)
        fmt = ctypes.c_void_p()
        self.client.call(8, [_PP], ctypes.byref(fmt))
        try:
            f = ctypes.cast(fmt, ctypes.POINTER(_WaveFormat)).contents
            self.rate, self.channels, self.bits = f.rate, f.channels, f.bits
            # Shared mode, loopback, 200 ms buffer
            self.client.call(3, [ctypes.c_int, wt.DWORD, ctypes.c_longlong, ctypes.c_longlong, _P, _P],
                             0, 0x00020000, 2_000_000, 0, fmt, None)
        finally:
            _ole.CoTaskMemFree(fmt)
        self.capture = self.client.get(14, [_P], _CAPTURE)
        self.client.call(10, [])

    def read(self):
        """All waiting samples, one column per channel."""
        parts = []
        n = wt.UINT()
        while True:
            self.capture.call(5, [ctypes.POINTER(wt.UINT)], ctypes.byref(n))
            if not n.value:
                break
            data, flags = ctypes.c_void_p(), wt.DWORD()
            self.capture.call(3, [_PP, ctypes.POINTER(wt.UINT), ctypes.POINTER(wt.DWORD), _P, _P],
                              ctypes.byref(data), ctypes.byref(n), ctypes.byref(flags), None, None)
            if flags.value & 2:
                parts.append(np.zeros((n.value, self.channels), np.float32))
            else:
                raw = ctypes.string_at(data, n.value * self.channels * self.bits // 8)
                if self.bits == 32:
                    x = np.frombuffer(raw, np.float32)
                else:
                    x = np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0
                parts.append(x.reshape(-1, self.channels))
            self.capture.call(4, [wt.UINT], n.value)
        return np.concatenate(parts) if parts else np.zeros((0, self.channels), np.float32)

    def close_sound(self):
        if self.client is not None:
            try:
                self.client.call(11, [])
            except OSError:
                pass
        for c in (self.capture, self.client):
            if c is not None:
                c.release()
        self.capture = self.client = None

    def close(self):
        self.close_sound()
        for c in (self.meter, self.device):
            if c is not None:
                c.release()


class _Onset:
    """Finds sudden rises in one part of the sound (kick, snare or hi-hat)."""

    def __init__(self, hz, low, high, gap):
        self.cut = slice(int(np.searchsorted(hz, low)), max(int(np.searchsorted(hz, low)) + 1, int(np.searchsorted(hz, high))))
        self.gap = gap
        self.prev = None
        self.mean = self.dev = 0.05
        self.last = -9.0
        self.strength = 0.0  # this hop's rise compared with what is usual
        self.count, self.power = 0, 0.0
        self.rate = 0.0      # hits per second, slowly averaged

    def feed(self, mag, loud, t, dt):
        now = math.log1p(300.0 * float(mag[self.cut].mean()) / loud)
        rise = max(0.0, now - self.prev) if self.prev is not None else 0.0
        self.prev = now if self.prev is None else max(now, self.prev + (now - self.prev) * 0.35)
        self.strength = rise / (self.mean + 1.5 * self.dev + 0.02)
        hit = self.strength > 1.6 and rise > 0.16 and t - self.last > self.gap
        k = dt / 1.5
        self.dev += (abs(rise - self.mean) - self.dev) * k
        self.mean += (rise - self.mean) * k
        self.rate += ((1.0 / dt if hit else 0.0) - self.rate) * dt / 2.5
        if hit:
            self.last = t
            self.count += 1
            self.power = min(1.0, 0.35 + 0.65 * rise / 1.6)
        return hit


class _Character:
    """Who is making the music: a singer, somebody talking, and which instrument leads.

    Fed about three times a second by the trained sound recogniser. One look can be wrong, so everything is
    judged over the last seconds: singing must last before it counts, and the leading instrument of a song
    only changes when another one is clearly ahead for a while.
    """

    def __init__(self):
        self.reset()

    def reset(self):
        self.sing = self.talk = -4.0
        self.tune = 0.3  # how much this sounds like music at all
        self.singing = self.talking = False
        self.lead = None
        self.rise = {k: 0.0 for k in USUAL}
        self.looks = 0
        self.rival, self.rival_time = None, 0.0

    def hear(self, found, dt):
        dt = min(dt, 1.0)
        log = {k: math.log10(v + 1e-5) for k, v in found.items()}
        k = 1.0 - math.exp(-dt / (0.55 if log["singing"] > self.sing else 0.9))
        self.sing += (log["singing"] - self.sing) * k
        sang, self.singing = self.singing, self.sing > (-2.15 if self.singing else -1.65)
        if sang and not self.singing:
            self.lead, self.looks = None, 0  # who plays now that the singer is quiet? Listen afresh
        self.talk += (log["speech"] - self.talk) * (1.0 - math.exp(-dt / 1.2))
        self.tune += (found["music"] - self.tune) * (1.0 - math.exp(-dt / 1.5))
        self.talking = self.talk > (-1.5 if self.talking else -0.8) and self.tune < (0.5 if self.talking else 0.3)
        if found["music"] < 0.4:
            return  # no music, no instrument
        self.looks += 1
        pace = max(1.0 / self.looks, 1.0 - math.exp(-dt / 3.0))
        for name, usual in USUAL.items():
            self.rise[name] += (log[name] - usual - self.rise[name]) * pace
        best = max(self.rise, key=self.rise.get)
        if self.lead is None:
            if self.looks >= 3:
                self.lead = best
        elif best != self.lead and self.rise[best] > self.rise[self.lead] + 0.45:
            self.rival_time = self.rival_time + dt if best == self.rival else 0.0
            self.rival = best
            if self.rival_time > 1.5:
                self.lead, self.rival_time = best, 0.0
        else:
            self.rival_time = 0.0


class MusicMind:
    """Listens like a dancer: spectrum, loudness, drums, tempo and the character of the moment."""
    BARS, SIZE, HOP = 26, 2048, 512
    RANGE = 40.0  # dB from a dark column to a full one

    def __init__(self, rate):
        self.rate = rate
        self.dt = self.HOP / rate
        self.buf = np.zeros(self.SIZE, np.float32)
        self.pending = np.zeros(0, np.float32)
        self.win = np.hanning(self.SIZE).astype(np.float32)
        self.short = np.hanning(self.SIZE // 2).astype(np.float32)
        hz = np.fft.rfftfreq(self.SIZE, 1.0 / rate)
        fast = np.fft.rfftfreq(self.SIZE // 2, 1.0 / rate)
        edges = np.geomspace(42, 13000, self.BARS + 1)
        at = np.searchsorted(hz, edges)
        self.cuts = [slice(int(a), max(int(a) + 1, int(b))) for a, b in zip(at, at[1:])]
        self.tilt = np.linspace(-3.0, 15.0, self.BARS)  # music is quieter up high; ears are not
        self.voice_cut = slice(int(np.searchsorted(hz, 300)), int(np.searchsorted(hz, 3400)))
        self.bars = np.zeros(self.BARS)
        self.usual = np.full(self.BARS, -60.0)
        self.top = -30.0
        self.kick, self.snare = _Onset(fast, 35, 140, 0.20), _Onset(fast, 1200, 5000, 0.18)
        self.hat = _Onset(fast, 7000, 14000, 0.09)
        self.t = 0.0
        self.rms, self.quiet = 0.0, 0.5   # quiet: seconds without any sound (nothing heard yet)
        self.loud, self.calm = 1e-3, 1e-3  # loudness of the last seconds / of the whole song
        self.level = self.energy = 0.0
        self.low = self.mid = self.high = 0.0
        self.voice = 0.0
        self.recent = np.zeros(SoundTagger.need(rate), np.float32)  # the last second, for the recogniser
        self.character = _Character()
        self.env = np.zeros(int(6.0 / self.dt))
        self.deep = self.env.copy()  # bass drum only
        self.period, self.steady = 0.5, 0.0
        self.next_beat = 0.0
        self.beats, self.power = 0, 0.6
        self._think = 0
        self._solo = 0.0

    def feed(self, x):
        """x: samples in one column per channel, or mono."""
        if x.ndim == 2:
            x = x.mean(axis=1)
        self.recent = np.concatenate((self.recent, x))[-len(self.recent):]
        x = np.concatenate((self.pending, x))
        while len(x) >= self.HOP:
            self._hop(x[:self.HOP])
            x = x[self.HOP:]
        self.pending = x

    @staticmethod
    def _ease(v, to, dt, tau):
        return v + (to - v) * (1.0 - math.exp(-dt / tau))

    def _hop(self, x):
        dt = self.dt
        self.t += dt
        self.buf = np.concatenate((self.buf[self.HOP:], x))
        self.rms = float(np.sqrt(np.mean(x * x)))
        self.quiet = self.quiet + dt if self.rms < 1.5e-4 else 0.0
        if self.quiet > 0.06:  # the song paused: everything falls, nothing is imagined
            self.bars *= math.exp(-dt / 0.07)
            self.level *= math.exp(-dt / 0.08)
            self.low, self.mid, self.high = (v * math.exp(-dt / 0.08) for v in (self.low, self.mid, self.high))
            self.voice *= math.exp(-dt / 0.08)
            if 0.6 < self.quiet < 0.6 + 2 * dt:
                self.character.reset()  # the next sound may be another song
            self.env = np.append(self.env[1:], 0.0)
            self.deep = np.append(self.deep[1:], 0.0)
            self.steady *= math.exp(-dt / 0.5)
            return
        self.loud = max(self.loud * 0.5 ** (dt / 1.5), self.rms, 2e-4)
        self.calm = self._ease(self.calm, self.rms, dt, 9.0 if self.t > 2 else 0.4)
        self.energy = self._ease(self.energy, min(1.6, self._short_rms() / (self.calm + 1e-6)) - 0.35, dt, 0.3)

        # Columns: true loudness of 26 slices from bass to treble. One shared scale keeps their
        # differences; a small push for sudden changes makes every column answer to its own notes.
        mag = np.abs(np.fft.rfft(self.buf * self.win))
        db = 20 * np.log10(np.array([mag[c].max() for c in self.cuts]) + 1e-7) + self.tilt
        self.top = max(self.top - 2.5 * dt, float(db.max()))
        self.usual += (db - self.usual) * dt / 1.2
        height = (db - self.top + self.RANGE) / self.RANGE
        want = np.clip(height, 0, 1) ** 1.7 * 0.90 + np.clip((db - self.usual) / 14.0, 0, 1) * 0.20 * (height > 0.1)
        want = np.clip(want, 0, 1)
        self.bars += (want - self.bars) * np.where(want > self.bars, 1 - math.exp(-dt / 0.035), 1 - math.exp(-dt / 0.15))
        self.level = self._ease(self.level, min(1.0, (self.rms / self.loud) ** 0.8), dt, 0.05)
        n = self.BARS
        self.low, self.mid, self.high = float(self.bars[:n // 4].mean()), float(self.bars[n // 4:2 * n // 3].mean()), float(self.bars[2 * n // 3:].mean())

        v = mag[self.voice_cut]
        now = float(np.sqrt(np.mean(v * v))) / self.loud
        self.voice = self._ease(self.voice, min(1.0, now / 40.0), dt, 0.05)

        # Drums, on a shorter window so hits are felt on time
        quick = np.abs(np.fft.rfft(self.buf[-self.SIZE // 2:] * self.short))
        size = self.SIZE / 2 * self.loud
        kick = self.kick.feed(quick, size, self.t, dt)
        self.snare.feed(quick, size, self.t, dt)
        self.hat.feed(quick, size, self.t, dt)
        push = min(3.0, self.kick.strength) + 0.6 * min(3.0, self.snare.strength) + 0.15 * min(3.0, self.hat.strength)
        self.env = np.append(self.env[1:], push)
        self.deep = np.append(self.deep[1:], min(3.0, self.kick.strength) if self.kick.strength > 0.8 else 0.0)
        self._think += 1
        if self._think % 40 == 0 and self.t > 2.5:
            self._find_tempo()
        self._count_beats(kick)

    def _short_rms(self):
        return float(np.sqrt(np.mean(self.buf * self.buf)))

    def _find_tempo(self):
        """Tempo from how well the hits of the last six seconds repeat; phase from where they fall."""
        e = np.convolve(self.env, (0.1, 0.24, 0.32, 0.24, 0.1), "same")  # players are never exact to 10 ms
        e = e - e.mean()
        size = 2 * len(e)
        spec = np.fft.rfft(e, size)
        repeat = np.fft.irfft(spec * np.conj(spec), size)[:len(e)]
        if repeat[0] <= 1e-6:
            self.steady *= 0.8
            return
        repeat = repeat / repeat[0]
        lags = np.arange(int(60 / 185 / self.dt), int(60 / 62 / self.dt))
        double = repeat[np.minimum(2 * lags, len(e) - 1)]
        score = (repeat[lags] + 0.5 * double) * np.exp(-0.5 * (np.log2(lags * self.dt / 0.54) / 0.6) ** 2)
        k = int(score.argmax())
        lag = float(lags[k])
        if 0 < k < len(lags) - 1:  # between two hops
            a, b, c = score[k - 1:k + 2]
            lag += 0.5 * (a - c) / (a - 2 * b + c - 1e-9)
        sure = float(max(0.0, min(1.0, repeat[lags[k]] * 1.6)))
        self.steady += (sure - self.steady) * 0.35
        period = lag * self.dt
        if period < 60 / 152:  # nobody dances every beat of a very fast count
            period *= 2
        self.period = period if abs(period / self.period - 1) > 0.08 else self.period + (period - self.period) * 0.3
        # Phase: the offset whose comb collects the most hits
        ago = np.arange(0, len(self.env) * self.dt - self.period, self.period)
        shifts = np.arange(0, self.period, self.dt)
        at = len(self.env) - 1 - ((shifts[:, None] + ago[None, :]) / self.dt).round().astype(int)
        # Bass drums mark the beat; claps and hats often sit between beats
        hits = np.maximum(self.deep, np.maximum(np.roll(self.deep, 1), np.roll(self.deep, -1))) + 0.15 * self.env
        fit = (hits[np.clip(at, 0, None)] * (at >= 0)).sum(axis=1)
        here = int(((self.t + self.period - self.next_beat) % self.period) / self.dt) % len(shifts)
        near = [(here + d) % len(shifts) for d in range(-5, 6)]
        best = int(fit.argmax())
        if fit[best] < 1.3 * fit[near].max():  # do not flip to the off-beat for a small gain
            best = max(near, key=lambda q: fit[q])
        phase = float(shifts[best])
        due = self.t - phase + self.period
        off = (due - self.next_beat + self.period / 2) % self.period - self.period / 2
        self.next_beat += off if abs(off) > 0.12 else 0.5 * off

    def _count_beats(self, kick):
        if self.steady > 0.16:  # a clear pulse: keep time like a dancer, also through missing kicks
            if self.t >= self.next_beat:
                while self.next_beat <= self.t:
                    self.next_beat += self.period
                self.beats += 1
                recent = self.t - self.kick.last < 0.12 or self.t - self.snare.last < 0.12
                self.power = min(1.0, (0.35 + 0.35 * recent) + 0.45 * max(0.0, self.energy - 0.4))
        elif kick and self.t - self._solo > 0.34:
            self._solo = self.t
            self.beats += 1
            self.power = 0.6 * max(self.kick.power, 0.4)
            self.next_beat = self.t + self.period

    @property
    def phase(self):
        return max(0.0, min(1.0, 1.0 - (self.next_beat - self.t) / self.period))


_user = ctypes.WinDLL("user32")
_user.GetForegroundWindow.restype = wt.HWND
_user.GetWindowLongW.argtypes = [wt.HWND, ctypes.c_int]
_user.GetWindowRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
_user.GetClassNameW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
_user.MonitorFromWindow.argtypes, _user.MonitorFromWindow.restype = [wt.HWND, wt.DWORD], wt.HANDLE
_user.GetMonitorInfoW.argtypes = [wt.HANDLE, ctypes.c_void_p]


class _MonitorInfo(ctypes.Structure):
    _fields_ = [("size", wt.DWORD), ("whole", wt.RECT), ("work", wt.RECT), ("flags", wt.DWORD)]


def _covers_screen(hwnd):
    """True for a game or film filling a whole monitor. Windows' own answer also counts the empty desktop
    (Win+D) and some maximised windows, which must not send the robot away."""
    if not hwnd:
        return False
    name = ctypes.create_unicode_buffer(64)
    _user.GetClassNameW(hwnd, name, 64)
    if name.value in ("Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd", "XamlExplorerHostIslandWindow",
                      "MultitaskingViewFrame", "ForegroundStaging", "Windows.UI.Core.CoreWindow"):
        return False
    style = _user.GetWindowLongW(hwnd, -16)
    if style & 0x00040000 or (style & 0x00C00000) == 0x00C00000:  # has a sizing border or title bar
        return False
    r, info = wt.RECT(), _MonitorInfo(size=ctypes.sizeof(_MonitorInfo))
    _user.GetWindowRect(hwnd, ctypes.byref(r))
    if not _user.GetMonitorInfoW(_user.MonitorFromWindow(hwnd, 2), ctypes.byref(info)):
        return False
    m = info.whole
    return r.left <= m.left and r.top <= m.top and r.right >= m.right and r.bottom >= m.bottom


def _fullscreen_app():
    v = ctypes.c_int()
    owned = _shell.SHQueryUserNotificationState(ctypes.byref(v)) == 0 and v.value in (3, 4)  # 3D game, presentation
    return owned or _covers_screen(_user.GetForegroundWindow())


class Heard:
    """One consistent moment of music, handed from the listening thread to the screen."""
    __slots__ = ("bars", "level", "low", "mid", "high", "voice", "energy", "beats", "power", "period", "phase", "steady",
                 "kicks", "snares", "hats", "at", "sounding", "singing", "talking", "lead")

    def __init__(self):
        self.bars = [0.0] * MusicMind.BARS
        self.level = self.low = self.mid = self.high = self.voice = self.energy = 0.0
        self.beats = self.kicks = self.snares = self.hats = 0
        self.power, self.period, self.phase, self.steady = 0.6, 0.5, 0.0, 0.0
        self.at = 0.0
        self.sounding = self.singing = self.talking = False
        self.lead = None  # drums, guitar, keys or dj


class MusicEar:
    START, STOP = 1.0, 1.8  # seconds of sound before joining, of silence before leaving
    HUSH = 0.18             # silence after which the dancing stops
    QUIET = 0.002

    def __init__(self):
        self.playing = False      # the robot should be on stage
        self.want_sound = False   # set by the UI while the robot is on stage
        self.heard = Heard()
        self._base = [0, 0, 0, 0]
        self._on = False
        self._busy_screen = False
        self._deaf = set()  # ids of devices that show volume but hand out silence
        self._wake = threading.Event()
        self._thread = self._ears = None
        self._mind = None  # shared with the recogniser thread

    def _publish(self, m):
        h = Heard()
        if m is not None:
            h.sounding = m.quiet < self.HUSH
            h.singing, h.talking, h.lead = m.character.singing, m.character.talking, m.character.lead
            h.bars = m.bars.tolist()
            h.level, h.low, h.mid, h.high, h.voice, h.energy = m.level, m.low, m.mid, m.high, m.voice, m.energy
            h.power, h.period, h.phase, h.steady = m.power, m.period, m.phase, m.steady
            h.beats, h.kicks, h.snares, h.hats = (b + n for b, n in zip(self._base, (m.beats, m.kick.count, m.snare.count, m.hat.count)))
        else:
            h.beats, h.kicks, h.snares, h.hats = self._base
        h.at = time.monotonic()
        self.heard = h

    def enable(self, on):
        self._on = bool(on)
        self._wake.set()
        if on and (self._thread is None or not self._thread.is_alive()):
            self._thread = threading.Thread(target=self._loop, daemon=True)
            self._thread.start()
        if on and (self._ears is None or not self._ears.is_alive()):
            self._ears = threading.Thread(target=self._recognise, daemon=True)
            self._ears.start()

    LOOK = 0.25  # seconds between looks of the recogniser

    def _recognise(self):
        """Runs beside the listening thread, so its 10 ms never disturb the beat."""
        try:
            tagger = SoundTagger()
        except Exception as e:
            print(f"[Music] Sound recogniser unavailable ({e}); dancing without instruments")
            return
        last = time.monotonic()
        while self._on:
            time.sleep(self.LOOK)
            mind, now = self._mind, time.monotonic()
            dt, last = now - last, now
            if mind is not None and mind.quiet < 0.3 and mind.t > 1.0:
                try:
                    mind.character.hear(tagger.groups(mind.recent, mind.rate), dt)
                except Exception as e:
                    print(f"[Music] Recogniser skipped a look ({e})")

    def _refresh(self, outs):
        """Current speaker/headphone devices, keeping the ones already known. Any app may play on any of them,
        so all are watched, not only the main one."""
        known = {o.id: o for o in outs}
        fresh = []
        for o in _all_outputs():
            if o.id in known:
                o.close()
                fresh.append(known.pop(o.id))
            else:
                fresh.append(o)
        for gone in known.values():
            gone.close()
        self._deaf &= {o.id for o in fresh}
        return fresh

    def _loudest(self, outs):
        """Devices that are playing, loudest first; those that only pretend to come last."""
        playing = []
        for o in outs:
            try:
                peak = o.peak()
            except OSError:
                continue  # just unplugged; the next refresh drops it
            if peak > self.QUIET:
                playing.append((o.id in self._deaf, -peak, o))
        return [o for *_, o in sorted(playing, key=lambda p: p[:2])]

    def _loop(self):
        _ole.CoInitializeEx(None, 0)
        outs, src, mind = [], None, None
        blank, real = 0.0, False  # real: this source has delivered actual sound
        heard = silent = checked = fed = 0.0
        last = time.monotonic()

        def drop_source():
            nonlocal src, mind, blank, real
            if src is not None:
                src.close_sound()
            if mind is not None:
                self._base = [self.heard.beats, self.heard.kicks, self.heard.snares, self.heard.hats]
            src, mind, blank, real = None, None, 0.0, False
            self._mind = None

        while self._on:
            now = time.monotonic()
            dt, last = min(1.0, now - last), now
            try:
                if now - checked > 3.0:  # headphones plugged in, devices switched
                    checked = now
                    outs = self._refresh(outs)
                    if src is not None and src not in outs:
                        drop_source()
                    self._busy_screen = _fullscreen_app()
                playing = self._loudest(outs)
                sound = any(o.id not in self._deaf for o in playing)
                if real and mind is not None:
                    sound = mind.quiet < self.HUSH  # the sound itself is more honest than a meter
                heard, silent = (heard + dt, 0.0) if sound else (0.0 if silent > 0.6 else heard, silent + dt)
                if self._busy_screen or silent > self.STOP:
                    self.playing = False
                elif heard > self.START:
                    self.playing = True
                if self.playing and self.want_sound:
                    if src is None:
                        for o in playing:
                            try:
                                o.open()
                            except OSError:
                                o.close_sound()
                                continue
                            src, mind, fed = o, MusicMind(o.rate), now
                            self._mind = mind
                            break
                        if src is None:  # nothing usable right now
                            self._publish(None)
                            self._wake.wait(0.2)
                            self._wake.clear()
                            continue
                    x = src.read()
                    if len(x):
                        mind.feed(x)
                        fed = now
                    elif now - fed > 0.05:  # Windows sends nothing at all during silence
                        mind.feed(np.zeros((int(min(0.1, now - fed) * src.rate), 2), np.float32))
                        fed = now
                    if x.any():
                        blank, real = 0.0, True
                        self._deaf.discard(src.id)
                    elif playing:
                        blank += dt
                    self._publish(mind)
                    if blank > (1.0 if real else 0.35):
                        # Something plays, but not here. Virtual surround drivers even show volume on their own
                        # meter while handing out silence; the sound is on the real speakers behind them.
                        if not real:
                            self._deaf.add(src.id)
                        drop_source()
                    self._wake.wait(0.010)
                else:
                    drop_source()
                    if self.heard.sounding or self.heard.level:
                        self._publish(None)
                    self._wake.wait(0.2 if sound else 0.4)
            except OSError:  # device unplugged or changed: start over
                drop_source()
                for o in outs:
                    o.close()
                outs, checked = [], 0.0
                self.playing = False
                self._wake.wait(1.5)
            self._wake.clear()
        drop_source()
        for o in outs:
            o.close()
        self.playing = False
        self._publish(None)
        _ole.CoUninitialize()
