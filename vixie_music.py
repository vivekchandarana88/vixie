# vixie. Copyright (C) 2026 Vivek Chandarana <https://vivekchandarana.in>
# SPDX-License-Identifier: GPL-3.0-only
# This notice must be preserved in all copies and modified versions. Additional terms: see NOTICE.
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
import vixie_media
import vixie_sounds
import numpy as np

from vixie_ears import GAME_GROUPS, MOOD_GROUPS, USUAL, SoundTagger
from vixie_games import Eye, GameMind, path_of_process
from vixie_mood import Mood
from vixie_watch import says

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


class _Beat:
    """The one steady beat of the music, felt ahead of time like a dancer does.

    Every sudden rise in the sound is remembered for eight seconds. How well they repeat gives the tempo, where
    they fall gives the beat. Bands do not play like a clock, so both follow slowly.
    """
    REMEMBER, RECENT = 8.0, 5.0

    def __init__(self, dt, bars):
        self.dt = dt
        self.weight = np.r_[np.full(9, 1.5), np.ones(9), np.full(bars - 18, 0.3)]
        self.hits = np.zeros(int(self.REMEMBER / dt))
        self.last = [np.zeros(bars)] * 3
        self.drum = [(0.0, 0.0)] * 12
        self.usual = 0.1
        self.t = 0.0
        self.period, self.next, self.count = 0.6, None, 0
        self.known = False
        self.sure = 0.0           # 0..1: how clearly the sound lands on the beat
        self.boom = [0.0, 0.0]    # bass against treble on even and odd beats
        self.odd = 0              # 1 when the bass drum plays on the odd ones
        self._due = self._judge = 0

    def feed(self, bars):
        self.t += self.dt
        rise = np.maximum(0.0, bars - self.last[0])
        self.last = [*self.last[1:], bars.copy()]
        now = float(rise @ self.weight)
        self.usual += (now - self.usual) * self.dt / 2.0
        self.hits = np.append(self.hits[1:], now / (self.usual + 1e-3))
        self.drum = [*self.drum[1:], (float(rise[:6].sum()), float(rise[15:].sum()))]
        self._due += 1
        if self._due * self.dt >= 0.4 and self.t > 2.0:
            self._due = 0
            self._think()
        if self.next is None:
            return
        if self.t >= self.next:
            self.next += self.period
            self.count += 1
            self._judge = max(2, int(0.06 / self.dt))
        elif self._judge:
            self._judge -= 1
            if not self._judge:  # just after the beat: was there really something?
                self.sure += (min(1.0, max(0.0, (float(self.hits[-10:].max()) - 1.5) / 3.0)) - self.sure) * 0.25
                k = self.count % 2
                self.boom[k] += (max(a for a, _ in self.drum) - max(b for _, b in self.drum) - self.boom[k]) * 0.15
                if self.boom[1 - self.odd] > self.boom[self.odd] + 0.12:
                    self.odd = 1 - self.odd

    def _think(self):
        dt, seen = self.dt, min(len(self.hits), int(self.t / self.dt))
        e = self.hits[-seen:]
        e = np.convolve(e - e.mean(), (0.1, 0.24, 0.32, 0.24, 0.1), "same") * np.linspace(0.4, 1.0, seen)
        repeat = np.fft.irfft(np.abs(np.fft.rfft(e, 2 * seen + 2)) ** 2)[:seen]
        if repeat[0] < 1e-6:
            return
        repeat = repeat / repeat[0]
        lags, at = np.arange(0.45, 1.0, 0.0025), np.arange(seen)
        fit = sum(np.interp(lags * k / dt, at, repeat, right=0.0) / math.sqrt(k) for k in (1, 2, 3, 4))
        fit = fit * np.exp(-0.5 * (np.log2(lags / 0.6) / 0.55) ** 2)
        if self.known:
            fit = fit * (1.0 + 0.35 * np.exp(-0.5 * ((lags / self.period - 1.0) / 0.03) ** 2))
        period = float(lags[int(fit.argmax())])
        same = self.known and abs(period / self.period - 1.0) < 0.08
        self.period = self.period + (period - self.period) * 0.35 if same else period
        self.known = True

        recent = self.hits[-min(seen, int(self.RECENT / dt)):]
        recent = np.convolve(recent, (0.25, 0.5, 0.25), "same")[::-1]
        ago, shift = np.arange(0.0, len(recent) * dt - self.period, self.period), np.arange(0.0, self.period, dt)
        fit = np.interp((shift[:, None] + ago[None, :]) / dt, np.arange(len(recent)), recent) @ np.exp(-ago / 4.0)
        if self.next is not None:  # rather stay with the beat already felt
            here = (self.period - (self.next - self.t)) % self.period
            away = (shift - here + self.period / 2) % self.period - self.period / 2
            fit = fit * (1.0 + 0.5 * np.exp(-0.5 * (away / 0.05) ** 2))
        due = self.t - float(shift[int(fit.argmax())]) + self.period
        if self.next is None:
            self.next = due
        else:
            off = (due - self.next + self.period / 2) % self.period - self.period / 2
            self.next += off if abs(off) > 0.12 else 0.5 * off

    @property
    def place(self):
        """Beats so far, with the part of the current one behind the point. Even beats have the bass drum."""
        if self.next is None:
            return 0.0
        return self.count + self.odd + min(0.999, max(0.0, 1.0 - (self.next - self.t) / self.period))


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
        self.tune = 0.3   # how much this sounds like music at all
        self.other = -3.0  # keys and synths, which can sound a little like a choir
        self.past = []     # singing score of this song so far
        self.singing = self.talking = False
        self.lead = None
        self.rise = {k: 0.0 for k in USUAL}
        self.looks = 0
        self.rival, self.rival_time = None, 0.0

    def hear(self, found, dt):
        dt = min(dt, 1.0)
        log = {k: math.log10(v + 1e-5) for k, v in found.items()}
        self.tune += (found["music"] - self.tune) * (1.0 - math.exp(-dt / 1.5))
        self.talk += (log["speech"] - self.talk) * (1.0 - math.exp(-dt / 1.2))
        self.talking = self.talk > (-1.5 if self.talking else -0.8) and self.tune < (0.5 if self.talking else 0.3)

        # A clear voice scores high in any song. A rough rock voice scores low, but still far above what the
        # same song scores without its singer.
        self.sing += (log["singing"] - self.sing) * (1.0 - math.exp(-dt / (0.6 if log["singing"] > self.sing else 1.0)))
        self.other += (math.log10(max(found["keys"], 0.5 * found["dj"]) + 1e-5) - self.other) * (1.0 - math.exp(-dt / 2.0))
        self.past = (self.past + [log["singing"]])[-480:]
        without = max(-3.6, float(np.percentile(self.past, 10))) if len(self.past) > 8 else -3.4
        if self.singing:
            self.singing = self.sing > max(-2.75, min(without + 0.55, -2.1))
        else:
            rough = self.sing > max(-2.45, without + 0.85, self.other + 0.8)
            self.singing = self.sing > -1.65 or (rough and self.tune > 0.3)
        if found["music"] < 0.4:
            return  # no music, no instrument
        self.looks += 1
        pace = max(1.0 / self.looks, 1.0 - math.exp(-dt / 3.0))
        for name, usual in USUAL.items():
            self.rise[name] += (log[name] - usual - self.rise[name]) * pace
        score = dict(self.rise, drums=self.rise["drums"] - 0.35)  # nearly every song has drums; what plays over them leads
        best = max(score, key=score.get)
        if self.lead is None:
            if self.looks >= 3:
                self.lead = best
        elif best != self.lead and score[best] > score[self.lead] + 0.3:
            self.rival_time = self.rival_time + dt if best == self.rival else 0.0
            self.rival = best
            if self.rival_time > 1.0:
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
        hz = np.fft.rfftfreq(self.SIZE, 1.0 / rate)
        edges = np.geomspace(42, 13000, self.BARS + 1)
        at = np.searchsorted(hz, edges)
        self.cuts = [slice(int(a), max(int(a) + 1, int(b))) for a, b in zip(at, at[1:])]
        self.tilt = np.linspace(-3.0, 15.0, self.BARS)  # music is quieter up high; ears are not
        self.voice_cut = slice(int(np.searchsorted(hz, 300)), int(np.searchsorted(hz, 3400)))
        self.bars = np.zeros(self.BARS)
        self.usual = np.full(self.BARS, -60.0)
        self.top = -30.0
        self.t = 0.0
        self.rms, self.quiet = 0.0, 0.5   # quiet: seconds without any sound (nothing heard yet)
        self.loud, self.calm = 1e-3, 1e-3  # loudness of the last seconds / of the whole song
        self.level = self.energy = 0.0
        self.low = self.mid = self.high = 0.0
        self.voice = 0.0
        self.recent = np.zeros(SoundTagger.need(rate), np.float32)  # the last second, for the recogniser
        self.character = _Character()
        self.beat = _Beat(self.dt, self.BARS)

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
                self.beat = _Beat(dt, self.BARS)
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

        self.beat.feed(self.bars)

    def _short_rms(self):
        return float(np.sqrt(np.mean(self.buf * self.buf)))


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


def _exclusive_screen():
    """A game in exclusive full screen: Windows draws nothing else over it."""
    v = ctypes.c_int()
    return _shell.SHQueryUserNotificationState(ctypes.byref(v)) == 0 and v.value == 3


def _fullscreen_app():
    """Is the screen taken by something the partner must not disturb? A presentation, or a call in full screen.
    Films and everything else in full screen keep it."""
    v = ctypes.c_int()
    if _shell.SHQueryUserNotificationState(ctypes.byref(v)) == 0 and v.value in (3, 4):  # 3D game, presentation
        return True
    front = _user.GetForegroundWindow()
    name = ctypes.create_unicode_buffer(64)
    _user.GetClassNameW(front, name, 64)
    return name.value == "screenClass" or _covers_screen(front) and vixie_sounds.in_a_call()  # PowerPoint's slide show


_SESSIONS = _guid("77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F")
_CONTROL = _guid("BFB7FF88-7239-4FC9-8FA2-07C950BE9C6D")


def _programs(output, running=None):
    """The programs that make a sound on this device right now. running (a set) also gets those that play but are silent."""
    found = set()
    manager = output._activate(_SESSIONS)
    try:
        many = manager.get(5, [])
        try:
            n = ctypes.c_int()
            many.call(3, [ctypes.POINTER(ctypes.c_int)], ctypes.byref(n))
            for i in range(n.value):
                one = many.get(4, [ctypes.c_int], i)
                parts = [one]
                try:
                    parts.append(one.get(0, [_P], _METER))
                    v, pid = ctypes.c_float(), wt.DWORD()
                    parts[1].call(3, [ctypes.POINTER(ctypes.c_float)], ctypes.byref(v))
                    state = ctypes.c_int()
                    one.call(3, [ctypes.POINTER(ctypes.c_int)], ctypes.byref(state))
                    if v.value > 0.002 or (running is not None and state.value == 1):
                        parts.append(one.get(0, [_P], _CONTROL))
                        parts[2].call(14, [ctypes.POINTER(wt.DWORD)], ctypes.byref(pid))
                        path = path_of_process(pid.value) if pid.value and pid.value != os.getpid() else ""
                        if path and not path.lower().endswith("audiodg.exe"):  # Windows itself, passing it on
                            name = os.path.basename(path).lower()
                            if v.value > 0.002:
                                found.add(name)
                            if running is not None and state.value == 1:
                                running.add(name)
                except OSError:
                    pass
                finally:
                    for c in parts:
                        c.release()
        finally:
            many.release()
    finally:
        manager.release()
    return found


class Heard:
    """One consistent moment of music, handed from the listening thread to the screen."""
    __slots__ = ("bars", "level", "low", "mid", "high", "voice", "energy", "place", "period", "sure", "at", "sounding",
                 "singing", "talking", "lead", "pep")

    def __init__(self):
        self.bars = [0.0] * MusicMind.BARS
        self.level = self.low = self.mid = self.high = self.voice = self.energy = 0.0
        self.place, self.period, self.sure = 0.0, 0.6, 0.0  # see _Beat
        self.at = 0.0
        self.sounding = self.singing = self.talking = False
        self.lead = None  # drums, guitar, keys or dj
        self.pep = 1.0    # 0: sways quietly, 1: dances with everything it has


class MusicEar:
    START, STOP = 1.0, 1.8  # seconds of sound before joining, of silence before leaving
    KNOWN, OVER = 0.7, 0.5  # the same when a player itself says "I play", or "I am paused"
    ASK, GAME_ASK = 0.25, 1.0  # seconds between questions who plays
    HUSH = 0.18             # silence after which the dancing stops
    QUIET = 0.002
    DEAF = 12.0             # seconds until a silent device gets another chance

    def __init__(self):
        self._peek = threading.Event()  # something was pressed: look at the game now
        self.still = None         # (which game, the scene the UI uses as long as it has made no sound)
        self._scene_of = None     # which game self.scene belongs to
        self.playing = False      # the robot should be on stage
        self.want_sound = False   # set by the UI while the robot is on stage
        self.heard = Heard()
        self._on = False
        self.busy_screen = False
        self._deaf = {}      # devices that show volume but hand out silence, and until when they are left alone
        self._proven = set()  # devices that have delivered real sound: never deaf, at most between two clips
        self._wake = threading.Event()
        self._thread = self._ears = None
        self._mind = None  # shared with the recogniser thread
        self.report = None  # called with an unexpected error
        self.tune = self.talk = 0.0  # how much music and how much speech the last seconds held
        self.mood = Mood()           # the five values, for songs and for videos nobody knows anything about
        self.known_song = False      # set by the UI: a music app plays, or the title says it is a song
        self.sources = set()         # the programs that make a sound now
        self.running = None          # the programs whose sound is open, even while they are silent; None: not known
        self.ask_now = False         # set by the UI: the game has just been left, look at once who plays
        self._from = set()           # the programs the present music came from
        self.players = {}            # what programs say about themselves: True plays, False paused
        self.sounding = False
        self.game = None    # the vixie_games.Game in front, set by the UI; None: listen for music
        self.scene = None   # what happens in the game: a vixie_games.GameMind, while one is in front

    def _publish(self, m):
        h = Heard()
        if m is not None:
            h.sounding = m.quiet < self.HUSH
            h.singing, h.talking, h.lead = m.character.singing, m.character.talking, m.character.lead
            h.pep = self.mood.pep
            if not self.known_song and (self.mood.valence < -0.25 or self.mood.speech > Mood.TALKED) and not self.mood.drives:
                h.singing, h.lead = False, None  # somebody cries or has just been talking: no concert
            h.bars = m.bars.tolist()
            h.level, h.low, h.mid, h.high, h.voice, h.energy = m.level, m.low, m.mid, m.high, m.voice, m.energy
            h.place, h.period, h.sure = m.beat.place, m.beat.period, m.beat.sure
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

    LOOK = 0.25       # seconds between looks of the recogniser
    GAME_SEE = 0.75   # seconds between tiny looks at the screen in a game: is a life lost?
    GAME_WATCH = 0.35  # seconds between looks at what the picture shows. Below GAME_LOOK, so that it happens every time: about twice a second
    _blind = False
    GAME_LOOK = 0.40  # in a game: it needs the computer more than vixie does

    def _recognise(self):
        """Runs beside the listening thread, so its 10 ms never disturb the beat."""
        try:
            tagger = SoundTagger()
        except Exception as e:
            print(f"[Music] Sound recogniser unavailable ({e}); dancing without instruments")
            return
        last = seen = watched = ended = time.monotonic()
        eye, want, cost = None, False, 0.1  # want: something was pressed and the look for it has not happened yet
        fails, blind_until = 0, 0.0
        while self._on:
            pause = self.LOOK if self.scene is None and self.game is None else self.GAME_LOOK
            wait = last + pause - time.monotonic()
            if want:
                wait = min(wait, ended + max(0.15, 1.5 * cost) - time.monotonic())
            if self._peek.wait(max(0.01, wait)):
                want = True
            self._peek.clear()
            game, now = self.game, time.monotonic()
            mind = self._mind
            if mind is None and game is not None:
                mind = self.scene or self._still(game)  # a game without any sound is still there to be seen
            gaming = isinstance(mind, GameMind) and game is not None and not game.show
            turn = now - last >= 0.95 * pause  # the sounds have their own rhythm, a press must not disturb it
            if self._blind or now < blind_until:
                want = False
            if gaming:
                mind.look = self._peek.set
                soon = want and now - ended >= max(0.15, 1.5 * cost)
                if (soon or turn and now - watched > max(self.GAME_WATCH, 2.0 * cost)) and not self._blind and now >= blind_until:
                    want = False
                    try:
                        eye = eye or Eye()
                        scenes = eye.scene()
                        if scenes:
                            mind.watch(scenes, now - watched)
                        fails = 0
                    except FileNotFoundError as e:
                        self._blind = True  # sounds and hands go on without it
                        print(f"[Game] The picture recogniser is missing ({e})")
                    except Exception as e:
                        fails += 1
                        blind_until = now + min(60.0, 5.0 * 2 ** fails)
                        print(f"[Game] Skipped a look at the screen ({e})")
                    watched, ended = now, time.monotonic()
                    cost = ended - now
            else:
                want, fails, blind_until = False, 0, 0.0
            if not turn:
                continue
            dt, last = now - last, now
            if gaming and not game.soft and now - seen > self.GAME_SEE:
                seen = now
                try:
                    eye = eye or Eye()
                    mind.see(*eye.look())
                except Exception as e:
                    print(f"[Game] Skipped a look at the screen ({e})")
            elif game is None or game.show:
                eye = None  # its tables are large: only while somebody plays
            if mind is not None and mind is self._mind and mind.quiet < 0.3 and mind.t > 1.0:
                try:
                    if isinstance(mind, GameMind):
                        found = tagger.groups(mind.recent, mind.rate, GAME_GROUPS)
                        mind.hear(found, dt)
                        pulse = getattr(mind, "pulse", None)  # only a video that may be a song has one
                    else:
                        found = tagger.groups(mind.recent, mind.rate, MOOD_GROUPS)
                        mind.character.hear(found, dt)
                        pulse = mind
                    if pulse is not None:
                        self.mood.hear(found, pulse.low, pulse.beat.sure, mind.level, dt, self.known_song)
                    k = 1.0 - math.exp(-min(dt, 1.5) / 3.0)  # slowly: what kind of thing is playing
                    self.tune += (max(found["music"], found.get("singing", 0.0)) - self.tune) * k
                    self.talk += (found["speech"] - self.talk) * k
                except Exception as e:
                    print(f"[Music] Recogniser skipped a look ({e})")

    def _still(self, game):
        """The scene of this very game while it is silent, never that of an earlier one."""
        still = self.still
        return still[1] if still and game is not None and still[0] == (game.kind, "" if game.show else game.name) else None

    def _all_quiet(self):
        """Has the program that played been paused or closed? In a gap between two songs it still says that it plays."""
        if any(self.players.values()):
            return False
        return bool(self._from) and all(p not in self.running or says(os.path.splitext(p)[0], self.players) is False for p in self._from)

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
        here = {o.id for o in fresh}
        self._deaf = {k: v for k, v in self._deaf.items() if k in here}
        self._proven &= here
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
                playing.append((o.id in self._deaf, o.id not in self._proven, -peak, o))
        return [o for *_, o in sorted(playing, key=lambda p: p[:3])]

    def _loop(self):
        _ole.CoInitializeEx(None, 0)
        outs, src, mind = [], None, None
        blank, real = 0.0, False  # real: this source has delivered actual sound
        heard = silent = checked = fed = asked = 0.0
        last = time.monotonic()
        try:
            media = vixie_media.Players()
        except Exception as e:  # without it the sound alone decides
            media = None
            print(f"[Music] Players can't be asked ({e})")

        def drop_source():
            nonlocal src, mind, blank, real
            if src is not None:
                src.close_sound()
            src, mind, blank, real = None, None, 0.0, False
            self._mind = None

        while self._on:
            now = time.monotonic()
            dt, last = min(1.0, now - last), now
            try:
                game = self.game
                if mind is not None and isinstance(mind, GameMind) != (game is not None):
                    drop_source()  # a game came or went: listen in the other way
                this = None if game is None else (game.kind, "" if game.show else game.name)
                if self.scene is not None and (game is None or self._scene_of != this):
                    self.scene = None
                    drop_source()
                if now - checked > 3.0:  # headphones plugged in, devices switched
                    checked = now
                    outs = self._refresh(outs)
                    if src is not None and src not in outs:
                        drop_source()
                    self.busy_screen = _fullscreen_app()
                self._deaf = {k: v for k, v in self._deaf.items() if v > now}
                if self.ask_now or now - asked > (self.GAME_ASK if game is not None and not game.soft else self.ASK):
                    asked, who, running, self.ask_now = now, set(), set(), False
                    for o in outs:
                        try:
                            who |= _programs(o, running)
                        except Exception:  # only a hint: without it the title and the sound decide
                            pass
                    self.sources, self.running = who, running
                    self._from = self._from | who if silent < self.STOP else who
                    try:
                        self.players = media.look() if media is not None else {}
                    except Exception:
                        self.players = {}
                playing = self._loudest(outs)
                sound = any(o.id not in self._deaf for o in playing)
                if real and mind is not None:
                    sound = mind.quiet < self.HUSH  # the sound itself is more honest than a meter
                if not self.playing and now < vixie_sounds.busy_until:
                    sound = None  # that was vixie itself, no music
                heard, silent = (heard, silent) if sound is None else (heard + dt, 0.0) if sound else (0.0 if silent > 0.6 else heard, silent + dt)
                if sound and not self.sounding:
                    asked = 0.0  # something starts: ask at once who it is
                self.sounding = silent < self.STOP and heard > 0.1
                over = silent > self.STOP or silent > self.OVER and self._all_quiet()
                if (self.busy_screen or game is not None) or over:
                    self.playing = False
                elif sound and (heard > self.START or heard > self.KNOWN and any(self.players.values())):
                    self.playing = True
                if self.want_sound and (self.playing or (game is not None and playing)) or (game is not None and self.want_sound and src is not None):
                    if src is None:
                        for o in playing:
                            try:
                                o.open()
                            except OSError:
                                o.close_sound()
                                continue
                            src, fed = o, now
                            if game is None:
                                mind = MusicMind(o.rate)
                            elif self.scene is None or self.scene.rate != o.rate:
                                old = self.scene or self._still(game)
                                mind = game.mind(o.rate)
                                if isinstance(old, GameMind) and not game.show and old.kind == mind.kind and old.never == mind.never:
                                    mind.remember(old)
                                self.scene, self._scene_of = mind, this
                            else:
                                mind = self.scene  # the game was only silent for a moment: it remembers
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
                        self._deaf.pop(src.id, None)
                        self._proven.add(src.id)
                    elif playing:
                        blank += dt
                    if game is None:
                        self._publish(mind)
                    if blank > (1.0 if real or src.id in self._proven else 0.35):
                        # Something plays, but not here. Virtual surround drivers even show volume on their own
                        # meter while handing out silence; the sound is on the real speakers behind them.
                        # Not for ever: a clip in a feed that stops at the wrong moment looks just the same.
                        if not real and src.id not in self._proven:
                            self._deaf[src.id] = now + self.DEAF
                        drop_source()
                    self._wake.wait(0.010 if game is None else 0.040)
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
            except Exception as e:  # one bad moment must not end the listening until the next start
                if self.report is not None:
                    self.report(type(e), e, e.__traceback__)
                drop_source()
                self._wake.wait(1.0)
            self._wake.clear()
        drop_source()
        for o in outs:
            o.close()
        self.playing = False
        self._publish(None)
        _ole.CoUninitialize()
