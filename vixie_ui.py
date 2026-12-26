# vixie. Copyright (C) 2026 Vivek Chandarana <https://vivekchandarana.in>
# SPDX-License-Identifier: GPL-3.0-only
# This notice must be preserved in all copies and modified versions. Additional terms: see NOTICE.
"""vixie UI kit: live GPU liquid glass, Geist Pixel type, dot-matrix icons and controls.

The glass is one fragment shader shared by the floating bubble, the main panel and dialogs:
live desktop capture -> frost blur -> edge refraction + dispersion -> nested glass controls.
"""
import ctypes
import ctypes.wintypes as wt
import math
import os
import random
import sys
import threading
import time

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")  # numpy otherwise reserves ~25 MB per CPU core
import numpy as np
import vixie_sounds
from vixie_games import ACTS

GAME_ACTS = (*ACTS, "gun", "movie", "video", "podcast")  # with everything one can watch
from PyQt6.QtCore import QEvent, QObject, QPoint, QPointF, QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import (
    QColor, QFont, QFontDatabase, QFontMetricsF, QImage, QLinearGradient, QOffscreenSurface, QPixmap, QRegion,
    QOpenGLContext, QPainter, QPen, QSurfaceFormat,
)
from PyQt6.QtOpenGL import (
    QOpenGLFramebufferObject, QOpenGLShader, QOpenGLShaderProgram, QOpenGLTexture,
    QOpenGLVersionFunctionsFactory, QOpenGLVersionProfile, QOpenGLVertexArrayObject,
)
from PyQt6.QtWidgets import QAbstractButton, QApplication, QComboBox, QWidget

RED = QColor(255, 59, 48)
WDA_NONE, WDA_EXCLUDEFROMCAPTURE = 0x00, 0x11

# Private DLL handles, so these prototypes never collide with the main module's.
_u32 = ctypes.WinDLL("user32")
_g32 = ctypes.WinDLL("gdi32")
_u32.GetDC.argtypes, _u32.GetDC.restype = [wt.HWND], wt.HDC
_u32.ReleaseDC.argtypes = [wt.HWND, wt.HDC]
_u32.GetWindowRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
_u32.SetWindowDisplayAffinity.argtypes = [wt.HWND, wt.DWORD]
_u32.SetWindowDisplayAffinity.restype = wt.BOOL
_g32.CreateCompatibleDC.argtypes, _g32.CreateCompatibleDC.restype = [wt.HDC], wt.HDC
_g32.CreateDIBSection.argtypes = [wt.HDC, ctypes.c_void_p, wt.UINT, ctypes.POINTER(ctypes.c_void_p), wt.HANDLE, wt.DWORD]
_g32.CreateDIBSection.restype = wt.HBITMAP
_g32.SelectObject.argtypes, _g32.SelectObject.restype = [wt.HDC, wt.HGDIOBJ], wt.HGDIOBJ
_g32.DeleteObject.argtypes = [wt.HGDIOBJ]
_g32.DeleteDC.argtypes = [wt.HDC]
_g32.BitBlt.argtypes = [wt.HDC] + [ctypes.c_int] * 4 + [wt.HDC, ctypes.c_int, ctypes.c_int, wt.DWORD]
_g32.BitBlt.restype = wt.BOOL


# --------------------------------------------------------------------------- type
_family = "Consolas"


def load_pixel_font():
    """Register Geist Pixel. Looks next to the app, then inside a PyInstaller bundle."""
    global _family
    here = os.path.dirname(os.path.abspath(__file__))
    for base in (here, getattr(sys, "_MEIPASS", here)):
        path = os.path.join(base, "fonts", "GeistPixel.ttf")
        if os.path.exists(path):
            fams = QFontDatabase.applicationFontFamilies(QFontDatabase.addApplicationFont(path))
            if fams:
                _family = fams[0]
                print(f"[Font] {_family} loaded")
                return True
    print("[Font] GeistPixel.ttf not found, using Consolas")
    return False


# Every size in the app is written in design units, which are pixels at the largest setting (120%).
# Qt geometry goes through ui(); custom painting uses a painter scaled by ui_scale().
UI_SIZES = (80, 90, 100, 110, 120)
_scale = 1.0


def set_ui_size(percent):
    global _scale
    _scale = max(UI_SIZES[0], min(UI_SIZES[-1], int(percent))) / UI_SIZES[-1]


def ui_scale():
    return _scale


def ui(v):
    """Design units -> whole screen px."""
    return round(v * _scale)


def ui_painter(w):
    p = QPainter(w)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
    p.scale(_scale, _scale)
    return p


def ui_rect(w):
    return QRectF(0, 0, w.width() / _scale, w.height() / _scale)


def pixel_font(px, widget=False):
    """Font for a scaled painter, or (widget=True) for a Qt widget. Never drops below 10 screen px."""
    f = QFont(_family)
    f.setPixelSize(max(round(px * _scale), min(px, 10)) if widget else max(px, math.ceil(10 / _scale)))
    f.setWeight(QFont.Weight.Normal)  # the family has one weight; anything else is fake bold
    f.setLetterSpacing(QFont.SpacingType.PercentageSpacing, 96)
    f.setWordSpacing(-px * 0.12)
    f.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    return f


# --------------------------------------------------------------------------- motion
class AppleSpring:
    def __init__(self, value, response=0.44, damping_fraction=0.80):
        self.value = self.target = float(value)
        self.vel = 0.0
        self.omega = 2.0 * math.pi / max(0.05, float(response))
        self.zeta = float(damping_fraction)

    def set(self, target, response=None, damping_fraction=None):
        self.target = float(target)
        if response is not None:
            self.omega = 2.0 * math.pi / max(0.05, float(response))
        if damping_fraction is not None:
            self.zeta = float(damping_fraction)

    def impulse(self, dv):
        self.vel += float(dv)

    def snap(self, value):
        self.value = self.target = float(value)
        self.vel = 0.0

    @property
    def moving(self):
        return self.value != self.target or self.vel != 0.0

    def step(self, dt):
        dt = min(max(dt, 0.001), 0.033)
        h = dt / 8
        w2 = self.omega * self.omega
        zw = 2.0 * self.zeta * self.omega
        for _ in range(8):
            self.vel += (-w2 * (self.value - self.target) - zw * self.vel) * h
            self.value += self.vel * h
        if abs(self.value - self.target) < 0.002 and abs(self.vel) < 0.02:
            self.value, self.vel = self.target, 0.0
        return self.value


# --------------------------------------------------------------------------- dot-matrix icons
ICONS = {
    "mic": ("..###..", "..###..", "..###..", "#.###.#", "#.###.#", "#.....#", ".#####.", "...#...", "..###.."),
    "stop": ("#####", "#####", "#####", "#####", "#####"),
    "close": ("#.....#", ".#...#.", "..#.#..", "...#...", "..#.#..", ".#...#.", "#.....#"),
    "chevron": ("#.....#", ".#...#.", "..#.#..", "...#..."),
    "check": ("........#", ".......#.", "......#..", "#....#...", ".#..#....", "..##....."),
    "open": (".######", ".....##", "....#.#", "...#..#", "..#...#", ".#.....", "#......"),
    "eye": ("..#####..", ".#.....#.", "#...#...#", "#..###..#", "#...#...#", ".#.....#.", "..#####.."),
    "minimize": (".......", ".......", ".......", "#######", ".......", ".......", "......."),
    "copy": ("######..", "#....#..", "#.######", "#.#....#", "###....#", "..#....#", "..######"),
    "trash": ("..###..", "#######", ".......", ".#.#.#.", ".#.#.#.", ".#.#.#.", ".#####."),
    "key": (".###.....", "#...#....", "#...#####", "#...#.#.#", ".###....."),
    "camera": ("..###....", "#########", "#..###..#", "#.#...#.#", "#..###..#", "#########"),
    "refresh": ("..###.#", ".#...##", "#...###", "#......", "#.....#", ".#...#.", "..###.."),
    "power": ("...#...", ".#.#.#.", "#..#..#", "#..#..#", "#.....#", ".#...#.", "..###.."),
    "mute": ("#..###...", ".#.###...", "..#.##...", "#..#.#.#.", "#...#..#.", ".#...#...", "..###.#..", "....#..#.", "...###..#"),
    "history": ("..###..", ".#...#.", "#..#..#", "#..##.#", "#.....#", ".#...#.", "..###.."),
}


def draw_icon(p, name, center, pitch=1.9, color=None, rot=0.0, progress=1.0):
    """Draw a dot-matrix icon centred on `center`; `progress` lights the dots left to right."""
    rows = ICONS[name]
    h, w = len(rows), len(rows[0])
    p.save()
    p.translate(center)
    p.rotate(rot)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(color or QColor(255, 255, 255, 245))
    d = pitch * 0.92
    for y, row in enumerate(rows):
        for x, c in enumerate(row):
            if c == "#" and (progress >= 1.0 or x <= progress * w):
                p.drawEllipse(QPointF((x - (w - 1) / 2) * pitch, (y - (h - 1) / 2) * pitch), d / 2, d / 2)
    p.restore()


def draw_dot_spinner(p, center, t, radius=7.0, dot=2.4):
    p.save()
    p.setPen(Qt.PenStyle.NoPen)
    for i in range(8):
        a = i / 8.0 * math.tau - math.pi / 2
        k = 1.0 - ((t * 1.35 - i / 8.0) % 1.0)
        p.setBrush(QColor(255, 255, 255, int(38 + 214 * (1.0 - k) ** 2.2)))
        p.drawEllipse(QPointF(center.x() + math.cos(a) * radius, center.y() + math.sin(a) * radius), dot / 2, dot / 2)
    p.restore()


def draw_dot_wave(p, rect, bars, cols, rows, pitch, dot, t, mode):
    """Dot-matrix equaliser. mode: 'idle' (breathing line), 'listen' (voice bands), 'think' (sweep)."""
    p.save()
    p.setPen(Qt.PenStyle.NoPen)
    cx, cy = rect.center().x(), rect.center().y()
    mid = (rows - 1) / 2
    n = len(bars) if bars else 0
    for c in range(cols):
        u = c / max(1, cols - 1)
        if mode == "listen" and n:
            f = u * (n - 1)
            i = min(n - 2, int(f))
            level = bars[i] + (bars[i + 1] - bars[i]) * (f - i)
        elif mode == "think":
            level = 0.75 * math.exp(-(((u - (0.5 + 0.62 * math.sin(t * 2.6))) / 0.13) ** 2))
        else:
            level = 0.0
        span = 0.35 + level * (mid + 0.4)
        glow = 0.5 + 0.5 * math.sin(t * 1.6 - u * 7.0)
        for r in range(rows):
            dist = abs(r - mid)
            lit = max(0.0, min(1.0, span - dist + 0.5))
            if mode == "idle":
                lit = (0.30 + 0.45 * glow) if dist < 0.6 else 0.0
            size = dot * (0.62 + 0.38 * lit)
            p.setBrush(QColor(255, 255, 255, int(34 + 216 * lit)))
            p.drawEllipse(
                QPointF(cx + (c - (cols - 1) / 2) * pitch, cy + (r - mid) * pitch), size / 2, size / 2
            )
    p.restore()


def draw_dot_road(p, rect, far, curve, speed, sky=None):
    """A road of dots that comes towards you and bends with the steering. sky: a horizon that tilts instead."""
    p.save()
    p.setPen(Qt.PenStyle.NoPen)
    pitch, rows = 5.0, 7
    cols = max(5, int(rect.width() // pitch)) | 1
    cx, cy, mid = rect.center().x(), rect.center().y(), (cols - 1) / 2
    for r in range(rows):
        near = (r + 1) / rows
        half, shift = 0.6 + 8.6 * near ** 1.5, 9.0 * curve * (1.0 - near) ** 1.6
        for c in range(cols):
            x = c - mid
            if sky is not None:
                edge = 3.0 + 0.22 * sky * x
                lit = 1.0 if abs(r - edge) < 0.55 else 0.42 if r > edge and (c + int(far * 3) + r) % 4 == 0 else 0.0
            else:
                off = x - shift
                side = max(0.0, 1.0 - abs(abs(off) - half) / 1.1)
                line = 1.0 if abs(off) < 0.45 + 0.35 * near and (far - 2.2 / near) % 1.0 < 0.55 else 0.0
                lit = max(side * (0.65 + 0.35 * near), line * (0.45 + 0.55 * near))
            d = 3.5 * (0.62 + 0.38 * lit)
            p.setBrush(QColor(255, 255, 255, int(30 + 220 * lit)))
            p.drawEllipse(QPointF(cx + x * pitch, cy + (r - (rows - 1) / 2) * pitch), d / 2, d / 2)
    p.restore()


def _near(y, at, w=0.5):
    return max(0.0, min(1.0, w + 0.5 - abs(y - at)))


def _chance(n):
    x = math.sin(n * 127.1) * 43758.5453
    return x - math.floor(x)


def _film_dot(scene, c, y, cols, loud, t, q):
    """How bright one dot is in a scene. y: rows from the middle, loud: the sound at this place, q: seconds since it began."""
    u = c / max(1, cols - 1)
    if scene == "song":
        return 1.0 - 0.5 * (3.0 - y) / 7.0 if 3.0 - y < 6.6 * min(1.0, 1.35 * loud) else 0.0
    if scene == "cheer":  # fireworks
        lit = 0.0
        for k in range(5):
            g = t * 0.9 + k / 5.0
            i, a = math.floor(g), g % 1.0
            r = math.hypot(c - (_chance(i * 5 + k) * 0.8 + 0.1) * cols, y - _chance(i + k * 9) * 2.4 + 1.2)
            lit = max(lit, _near(r, a * 5.5, 0.85) * (1.0 - a) ** 0.6)
        return lit
    if scene == "bang":
        if q < 0.07:
            return 1.0
        r = math.hypot((c - cols / 2.0) / 2.2, y)
        dust = max(0.0, 0.9 - 0.62 * q) if _chance(c * 31 + y * 7 + math.floor(q * 9) * 3) > 0.5 + 0.4 * q else 0.0
        return max(_near(r, 17.0 * q, 0.9) * max(0.0, 1.0 - q / 1.1), dust)
    if scene == "scary":  # a heart that beats too fast
        v = (c - t * 15.0) % 20.0
        at = (0.0, -1.0, 1.0, -2.8, 2.7, -1.3, 0.0)[int(v)] if v < 7.0 else 0.35 * math.sin(c * 5.0 + t * 43.0)
        return _near(y, at, 0.35) * (1.0 if v < 7.0 else 0.55)
    if scene == "sad":  # rain
        if y > 2.5:
            return 0.3 + 0.3 * math.sin(c * 0.5 - t * 1.6)
        if _chance(c) < 0.42:
            return 0.0
        at = (t * (1.4 + _chance(c + 5)) + _chance(c + 2) * 9.0) % 9.0 - 4.0
        return max(_near(y, at, 0.45), 0.5 * _near(y, at - 1.2, 0.4))
    if scene == "laugh":
        return _near(y, 2.0 - 4.2 * abs(math.sin(c * 0.34 - t * 5.0)) * (0.75 + 0.25 * math.sin(t * 1.4)), 0.6)
    if scene == "shh":
        return 0.28 + 0.72 * _near(c, (t * 9.0) % (cols + 6) - 3.0, 0.6) if abs(y) < 0.5 else 0.0
    if scene == "slow":
        return 0.8 * _near(y, 2.1 * math.sin(u * 5.0 - t * 0.9) * (0.6 + 0.4 * math.sin(t * 1.5)), 0.3)
    if abs(y) > 2.5:
        return 0.85 if (c + int(t * 7.0)) % 3 else 0.0  # the holes of the film strip
    return 0.42 if (c + int(t * 7.0)) % 12 == 0 else _near(y, 0.0, 0.35 + 2.6 * loud)


def draw_dot_film(p, rect, bars, t, scene="", q=9.0):
    """The wave of a film. It changes with the scene: a strip of film, an equaliser, fireworks, a heartbeat, rain ..."""
    p.save()
    p.setPen(Qt.PenStyle.NoPen)
    pitch, rows = 5.0, 7
    cols = max(5, int(rect.width() // pitch))
    cx, cy = rect.center().x(), rect.center().y()
    for c in range(cols):
        loud = bars[min(len(bars) - 1, int(c / cols * len(bars)))] if bars else 0.0
        for r in range(rows):
            lit = max(0.0, min(1.0, _film_dot(scene, c, r - (rows - 1) / 2, cols, loud, t, q)))
            d = 3.5 * (0.62 + 0.38 * lit)
            p.setBrush(QColor(255, 255, 255, int(30 + 220 * lit)))
            p.drawEllipse(QPointF(cx + (c - (cols - 1) / 2) * pitch, cy + (r - (rows - 1) / 2) * pitch), d / 2, d / 2)
    p.restore()


def draw_dot_play(p, rect, bars, t):
    """The triangle of a video, and its sound beside it."""
    p.save()
    p.setPen(Qt.PenStyle.NoPen)
    pitch, rows = 5.0, 7
    cols = max(12, int(rect.width() // pitch))
    cx, cy = rect.center().x(), rect.center().y()
    for c in range(cols):
        loud = bars[min(len(bars) - 1, int((c - 6) / max(1, cols - 6) * len(bars)))] if bars and c >= 6 else 0.0
        for r in range(rows):
            if c < 4:
                lit = 1.0 if abs(r - 3) <= 3 - c else 0.0
            elif c < 6:
                lit = 0.0
            else:
                lit = max(0.0, min(1.0, 0.45 + 3.4 * loud - abs(r - 3) + 0.5))
            d = 3.5 * (0.62 + 0.38 * lit)
            p.setBrush(QColor(255, 255, 255, int(30 + 220 * lit)))
            p.drawEllipse(QPointF(cx + (c - (cols - 1) / 2) * pitch, cy + (r - (rows - 1) / 2) * pitch), d / 2, d / 2)
    p.restore()


def draw_dot_scope(p, rect, dx, shake):
    """What it sees through the scope: a ring and a cross that wander a little."""
    p.save()
    p.setPen(Qt.PenStyle.NoPen)
    pitch, rows = 5.0, 7
    cols = max(5, int(rect.width() // pitch)) | 1
    cx, cy, mid = rect.center().x(), rect.center().y(), (cols - 1) / 2
    ox, oy = 4.0 * dx, 0.5 * math.sin(dx * 7.0) - 1.2 * shake
    for r in range(rows):
        for c in range(cols):
            x, y = c - mid - ox, r - (rows - 1) / 2 - oy
            q = math.hypot(x, y)
            lit = max(0.0, 1.0 - abs(q - 3.0) / 0.6)
            if q > 0.7 and (abs(y) < 0.5 and 3.0 < abs(x) < 9.0 or abs(x) < 0.5):
                lit = max(lit, 0.55)
            if q < 0.6:
                lit = 1.0
            d = 3.5 * (0.62 + 0.38 * lit)
            p.setBrush(QColor(255, 255, 255, int(30 + 220 * lit)))
            p.drawEllipse(QPointF(cx + (c - mid) * pitch, cy + (r - (rows - 1) / 2) * pitch), d / 2, d / 2)
    p.restore()


# --------------------------------------------------------------------------- the vixie character
# Pixel robot, 17 x 16 cells. W shell, S shaded shell, D seams, K visor. Eyes, lights and limbs are live.
_BOT = (
    "..WWWWWWWWW..",
    ".WWWWWWWWWWS.",
    "WWKKKKKKKKKSS",
    "WKKKKKKKKKKKS",
    "WKKKKKKKKKKKS",
    "WKKKKKKKKKKKS",
    "DKKKKKKKKKKKD",
    "WWKKKKKKKKKSS",
    "WWWWWWWWWWWSS",
    "WWWWWWWWWWWSS",
    "WWWWWWWWWWWSS",
    "WWWWWW.WWWSSS",
    ".WWWW...WWSS.",
)
_KNOB_L, _KNOB_R = ("WWS.", "WWS.", ".DDD"), (".WWS", ".WWS", "DDD.")
_ARM_L, _ARM_R = (".W", "WW", "W."), ("S.", "SS", ".S")
_EYES = {
    "happy": (".#.", "#.#"),
    "squeeze": ("#..", ".#.", "#.."),
    "dizzy": ("#.#", ".#.", "#.#"),
    "angry": ("#..", "##.", "###"),
    "love": ("#.#", "###", ".#."),
    "out": ("#..#", ".##.", ".##.", "#..#"),
}
# Small signs that float up beside it, from half cells
_SIGNS = {
    "z": ("###", "..#", ".#.", "#..", "###"),
    "note": (".##", ".#.", ".#.", "##.", "##."),
    "?": ("##.", "..#", ".#.", "...", ".#."),
    "heart": ("#.#", "###", "###", ".#."),
    "steam": (".#.", "#.#", "..#"),
    "spark": (".#.", "###", ".#."),
    "star": ("..#..", ".###.", "#####", ".###.", "..#.."),
    "smoke": (".##.", "####", ".##."),
    "bit": ("##", "##"),
    "goldbit": ("##", "##"),
    "redbit": ("##", "##"),
    "wood": ("##", "#."),
    "drop": (".#.", "###", "###"),
    "bubble": (".#.", "#.#", ".#."),
    "joy": ("#.#", "###", "#.#", "#.#"),
    "shh": ("##.#.#.#", "#..#.#.#", ".#.###.#", "##.#.#..", "...#.#.#"),
    "halo": (".#####.", "#.....#", ".#####."),
}
_INK = {"W": QColor(250, 250, 252), "S": QColor(200, 202, 208), "D": QColor(128, 131, 140), "K": QColor(13, 13, 16)}


def _runs(rows):
    out = []
    for y, row in enumerate(rows):
        x = 0
        while x < len(row):
            n = x
            while n < len(row) and row[n] == row[x]:
                n += 1
            if row[x] != ".":
                out.append((x, n, y, row[x]))
            x = n
    return out


_BOT_RUNS = _runs(_BOT)


def draw_robot(p, feet, cell, *pose, **kw):
    '''Draw the robot standing on `feet`, `cell` screen px per pixel-art cell. Whole-pixel sizes are drawn
    directly; in-between sizes are drawn large and averaged down, so every size is even and in proportion.'''
    real = cell * p.device().devicePixelRatioF()
    if abs(real - round(real)) < 0.02:
        return _paint_robot(p, feet, cell, *pose, **kw)
    big, w, h = 6, 41 if kw.get("pose") is not None else 27, 29
    img = QImage(w * big, h * big, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(0)
    q = QPainter(img)
    _paint_robot(q, QPointF(w * big / 2, (h - 2) * big), big, *pose, **kw)
    q.end()
    img = img.scaled(round(w * real), round(h * real), Qt.AspectRatioMode.IgnoreAspectRatio,
                     Qt.TransformationMode.SmoothTransformation)
    dpr = p.device().devicePixelRatioF()
    img.setDevicePixelRatio(dpr)
    o = p.worldTransform().map(QPointF(feet))
    p.save()
    p.resetTransform()
    p.drawImage(QPointF(round((o.x() - w * cell / 2) * dpr) / dpr, round((o.y() - (h - 2) * cell) * dpr) / dpr), img)
    p.restore()


def _paint_robot(p, feet, cell, t, mood="idle", level=0.0, look=(0.0, 0.0), lean=0.0, squash=0.0, knob=(0.0, 0.0), lift=0.0,
                 pose=None):
    '''Every edge lands on a device pixel, so it
    stays crisp while it leans, squashes and hops. mood: idle listen think music happy held squeeze dizzy.'''
    origin = p.worldTransform().map(QPointF(feet))
    dpr = p.device().devicePixelRatioF()
    p.save()
    p.resetTransform()
    p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
    kx, ky = 1.0 + 0.13 * squash, 1.0 - 0.17 * squash
    ox, oy = origin.x(), origin.y() - lift * cell

    def snap(v):
        return round(v * dpr) / dpr

    def block(x0, x1, y0, y1, color, shift=0.0):
        # columns count from the body's left edge, rows from its top; row 13 is the ground
        s = shift + lean * (13.0 - y0) / 13.0
        a, b = snap(ox + ((x0 - 6.5) * kx + s) * cell), snap(ox + ((x1 - 6.5) * kx + s) * cell)
        c, d = snap(oy - (13.0 - y0) * ky * cell), snap(oy - (13.0 - y1) * ky * cell)
        p.fillRect(QRectF(a, c, b - a, d - c), color)

    def sprite(rows, x, y, shift=0.0):
        for x0, x1, r, c in _runs(rows):
            block(x + x0, x + x1, y + r, y + r + 1, _INK[c], shift * (len(rows) - r) / len(rows))

    # Antenna knobs: loose on their necks, they bounce with the voice
    pump = 1.1 * level if mood == "listen" else 0.0
    alt = 0.6 * math.sin(t * 7.0) if mood == "think" else 0.0
    sprite(_KNOB_L, 0, -3 - pump * (0.8 + 0.2 * math.sin(t * 6.0)) + max(0.0, alt) + knob[1], knob[0])
    sprite(_KNOB_R, 9, -3 - pump * (0.8 + 0.2 * math.cos(t * 5.2)) + max(0.0, -alt) + knob[1], knob[0])

    if mood == "music":  # headphones
        block(1.0, 12.0, -0.7, 0.1, _INK["D"])
        for x in (-1.1, 12.5):
            block(x, x + 1.6, 2.6, 6.4, RED)

    if pose is None:
        # Arms: up when excited, held or flying around
        up = mood in ("happy", "held", "squeeze", "dizzy")
        wag = 0.5 * math.sin(t * (22 if mood == "squeeze" else 13)) if up else 0.25 * math.sin(t * 2.4)
        left, right = up, up
        if mood == "music":  # one arm in the air, swapping with every beat
            left, right = lean < -0.25 or lift > 1.2, lean > 0.25 or lift > 1.2
            wag = 0.5 * math.sin(t * 9.0)
        sprite(_ARM_L[::-1] if left else _ARM_L, -2, (4.0 if left else 7.0) + wag)
        sprite(_ARM_R[::-1] if right else _ARM_R, 13, (4.0 if right else 7.0) - (wag if right else -wag))

    for x0, x1, y, c in _BOT_RUNS:
        block(x0, x1, y, y + 1, _INK[c])
    if pose is not None:
        _paint_act(block, pose, t)
    block(2.4, 4.4, 3, 3.7, QColor(92, 94, 104))  # reflection on the visor

    # Belly slot doubles as a level meter
    slot = [_INK["D"]] * 5
    if mood == "listen":
        slot = [RED if abs(i - 2) <= level * 3.4 - 0.4 else _INK["D"] for i in range(5)]
    elif mood == "think":
        k = round(2 + 2 * math.sin(t * 5.0))
        slot = [QColor(40, 42, 48) if i == k else _INK["D"] for i in range(5)]
    elif mood == "music":
        slot = [QColor(48, 210, 98) if abs(i - 2) <= level * 3.4 - 0.4 else _INK["D"] for i in range(5)]
    elif mood == "happy":
        slot = [QColor(48, 200, 92)] * 5
    if pose is None or pose.act not in (*INSTRUMENTS[:4], "pad", "wheel", "cover", "boat", "plane", "heli", "bike", "swim", "movie", "podcast"):  # those stand in front of it
        for i, c in enumerate(slot):
            block(4 + i, 5 + i, 9.3, 10.1, c)

    # Eyes
    white = QColor(255, 255, 255)
    lids = pose.lids if pose is not None else 0.0
    if pose is not None and pose.yawn > 0.05:
        block(6.5 - 0.7 - 0.7 * pose.yawn, 6.5 + 0.7 + 0.7 * pose.yawn, 6.2, 6.2 + 1.7 * pose.yawn, white)
        look = (look[0], look[1] - 0.6 * pose.yawn)
    lx, ly = max(-1.0, min(1.0, look[0])), max(-1.0, min(1.0, look[1]))
    if mood == "think":
        lx, ly = math.sin(t * 2.2), -0.9
    cx, cy = 6.5 + 1.5 * lx, 5.0 + 0.8 * ly
    if pose is not None and pose.eyes:
        mood = pose.eyes
    if pose is not None and pose.act == "mic":
        block(5.6, 7.4, 6.5, 6.8 + 1.1 * pose.mouth, QColor(255, 255, 255))
        ly -= 0.6
        cy = 5.0 + 0.8 * ly
    if mood == "music" and lift > 0.7 and (pose is None or pose.act not in ("bike", "board", "swing")):
        mood = "happy"  # eyes smile at the top of a jump
    if mood in _EYES:
        rows = _EYES[mood]
        for side in (-1, 1):
            u = 0.86
            ex, ey = 6.5 + 0.6 * lx + side * 2.35 - 1.5 * u, 5.0 - len(rows) * u / 2
            if mood == "dizzy":
                ey += 0.5 * math.sin(t * 9 + side * 1.6)
            for y, row in enumerate(rows):
                for x, c in enumerate(row if side < 0 else row[::-1]):
                    if c == "#":
                        block(ex + x * u, ex + (x + 1) * u, ey + y * u, ey + (y + 1) * u, RED if mood == "love" else white)
    else:
        blink = mood != "held" and ((t % 3.9) < 0.13 or 0.32 < (t % 7.8) < 0.44)
        w, h = (2.3, 3.7) if mood == "held" else (1.9, 3.1 + (0.4 if mood == "listen" else 0.0))
        h = 0.7 if blink else max(0.7, h * (1.0 - lids))
        cy += 0.9 * lids * (1.0 - (pose.yawn if pose is not None else 0.0))
        q = min(0.36, h / 3)
        for side in (-1, 1):
            if pose is not None and pose.wink == side:
                block(cx + side * 1.95 - 0.95, cx + side * 1.95 + 0.95, cy - 0.35, cy + 0.35, white)
                continue
            ex = cx + side * 1.95
            block(ex - w / 2, ex + w / 2, cy - h / 2 + q, cy + h / 2 - q, white)
            block(ex - w / 2 + q, ex + w / 2 - q, cy - h / 2, cy + h / 2, white)
    p.restore()


INSTRUMENTS = ("drums", "guitar", "keys", "dj", "mic")
MOVES = ("jump",)
_WOOD, _GOLD, _DARK = QColor(214, 150, 84), QColor(255, 198, 64), QColor(44, 46, 54)
_BLUE = QColor(64, 132, 255)
_POP = QColor(255, 240, 204)
_DESK, _SLEEVE = QColor(84, 88, 102), QColor(168, 173, 186)


def _paint_act(block, pose, t):
    """Arms and instrument of the dancing robot, in body cells (columns 0-13, rows 0-13)."""
    white, shade, dim = _INK["W"], _INK["S"], _INK["D"]
    down = (1.0 - pose.prop) * 7.0  # instruments pop up from the floor

    def limb(x0, y0, x1, y1, color, size=1.7, steps=4):
        for i in range(steps):
            k = i / (steps - 1)
            x, y = x0 + (x1 - x0) * k, y0 + (y1 - y0) * k
            block(x - size / 2, x + size / 2, y - size / 2, y + size / 2, color)

    (lx, ly), (rx, ry) = pose.hands
    if pose.act in GAME_ACTS:
        _paint_game(block, limb, pose, t, down)
    if pose.act == "guitar":
        d = down
        limb(8.0, 9.6 + d, 16.5, 5.6 + d, _WOOD, 1.0, 9)
        block(15.8, 17.8, 4.3 + d, 5.9 + d, RED)
        block(1.6, 4.6, 8.2 + d, 12.2 + d, RED)
        block(4.6, 6.0, 8.9 + d, 11.6 + d, RED)
        block(6.0, 8.6, 8.2 + d, 11.8 + d, RED)
        block(4.4, 6.0, 9.5 + d, 11.0 + d, _DARK)
    elif pose.act == "drums":
        d = down
        block(15.6, 16.2, 6.0 + d, 13, dim)
        tip = 0.8 * pose.cymbal
        block(13.6, 16.0, 5.3 + d + tip, 6.1 + d + tip, _GOLD)
        block(16.0, 18.4, 5.3 + d - tip, 6.1 + d - tip, _GOLD)
        block(2.2, 10.8, 9.4 + d, 10.2 + d, white)
        block(2.2, 10.8, 10.2 + d, 13, RED)
        block(2.2, 10.8, 11.4 + d, 11.8 + d, _GOLD)
    elif pose.act == "keys":
        d = down
        block(-1.0, -0.2, 11.4 + d, 13, dim)
        block(13.2, 14.0, 11.4 + d, 13, dim)
        block(-2.9, 15.9, 8.8 + d, 11.8 + d, _DARK)
        for i in range(8):  # the keys that sound light up
            x = -2.4 + i * 2.225
            on = pose.lit[i] if i < len(pose.lit) else 0.0
            block(x, x + 2.05, 9.3 + d, 11.0 + d, QColor(48, 210, 98) if on > 0.62 else white)
            if i not in (2, 6):
                block(x + 1.6, x + 2.6, 9.3 + d, 10.1 + d, _DARK)
    elif pose.act == "dj":
        d = down
        block(-3.0, 16.0, 9.8 + d, 13, _DESK)
        block(-3.0, 16.0, 9.6 + d, 10.1 + d, white)
        for cx, sign in ((0.9, 1), (12.1, -1)):
            block(cx - 2.6, cx + 2.6, 9.0 + d, 10.5 + d, shade)
            a = pose.disc * sign
            block(cx - 0.6 + 1.6 * math.cos(a), cx + 0.6 + 1.6 * math.cos(a), 9.4 + d + 0.3 * math.sin(a), 10.1 + d + 0.3 * math.sin(a), RED)
        for i in range(5):
            on = pose.level * 5.2 > i
            block(4.2 + i, 4.9 + i, 11.4 + d, 12.1 + d, QColor(48, 210, 98) if on else dim)

    busy = pose.act in INSTRUMENTS or pose.act in GAME_ACTS  # arms in front of the white body need their own tone
    limb(0.2, 7.8, lx, ly, _SLEEVE if busy else white)
    limb(12.8, 7.8, rx, ry, _SLEEVE if busy else shade)
    if pose.act == "drums":
        limb(lx + 0.4, ly - 0.2, lx + 5.0, ly + 0.9, _WOOD, 0.9, 6)
        limb(rx, ry - 0.2, rx + (1.6 if pose.on_cymbal else -5.0), ry + (0.0 if pose.on_cymbal else 0.9), _WOOD, 0.9, 6)
    elif pose.ball is not None and pose.act != "ball":
        x, y = pose.ball
        block(x - 0.5, x + 0.5, y - 1.0, y + 1.0, RED)
        block(x - 1.0, x + 1.0, y - 0.5, y + 0.5, RED)
    if pose.thing is not None:  # something to eat or drink, in front of the mouth
        kind, x, y, left = pose.thing
        if kind == "cookie":
            for row, (x0, x1) in enumerate(((-1.0, 1.0), (-1.6, 1.6), (-1.6, 1.6), (-1.0, 1.0))):
                block(x + max(x0, 1.6 - 3.2 * left), x + max(x1, 1.6 - 3.2 * left), y - 1.6 + 0.8 * row, y - 0.8 + 0.8 * row, _WOOD)
            for dx, dy in ((0.8, -0.8), (-0.4, 0.1), (0.9, 0.7)):
                if dx > 1.6 - 3.2 * left:
                    block(x + dx - 0.3, x + dx + 0.3, y + dy - 0.3, y + dy + 0.3, _DARK)
        else:  # a cup of tea
            block(x - 1.3, x + 1.3, y - 1.4, y + 1.4, RED)
            block(x + 1.3, x + 2.0, y - 0.8, y + 0.6, RED)
            block(x + 1.3, x + 1.5, y - 0.4, y + 0.2, white)
            block(x - 0.9, x + 0.9, y - 1.4, y - 1.0, _WOOD)
    for sign, x, y, alpha in pose.signs:
        ink, u = QColor({"heart": RED, "redbit": RED, "goldbit": _GOLD, "star": _GOLD, "spark": _GOLD, "wood": _WOOD, "smoke": dim, "drop": _BLUE, "halo": _GOLD}.get(sign, white)), 0.5
        ink.setAlphaF(max(0.0, min(1.0, alpha)))
        for row, dots in enumerate(_SIGNS[sign]):
            for col, c in enumerate(dots):
                if c == "#":
                    block(x + col * u, x + (col + 1) * u, y + row * u, y + (row + 1) * u, ink)
    if pose.act == "mic":
        if pose.prop > 0.3:
            block(rx - 0.8, rx + 0.8, ry - 2.6 + down * 0.4, ry - 0.9, dim)
            block(rx - 0.5, rx + 0.5, ry - 0.9, ry + 0.9, _DARK)
    elif pose.act in GAME_ACTS:
        _paint_in_hand(block, limb, pose, t, down)
    if pose.lamp:  # police: the light on its head turns
        on = int(t * 7.0) % 2
        top = -2.4 if pose.act in ("wheel", "cover", "gun", "plane", "heli", "bike", "board") else -1.7
        block(4.0, 6.5, top, top + 1.8, RED if on else QColor(90, 24, 20))
        block(6.5, 9.0, top, top + 1.8, QColor(22, 42, 100) if on else _BLUE)


def _paint_game(block, limb, pose, t, d):
    """What stands in front of the robot in a game. d: how far it is still below the floor."""
    white, shade, dim = _INK["W"], _INK["S"], _INK["D"]
    act = pose.act
    if act == "movie":  # a striped bucket of popcorn
        if pose.away > 0.55:  # the bucket stands on the floor somewhere: every scene has a thing of its own
            low = d + 7.0 * (1.0 - min(1.0, (pose.away - 0.55) / 0.35))
            if pose.holds == "blanket":
                soft, dark = QColor(255, 150, 142), QColor(206, 40, 36)
                for i in range(9):  # checked, and it breathes
                    x = -1.9 + 1.87 * i
                    y = min(13.4, 6.9 + low + 0.30 * math.sin(t * 1.4) + (0.7 if i in (0, 8) else 0.0))
                    block(x, x + 1.9, y, 13.5, RED if i % 2 else dark)
                    for h in (2.6, 4.9):
                        block(x, x + 1.9, min(13.4, y + h), min(13.5, y + h + 0.5), soft)
                    block(x, x + 1.9, y, min(13.5, y + 1.1), white)
            return
        d = d + 5.0 * pose.away
        for i in range(5):
            block(2.0 + 1.8 * i, 3.8 + 1.8 * i, min(13.0, 9.2 + d), 13.0, RED if i % 2 == 0 else white)
        for i, (x, y) in enumerate(((1.8, 8.5), (3.4, 7.9), (5.0, 8.4), (6.4, 7.7), (7.9, 8.3), (9.3, 7.9), (4.2, 7.2), (7.2, 7.1))):
            block(x, x + 1.7, y + d, y + 1.5 + d, _POP if i % 3 else _GOLD)
    elif act == "podcast":  # a studio microphone on its arm
        limb(18.6, 13.0, 16.4, 8.6 + d, dim, 0.8, 8)
        limb(16.4, 8.6 + d, 12.6, 9.6 + d, dim, 0.8, 7)
        block(9.4, 12.8, 7.8 + d, 11.4 + d, _DARK)
        for i in range(3):
            block(9.8, 12.4, 8.3 + d + i, 8.8 + d + i, dim)
        block(9.4, 12.8, 11.0 + d, 11.6 + d, RED if pose.mouth > 0.25 else _GOLD)
    elif act == "pad":
        block(2.4, 10.6, 8.7 + d, 11.2 + d, _DARK)
        block(1.6, 3.8, 9.2 + d, 12.2 + d, _DARK)
        block(9.2, 11.4, 9.2 + d, 12.2 + d, _DARK)
        x, y = 0.45 * pose.steer, 0.3 * pose.thumb
        block(3.7 + x, 5.1 + x, 9.2 + d + y, 10.4 + d + y, shade)
        for i, (bx, by, c) in enumerate(((8.4, 9.0, QColor(48, 210, 98)), (9.4, 9.7, RED), (7.5, 9.7, _BLUE), (8.4, 10.3, _GOLD))):
            block(bx, bx + 0.8, by + d, by + 0.8 + d, white if pose.thumb > 0.4 and i == pose.key % 4 else c)
    elif act == "heli":  # it sits in the glass cabin of a small helicopter
        y, body, dark = d + 0.3 * math.sin(t * 2.6), QColor(74, 92, 120), QColor(48, 60, 82)
        block(-1.6, 14.6, 9.6 + y, 12.0 + y, body)
        block(-0.8, 13.8, 12.0 + y, 12.7 + y, dark)
        block(-2.4, -1.2, 6.4 + y, 11.2 + y, body)
        block(14.2, 15.4, 6.4 + y, 11.2 + y, body)
        block(5.4, 7.6, 10.2 + y, 11.4 + y, QColor(255, 236, 170))
        for x in (-0.4, 12.4):
            block(x, x + 0.9, 12.6 + y, 14.0 + y, dim)
        block(-3.4, 16.4, 13.8 + y, 14.5 + y, dim)
    elif act == "cover":
        block(-2.4, 15.4, 9.0 + d, 13.0, _WOOD)
        block(-2.4, 15.4, 9.0 + d, 9.7 + d, QColor(236, 180, 116))
        block(-2.4, 15.4, 11.0 + d, 11.4 + d, QColor(150, 98, 48))
        for x in (-1.4, 6.0, 13.6):
            block(x, x + 0.8, 10.0 + d, 10.7 + d, QColor(150, 98, 48))
    elif act == "boat":
        y = 10.0 + d + 0.35 * math.sin(t * 2.2)
        block(-3.6, 16.6, y, y + 0.8, QColor(236, 180, 116))
        block(-2.8, 15.8, y + 0.8, y + 2.2, _WOOD)
        block(-1.6, 14.6, y + 2.2, 13.0, QColor(150, 98, 48))
    elif act == "horse":  # a hobby horse
        y = 0.5 * math.sin(pose.gallop)
        limb(12.0, 9.0 + d + y, 4.6, 13.0, _WOOD, 0.9, 9)
        hair, coat = QColor(92, 56, 26), QColor(190, 126, 66)
        block(10.6, 14.6, 3.2 + d + y, 9.6 + d + y, coat)       # neck
        block(12.0, 18.8, 2.0 + d + y, 5.6 + d + y, coat)       # head
        block(17.2, 19.4, 3.4 + d + y, 5.9 + d + y, QColor(226, 178, 126))
        block(9.6, 11.4, 1.6 + d + y, 9.8 + d + y, hair)        # mane
        block(11.2, 12.6, 0.4 + d + y, 2.4 + d + y, coat)       # ear
        block(14.4, 15.3, 2.8 + d + y, 3.8 + d + y, _DARK)
        block(12.4, 18.0, 4.5 + d + y, 5.0 + d + y, RED)        # bridle
    elif act == "bike":  # the front of a motorbike, it lies down in the bends
        tilt, x0 = 1.6 * pose.steer, -0.9 * pose.steer
        up = lambda x: tilt * (x - 6.5) / 9.5 + d
        block(4.3 + x0, 8.7 + x0, 9.4 + d, 15.6, _DARK)
        block(4.8 + x0, 8.2 + x0, 15.4, 16.2, _DARK)
        for i in range(3):  # the tread runs
            y = 10.6 + d + (pose.road * 0.9 + 1.9 * i) % 5.4
            block(4.3 + x0, 8.7 + x0, y, y + 0.5, dim)
        for x in (3.4, 8.8):  # fork
            block(x + 0.6 * x0, x + 0.9 + 0.6 * x0, 8.6 + d, 14.2, shade)
        for i in range(11):  # handlebar
            x = -5.6 + 2.2 * i
            block(x, x + 2.25, 7.4 + up(x + 1.1) - (0.6 if i in (0, 10) else 0.0), 8.4 + up(x + 1.1) - (0.6 if i in (0, 10) else 0.0), _DARK if i in (0, 1, 9, 10) else dim)
        for i in range(4):  # the lamp in its red mask
            x = 2.9 + 1.8 * i
            block(x, x + 1.85, (7.0 if i in (1, 2) else 7.7) + up(x + 0.9), (11.4 if i in (1, 2) else 10.4) + up(x + 0.9), RED)
        block(4.9, 8.1, 7.9 + d, 10.2 + d, QColor(255, 236, 170) if pose.speed > 0.05 else shade)
        block(5.5, 7.5, 7.5 + d, 10.6 + d, QColor(255, 236, 170) if pose.speed > 0.05 else shade)
    elif act == "board":
        tilt = 1.3 * pose.steer
        for i in range(10):
            x = -4.4 + 2.2 * i
            bend = 0.55 if i in (0, 9) else 0.0
            block(x, x + 2.25, 12.5 + d + tilt * (x - 5.4) / 9 - bend, 13.6 + d + tilt * (x - 5.4) / 9 - bend, _GOLD if i in (3, 6) else RED)
    elif act == "plane":
        tilt = 1.1 * pose.steer
        for i in range(12):
            x = -5.5 + 2.0 * i
            block(x, x + 2.05, 9.0 + d + tilt * (x - 6.5) / 9, 10.6 + d + tilt * (x - 6.5) / 9, shade if 0 < i < 11 else RED)
        block(3.2, 9.8, 8.6 + d, 13.0, white)
        w = 3.4 * abs(math.cos(t * 23.0))
        block(6.5 - w, 6.5 + w, 10.6 + d, 11.2 + d, dim)
        block(5.9, 7.1, 10.3 + d, 11.5 + d, _DARK)


def _helmet(block, color, stripe):
    block(1.0, 12.0, -0.6, 1.4, color)
    block(0.0, 13.0, 1.0, 3.0, color)
    block(5.6, 7.4, -0.6, 3.0, stripe)


def _paint_in_hand(block, limb, pose, t, d):
    """What the robot holds or wears in a game, over its arms."""
    white, shade, dim = _INK["W"], _INK["S"], _INK["D"]
    act, (lx, ly), (rx, ry) = pose.act, *pose.hands
    if pose.prop < 0.3:
        return
    if act == "movie":  # 3D glasses, and a piece on its way to the mouth
        if pose.holds not in ("tissue", "blanket"):  # one cannot cry or sleep with them on
            block(1.2, 11.8, 3.0, 3.7, white)
            block(1.6, 6.0, 3.6, 6.5, QColor(214, 44, 40))
            block(7.0, 11.4, 3.6, 6.5, QColor(30, 120, 214))
            block(6.0, 7.0, 3.6, 4.6, white)
        if pose.away > 0.55:
            low = 6.0 * (1.0 - min(1.0, (pose.away - 0.55) / 0.35))
            if pose.holds == "flag":  # a red pennant
                limb(rx, ry + 1.6, rx, ry - 6.4 + low, _WOOD, 0.6, 14)
                for i in range(6):
                    y = ry - 6.4 + low + 0.55 * math.sin(t * 11.0 - 0.8 * i) * i / 6
                    block(rx + 0.3 + 0.95 * i, rx + 1.3 + 0.95 * i, y + 0.30 * i, y + 3.8 - 0.30 * i, RED if i != 2 else white)
            elif pose.holds == "cushion":  # only the eyes look over it
                y, soft = 6.9 + low, QColor(255, 150, 142)
                for x0, x1, y0, y1 in ((0.6, 12.4, 0.0, 6.4), (-0.4, 13.4, 0.9, 5.5), (-1.3, 0.8, -0.5, 1.4), (12.2, 14.3, -0.5, 1.4), (-1.3, 0.8, 5.0, 6.9), (12.2, 14.3, 5.0, 6.9)):
                    block(x0, x1, y + y0, y + y1, RED)  # plump, with four corners
                block(1.4, 5.2, y + 0.9, y + 1.5, soft)
                block(1.4, 2.0, y + 0.9, y + 2.6, soft)
                block(6.0, 7.0, y + 2.8, y + 3.6, QColor(176, 34, 28))
                for x in (1.0, 10.2):
                    block(x, x + 1.8, y - 0.6, y + 0.8, white)
            elif pose.holds == "tissue":
                block(rx - 2.0, rx + 1.2, ry - 2.3, ry + 0.9, white)
                block(rx - 2.0, rx + 1.2, ry + 0.5, ry + 0.9, shade)
                block(rx - 2.5, rx - 1.7, ry - 0.8, ry + 1.7, white)
                block(rx + 0.4, rx + 1.2, ry - 2.3, ry - 1.5, _SLEEVE)
        if pose.snack == "samosa":
            crust, left = QColor(206, 142, 62), pose.left_over
            for i in range(5):  # a triangle that gets smaller with every bite
                if (4 - i) / 5.0 < left:
                    block(rx - 0.6 - 0.6 * i, rx + 0.6 + 0.6 * i, ry - 4.9 + 0.9 * i, ry - 3.9 + 0.9 * i, crust if i % 2 else QColor(240, 184, 96))
        elif pose.swing > 0.05 and pose.away < 0.3:
            block(rx - 0.9, rx + 0.8, ry - 1.9, ry - 0.4, _POP)
    elif act == "video":  # a cup with a straw
        block(rx - 1.6, rx + 1.6, ry - 2.6, ry + 1.9, RED)
        block(rx - 1.6, rx + 1.6, ry - 0.9, ry + 0.1, white)
        block(rx - 1.9, rx + 1.9, ry - 3.2, ry - 2.5, white)
        limb(rx + 0.2, ry - 3.2, rx - 1.0, ry - 5.6, shade, 0.5, 6)
    elif act == "wheel":
        turn, tilt = pose.steer * 1.3, 0.75 * pose.steer
        shake = 0.18 * pose.speed * math.sin(t * 41.0)
        low, high = QColor(176, 34, 28), QColor(255, 110, 98)

        def body(x0, x1, y0, y1, color):  # the car leans over in a bend: drawn in slices
            n = max(1, round((x1 - x0) / 2.2))
            for i in range(n):
                p0, p1 = x0 + (x1 - x0) * i / n, x0 + (x1 - x0) * (i + 1) / n
                up = tilt * ((p0 + p1) / 2 - 6.5) / 9.5 + shake + d
                block(p0, p1, y0 + up, y1 + up, color)

        # the steering wheel stands behind the bonnet
        cx, cy, r = 6.5, 9.4 + d, 3.5
        for i in range(24):
            q = i / 24 * math.tau
            px, py = cx + r * math.cos(q + turn), cy + 0.80 * r * math.sin(q + turn)
            block(px - 0.6, px + 0.6, py - 0.6, py + 0.6, dim if abs(i - 18) <= 1 else _DARK)
        for hx, hy in ((lx, ly), (rx, ry)):
            block(hx - 1.0, hx + 1.0, hy - 0.9, hy + 0.9, white)
        # tyres turn with the wheel
        for x in (-3.6, 13.4):
            block(x + 0.7 * pose.steer, x + 3.2 + 0.7 * pose.steer, 11.0 + d, 13.6, _DARK)
        for x in (-2.9, 15.0):  # windscreen
            body(x, x + 0.9, 5.4, 9.8, shade)
        body(-3.6, 16.6, 9.3, 10.1, high)
        body(-4.0, 17.0, 10.0, 12.3, RED)
        body(-4.0, 17.0, 12.2, 12.8, low)
        body(3.4, 9.6, 10.8, 12.0, _DARK)      # grille
        for x in (4.4, 6.1, 7.8):
            body(x, x + 0.7, 10.9, 11.9, dim)
        lamp = QColor(255, 236, 170) if pose.speed > 0.05 else dim
        body(-3.2, -0.2, 10.4, 11.7, lamp)
        body(13.2, 16.2, 10.4, 11.7, lamp)
        _helmet(block, white, RED)
    elif act == "cover":
        _helmet(block, _DESK, _DARK)
    elif act == "heli":
        y = 0.3 * math.sin(t * 2.6)
        w = 3.0 + 8.6 * abs(math.cos(t * 21.0))
        block(6.0, 7.0, -4.2 + y, -0.6, dim)
        block(6.5 - w, 6.5 + w, -4.9 + y, -4.1 + y, shade)
        block(5.4, 7.6, -4.9 + y, -4.0 + y, _DARK)
    elif act == "aim":  # a long rifle with a scope, one eye closed
        k = -2.4 * pose.swing
        up = -0.5 * pose.swing
        block(7.4 + k, 12.4 + k, 7.0 + up, 8.5 + up, _WOOD)
        block(11.0 + k, 16.0 + k, 6.7 + up, 8.0 + up, dim)
        block(15.6 + k, 21.4 + k, 6.8 + up, 7.7 + up, _SLEEVE)
        block(21.0 + k, 22.4 + k, 6.4 + up, 8.1 + up, white)
        block(10.0 + k, 15.6 + k, 4.7 + up, 5.9 + up, _DESK)
        block(9.4 + k, 10.4 + k, 4.4 + up, 6.2 + up, dim)
        block(15.2 + k, 16.2 + k, 4.4 + up, 6.2 + up, _BLUE)
        block(12.2 + k, 12.9 + k, 5.8 + up, 6.9 + up, _DARK)
        for hx, hy in ((lx, ly), (rx, ry)):
            block(hx - 1.0, hx + 1.0, hy - 0.9, hy + 0.9, white)
    elif act == "gun":  # a short rifle at the hip, with a flash while it fires
        _helmet(block, _DESK, _DARK)
        k = -1.3 * pose.swing
        block(5.6 + k, 8.6 + k, 9.0, 10.8, _DARK)
        block(8.2 + k, 15.4 + k, 8.4, 10.2, dim)
        block(8.2 + k, 15.4 + k, 8.4, 8.9, shade)
        block(11.2 + k, 12.8 + k, 10.2, 12.4, _DARK)
        block(15.2 + k, 19.4 + k, 8.8, 9.7, _SLEEVE)
        if pose.swing > 0.35:
            f = 1.6 + 1.8 * pose.swing
            block(19.4 + k, 19.4 + k + f, 8.6, 9.9, _GOLD)
            block(19.4 + k, 19.4 + k + 0.6 * f, 7.9, 10.6, QColor(255, 236, 170))
        for hx, hy in ((lx, ly), (rx, ry)):
            block(hx - 1.0, hx + 1.0, hy - 0.8, hy + 0.9, white)
    elif act == "plane":
        _helmet(block, QColor(150, 98, 48), QColor(120, 76, 34))
        block(-4.6 - 0.6 * math.sin(t * 9), 0.6, 7.6 + 0.3 * math.sin(t * 11), 9.0 + 0.3 * math.sin(t * 11), RED)
    elif act == "sword":
        a = math.radians(-78.0 + 128.0 * pose.swing)
        ca, sa = math.cos(a), math.sin(a)
        limb(rx + 1.2 * ca, ry + 1.2 * sa, rx + 8.4 * ca, ry + 8.4 * sa, white, 1.1, 9)
        limb(rx + 1.4 * ca - 1.5 * sa, ry + 1.4 * sa + 1.5 * ca, rx + 1.4 * ca + 1.5 * sa, ry + 1.4 * sa - 1.5 * ca, _GOLD, 0.8, 4)
        block(rx - 0.6, rx + 0.6, ry - 0.6, ry + 0.8, _WOOD)
        block(lx - 1.9, lx + 1.7, ly - 2.4, ly + 1.6, RED)
        block(lx - 1.2, lx + 1.0, ly + 1.6, ly + 2.5, RED)
        block(lx - 0.5, lx + 0.3, ly - 2.4, ly + 2.5, _GOLD)
        block(lx - 1.9, lx + 1.7, ly - 0.7, ly + 0.1, _GOLD)
    elif act == "knife":  # the blade comes from below and draws a short arc
        a = math.radians(-52.0 + 84.0 * pose.swing)
        ca, sa = math.cos(a), math.sin(a)
        if 0.05 < pose.swing < 0.98:
            for i in range(5):
                q = a - 0.20 * (i + 1)
                x, y, u = rx + 6.6 * math.cos(q), ry + 6.6 * math.sin(q), 0.75 - 0.12 * i
                block(x - u, x + u, y - u, y + u, QColor(255, 255, 255, 190 - 34 * i))
        limb(rx + 1.4 * ca, ry + 1.4 * sa, rx + 5.4 * ca, ry + 5.4 * sa, shade, 1.5, 6)
        limb(rx + 1.6 * ca + 0.4 * sa, ry + 1.6 * sa - 0.4 * ca, rx + 6.6 * ca, ry + 6.6 * sa, white, 0.8, 8)
        limb(rx + 1.2 * ca - 1.1 * sa, ry + 1.2 * sa + 1.1 * ca, rx + 1.2 * ca + 1.1 * sa, ry + 1.2 * sa - 1.1 * ca, _DARK, 0.8, 4)
        limb(rx - 1.5 * ca, ry - 1.5 * sa, rx + 0.8 * ca, ry + 0.8 * sa, _DARK, 1.3, 4)
        for hx, hy in ((lx, ly), (rx, ry)):
            block(hx - 0.9, hx + 0.9, hy - 0.8, hy + 0.8, white)
    elif act == "swing":  # hangs on a thread, first on one side, then on the other
        hx, hy = (rx, ry) if pose.key else (lx, ly)
        limb(hx, hy, hx + (7.5 if pose.key else -7.5) * (0.35 + 0.65 * pose.pull), hy - 13.0, white, 0.45, 30)
        block(hx - 0.9, hx + 0.9, hy - 0.9, hy + 0.9, white)
    elif act == "swim":  # goggles, a snorkel, and the water in front of it
        block(0.6, 12.4, 2.6, 3.4, _BLUE)
        block(12.4, 13.4, -2.0, 6.6, _GOLD)
        block(12.4, 13.4, -2.4, -1.2, RED)
        water, foam = QColor(64, 132, 255, 205), QColor(170, 206, 255)
        for i in range(12):
            x = -5.5 + 2.0 * i
            y = 8.6 + d + 0.7 * math.sin(t * 3.0 + i * 0.9)
            block(x, x + 2.12, y, 9.8 + d, QColor(64, 132, 255))
            block(x, x + 2.12, y - 0.5, y + 0.2, foam)
        block(-5.5, 18.5, 9.7 + d, 13.6, water)
    elif act == "bike":
        _helmet(block, RED, white)
        block(0.0, 13.0, 2.6, 3.4, _DARK)
        for hx, hy in ((lx, ly), (rx, ry)):
            block(hx - 1.1, hx + 1.1, hy - 0.8, hy + 0.9, _DARK)
    elif act == "board":  # a woolly hat with a bobble
        block(1.0, 12.0, -0.8, 1.6, _BLUE)
        block(0.4, 12.6, 1.2, 2.5, white)
        block(5.4, 7.6, -2.6, -0.8, white)
    elif act == "bow":
        for i in range(9):
            q = -1.0 + i / 4
            x = lx - 1.6 + 1.9 * q * q
            block(x - 0.45, x + 0.45, ly + 4.2 * q - 0.55, ly + 4.2 * q + 0.55, _WOOD)
        limb(lx + 0.3, ly - 4.2, rx, ry, shade, 0.35, 9)
        limb(lx + 0.3, ly + 4.2, rx, ry, shade, 0.35, 9)
        if pose.pull > 0.15:
            limb(rx, ry, lx - 3.2, ly, white, 0.5, 9)
            block(lx - 4.2, lx - 3.0, ly - 0.55, ly + 0.55, RED)
    elif act == "wand":
        limb(rx, ry + 5.0, rx + 0.4, ry - 4.0, _WOOD, 0.9, 11)
        g = 0.8 + 0.9 * pose.glow
        block(rx + 0.4 - g, rx + 0.4 + g, ry - 5.2 - 0.6 * g, ry - 5.2 + 0.6 * g, _BLUE)
        block(rx + 0.4 - 0.6 * g, rx + 0.4 + 0.6 * g, ry - 5.2 - g, ry - 5.2 + g, _BLUE)
        block(rx - 0.1, rx + 0.9, ry - 5.7, ry - 4.7, white)
        block(1.0, 12.0, -1.2, 0.2, _BLUE)
        block(3.0, 10.0, -2.6, -1.2, _BLUE)
        block(5.0, 8.4, -4.0, -2.6, _BLUE)
        block(3.0, 10.0, -1.5, -1.0, _GOLD)
    elif act == "gloves":
        for x, y in ((lx, ly), (rx, ry)):
            block(x - 1.7, x + 1.7, y - 1.5, y + 1.5, RED)
            block(x - 1.2, x + 1.2, y - 1.9, y + 1.9, RED)
            block(x - 1.0, x - 0.2, y - 1.2, y - 0.5, QColor(255, 150, 142))
        block(0.6, 12.4, 1.6, 2.6, RED)
    elif act == "pick":
        a = math.radians(-120.0 + 128.0 * pose.swing)
        ca, sa = math.cos(a), math.sin(a)
        limb(rx - 1.0 * ca, ry - 1.0 * sa, rx + 6.6 * ca, ry + 6.6 * sa, _WOOD, 0.9, 9)
        for i in range(7):
            q = -1.0 + i / 3
            x, y = rx + (6.8 - 1.5 * q * q) * ca - 3.0 * q * sa, ry + (6.8 - 1.5 * q * q) * sa + 3.0 * q * ca
            block(x - 0.6, x + 0.6, y - 0.6, y + 0.6, shade)
        block(16.6, 20.0, 9.6 + d, 13.0, dim)
        block(16.6, 20.0, 9.6 + d, 10.3 + d, shade)
        block(17.4, 18.2, 11.0 + d, 11.8 + d, _BLUE)
        block(18.6, 19.3, 12.0 + d, 12.6 + d, _GOLD)
    elif act == "ball" and pose.ball is not None:
        x, y = pose.ball
        block(x - 1.4, x + 1.4, y - 0.9, y + 0.9, white)
        block(x - 0.9, x + 0.9, y - 1.4, y + 1.4, white)
        s = 0.5 * math.sin(t * 6.0)
        block(x - 0.5 + s, x + 0.5 + s, y - 0.5, y + 0.5, _DARK)


class Robot(QAbstractButton):
    '''The character as a widget, with its own little body physics. The window feeds it speed and touch.'''

    def __init__(self, parent=None, height=58):
        super().__init__(parent)
        self.cell = height / 19.33 * _scale
        self.mood, self.level = "idle", 0.0
        self.lean_sp = AppleSpring(0.0, 0.52, 0.26)
        self.squash_sp = AppleSpring(0.0, 0.34, 0.34)
        self.lift_sp = AppleSpring(0.0, 0.42, 0.36)
        self.knob_sp = (AppleSpring(0.0, 0.40, 0.15), AppleSpring(0.0, 0.34, 0.15))
        self.setFixedSize(math.ceil(self.cell * 23), math.ceil(self.cell * 21))  # room for leaning, hopping and wobbling knobs
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setAccessibleName("vixie")
        self.pressed.connect(self._poke)
        self.life = Stage()  # the same moods as the music partner
        self.life.say = self._say
        self._picture = None
        self._happy_until = self._dizzy_until = 0.0
        self._shake = 0.0
        self._dir = 0
        self._speed = self._held = 0.0
        self._acc = 0.0

    def _poke(self):
        if self.mood != "idle":  # listening and thinking come first
            self.hop()
            return
        self.hop(0.35)
        self.life.next()

    def _say(self, name, n, loud):
        if self.life._touched < 7.0 and self.isVisible():  # only heard when somebody plays with it
            vixie_sounds.play(name, n, 0.8 * loud)

    def hop(self, happy=1.1):
        self.lift_sp.impulse(38.0)
        self.squash_sp.impulse(-7.0)
        self._happy_until = time.monotonic() + happy

    def enterEvent(self, e):
        self.lift_sp.impulse(16.0)
        super().enterEvent(e)

    def drive(self, vel, held, dt):
        '''vel: window speed in design units/s; held: seconds the glass has been pressed.'''
        vx, vy = vel
        self._speed = math.hypot(vx, vy)
        self.lean_sp.set(max(-3.2, min(3.2, -vx / 420.0)))
        self.knob_sp[0].set(max(-2.6, min(2.6, -vx / 480.0)))
        self.knob_sp[1].set(max(-1.4, min(1.4, -vy / 900.0)))
        self.squash_sp.set(max(-0.9, min(1.0, -vy / 1100.0)) + (0.75 if held > 0 and self._speed < 60 else 0.0))
        if self._held > 0.25 and held == 0.0:  # let go: spring up, relieved
            self.hop(0.9)
        self._held = held
        # Quick back-and-forth shaking makes it dizzy
        way = (vx > 500) - (vx < -500)
        if way and way != self._dir:
            self._shake += 1.0 if self._dir else 0.0
            self._dir = way
        self._shake = max(0.0, self._shake - dt * 1.1)
        if self._shake > 2.4:
            self._dizzy_until, self._shake = time.monotonic() + 2.0, 0.0

    def feeling(self, now):
        if now < self._dizzy_until:
            return "dizzy"
        if self._speed > 650:
            return "squeeze"
        if self._held > 0.10 or self._speed > 90:
            return "held"
        if now < self._happy_until and self.mood == "idle":
            return "happy"
        return self.mood

    def step(self, dt):
        moving = False
        for s in (self.lean_sp, self.squash_sp, self.lift_sp, *self.knob_sp):
            moving |= s.moving
            s.step(dt)
        self._acc += dt
        now = time.monotonic()
        feels = self.feeling(now)
        if feels == "idle":
            from PyQt6.QtGui import QCursor
            at = QPointF(self.mapFromGlobal(QCursor.pos()))
            d = (at - QPointF(self.width() / 2, self.height() / 2)) / _scale
            last, self._mouse = getattr(self, "_mouse", d), d
            speed = math.hypot(d.x() - last.x(), d.y() - last.y()) / max(dt, 0.008)
            self.life.step(_Silence, dt, Around(d.x(), d.y(), 0.0 if self._speed > 1 else speed, self.underMouse(), 0.0))
        elif self.mood != "idle":
            self.life._set_mood("")
        picture = self.life.picture(now) if feels == "idle" else None
        if moving or feels != "idle" or picture != self._picture or self._acc > 0.08:
            self._acc, self._picture = 0.0, picture
            self.update()
        return False  # repaints only itself, the glass does not need a redraw

    def paintEvent(self, _e):
        from PyQt6.QtGui import QCursor
        now = time.monotonic()
        d = QPointF(self.mapFromGlobal(QCursor.pos())) - QPointF(self.width() / 2, self.height() / 2)
        lift = self.lift_sp.value
        p = QPainter(self)
        feels, life = self.feeling(now), self.life
        if feels == "idle":
            up = lift + life.lift.value
            draw_robot(p, QPointF(self.width() / 2, self.height() - self.cell), self.cell, now, "music" if life.act != "rest" else "idle", life.level,
                       tuple(life.gaze), self.lean_sp.value + life.lean.value,
                       max(-1.0, min(1.4, self.squash_sp.value + life.squash.value - 0.5 * min(0.0, up))),
                       (max(-2.6, min(2.6, self.knob_sp[0].value + life.knob[0].value)), max(-1.6, min(1.6, self.knob_sp[1].value + life.knob[1].value))),
                       max(0.0, min(3.5, up)), pose=life)
            return
        draw_robot(p, QPointF(self.width() / 2, self.height() - self.cell), self.cell, now, feels, self.level,
                   (d.x() / 170.0, d.y() / 170.0), self.lean_sp.value,
                   max(-1.0, min(1.4, self.squash_sp.value - 0.5 * min(0.0, lift))),
                   (self.knob_sp[0].value, self.knob_sp[1].value), max(0.0, min(3.5, lift)))


class Around:
    """What the robot notices while no music plays, in design units."""
    __slots__ = ("dx", "dy", "speed", "hover", "away", "carried", "danger")

    def __init__(self, dx=0.0, dy=0.0, speed=0.0, hover=False, away=0.0, carried=None, danger=False):
        self.dx, self.dy = dx, dy   # from the robot to the mouse
        self.speed = speed          # of the mouse, per second
        self.hover = hover
        self.away = away            # seconds without mouse and keyboard
        self.carried = carried      # sideways speed while it is dragged, else None
        self.danger = danger        # held over the cross that switches it off


class _Silence:
    """What a robot hears that has nothing to do with music."""
    sounding, singing, talking, level, bars = False, False, False, 0.0, ()


class _OwnTune:
    """What it plays for itself in the silence: a slow, quiet beat in the form the music arrives in."""
    period, sure, energy, level, voice, pep = 0.62, 0.7, 0.75, 0.42, 0.0, 1.0
    sounding, singing, talking = True, False, False

    def __init__(self):
        self.place = self.at = 0.0
        self.lead = None
        self.lead_note = 0
        self.bars = [0.0] * 24

    def play(self, act, dt):
        self.lead = act
        self.place += dt / self.period
        self.at = time.monotonic()
        since = self.place % 1.0
        note = self.lead_note = int(self.place) * 7 % 8
        self.bars = [math.exp(-since * 3.0) if i // 3 == note else 0.0 for i in range(24)]
        return self


class Stage:
    """The dancing robot. Two simple rules:

    what it plays   is what the recogniser hears: a singer, guitar, drums, keys or electronic music
    when it moves   is the steady beat: every stroke, step and jump lands on it, the bass drum left, the snare right
    It waves hello when music starts and goodbye when it ends.

    Without music it keeps company, see _alone: mostly it does nothing but look at the mouse. Now and then, at
    random, it gets bored, and rarely it plays something for itself.
    """
    # seconds each small mood lasts, and how often it is picked
    MOODS = {"around": (3.4, 5), "yawn": (2.3, 3), "stretch": (1.9, 2), "nod off": (6.0, 2), "tap": (3.0, 3), "wave": (1.3, 1),
             "angry": (3.6, 2), "eat": (6.4, 3), "tea": (5.6, 2), "laugh": (2.6, 2), "love": (2.8, 1), "sneeze": (2.4, 1),
             "whistle": (4.2, 2), "wonder": (2.8, 2)}
    GAMES = {"ball": (6.5, 3), "guitar": (6.0, 1), "keys": (6.0, 1), "drums": (5.0, 1), "hop": (1.8, 2), "dance": (6.4, 4)}
    JOYS = {"laugh": 4, "love": 3, "hop": 3, "dance": 3, "ball": 2, "wave": 2, "whistle": 1, "guitar": 1, "drums": 1, "keys": 1}  # when clicked
    PAUSE = (11.0, 34.0)     # seconds of just watching between two moods
    GAME_PAUSE = (90.0, 240.0)
    TIRED = 150.0            # seconds without mouse and keyboard until it falls asleep
    HOLD = 2.0    # seconds an act lasts at least
    BREATH = 3.0  # seconds a singer may pause before the microphone goes away
    HELLO = 1.3   # seconds of waving
    POKED = 8.0   # seconds an act chosen by the user stays

    def __init__(self):
        self.lift = AppleSpring(0.0, 0.36, 0.48)
        self.squash = AppleSpring(0.0, 0.28, 0.40)
        self.lean = AppleSpring(0.0, 0.34, 0.62)
        self.knob = (AppleSpring(0.0, 0.34, 0.18), AppleSpring(0.0, 0.30, 0.18))
        self.pop = AppleSpring(1.0, 0.34, 0.62)
        self.act, self.eyes = "rest", ""
        self.prop, self.mouth, self.disc, self.level = 1.0, 0.0, 0.0, 0.0
        self.cymbal, self.on_cymbal = 0.0, False
        self.lit = []
        self.hands = [[-1.6, 10.0], [14.6, 10.0]]
        self._goal = [[-1.6, 10.0], [14.6, 10.0]]
        self._key = [1, 6]
        self._beat = 0
        self._grip = 0.3        # how much it trusts the beat
        self._pep = 0.4         # how much it dances: 0 sways, 1 jumps
        self._poked = False
        self._next = None
        self._still = 0.0
        self._hello = 0.0       # seconds of waving left
        self._away = 99.0       # seconds without music before now
        self._age = 0.0
        self._sang = 9.0        # seconds since somebody sang
        self._reach = 0.0
        self._rng = random.Random()
        # without music
        self.gaze = [0.0, -0.1]
        self.lids = self.yawn = 0.0
        self.ball = None
        self.signs, self.thing = [], None
        self._pokes = []
        # in games, see _game
        self.gaming = self.lamp = False
        self.yawn_now = 0.0
        self.away = 0.0                    # how far the popcorn is put away
        self._scene = None
        self.holds = "bucket"              # one scene, one thing: bucket, snack, flag, cushion, tissue, belly, blanket, or nothing
        self.scene_now = ""                # the wave of a film, see film_scene
        self.snack, self.left_over = "", 1.0
        self.wink = 0                      # -1 or 1: this eye is closed
        self.steer = self.swing = self.thumb = self.glow = self.pull = self.gallop = 0.0
        self.key = 0
        self.road = self.speed = 0.0       # how far it has driven, and how fast it is now
        self._hits = self._events = self._pressed = 0
        self._hit_t = self._event_t = 9.0
        self._event, self._side = "", 1
        self.alone = False
        self.say = None      # called with (sound, number, loudness) at the moment of each movement
        self._touched = 99.0 # seconds since somebody touched or frightened it
        self._own_beat = -1
        self.mood, self._mood_t, self._last_mood = "", 0.0, ""
        self._pause = self._rng.uniform(*self.PAUSE)
        self._game_in = self._rng.uniform(*self.GAME_PAUSE)
        self._scared = self._calm = self._watched = 0.0
        self._near = False
        self._own = _OwnTune()

    # -- choosing ---------------------------------------------------------------
    def _wanted(self, h):
        """The act that fits this moment."""
        if h.talking:
            return "jump"  # a conversation, not a concert: _play keeps its feet on the ground
        if h.singing or (self.act == "mic" and self._sang < self.BREATH):
            return "mic"
        return h.lead or "jump"

    def start(self, act):
        if (self.act in INSTRUMENTS or self.act in GAME_ACTS) and self.prop > 0.15 and act != self.act:
            self._next = act
            self.pop.set(0.0, 0.18, 1.0)
        else:
            self._begin(act)

    def _begin(self, act):
        self._next = None
        self.act = act
        self.away, self.holds, self.snack = 0.0, "bucket", ""
        self._age, self._poked = 0.0, False
        self.pop.snap(0.0)
        self.pop.set(1.0, 0.28, 0.74)
        self.squash.impulse(-3.0)

    def next(self):
        """Poked: show something else."""
        if self.alone:
            now = time.monotonic()
            self._touched = 0.0
            self._sound("pop")
            self._pokes = [t for t in self._pokes if now - t < 4.0] + [now]
            if len(self._pokes) >= 5:  # that is too much
                self._pokes = []
                self._set_mood("")
                self._set_mood("angry")
            elif self.mood != "angry":
                before = self.mood or self._last_mood
                names = [m for m in self.JOYS if m != before]
                self._set_mood("")
                self._set_mood(self._rng.choices(names, [self.JOYS[m] for m in names])[0])
            self._scared = 0.0
            return
        self.start(self._rng.choice([a for a in INSTRUMENTS + MOVES if a != self.act]))
        self._poked = True

    # -- playing along in a game -------------------------------------------------
    @property
    def knocked_out(self):
        return self.gaming and self._event == "down" and self._event_t < 4.6

    def film_scene(self):
        """(scene, seconds since it began): what the wave beside it shows while something is watched."""
        e, q = self._event, self._event_t
        for names, scene, long in ((("scare", "boom"), "bang", 1.5), (("laugh",), "laugh", 2.6), (("cry",), "sad", 4.0), (("cheer", "clap"), "cheer", 2.8)):
            if e in names and q < long and not (scene == "sad" and self.scene_now in ("song", "scary")):  # the film went on
                return scene, q
        return self.scene_now, self._age

    def _game(self, g, hands, dt):
        """g: a vixie_games.GameMind. It says what is played; every movement here answers a sound or the player's hands."""
        if not self.gaming:
            self.gaming, self.alone = True, False
            self._set_mood("")
            self._hits, self._events, self._pressed = g.hits, g.events, hands.pressed
            self._hit_t = self._event_t = 9.0
        want = "rest" if (g.event == "down" and g.events and self._event_t < 5.5) or (self._event == "phew" and self._event_t < 4.2) else g.act
        if self.act != want and (want in ("gun", "aim") and self.act in ("gun", "aim", "cover", "pad", "rest", "knife") or want == "knife" and self.act in ("gun", "aim")):
            self._begin(want)  # the hands of the player do not wait, so neither does it
            self.pop.snap(1.0)
        elif self._next is None and self.act != want:
            self.start(want)
        t, act = self._age, self.act
        self.level = ease(self.level, g.level, dt, 0.06)
        self._hit_t += dt
        self._event_t += dt
        if g is not self._scene:  # another game, or the same one on another speaker: its counters start anew
            self._scene, self._hits, self._events = g, g.hits, g.events
        hit = g.hits != self._hits
        if hit:
            self._hits, self._hit_t, self._side = g.hits, 0.0, -self._side
            self.knob[1].impulse(-7.0 * g.hit if act not in ("movie", "video", "podcast") else -1.5 * g.hit)
            if act not in ("cover", "wheel", "boat"):
                self.squash.impulse((1.2 if act in ("movie", "video", "podcast") else 6.0) * g.hit)
        if g.events != self._events:
            self._events, self._event, self._event_t = g.events, g.event, 0.0
            if g.event == "down":
                self.squash.impulse(18.0)
                self.lift.impulse(16.0)
            elif g.event == "scare":
                self.lift.impulse(44.0)
                self.squash.impulse(-10.0)
            elif g.event in ("boom", "roar"):
                self.lift.impulse(38.0)
                self.squash.impulse(-9.0)
            elif g.event == "crash":
                self.squash.impulse(16.0)
                self.knob[0].impulse(26.0)
        if hands.pressed != self._pressed:
            self._pressed, self.thumb, self.key = hands.pressed, 1.0, self.key + 1
        self.thumb = ease(self.thumb, 0.0, dt, 0.12)
        still = g.quiet > 3.0 or (g.level < 0.10 and self._hit_t > 4.0)  # a menu, a pause
        steer = hands.steer
        self.wink = 0
        gaze, eyes, lids, lean, sag, signs, hover = [0.0, 0.05], "", 0.0, 0.35 * steer, 0.0, [], 0.0  # hover: how high it hangs
        left, right = [-1.6, 9.8], [14.6, 9.8]

        if act == "movie":  # hand into the bucket, up to the mouth, chew
            q = (t + 0.6) % 3.6
            up = smooth(q, 0.5, 1.0) * (1.0 - smooth(q, 1.5, 1.9))
            self.swing = up * (1.0 - smooth(q, 1.35, 1.5))
            left, right = [1.2, 10.8], [9.6 - 1.6 * up, 8.6 - 1.4 * up]
            hide = min(1.0, max(0.0, (getattr(g, "tense", 0.0) - 0.30) * 3.0))  # frightening music: only the eyes look over the bucket
            sag, lean = 0.95 * hide, 0.25 * math.sin(t * 0.6)
            gaze = [0.35 * math.sin(t * 0.7) * (1.0 - hide), 0.05 - 0.2 * hide]
            chew = 1.4 < q < 3.0 and hide < 0.3
            sag += 0.10 * abs(math.sin(t * 9.0)) if chew else 0.0
            if hide > 0.4:
                eyes = "held"
            # Every other round a samosa in three bites
            self.snack = "samosa" if t % 43.2 > 28.8 and hide < 0.3 else ""
            self.left_over = 1.0 - math.floor((t % 43.2 - 28.8 + 2.1) / 3.6) / 4.0 if self.snack else 1.0
            song = getattr(g, "song", 0.0) > 4.0 and not (self._event_t < 1.6)
            slow, e, q = getattr(g, "slow", 0.0), self._event, self._event_t
            hush = getattr(g, "talk", 0.0) > 0.35 and 9.0 < t % 57.0 < 11.4
            holds = "bucket" if e in ("scare", "boom") and q < 1.5 else "tissue" if e == "cry" and q < 4.0 and not song and hide <= 0.4 else "belly" if e == "laugh" and q < 2.6 else (
                "flag" if e == "cheer" and q < 2.8 else "" if song else "cushion" if hide > 0.4 else "blanket" if slow > 45.0 else "hush" if hush else "snack" if self.snack else "bucket")
            if holds == "snack":
                right = [14.2 - 5.4 * up, 9.4 - 1.0 * up]
            else:
                self.snack = ""  # one scene, one thing
            if holds != self.holds and self.away > 0.3 and holds != "bucket" and self.holds != "bucket":
                self.away = 0.56  # from one thing to the next: it comes up anew
            if holds != "bucket" or self.away < 0.5:
                self.holds = holds
            self.away = ease(self.away, 0.0 if holds == "bucket" else 1.0, dt, 0.05 if e == "scare" and q < 1.5 else 0.16)
            if self.away > 0.4 and song and holds == "":  # a song in the film: it dances in its seat, glasses on
                b = t * 2.0 * math.pi * 0.95
                left, right = [-2.8, 4.8 + 2.6 * math.sin(b)], [15.8, 4.8 - 2.6 * math.sin(b)]
                lean, sag, gaze = 1.9 * math.sin(b * 0.5), 0.35 * abs(math.sin(b)), [0.4 * math.sin(b * 0.5), -0.1]
                eyes = "happy"
                signs = [("note", -4.5 + 21.0 * i, -1.0 - 3.0 * ((t * 0.6 + 0.5 * i) % 1.0), 1.0 - (t * 0.6 + 0.5 * i) % 1.0) for i in range(2)]
            self.scene_now = "song" if song and self.away > 0.4 else "scary" if hide > 0.4 else ""
            if self.holds == "cushion":
                left, right, self.swing = [1.9, 7.4], [11.1, 7.4], 0.0
            if holds == "blanket":  # nothing happens for a long time: it nods off, until something bangs
                k = smooth(slow, 45.0, 49.0)
                self.scene_now = "slow"
                lids, lean, sag, eyes = 0.95 * k, 1.1 * k, 0.55 * k + 0.12 * math.sin(t * 1.4), ""
                left, right, self.swing = [1.2, 10.8], [10.6, 10.6], 0.0
                signs = [("z", 13.0 + 3.0 * ((t * 0.35 + 0.5 * i) % 1.0), -1.0 - 5.0 * ((t * 0.35 + 0.5 * i) % 1.0), k * (1.0 - (t * 0.35 + 0.5 * i) % 1.0)) for i in range(2)]
            elif holds == "hush":  # psst, a quiet talk
                self.swing, right, eyes = 0.0, [6.6, 7.4], "held"
                self.scene_now = "shh"
                signs = [("shh", 15.5, -2.4 - 0.3 * math.sin(t * 6.0), 1.0)]
        elif act == "video":  # leans back with a drink
            self.scene_now = ""
            q = t % 6.4
            sip = smooth(q, 3.4, 3.9) * (1.0 - smooth(q, 5.0, 5.5))
            left, right = [-1.4, 10.4], [13.2 - 3.4 * sip, 9.4 - 0.2 * sip]
            lean, gaze = -0.5 + 0.7 * sip + 0.2 * math.sin(t * 0.8), [0.45 * math.sin(t * 0.55) * (1.0 - sip), 0.05 + 0.3 * sip]
            lids = 0.35 * sip
        elif act == "podcast":  # talks along, nods, and moves its hand while it explains
            self.scene_now = ""
            talk = getattr(g, "talk", 0.0) * min(1.0, 1.6 * g.level)
            wave = math.sin(t * 2.3) * math.sin(t * 0.9 + 1.0)
            left, right = [-2.0 - 0.8 * talk * abs(wave), 9.6 - 3.4 * talk * max(0.0, wave)], [14.2, 9.9]
            sag = 0.22 * talk * max(0.0, math.sin(t * 3.1))
            lean, gaze = 0.4 + 0.5 * talk * math.sin(t * 1.3), [0.45 + 0.2 * math.sin(t * 0.6), 0.10]
        elif act == "pad":
            self.steer = steer
            press = 0.5 * self.thumb + (0.0 if still else 0.25 * abs(math.sin(t * 7.0)) * g.level)
            left, right = [2.6, 10.6 - press], [10.4, 10.6 - (0.5 - press if not still else 0.0)]
            gaze = [0.25 * math.sin(t * 0.9), 0.35 if still else 0.1]
            if self._hit_t < 0.5:
                eyes = "held"
        elif act == "wheel":
            drive = hands.gas if hands.gas > 0.05 else min(1.0, 1.6 * g.engine) * (0.35 + 0.65 * g.level)
            self.speed = ease(self.speed, 0.0 if still else max(0.0, drive - 0.8 * hands.brake), dt, 0.5)
            free = steer if abs(steer) > 0.03 else 0.35 * self.speed * math.sin(t * 0.7) * math.sin(t * 0.31 + 1.0)
            self.steer = ease(self.steer, free, dt, 0.06)
            self.road += dt * (0.6 + 9.0 * self.speed) * (self.speed > 0.02)
            a = 1.3 * self.steer
            left = [6.5 - 3.5 * math.cos(a + 0.5), 9.4 - 2.8 * math.sin(a + 0.5)]
            right = [6.5 + 3.5 * math.cos(a - 0.5), 9.4 + 2.8 * math.sin(a - 0.5)]
            lean, gaze = 2.0 * self.steer, [0.9 * self.steer, 0.0]
            sag = 0.10 * self.speed * math.sin(t * 38.0) - 0.25 * self.speed + 0.5 * hands.brake
            eyes = "squeeze" if self.speed > 0.92 else ""
        elif act in ("sword", "pick"):
            if act == "pick" and not still and self._hit_t > 0.7 and g.proof["pick"] > 0.1:
                self._hit_t = 0.0  # digging goes on steadily
            q = self._hit_t
            self.swing = smooth(q, -0.05, 0.06) * (1.0 - smooth(q, 0.16, 0.44))  # half way in the first picture
            if act == "sword":
                left, right = [-0.8, 9.2 - 1.4 * self.swing], [14.2 + 1.2 * self.swing, 8.2 - 0.6 * self.swing]
                lean = 1.4 * self.swing - (0.0 if still else 0.35 * math.sin(t * 1.7))
                eyes = "angry" if q < 0.6 else ""
                if 0.08 < q < 0.42 and g.proof["sword"] > 0.05:
                    signs = self._burst("spark", q - 0.08, 0.34, 18.5, 9.6)
            else:
                left, right = [9.6, 9.4 - 2.0 * (1 - self.swing)], [13.4, 8.6 - 1.4 * (1 - self.swing)]
                lean = 0.9 * self.swing
                if 0.10 < q < 0.5:
                    signs = self._burst("bit", q - 0.10, 0.40, 17.2, 9.0)
        elif act == "bow":
            q = self._hit_t
            self.pull = 0.0 if q < 0.12 else smooth(q, 0.35, 1.1)
            left, right = [-2.4, 7.2], [-0.6 + 7.0 * self.pull, 7.2]
            gaze, lean = [-0.9, 0.0], -0.5
            lids = 0.25 * self.pull
            if q < 0.35:
                self.signs = []
                signs = [("bit", -8.0 - 40.0 * q, 6.8, 1.0 - q / 0.35)]
        elif act == "wand":
            self.glow = ease(self.glow, g.level if not still else 0.1, dt, 0.08)
            up = 1.0 - smooth(self._hit_t, 0.0, 0.7)
            left, right = [-1.6, 9.6 - 3.0 * up], [14.8, 7.6 - 2.6 * up]
            gaze = [0.6, -0.5]
            if self._hit_t < 0.8:
                signs = self._burst("spark", self._hit_t, 0.8, 15.0, 0.0, 5)
        elif act == "knife":
            q = self._hit_t
            self.swing = smooth(q, -0.04, 0.06) * (1.0 - smooth(q, 0.14, 0.36))
            sway = 0.0 if still else 0.35 * math.sin(t * 2.6)
            left, right = [-1.8, 7.6 + sway], [14.6 + 1.6 * self.swing, 8.8 - sway - 0.8 * self.swing]
            lean, gaze = 1.5 * self.swing + 0.5 * sway, [0.6, 0.05]
            eyes = "angry" if q < 0.5 else ""
        elif act == "swing":
            self.road += dt * (0.0 if still else 1.0)
            w = self.road / 1.15
            q, self.key = w % 1.0, int(w) % 2
            side = 1.0 if self.key else -1.0
            self.pull = 1.0 - q
            arc = math.cos(q * math.tau)  # high at both ends, low in the middle
            hover = 1.5 + 1.3 * arc  # low enough that the glass keeps its shape
            up, low = [15.4, 1.6 + 0.8 * arc], [14.8, 9.6]
            left, right = ([-1.8, 9.6], up) if self.key else ([-2.4, up[1]], low)
            lean = side * 2.8 * math.cos(q * math.pi)
            gaze, eyes = [0.8 * side, -0.4 + 0.5 * q], "happy" if not still and (q > 0.82 or q < 0.12) else ""
        elif act == "swim":
            a = t * (1.2 if still else 4.6)
            left, right = [-2.6, 6.8 - 3.8 * max(0.0, math.sin(a))], [15.6, 6.8 - 3.8 * max(0.0, -math.sin(a))]
            lean, sag = 1.0 * math.sin(a), 0.25 * math.sin(t * 2.2)
            gaze = [0.3 * math.sin(a), -0.1]
            signs = [("bubble", 14.6 + 1.2 * math.sin(3.0 * i + t), -2.6 - 5.0 * ((t * 0.5 + i / 3) % 1.0), 0.9 - 0.9 * ((t * 0.5 + i / 3) % 1.0)) for i in range(3)]
        elif act in ("bike", "board"):
            drive = hands.gas if hands.gas > 0.05 else min(1.0, 1.6 * g.engine) * (0.35 + 0.65 * g.level) if act == "bike" else 0.55
            self.speed = ease(self.speed, 0.0 if still else max(0.0, drive - 0.8 * hands.brake), dt, 0.5)
            free = steer if abs(steer) > 0.03 else (0.9 if act == "board" else 0.6) * min(1.0, 1.6 * self.speed) * math.sin(t * 1.1)
            self.steer = ease(self.steer, free, dt, 0.10)
            self.road += dt * (0.6 + 9.0 * self.speed) * (self.speed > 0.02)
            tip = 1.5 * self.steer
            if act == "bike":
                left, right = [-3.2, 7.6 - tip * 1.0], [16.2, 7.6 + tip * 1.0]
                sag, hover = 0.08 * self.speed * math.sin(t * 44.0) + 0.25 * self.speed, 3.0
            else:
                left, right = [-3.4, 6.4 - 1.9 * self.steer], [16.4, 6.4 + 1.9 * self.steer]
                sag, hover = 0.35 + 0.15 * math.sin(t * 5.0), 0.7
                if self.speed > 0.1 and abs(self.steer) > 0.25:
                    signs = self._burst("smoke", t * 1.6 % 1.0, 1.0, -7.0 if self.steer > 0 else 18.0, 12.0, 4)
            lean, gaze = 2.9 * self.steer, [0.9 * self.steer, 0.0]
        elif act == "gloves":
            punch = 1.0 - smooth(self._hit_t, 0.08, 0.30)
            bob = 0.0 if still else 0.5 * math.sin(t * 6.0)
            left, right = [1.8, 7.8 + bob], [11.2, 7.8 - bob]
            if punch > 0.02:
                (left if self._side < 0 else right)[:] = [1.8 - 7.0 * punch, 6.6] if self._side < 0 else [11.2 + 7.0 * punch, 6.6]
            lean, eyes = 1.6 * punch * self._side + 0.4 * bob, "angry" if self._hit_t < 0.6 else ""
            if self._hit_t < 0.3:
                signs = self._burst("star", self._hit_t, 0.3, -7.0 if self._side < 0 else 18.0, 4.0, 1)
        elif act == "cover":
            fear = 1.0 - smooth(self._hit_t, 0.35, 0.9) if g.proof["cover"] > 0.08 or self._hit_t < 0.5 else 0.0
            sag = 1.5 * fear
            left, right = [1.4, 9.0], [11.6, 9.0]
            look = math.sin(t * 0.8)
            gaze, lean = [max(-1.0, min(1.0, 2.2 * look)) * (1.0 - fear), 0.2 * fear], 1.2 * look * (1.0 - fear)
            eyes = "squeeze" if fear > 0.4 else ""
        elif act == "horse":
            pace = 0.0 if still else 0.35 + 0.65 * g.level
            self.gallop += dt * 13.0 * pace
            if pace and math.sin(self.gallop) > 0.96 and self.lift.value < 0.3:
                self.lift.impulse(20.0 * pace)
            left, right = [9.4, 8.4], [12.6, 8.6]
            lean = 0.6 + 0.6 * math.sin(self.gallop)
        elif act == "plane":
            self.steer = ease(self.steer, steer if abs(steer) > 0.03 else 0.6 * math.sin(t * 0.6), dt, 0.25)
            left, right = [-2.0, 9.0 - 0.9 * self.steer], [15.0, 9.0 + 0.9 * self.steer]
            lean, gaze = 2.2 * self.steer, [0.8 * self.steer, -0.1]
            self.speed = ease(self.speed, max(g.level, hands.gas), dt, 0.5)
            self.road += dt * 4.0
        elif act == "heli":
            self.steer = ease(self.steer, steer if abs(steer) > 0.03 else 0.5 * math.sin(t * 0.5), dt, 0.3)
            left, right = [3.6, 9.4], [9.4, 9.4]
            lean, gaze = 1.8 * self.steer, [0.8 * self.steer, 0.35 * math.sin(t * 0.8)]
            self.road += dt * 3.0
        elif act == "aim":
            q = self._hit_t
            self.swing = 1.0 - smooth(q, 0.04, 0.35)  # the kick comes at once
            self.wink = -1
            left, right = [14.2 - 2.4 * self.swing, 8.2], [10.6 - 2.4 * self.swing, 8.4]
            gaze, lean = [0.75, 0.05], 0.7 - 1.6 * self.swing + 0.12 * math.sin(t * 1.6)
            self.steer = ease(self.steer, 0.6 * math.sin(t * 0.55) + 0.4 * steer, dt, 0.3)
            if q < 0.22:
                signs = self._burst("spark", q, 0.22, 23.5, 7.0, 3)
        elif act == "gun":  # fires from the hip: a kick and a flash for every shot
            q = self._hit_t
            self.swing = 1.0 - smooth(q, 0.02, 0.14)
            left, right = [13.6 - 1.3 * self.swing, 9.2], [8.6 - 1.3 * self.swing, 9.8]
            gaze, lean = [0.85, 0.1], 0.9 - 1.1 * self.swing
            eyes = "angry" if q < 0.5 else ""
            if q < 0.10:
                signs = self._burst("spark", q, 0.10, 21.5, 8.0, 4)
        elif act == "ball":
            q = t / 0.66 % 1.0
            if still:
                self.ball = (14.6, 11.6)
            else:
                self.ball = (13.4 + 0.8 * math.sin(t), 11.4 - 44.0 * q * (1.0 - q))
                gaze = [0.7, max(-1.0, min(1.0, (self.ball[1] - 5.0) / 7.0))]
                lean = 0.7 * math.exp(-q / 0.2)
            left, right = [-2.4, 8.4], [14.6, 8.2]
        elif act == "boat":
            rock = math.sin(t * 2.2)
            lean, sag = 0.9 * rock, 0.1 * rock
            left, right = [-1.0, 9.4 + 0.4 * rock], [14.0, 9.4 - 0.4 * rock]
        if act != "ball":
            self.ball = None

        # Events lie over whatever it is doing
        e, q = self._event, self._event_t
        self.lamp = g.siren > 0.22 or (e == "siren" and q < 2.5)
        if self.lamp:
            gaze, eyes = [math.sin(t * 5.0), 0.0], eyes or "held"
        if e == "crash" and q < 1.7:
            eyes, lean = "dizzy", 1.6 * math.sin(q * 9.0) * (1.0 - q / 1.7)
            signs = [("star", 6.0 + 6.5 * math.cos(q * 5.0 + i * 2.09), -4.4 + 1.2 * math.sin(q * 5.0 + i * 2.09), 1.0 - q / 1.7) for i in range(3)]
            if act == "wheel":
                signs += self._burst("smoke", q, 1.7, 6.0, 7.6, 5)
        elif e == "boom" and q < 1.1:
            eyes = "held" if q < 0.6 else "squeeze"
            signs = self._burst("smoke", q, 1.1, 6.0, -2.0, 6)
            if act not in ("cover", "wheel", "movie", "bike", "swing"):
                left, right = [-2.8, 4.6], [15.8, 4.6]
        elif e == "laugh" and q < 2.6:
            eyes = "happy"
            sag += 0.30 * abs(math.sin(q * 13.0)) * (1.0 - q / 2.6)
            signs = [("joy", -4.6, 0.6 - 1.4 * q, 1.0 - q / 2.6), ("joy", 16.4, -0.4 - 1.2 * q, 1.0 - q / 2.6)]
            if act == "movie":  # holds its belly
                shake = 0.35 * math.sin(q * 26.0) * (1.0 - q / 2.6)
                left, right, self.swing = [3.6, 10.3 + shake], [9.4, 10.3 - shake], 0.0
                lean, gaze = -1.1 + 0.5 * math.sin(q * 13.0) * (1.0 - q / 2.6), [0.0, -0.4]
        elif e == "clap" and q < 2.6:
            eyes, c = "happy", 0.5 + 0.5 * math.cos(q * 24.0)
            left, right = [5.4 - 2.0 * c, 7.6], [7.6 + 2.0 * c, 7.6]
        elif e == "scare" and q < 1.5:  # jumps, and the popcorn flies
            eyes = "held"
            left, right = [-2.8, 4.6], [15.8, 4.6]
            if act == "movie":
                signs = [("bit" if i % 2 else "goldbit", 6.0 + (i - 4) * (1.4 + 3.2 * q), 7.0 - 15.0 * q + 13.0 * q * q - (i % 3), 1.0 - q / 1.5) for i in range(9)]
        elif e == "cry" and q < 4.0 and self.scene_now not in ("song", "scary"):
            lids = max(lids, 0.45)
            if act == "movie":  # dabs its eye
                dab = 0.5 + 0.5 * math.sin(q * 5.0)
                left, right, self.swing = [0.6, 10.6], [11.6 + 0.7 * dab, 5.9 + 0.8 * dab], 0.0
                lean, gaze = -0.6, [-0.35, 0.35]
            signs = [("drop", 2.6 if i else 10.2, 6.6 + 6.0 * ((q * 0.7 + 0.5 * i) % 1.0), 1.0 - (q * 0.7 + 0.5 * i) % 1.0) for i in range(2)]
        elif e == "roar" and q < 1.0:
            eyes = "held"
        elif e == "down" and q < 5.5:  # knocked out: it falls over, stars turn, then it shakes itself awake
            fall = smooth(q, 0.0, 0.35) * (1.0 - smooth(q, 4.6, 5.1))
            eyes = "out" if q < 4.4 else "held"
            sag, lean = 1.45 * fall, 2.6 * fall * (1.0 - 0.10 * math.sin(q * 3.0))
            left, right = [-3.0 - 0.8 * fall, 11.6], [15.6 + 0.8 * fall, 11.8]
            signs = [("halo", 5.0, -5.2 - 1.6 * q + 0.3 * math.sin(q * 5.0), max(0.0, 1.0 - q / 3.2))] if q > 0.5 else []
            signs += [("star", 6.0 + 6.0 * math.cos(q * 3.4 + i * 2.09), -1.6 + 1.0 * math.sin(q * 3.4 + i * 2.09), 0.9 * fall) for i in range(3)]
            self.lamp = False
        elif e == "phew" and q < 4.2:  # that was close: wipes its forehead, breathes out, smiles
            wipe = smooth(q, 0.1, 0.5) * (1.0 - smooth(q, 2.1, 2.5))
            left = [-1.8, 9.6]
            right = [14.6 - 9.4 * wipe + 2.6 * math.sin(q * 5.0) * wipe, 9.6 - 9.2 * wipe]
            sag, lean = 0.9 * smooth(q, 2.3, 2.9) * (1.0 - smooth(q, 3.6, 4.2)) - 0.4 * wipe, 0.5
            eyes = "" if q < 2.3 else "happy"
            lids = 0.5 * wipe
            self.yawn_now = 0.45 * smooth(q, 2.3, 2.6) * (1.0 - smooth(q, 3.0, 3.4))
            signs = [("drop", 13.6 + 5.0 * ((q * 1.1 + i * 0.5) % 1.0), 0.0 + 9.0 * ((q * 1.1 + i * 0.5) % 1.0) ** 2, 1.0 - (q * 1.1 + i * 0.5) % 1.0) for i in range(2)] if q < 2.3 else [
                ("smoke", 8.0 + 6.0 * (q - 2.3), 6.6 - 1.5 * (q - 2.3), max(0.0, 1.0 - (q - 2.3) / 1.1))]
        elif e == "skid" and q < 0.8:
            lean += 1.4 * (1 if self.steer >= 0 else -1)
            signs = self._burst("smoke", q, 0.8, -5.0 if self.steer >= 0 else 16.5, 11.6, 5)
        elif e == "cheer" and q < 2.8:
            eyes = "happy"
            up = abs(math.sin(q * 7.0))
            if act not in ("wheel", "plane", "bike", "swing"):
                left, right = [-2.6, 5.4 - 2.4 * up], [15.6, 5.4 - 2.4 * (1 - up)]
                if act == "movie":
                    right, self.swing = [14.8 + 1.6 * math.sin(q * 7.0), 5.2], 0.0
            signs = [(("bit", "goldbit", "redbit")[i % 3], -5.0 + 24.0 * ((i * 0.618) % 1.0), -8.0 + 16.0 * ((q * 0.7 + i * 0.37) % 1.0), 1.0 - q / 2.8) for i in range(12)]
        if still and not self.lamp and self._event_t > 3.0:
            lids = max(lids, 0.35)
        self.eyes, self.signs = eyes, signs
        self._look_to(gaze, dt, 0.09)
        self.lids = ease(self.lids, lids, dt, 0.12)
        self.yawn, self.thing, self.mouth = (self.yawn_now if e == "phew" and q < 4.2 else 0.0), None, 0.0
        if act == "podcast":
            self.mouth = min(1.0, 1.5 * getattr(g, "talk", 0.0) * g.level) * (0.45 + 0.55 * abs(math.sin(t * 9.0) * math.sin(t * 5.3 + 1.0)))
        self.lean.set(max(-3.2, min(3.2, lean)))
        self.squash.set(max(-0.8, min(1.5, sag)))
        self.lift.set(hover if self.eyes != "out" else 0.0)
        self._goal = [left, right]
        for s in (self.lift, self.squash, self.lean, self.pop, *self.knob):
            s.step(dt)
        self.prop = max(0.0, min(1.15, self.pop.value))
        if self._next is not None and self.prop < 0.10:
            self._begin(self._next)
        for hand, goal in zip(self.hands, self._goal):
            hand[0], hand[1] = ease(hand[0], goal[0], dt, 0.035), ease(hand[1], goal[1], dt, 0.035)

    @staticmethod
    def _burst(sign, q, life, x, y, count=4):
        """Signs that fly apart from one spot."""
        k = max(0.0, min(1.0, q / life))
        return [(sign, x + (1.0 + 6.0 * k) * math.cos(i * 2.4 + 0.6), y + (0.6 + 4.6 * k) * math.sin(i * 2.4 + 0.6), 1.0 - k) for i in range(count)]

    # -- moving -----------------------------------------------------------------
    def greet(self):
        """It has just been called: wave."""
        self._still, self._away = 0.7, 0.0
        self._set_mood("")

    def step(self, h, dt, around=None, game=None, hands=None):
        """game, hands: a vixie_games.GameMind and Hands while a game is in front. around: what happens near it while no music plays, see Around. None: only the music matters."""
        dt = min(max(dt, 0.001), 0.05)
        self._age += dt
        if game is not None:
            self._game(game, hands, dt)
            return
        if self.gaming:  # back from the game
            self.gaming = self.lamp = False
            self.lift.set(0.0)
            self.wink = 0
            self.signs, self.ball, self.lids = [], None, 0.0
            self.start("rest")
            self._still = 3.0
        if h.sounding:
            self._set_mood("")
            around = None
        self.alone = around is not None
        if self.alone and self.mood in INSTRUMENTS:
            h = self._own.play(self.mood, dt)
            self._stroke()
        self.level = ease(self.level, h.level if h.sounding else 0.0, dt, 0.05)
        self.lit = [max(h.bars[i * 3:i * 3 + 4], default=0.0) for i in range(8)] if h.sounding else []
        if h.sounding:
            if self.act == "rest":
                if self._away > 3.0:
                    self._hello = self.HELLO
                self._begin("jump" if self._hello else self._wanted(h))
            self._still = self._away = 0.0
            self._play(h, dt)
        else:
            self._away += dt
            self._rest(dt)
        if around is not None:
            self._away = 99.0
            self._alone(around, dt)
        else:
            self._look_to((self.lean.value / 2.5, -0.1), dt, 0.05)
            self.squash.set(0.0)
            self.lids, self.yawn, self.ball, self.signs, self.thing = ease(self.lids, 0.0, dt, 0.1), 0.0, None, [], None
        for s in (self.lift, self.squash, self.lean, self.pop, *self.knob):
            s.step(dt)
        self.prop = max(0.0, min(1.15, self.pop.value))
        if self._next is not None and self.prop < 0.10:
            poked = self._poked
            self._begin(self._next)
            self._poked = poked
        self.cymbal *= math.exp(-dt / 0.16)
        for hand, goal in zip(self.hands, self._goal):
            tau = 0.012 if self.act in INSTRUMENTS else 0.05
            hand[0], hand[1] = ease(hand[0], goal[0], dt, tau), ease(hand[1], goal[1], dt, tau)

    def _rest(self, dt):
        self._still += dt
        self.lean.set(0.0)
        self.mouth, self.eyes, self._hello = 0.0, "", max(0.0, self._hello - dt)
        if self._still > 0.6 and self.act != "rest" and self._next != "rest":
            self.start("rest")  # puts the instrument away
        self._goal = [[-1.6, 10.0], [14.6, 10.0]]
        if self._hello or 0.7 < self._still < 2.6:
            self._wave(self._still)  # hello through a short pause, or goodbye

    # -- without music ------------------------------------------------------------
    def _look_to(self, to, dt, tau):
        for i in (0, 1):
            self.gaze[i] = ease(self.gaze[i], max(-1.0, min(1.0, to[i])), dt, tau)

    def _set_mood(self, mood):
        if mood == self.mood:
            return
        if self.mood in INSTRUMENTS and mood not in INSTRUMENTS and self.act == self.mood:
            self.start("rest")
            self._still = 3.0  # no goodbye, it was only playing for itself
        if self.mood:
            self._last_mood = self.mood
        self.mood, self._mood_t, self.ball, self.signs, self.thing = mood, 0.0, None, [], None
        if mood in INSTRUMENTS:
            self.start(mood)

    def _pick(self, moods):
        names = [m for m in moods if m != self._last_mood]
        return self._rng.choices(names, [moods[m][1] for m in names])[0]

    def _sound(self, name, n=0):
        """Quiet when it is busy with itself, clearer when somebody plays with it."""
        if self.say is not None:
            self.say(name, n, 1.0 if self._touched < 7.0 else 0.4)

    def _cues(self, t0, t1):
        """The sounds of the movements between these two seconds of the mood."""
        def each(every, first, name, last=99.0, note=None):
            i = max(0, math.ceil((t0 - first) / every))
            while first + i * every <= t1:
                if t0 < first + i * every <= last:
                    self._sound(name, note[i % len(note)] if note else i)
                i += 1
        m = self.mood
        if m == "yawn":
            each(99, 0.3, "yawn")
        elif m == "stretch":
            each(99, 0.1, "stretch")
        elif m == "nod off":
            each(99, 2.4, "breathe")
        elif m == "tap":
            each(1 / 2.6, 1 / 2.6, "tap", 2.9)
        elif m == "eat":
            each(0.92, 0.77, "crunch", 4.5)
            each(0.33, 1.1, "chew", 5.2)
        elif m == "tea":
            each(99, 1.95, "sip")
            each(99, 3.9, "ahh")
        elif m == "laugh":
            each(math.pi / 13, 0.12, "ha", 2.1)
        elif m == "love":
            each(0.9, 0.1, "pop", 2.2)
        elif m == "angry":
            each(0.604, 0.16, "stomp", 3.1)
            each(0.9, 0.4, "steam", 3.0)
        elif m == "whistle":
            each(0.52, 0.15, "whistle", 3.8, (2, 4, 3, 5, 4, 2, 3, 0))
        elif m == "wonder":
            each(99, 0.3, "hm")
        elif m == "sneeze":
            each(99, 0.1, "sniff")
            each(99, 1.25, "sneeze")
        elif m == "ball":
            each(0.72, 0.02, "catch")
        elif m == "dance":
            each(0.40, 0.05, "swish", 6.0)
        elif m == "sleep":  # not all night
            each(4.19, 2.0, "snore", 27.0)
            each(4.19, 3.9, "breathe", 29.0)

    def _stroke(self):
        """One beat of the instrument it plays for itself."""
        beat = int(self._own.place)
        if beat == self._own_beat:
            return
        self._own_beat = beat
        if self.act == "drums":
            self._sound("snare" if beat % 2 else "kick")
        elif self.act == "guitar":
            self._sound("strum", beat // 4 % 2)
        elif self.act == "keys":
            self._sound("key", (self._own.lead_note + (0 if beat % 2 else 3)) % 8)

    def _alone(self, a, dt):
        """Nothing plays. a: see Around."""
        self._touched += dt
        if self._still < 2.7 and self.act == "rest" and self.eyes == "happy":
            self._look_to((a.dx / 170.0, a.dy / 170.0), dt, 0.10)
            return  # still waving goodbye or hello
        far = math.hypot(a.dx, a.dy)
        self._calm += dt
        self._scared = max(0.0, self._scared - dt)
        self._mood_t += dt

        if a.carried is not None:
            self._set_mood("")
            self.eyes, self.yawn, self.ball, self.signs, self.thing = "squeeze" if a.danger else "held", 0.0, None, [], None
            wag = 0.8 * math.sin(self._age * (26.0 if a.danger else 9.0))
            self._goal = [[-2.6, 3.4 + wag], [15.6, 3.4 - wag]]
            self.lean.set(max(-3.0, min(3.0, -a.carried / 420.0)))
            self.squash.set(-0.4)
            self.lids = ease(self.lids, 0.0, dt, 0.05)
            self._look_to((0.0, 0.9 if a.danger else 0.3), dt, 0.06)
            self._scared, self._pause = 0.0, self._rng.uniform(*self.PAUSE)
            return

        # What the mouse does comes first
        asleep = self.mood == "sleep"
        if asleep and a.away < 1.0:
            self._set_mood("")
            self._startle()
        elif far < 95 and a.speed > 1500 and self._calm > 5.0 and self.mood not in self.GAMES:
            self._set_mood("")
            self._startle()
        if a.hover:
            self._touched = 0.0
        if a.hover and not self._near and not self._scared:
            self._sound("hover")
            self.lift.impulse(16.0)
            if self.mood and self.mood not in self.GAMES:
                self._set_mood("")
        self._near = a.hover
        if a.hover:
            self._pause = max(self._pause, 4.0)

        if not self.mood:
            self._pause -= dt
            self._game_in -= dt
            if a.away > self.TIRED:
                self._set_mood("sleep")
            elif self._pause <= 0.0:
                self._pause = self._rng.uniform(*self.PAUSE)
                game = self._game_in <= 0.0
                if game:
                    self._game_in = self._rng.uniform(*self.GAME_PAUSE)
                self._set_mood(self._pick(self.GAMES if game else self.MOODS))
        elif self.mood != "sleep" and self._mood_t > {**self.MOODS, **self.GAMES}[self.mood][0]:
            self._set_mood("")

        if self.mood:
            self._cues(self._mood_t - dt, self._mood_t)

        # The mouse at rest for a while is no longer interesting
        self._watched = 0.0 if a.speed > 30 else self._watched + dt
        dull = smooth(self._watched, 5.0, 8.0)
        gaze, tau = [a.dx / 170.0 * (1.0 - dull), a.dy / 170.0 * (1.0 - dull)], 0.09
        lids, sag, lean, t = 0.0, 0.0, 0.5 * max(-1.0, min(1.0, a.dx / 170.0)) if a.hover or far < 95 else 0.0, self._mood_t
        self.yawn, self.eyes = 0.0, ""
        left, right = [-1.6, 9.8 + 0.2 * math.sin(self._age * 2.4)], [14.6, 9.8 - 0.2 * math.sin(self._age * 2.4)]

        if self.mood == "around":  # looks left, right, up: anything going on?
            gaze = [(-0.95, 0.1), (-0.95, 0.1), (0.95, 0.0), (0.95, 0.0), (0.2, -1.0)][min(4, int(t / 0.68))]
            lean = 0.6 * gaze[0]
            tau = 0.07
        elif self.mood == "yawn":
            self.yawn = smooth(t, 0.2, 0.9) * (1.0 - smooth(t, 1.5, 2.0))
            lids, sag = 0.15 + 0.85 * self.yawn, -0.5 * self.yawn
            right = [11.0 + 1.0 * (1 - self.yawn), 9.8 - 2.6 * self.yawn]
        elif self.mood == "stretch":
            k = smooth(t, 0.0, 0.6) * (1.0 - smooth(t, 1.3, 1.8))
            left, right = [-1.6 - 0.8 * k, 9.8 - 8.0 * k], [14.6 + 0.8 * k, 9.8 - 8.0 * k]
            sag, lids = -0.8 * k, 0.9 * k
        elif self.mood == "nod off":  # the eyes get heavy, the head sinks, and it wakes with a start
            k = smooth(t, 0.3, 4.6)
            lids, sag, lean, gaze = 0.95 * k, 0.9 * k, 1.2 * k, [0.0, 0.8 * k]
            if t > 5.0:
                self._set_mood("")
                self._startle(0.7)
        elif self.mood == "tap":  # waiting: one foot, one hand
            q = t * 2.6 % 1.0
            lean, lids = 0.8, 0.35
            left = [-1.6, 9.8 - 1.1 * abs(math.sin(math.pi * q))]
            sag, gaze = 0.18 * math.sin(math.tau * q), [-0.5, -0.7]
        elif self.mood == "wave":
            self._wave(t)
            right = self._goal[1]
        elif self.mood == "ball":  # throws a ball from hand to hand
            n, q = int(t / 0.72), t / 0.72 % 1.0
            x = (-2.0 + 17.0 * q) if n % 2 == 0 else (15.0 - 17.0 * q)
            y = 7.6 - 50.0 * q * (1.0 - q)
            self.ball = (x, y)
            gaze, tau = [(x - 6.5) / 8.0, (y - 3.0) / 9.0], 0.04
            catch = math.exp(-q / 0.18)
            left = [-2.0, 8.8 + (1.0 * catch if n % 2 == 0 else 0.0)]
            right = [15.0, 8.8 + (1.0 * catch if n % 2 else 0.0)]
        elif self.mood == "hop":
            if t < 1.3 and self.lift.value < 0.15 and self.lift.vel < 2.0:
                self._sound("boing")
                self.lift.impulse(46.0)
                self.squash.impulse(-9.0)
            up = min(1.0, max(0.0, self.lift.value) / 2.5)
            self.eyes = "happy"
            left, right = [-2.4, 8.6 - 6.0 * up], [15.4, 8.6 - 6.0 * up]
        elif self.mood == "dance":  # sways with one arm up, then the other, a hop on every fourth step
            q = t / 0.40
            step, side, k = int(q), 1 if int(q) % 2 else -1, smooth(t, 0.0, 0.4) * (1.0 - smooth(t, 5.8, 6.3))
            lean, sag = 2.2 * k * math.sin(math.pi * q), 0.55 * k * math.exp(-(q - step) / 0.25)
            if int((t - dt) / 0.40) != step and step % 4 == 3 and k > 0.9:
                self._sound("boing")
                self.lift.impulse(38.0)
            self.eyes = "happy" if step % 8 > 3 else ""
            gaze = [0.6 * side, -0.2]
            left, right = [-2.4, 9.4 - (6.2 * k if side < 0 else 0.0)], [15.4, 9.4 - (6.2 * k if side > 0 else 0.0)]
        elif self.mood == "sleep":
            breath = math.sin(self._mood_t * 1.5)
            lids, sag, lean, gaze, tau = 1.0, 0.75 + 0.25 * breath, 1.0, [0.0, 0.7], 0.5
            self.signs = self._rising("z", t, 3.4, 3)
        elif self.mood in INSTRUMENTS:
            return  # _play does the rest
        elif self.mood == "angry":  # stamps, shakes its fists, steam comes out
            k = smooth(t, 0.0, 0.25) * (1.0 - smooth(t, 3.1, 3.5))
            shake = math.sin(t * 34.0) * smooth(math.sin(t * 5.2), 0.1, 0.6)
            self.eyes, gaze = "angry" if k > 0.4 else "", [0.0, 0.25]
            left, right = [-2.2, 9.6 - 3.4 * k + 0.5 * shake], [15.2, 9.6 - 3.4 * k - 0.5 * shake]
            lean, sag = 0.35 * shake, 0.35 * k * max(0.0, math.sin(t * 10.4))
            self.signs = self._rising("steam", t, 0.9, 2, x=13.0) if k > 0.4 else []
        elif self.mood == "eat":  # five bites
            k = smooth(t, 0.1, 0.6) * (1.0 - smooth(t, 5.4, 5.9))
            bite, q = min(5, int(max(0.0, t - 0.7) / 0.92)), max(0.0, t - 0.7) / 0.92 % 1.0
            near = math.exp(-((q - 0.08) / 0.12) ** 2) if t < 5.3 else 0.0
            x, y = 9.4 + 3.6 * (1 - k) - 1.2 * near, 8.0 + 2.0 * (1 - k)
            self.thing = ("cookie", x, y, 1.0 - 0.2 * bite) if bite < 5 and k > 0.05 else None
            right = [x + 1.4, y + 0.8]
            self.yawn = 0.55 * near + (0.22 * (0.5 + 0.5 * math.sin(t * 19.0)) if 0.2 < q < 0.85 and 0.8 < t < 5.4 else 0.0)
            gaze = [0.35, 0.5]
            self.eyes = "happy" if t > 5.4 else ""
        elif self.mood == "tea":  # blows on it, drinks, is content
            k = smooth(t, 0.1, 0.6) * (1.0 - smooth(t, 4.9, 5.4))
            sip = smooth(t, 1.9, 2.4) * (1.0 - smooth(t, 3.4, 3.8))
            x, y = 9.6 + 3.6 * (1 - k) - 1.8 * sip, 9.2 + 1.2 * (1 - k) - 1.6 * sip
            self.thing = ("tea", x, y, 1.0) if k > 0.05 else None
            right, gaze = [x + 2.0, y + 0.4], [0.3, 0.4]
            self.signs = self._rising("steam", t, 1.8, 2, x=12.0, y=4.0) if sip < 0.2 and k > 0.9 else []
            lids, sag = sip, -0.4 * sip
            self.eyes = "happy" if t > 3.8 else ""
        elif self.mood == "laugh":
            k = smooth(t, 0.0, 0.2) * (1.0 - smooth(t, 2.0, 2.5))
            ha = abs(math.sin(t * 13.0))
            self.eyes, self.yawn = "happy", 0.75 * k * ha
            sag, lean = 0.6 * k * ha, 0.8 * k * math.sin(t * 3.1)
            left, right = [1.6 * k - 1.6 * (1 - k), 9.8], [11.4 * k + 14.6 * (1 - k), 9.8]  # holds its belly
        elif self.mood == "love":
            self.eyes, lean = "love", 0.9 * math.sin(t * 3.4)
            left, right = [3.6, 9.4], [9.4, 9.4]
            self.signs = self._rising("heart", t, 1.8, 2, x=13.0)
        elif self.mood == "sneeze":
            k = smooth(t, 0.0, 1.2)
            if t < 1.25:
                self.yawn, lids, sag, gaze = 0.8 * k, 0.8 * k, -0.9 * k, [0.0, -0.8 * k]
            else:
                q = math.exp(-(t - 1.25) / 0.22)
                self.eyes = "squeeze" if t < 1.75 else ""
                sag, gaze = 1.2 * q, [0.0, 0.6 * q]
                right = [9.4 + 5.2 * (1 - q), 8.4 + 1.4 * (1 - q)]
                if self._mood_t - dt < 1.25:
                    self.knob[1].impulse(-30.0)
                    self.knob[0].impulse(24.0)
        elif self.mood == "whistle":  # looks innocent
            self.yawn, gaze = 0.16, [0.7 * math.sin(t * 1.5), -0.8]
            lean, sag = 1.1 * math.sin(t * 3.0), 0.2 * abs(math.sin(t * 3.0))
            self.signs = self._rising("note", t, 1.5, 2, x=12.5)
        elif self.mood == "wonder":
            k = smooth(t, 0.0, 0.35) * (1.0 - smooth(t, 2.3, 2.7))
            gaze, lean = [0.5, -0.9], 1.6 * k
            right = [14.6 - 3.8 * k, 9.8 - 2.4 * k]
            self.signs = [("?", 14.2, -3.0 - 0.4 * math.sin(t * 5.0), k)]
        if self._scared:
            self.eyes, gaze = "held", [a.dx / 120.0, a.dy / 120.0]
            left, right = [-2.8, 6.4], [15.8, 6.4]
            lean = -1.2 * max(-1.0, min(1.0, a.dx / 60.0))
        elif a.hover and not self.mood:
            self.eyes = "happy" if self._mood_t % 5.0 > 3.4 else ""
        self._look_to(gaze, dt, tau)
        self.lids = ease(self.lids, lids, dt, 0.12)
        self.lean.set(max(-3.0, min(3.0, lean)))
        self.squash.set(sag)
        self._goal = [left, right]

    @staticmethod
    def _rising(sign, t, life, count, x=14.0, y=0.5):
        """Signs that come up one after the other, drift away and fade."""
        out = []
        for i in range(count):
            k = t / life - i / count
            if k > 0:
                k %= 1.0
                out.append((sign, x + 2.6 * k + 0.5 * math.sin(k * 6.0), y - 6.5 * k, 0.9 * math.sin(math.pi * k)))
        return out

    def _startle(self, much=1.0):
        self._scared, self._calm = 0.7 * much, 0.0
        self._sound("startle")
        self.lift.impulse(34.0 * much)
        self.squash.impulse(-10.0 * much)

    def picture(self, t):
        """Changes whenever the resting robot looks different, so it is only drawn again when it has to be."""
        blink = (t % 3.9) < 0.13 or 0.32 < (t % 7.8) < 0.44
        flat = [self.lift.value, self.squash.value, self.lean.value, *self.gaze, self.lids, self.yawn, self.pop.value, self.knob[0].value,
                self.knob[1].value, *self.hands[0], *self.hands[1], *(self.ball or ()), *(self.thing or ())[1:], *(v for sign in self.signs for v in sign[1:])]
        return self.act, self.eyes, blink, self.act != "rest" and t, tuple(round(v * 12) for v in flat)

    def _wave(self, t):
        self._goal[1] = [16.0 + 1.3 * math.sin(t * 14.0), 3.6]
        self.eyes = "happy"

    @staticmethod
    def _strike(q, every):
        """A stick or finger: 0 down on the note, 1 lifted. q: beats since its last note, one note `every` beats."""
        return smooth(q, 0.02, 0.40) * (1.0 - smooth(q, every - 0.26, every - 0.01))

    def _play(self, h, dt):
        self._sang = 0.0 if h.singing else self._sang + dt
        self._hello = max(0.0, self._hello - dt)
        if self._poked:
            self._poked = self._age < self.POKED or self._next is not None
        elif not self._hello:
            want = self._wanted(h)
            if self._next is not None:
                self._next = want  # changed its mind while putting the instrument away
            elif want != self.act and self._age > self.HOLD:
                self.start(want)

        # Where the music is now: whole beats, and the part of a beat since the last one
        place = h.place + min(0.1, max(0.0, time.monotonic() - h.at)) / h.period
        beat = int(place)
        since = place - beat
        self._grip = ease(self._grip, 0.3 if h.talking else 0.35 + 0.65 * h.sure, dt, 0.8)
        g = self._grip * (0.55 + 0.45 * h.level) * max(0.75, min(1.2, 0.7 + 0.5 * h.energy))
        bass = beat % 2 == 0
        on = beat > self._beat or beat < self._beat - 1
        self._beat = max(beat, self._beat) if not beat < self._beat - 1 else beat
        self.eyes = "happy" if self.lift.value > 1.3 else ""

        # The body: down on the bass drum, up on the snare, leaning from side to side between them
        if on:
            self.squash.impulse((15.0 if bass else -5.0) * g)
            self.lift.impulse(0.0 if bass else 13.0 * g * (self._pep if self.act == "jump" else 1.0))
            self.knob[1].impulse(-9.0 * g)
        lean = -1.5 * g * math.cos(math.pi * place)
        left, right = [-1.6, 9.6], [14.6, 9.6]
        act = self.act
        self._pep = ease(self._pep, h.pep, dt, 0.5)

        if act == "drums":  # left stick on the bass beat, right stick on the snare beat
            left = [-1.6, 8.2 - 4.0 * self._strike(place % 2, 2)]
            right = [14.6, 8.2 - 4.0 * self._strike((place + 1) % 2, 2)]
        elif act == "guitar":  # one stroke down on every beat, the other hand changes every four
            if since > 0.86:
                down = smooth(since, 0.86, 1.0) - 1.0  # through the strings exactly on the beat
            else:
                down = smooth(since, 0.0, 0.14) - 2.0 * smooth(since, 0.30, 0.80)
            left = [5.2, 10.2 + 2.3 * down * min(1.0, g + 0.25)]
            chord = beat // 4 % 3
            right = [11.4 + 1.1 * chord, 8.3 - 0.5 * chord]
            lean += 0.4
        elif act == "keys":  # left and right hand in turns
            if on and self.lit:  # this hand goes to its loudest note
                hand = beat % 2
                self._key[1 - hand] = max(range(4 * (1 - hand), 4 * (1 - hand) + 4), key=lambda i: self.lit[i])
            left = [-1.4 + min(3, self._key[0]) * 2.2, 8.9 - 2.6 * self._strike(place % 2, 2)]
            right = [-1.4 + max(4, self._key[1]) * 2.2, 8.9 - 2.6 * self._strike((place + 1) % 2, 2)]
        elif act == "dj":  # scratches on the snare beat, one arm pumps with every beat
            scratch = 1.0 - smooth((place + 1) % 2, 0.0, 0.6)
            self.disc += dt * (3.0 + 8.0 * scratch)
            left = [0.9 + 1.5 * scratch * math.sin(self._age * 18.0), 8.8]
            right = [15.0, 2.6 + 2.4 * self._strike(since, 1)]
        elif act == "mic":  # the mouth follows the voice, the body the beat
            self.mouth = ease(self.mouth, h.voice if h.singing and h.voice > 0.12 else 0.0, dt, 0.03)
            right = [9.6, 9.2]
            self._reach = ease(self._reach, h.voice if h.singing else 0.0, dt, 0.35)
            left = [-2.6, 9.0 - 6.5 * min(1.0, self._reach * 1.3)]
        elif act == "jump":
            if on and not h.talking and not self._hello:
                self.lift.impulse(66.0 * g * self._pep)
                self.squash.impulse(-14.0 * g * self._pep)
            # Calm music: the feet stay on the ground and it sways, one side to the other in two beats
            lean = lean * self._pep - 1.2 * (1.0 - self._pep) * math.cos(0.5 * math.pi * place) * (not h.talking)
            up = min(1.0, max(0.0, self.lift.value) / 2.5)
            left, right = [-2.4, 8.6 - 6.4 * up], [15.4, 8.6 - 6.4 * up]
        self.lean.set(max(-3.0, min(3.0, lean)))
        self._goal = [left, right]
        if self._hello:
            self._wave(self._hello)

    def draw(self, p, feet, cell, t):
        lift = self.lift.value
        draw_robot(p, feet, cell, t, "music" if self.act != "rest" else "idle", self.level, tuple(self.gaze), self.lean.value,
                   max(-1.0, min(1.3, self.squash.value - 0.6 * min(0.0, lift))),
                   (max(-2.6, min(2.6, self.knob[0].value)), max(-1.6, min(1.6, self.knob[1].value))),
                   max(0.0, min(5.0, lift)), pose=self)


def smooth(x, a=0.0, b=1.0):
    """0 below a, 1 above b, a soft S in between."""
    x = max(0.0, min(1.0, (x - a) / (b - a)))
    return x * x * (3 - 2 * x)


def ease(value, target, dt, tau):
    """Move towards target; the same speed whatever the frame rate."""
    return value + (target - value) * (1.0 - math.exp(-dt / tau))


class VoiceBands:
    """Turns raw mic samples into 19 mirrored, voice-shaped levels (low bands in the centre).

    Loudness drives the height and the spectrum only shapes it, slowly. Showing every spectrum as it comes
    makes each column jump on its own ~17 times a second, which reads as flicker instead of a voice.
    """
    HALF, SIZE = 10, 2048

    def __init__(self):
        self.bars = [0.0] * (self.HALF * 2 - 1)
        self.level = 0.0
        self.swell = 0.0  # slow loudness for the glass itself
        self._env = self._env2 = 0.0
        self._shape = np.full(self.HALF, 0.6)
        self._loud = 0.0
        self._floor = 0.0015

    def reset(self):
        self.__init__()

    def update(self, samples, sr, dt):
        """samples: the most recent audio, ideally SIZE samples, overlapping from call to call."""
        dt = min(max(dt, 0.001), 0.05)
        loud = 0.0
        if samples is not None and len(samples) >= 256:
            x = samples[-self.SIZE:]
            rms = float(np.sqrt(np.mean(x * x)))
            # Follow the room noise, then scale to this mic: quiet voices fill the wave too
            self._floor = min(0.008, ease(self._floor, rms, dt, 0.17 if rms < self._floor else 2.5))
            self._loud = max(self._loud * (0.5 ** (dt / 2.5)), rms, 0.004)
            over = max(0.0, rms - max(0.0009, self._floor * 1.7))
            loud = min(1.0, (over / self._loud) ** 0.6 * 1.1) * min(1.0, over / 0.0022)
            if loud > 0.05:
                mag = np.abs(np.fft.rfft(x * np.hanning(len(x))))
                hz = np.fft.rfftfreq(len(x), 1.0 / sr)
                edges = np.geomspace(90, 5200, self.HALF + 1)
                bands = np.empty(self.HALF)
                for i in range(self.HALF):
                    sel = mag[(hz >= edges[i]) & (hz < edges[i + 1])]
                    src = sel.max() if sel.size else np.interp(math.sqrt(edges[i] * edges[i + 1]), hz, mag)
                    bands[i] = src * (1.0 + i * 0.35)  # tilt: speech has little energy up high
                bands = (bands / (bands.max() + 1e-9)) ** 0.5
                padded = np.concatenate((bands[:1], bands, bands[-1:]))
                bands = 0.25 * padded[:-2] + 0.5 * padded[1:-1] + 0.25 * padded[2:]  # neighbours move together
                self._shape += (bands / (bands.max() + 1e-9) - self._shape) * (1.0 - math.exp(-dt / 0.12))
        # Two gentle stages: rises within a syllable, falls like a wave
        self._env = ease(self._env, loud, dt, 0.035 if loud > self._env else 0.11)
        self._env2 = ease(self._env2, self._env, dt, 0.035)
        self.level = ease(self.level, self._env2 * 0.9, dt, 0.10)
        self.swell = ease(self.swell, self.level, dt, 0.45)
        for i in range(len(self.bars)):
            d = abs(i - (self.HALF - 1))
            self.bars[i] = min(1.0, self._env2 * (0.22 + 0.86 * float(self._shape[d])))
        return self.bars


# --------------------------------------------------------------------------- one clock for every window
class FrameClock(QObject):
    """Ticks in step with the screen refresh, so motion is even and every window draws in the same frame.

    Runs at the refresh rate divided down to at most ~65 fps. Sleeps when no window needs it.
    """
    first = pyqtSignal()  # small windows draw first, so they are never late because of a big one
    beat = pyqtSignal()
    _instance = None

    @classmethod
    def get(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        super().__init__()
        self._users = set()
        self._run = threading.Event()
        self._done = threading.Event()
        self._thread = None

    def use(self, who, slot, first=False):
        if who not in self._users:
            self._users.add(who)
            (self.first if first else self.beat).connect(slot, Qt.ConnectionType.QueuedConnection)
        self._run.set()
        if self._thread is None:
            self._thread = threading.Thread(target=self._loop, daemon=True)
            self._thread.start()

    def leave(self, who, slot, first=False):
        if who in self._users:
            self._users.discard(who)
            (self.first if first else self.beat).disconnect(slot)
        if not self._users:
            self._run.clear()

    def frame_done(self):
        self._done.set()

    def _loop(self):
        try:
            flush = ctypes.WinDLL("dwmapi").DwmFlush
        except OSError:
            flush = None
        period, last, passed, sent = 1 / 60, time.perf_counter(), 0, 0.0
        self._done.set()
        while True:
            if not self._run.is_set():
                self._run.wait()
                last, passed = time.perf_counter(), 99
                self._done.set()
            t0 = time.perf_counter()
            if flush is None or flush() != 0 or time.perf_counter() - t0 < 0.0005:
                time.sleep(max(0.0, 1 / 60 - (time.perf_counter() - t0)))  # no compositor to follow
            now = time.perf_counter()
            gap, last = now - last, now
            if 0.003 < gap < 0.025:
                period += (gap - period) * 0.05
            passed += max(1, round(gap / period))
            # Every nth refresh, but never queue frames faster than they can be drawn. A window that stops drawing
            # just as its turn comes never answers. Without the limit everything would then wait for it for ever:
            # nothing moves, and no hotkey is carried out.
            if passed >= max(1, math.ceil(0.0152 / period)) and (self._done.is_set() or now - sent > 0.2):
                self._done.clear()
                passed, sent = 0, now
                try:
                    self.first.emit()
                    self.beat.emit()
                except RuntimeError:
                    return  # the app is closing


# --------------------------------------------------------------------------- live desktop capture
class _BmpHeader(ctypes.Structure):
    _fields_ = [
        ("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG), ("biPlanes", wt.WORD),
        ("biBitCount", wt.WORD), ("biCompression", wt.DWORD), ("biSizeImage", wt.DWORD),
        ("biXPelsPerMeter", wt.LONG), ("biYPelsPerMeter", wt.LONG), ("biClrUsed", wt.DWORD),
        ("biClrImportant", wt.DWORD),
    ]


def _grab(region):
    """BGRA pixels of a screen region (physical px), or None."""
    x, y, w, h = region
    scr = _u32.GetDC(None)
    mem = _g32.CreateCompatibleDC(scr)
    hdr = _BmpHeader(ctypes.sizeof(_BmpHeader), w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
    bits = ctypes.c_void_p()
    bmp = _g32.CreateDIBSection(mem, ctypes.byref(hdr), 0, ctypes.byref(bits), None, 0)
    try:
        if not bmp or not bits.value:
            return None
        old = _g32.SelectObject(mem, bmp)
        ok = _g32.BitBlt(mem, 0, 0, w, h, scr, x, y, 0x00CC0020)
        out = np.frombuffer((ctypes.c_ubyte * (w * h * 4)).from_address(bits.value), np.uint8).copy() if ok else None
        _g32.SelectObject(mem, old)
        return out
    finally:
        if bmp:
            _g32.DeleteObject(bmp)
        _g32.DeleteDC(mem)
        _u32.ReleaseDC(None, scr)


class _MagHeader(ctypes.Structure):
    _fields_ = [("width", wt.UINT), ("height", wt.UINT), ("format", ctypes.c_byte * 16), ("stride", wt.UINT),
                ("offset", wt.UINT), ("cbSize", ctypes.c_size_t)]


# Structs larger than 8 bytes arrive as pointers on 64-bit Windows, hence the pointer types
_MAG_CB = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, ctypes.c_void_p, ctypes.POINTER(_MagHeader), ctypes.c_void_p,
                             ctypes.POINTER(_MagHeader), ctypes.c_void_p, ctypes.c_void_p, wt.HANDLE)
_u32.CreateWindowExW.argtypes = ([wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD] + [ctypes.c_int] * 4
                                 + [wt.HWND, wt.HANDLE, wt.HANDLE, ctypes.c_void_p])
_u32.CreateWindowExW.restype = wt.HWND
_u32.DestroyWindow.argtypes = [wt.HWND]
_u32.SetWindowPos.argtypes = [wt.HWND, wt.HWND] + [ctypes.c_int] * 4 + [wt.UINT]
_u32.SetLayeredWindowAttributes.argtypes = [wt.HWND, wt.DWORD, ctypes.c_ubyte, wt.DWORD]
_u32.PeekMessageW.argtypes = [ctypes.POINTER(wt.MSG), wt.HWND, wt.UINT, wt.UINT, wt.UINT]
_u32.DispatchMessageW.argtypes = [ctypes.POINTER(wt.MSG)]
_u32.DispatchMessageW.restype = ctypes.c_ssize_t


class MagCapture:
    """Screen capture through the Windows Magnifier, which can leave out chosen windows.

    This is what lets the glass look *through* vixie while vixie itself stays visible to screenshots
    and recorders. It owns a window, so create, use and close it on one thread and never leave it idle.
    """

    LIMIT = (8192, 8192)  # the control must never outgrow its host window: that crashes the magnifier

    def __init__(self):
        self._px, self._size, self._skip = None, None, None
        self._loose = 0
        self._cb = _MAG_CB(self._on_frame)
        self.host = self.mag = None
        self._m = m = ctypes.WinDLL("magnification")
        m.MagSetWindowSource.argtypes = [wt.HWND, wt.RECT]
        m.MagSetWindowFilterList.argtypes = [wt.HWND, wt.DWORD, ctypes.c_int, ctypes.c_void_p]
        m.MagSetImageScalingCallback.argtypes = [wt.HWND, _MAG_CB]
        if not m.MagInitialize():
            raise OSError("MagInitialize failed")
        # Never shown: layered, tool window, no activation, click-through
        self.host = _u32.CreateWindowExW(0x080800A0, "Static", "vixie capture", 0x80000000, 0, 0, *self.LIMIT, None, None, None, None)
        _u32.SetLayeredWindowAttributes(self.host, 0, 255, 2)
        self.mag = _u32.CreateWindowExW(0, "Magnifier", "", 0x50000000, 0, 0, 256, 256, self.host, None, None, None)
        if not self.mag or not m.MagSetImageScalingCallback(self.mag, self._cb):
            self.close()
            raise OSError("magnifier capture unavailable")

    def _on_frame(self, _h, src, head, *_a):
        h = head.contents
        if h.stride == h.width * 4:
            self._px = (h.width, h.height, np.frombuffer(ctypes.string_at(src + h.offset, h.stride * h.height), np.uint8))
        return 1

    def grab(self, region, skip):
        x, y, rw, rh = region
        # Capture in one shared, rounded-up size and crop: resizing the control is slow and best avoided
        need = tuple(min(m, -(-v // 128) * 128) for m, v in zip(self.LIMIT, (rw, rh)))
        have = self._size or (0, 0)
        self._loose = self._loose + 1 if have[0] * have[1] > 2 * need[0] * need[1] else 0
        w, h = need if self._loose > 60 else (max(have[0], need[0]), max(have[1], need[1]))
        if skip != self._skip:
            arr = (wt.HWND * max(1, len(skip)))(*skip)
            self._m.MagSetWindowFilterList(self.mag, 0, len(skip), arr)
            self._skip = skip
        if (w, h) != self._size:
            _u32.SetWindowPos(self.mag, None, 0, 0, w, h, 0x14)
            self._size = (w, h)
        self._px = None
        self._m.MagSetWindowSource(self.mag, wt.RECT(x, y, x + w, y + h))
        self.pump()
        px, self._px = self._px, None
        if not px or px[:2] != (w, h) or rw > w or rh > h:
            return None
        return px[2].reshape(h, w, 4)[:rh, :rw].copy().reshape(-1)

    def forget_list(self):
        self._skip = None

    @staticmethod
    def pump():
        msg = wt.MSG()
        while _u32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1):
            _u32.DispatchMessageW(ctypes.byref(msg))

    def close(self):
        if self.host:
            _u32.DestroyWindow(self.host)
        self.host = self.mag = None
        self._m.MagUninitialize()


_u32.IsWindow.argtypes = _u32.IsWindowVisible.argtypes = [wt.HWND]


def _windows_to_skip():
    """vixie's windows that are on screen right now.

    Windows ignores a list entry for a window that is still hidden, and does not notice when it appears
    later: the window would then film itself. So the list is made fresh for every picture.
    """
    for h in [h for h in _glass_windows.copy() if not _u32.IsWindow(h)]:
        _glass_windows.discard(h)
    return tuple(sorted(h for h in _glass_windows.copy() if _u32.IsWindowVisible(h)))[:24]  # Windows takes 24


_hide_from_capture = False
_glass_windows = set()  # handles the magnifier capture must look through


def set_hide_from_capture(on):
    global _hide_from_capture
    _hide_from_capture = bool(on)


def apply_capture_rule(w):
    """Hide or show one top-level window in screenshots and recordings, per the setting."""
    _glass_windows.add(int(w.winId()))  # and never let the glass film it
    return bool(_u32.SetWindowDisplayAffinity(int(w.winId()), WDA_EXCLUDEFROMCAPTURE if _hide_from_capture else WDA_NONE))


class LiveBackdrop:
    """The newest desktop pixels behind one window. `seq` advances only when they really changed.

    Reading the screen costs the whole desktop a little smoothness, so it happens on demand: every frame
    while something behind the glass moves, a few times a second when nothing does. During a drag the area
    is much larger than the window, so the glass can slide over it without waiting for new captures.
    """
    PAD, MOVE_PAD = 48, 420

    def __init__(self):
        self.frame = None  # (pixels, region, number)
        self.seq = 0
        self.look_through = False  # True: magnifier capture that skips vixie's windows
        self.active = False
        self._win = None
        self._moved = -9.0

    def set_window(self, x, y, w, h):
        win = (x, y, w, h)
        if win == self._win:
            return
        if self._win is not None and self.active:
            self._moved = time.monotonic()
        self._win = win
        if not self._covered(8):
            _hub.wake()

    def _clip(self, pad):
        """Window rect grown by `pad`, cut to the desktop."""
        x, y, w, h = self._win
        vx, vy, vw, vh = (_u32.GetSystemMetrics(i) for i in (76, 77, 78, 79))
        x1, y1 = max(vx, x - pad), max(vy, y - pad)
        x2, y2 = min(vx + vw, x + w + pad), min(vy + vh, y + h + pad)
        return (x1, y1, x2 - x1, y2 - y1) if x2 - x1 > 8 and y2 - y1 > 8 else None

    def _covered(self, margin):
        need, frame = self._clip(margin), self.frame
        return need is not None and frame is not None and _inside(need, frame[1])

    def region(self):
        if self._win is None:
            return None
        if time.monotonic() - self._moved < 0.35:
            return self.frame[1] if self._covered(self.PAD) else self._clip(self.MOVE_PAD)
        return self._clip(self.PAD)

    def store(self, px, region):
        """Returns True when the picture is new."""
        last = self.frame
        if last is not None and last[1] == region and np.array_equal(last[0], px):
            return False
        self.frame = (px, region, self.seq + 1)
        self.seq += 1
        return True

    def grab_now(self):
        region = self.region()
        px = _grab(region) if region else None
        if px is None:
            return
        # This plain picture also shows vixie's other windows. They know what is behind them: use that instead
        x, y, w, h = region
        whole = px.reshape(h, w, 4)
        for other in list(_hub.clients):
            if other is self or not other.active or other.frame is None:
                continue
            clean, (ox, oy, ow, oh) = other.frame[:2]
            x1, y1, x2, y2 = max(x, ox), max(y, oy), min(x + w, ox + ow), min(y + h, oy + oh)
            if x2 > x1 and y2 > y1:
                whole[y1 - y:y2 - y, x1 - x:x2 - x] = clean.reshape(oh, ow, 4)[y1 - oy:y2 - oy, x1 - ox:x2 - ox]
        self.store(px, region)

    def start(self):
        self.active = True
        _hub.add(self)

    def stop(self):
        self.active = False


def _inside(a, b):
    return a[0] >= b[0] and a[1] >= b[1] and a[0] + a[2] <= b[0] + b[2] and a[1] + a[3] <= b[1] + b[3]


class _CaptureHub:
    """One thread, one picture for all glass windows.

    The magnifier answers late: ask it for one area and then another, and the second answer may still hold
    the first area. Windows taking turns therefore ended up showing each other's background. So it is only
    ever asked for one area that covers every window, and each window cuts its own part out.
    """
    FAST, SLOW = 0.028, 0.07
    GAME = 0.050    # beside a game: 20 pictures a second
    SHARE = 5       # and never busy for more than a fifth of the time: a slow computer gets fewer pictures, not other glass

    def __init__(self):
        self.clients = []
        self.mag = None
        self._area = {}  # look_through -> last captured area
        self.gentle = False  # a game is running
        self.cost = 0.0      # seconds one picture takes, on average
        self.spent = 0.0     # the last one alone, without the preparations for a new window or area
        self._skip, self._listed, self._changed = None, 0.0, 0.0
        self._event = threading.Event()
        self._thread = None

    def wake(self):
        self._event.set()

    def add(self, backdrop):
        if backdrop not in self.clients:
            self.clients.append(backdrop)
        if self._thread is None:
            self._thread = threading.Thread(target=self._loop, daemon=True)
            self._thread.start()
        self.wake()

    def _loop(self):
        every = self.FAST
        while True:
            woken = self._event.is_set()
            self._event.clear()
            self.clients = [b for b in self.clients if b.active]
            if self.mag is not None and not any(b.look_through for b in self.clients):
                self._drop_mag()  # a window must not sit on a sleeping thread
            if not self.clients:
                self._area.clear()
                self._event.wait()
                continue
            t0 = time.perf_counter()
            try:
                changed, self.spent = False, 0.0
                for through in (True, False):
                    group = [(b, b.region()) for b in self.clients if b.look_through == through]
                    changed |= self._serve([g for g in group if g[1]], through)
                self.cost = self.spent if not self.cost else self.cost + (self.spent - self.cost) * 0.1
                every = self.FAST if changed or woken else min(self.SLOW, every * 1.3)
                if self.gentle:
                    every = max(every, self.GAME, min(0.30, self.cost * self.SHARE))
                if self.mag is not None:
                    self.mag.pump()
            except Exception as e:
                print(f"[Glass] Live capture failed, keeping the last picture ({e})")
                if self.mag is not None:
                    self._drop_mag()
                every = 1.0
            self._event.wait(max(0.003, every - (time.perf_counter() - t0)))

    def _drop_mag(self):
        self.mag.close()
        self.mag = None
        self._skip = None
        self._area.pop(True, None)

    def _serve(self, group, through):
        if not group:
            return False
        area = self._cover([g[1] for g in group], self._area.get(through))
        if through:
            if self.mag is None:
                self.mag = MagCapture()
            skip = _windows_to_skip()
            now = time.monotonic()
            fresh = skip != self._skip
            if fresh:
                self._skip, self._changed = skip, now
            # Windows needs a moment before it accepts a window that has only just appeared, and never says so:
            # repeat the list for a while after every change, and now and then after that
            if now - self._changed < 0.8 or now - self._listed > 1.0:
                self.mag.forget_list()
                self._listed = now
            if fresh or area != self._area.get(through):
                for _ in range(2):  # flush answers that still belong to the previous area
                    self.mag.grab(area, skip)
            while now - self._changed < 0.10:  # a new list takes effect a few frames late: look away until then
                self.mag.forget_list()
                self.mag.grab(area, skip)
                now = time.monotonic()
            t = time.perf_counter()
            px = self.mag.grab(area, skip)
        else:
            t = time.perf_counter()
            px = _grab(area)
        self.spent += time.perf_counter() - t
        self._area[through] = area
        if px is None:
            return False
        ax, ay, aw, ah = area
        whole = px.reshape(ah, aw, 4)
        changed = False
        for b, (x, y, w, h) in group:
            if b.active and b.look_through == through:
                part = whole[y - ay:y - ay + h, x - ax:x - ax + w]
                changed |= b.store(np.ascontiguousarray(part).reshape(-1).copy(), (x, y, w, h))
        return changed

    @staticmethod
    def _cover(regions, last):
        """One area around all regions. Kept while it still fits, because every change costs extra frames."""
        x1, y1 = min(r[0] for r in regions), min(r[1] for r in regions)
        x2, y2 = max(r[0] + r[2] for r in regions), max(r[1] + r[3] for r in regions)
        need = (x1, y1, x2 - x1, y2 - y1)
        if last is not None and _inside(need, last) and last[2] * last[3] < 1.8 * need[2] * need[3]:
            return last
        return need


_hub = _CaptureHub()


def capture_gently(on):
    """Beside a game the glass looks at the screen less often."""
    _hub.gentle, _hub.cost = bool(on), 0.0


def capture_cost():
    return _hub.cost


# --------------------------------------------------------------------------- GPU glass
_VERT = """#version 330 core
void main(){ vec2 p = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2); gl_Position = vec4(p*2.0-1.0, 0.0, 1.0); }
"""

_BLUR = """#version 330 core
out vec4 o; uniform sampler2D uTex; uniform vec2 uOut; uniform vec2 uStep; uniform float uSigma;
void main(){
    vec2 uv = gl_FragCoord.xy / uOut; vec3 c = vec3(0.0); float w = 0.0;
    int n = int(ceil(uSigma*2.5));
    for(int i=-n;i<=n;i++){ float g = exp(-0.5*float(i*i)/(uSigma*uSigma));
        c += texture(uTex, uv + uStep*float(i)).rgb*g; w += g; }
    o = vec4(c/w, 1.0);
}
"""

_COPY = """#version 330 core
out vec4 o; uniform sampler2D uTex; uniform vec2 uOut; uniform float uK;
void main(){ o = vec4(texture(uTex, gl_FragCoord.xy / uOut).rgb, uK); }
"""

MAX_SHAPES, MAX_INNER, MAX_RIPPLES = 6, 26, 10

_GLASS = """#version 330 core
out vec4 o;
uniform sampler2D uSharp, uSoft;
uniform vec2 uOff, uCap;
uniform float uDpr, uBevel, uTime, uFlow, uLevel;
uniform vec2 uSlosh;                         // the liquid lags behind when the window moves
uniform int uN, uM, uR;
uniform vec4 uS[6]; uniform vec4 uSP[6];     // centre+half size | radius, merge
uniform vec4 uI[26]; uniform vec4 uIP[26];   // centre+half size | radius, hover, refraction, alpha
uniform vec4 uW[10];                         // ripple xy, age, amplitude
uniform vec4 uC;                             // cursor xy, presence, blob radius
const vec2 L = vec2(-0.7071, -0.7071);       // light: -45 deg, top left

float rr(vec2 p, vec4 s, float r){
    r = min(r, min(s.z, s.w)); vec2 q = abs(p-s.xy)-s.zw+r;
    return length(max(q,0.0)) + min(max(q.x,q.y),0.0) - r; }
float smin(float a, float b, float k){
    if(k < 0.2) return min(a,b);
    float h = clamp(0.5+0.5*(b-a)/k, 0.0, 1.0); return mix(b,a,h) - k*h*(1.0-h); }
float wave(vec2 p, vec4 w, out vec2 dir){
    vec2 q = p-w.xy; float r = length(q)+1e-3; dir = q/r;
    float x = (r - w.z*330.0*uDpr)/uDpr;                   // px behind (-) or ahead (+) of the front
    float env = x > 0.0 ? exp(-x*x/500.0) : exp(x/62.0);
    return w.w*env*cos(x*0.115)*exp(-w.z*2.1)*smoothstep(0.0,0.05,w.z); }
float gWobble;                               // outline wobble; off while measuring the bend, so speech never shakes the view
float scene(vec2 p){
    float d = rr(p, uS[0], uSP[0].x);
    for(int i=1;i<uN;i++) d = smin(d, rr(p,uS[i],uSP[i].x), uSP[i].y);
    if(uC.w > 0.5) d = smin(d, length(p-uC.xy)-uC.w, 30.0*uDpr);
    if(gWobble > 0.001) d += gWobble*3.2*uDpr*(0.6*sin(p.x*0.045/uDpr+uTime*5.0)+0.4*cos(p.y*0.055/uDpr-uTime*4.1+p.x*0.02/uDpr));
    vec2 dir; for(int i=0;i<uR;i++) d -= wave(p,uW[i],dir)*3.0*uDpr;
    return d; }
vec2 D_ripple(vec2 p){ vec2 s = vec2(0.0), dir; for(int i=0;i<uR;i++) s -= wave(p,uW[i],dir)*dir*22.0*uDpr; return s; }
float lit(vec2 n){ float k = dot(n,L); return max(k,0.0) + 0.55*max(-k,0.0); }
vec3 bg(vec2 q, float frost){
    vec2 uv = clamp((q+uOff)/uCap, 0.002, 0.998);
    return mix(texture(uSharp,uv).rgb, texture(uSoft,uv).rgb, frost); }

void main(){
    gWobble = uLevel;
    vec2 p = gl_FragCoord.xy;                // y runs down: row 0 is the top of the window
    float d = scene(p);
    if(d > 30.0*uDpr){ o = vec4(0.0); return; }
    float cov = clamp(0.5-d, 0.0, 1.0);
    float ds = scene(p-vec2(0.0,5.0*uDpr));
    float sh = 0.24*pow(clamp(1.0-ds/(24.0*uDpr),0.0,1.0),2.6);
    float al = cov + sh*(1.0-cov);
    if(cov <= 0.0){ o = vec4(0.0,0.0,0.0, al < 0.012 ? 0.0 : al); return; }

    gWobble = 0.0;
    vec2 e = vec2(uDpr,0.0);
    vec2 n = vec2(scene(p+e.xy)-scene(p-e.xy), scene(p+e.yx)-scene(p-e.yx));
    n /= length(n)+1e-5;
    // Splay: a gradient measured over a wide step turns smoothly around the corners and fades out in
    // the middle, so the bend fans across the glass instead of stopping at a hard bevel line.
    vec2 g = vec2(uBevel*0.42, 0.0);
    vec2 nw = vec2(scene(p+g.xy)-scene(p-g.xy), scene(p+g.yx)-scene(p-g.yx))/(2.0*g.x);
    float t = clamp(1.0+d/uBevel, 0.0, 1.0), ts = clamp(1.0+d/(uBevel*2.6), 0.0, 1.0);
    vec2 no = mix(nw, n, t*t*t);
    vec2 D = -no*((1.0-sqrt(max(0.0,1.0-t*t)))*uBevel*1.25 + ts*ts*ts*uBevel*0.50);
    float edge = max(t*t, 0.45*ts*ts);
    D += uSlosh*uDpr*(1.0-0.6*t);
    float spec = 0.0;

    for(int i=0;i<uR;i++){ vec2 dir; float w = wave(p,uW[i],dir); D -= dir*w*22.0*uDpr; spec += w*(0.45+0.55*dot(dir,L)); }
    vec2 pi = p + D_ripple(p)*0.22;
    vec2 cq = p-uC.xy; float cf = exp(-dot(cq,cq)/(4200.0*uDpr*uDpr))*uC.z;
    D -= cq*0.34*cf;
    if(uFlow > 0.001){ vec2 f = p/uDpr;
        D += uFlow*uDpr*5.0*vec2(sin(f.y*0.021+uTime*1.1)+0.5*sin(f.x*0.013-uTime*0.7), cos(f.x*0.019-uTime*0.9)+0.5*cos(f.y*0.015+uTime*0.6)); }

    float fill = 0.0, rim = 0.0;
    for(int i=0;i<uM;i++){
        vec4 s = uI[i]; vec4 q = uIP[i];
        float di = rr(pi,s,q.x); if(di > 1.0) continue;
        float a = clamp(0.5-di,0.0,1.0)*q.w;
        vec2 ni = vec2(rr(pi+e.xy,s,q.x)-rr(pi-e.xy,s,q.x), rr(pi+e.yx,s,q.x)-rr(pi-e.yx,s,q.x)); ni /= length(ni)+1e-5;
        float b = min(min(s.z,s.w), 22.0*uDpr), ti = clamp(1.0+di/b,0.0,1.0);
        D -= ni*(1.0-sqrt(max(0.0,1.0-ti*ti)))*b*1.35*q.z*a;
        edge = max(edge, ti*ti*q.z*a*0.8);
        float g = clamp(dot((p-s.xy)/s.zw, -L)*0.7071*0.5+0.5, 0.0, 1.0);
        fill += a*(mix(0.035,0.10,q.z)*(1.0-0.65*g) + 0.13*q.y + 0.10*q.z*ti*ti*ti*lit(ni));
        rim += a*smoothstep(1.5*uDpr,0.5*uDpr,abs(di+0.7*uDpr))*(0.13+0.50*pow(lit(ni),1.6)+0.25*q.y);
    }

    // Spectral split: strongest where the glass bends the most
    float frost = mix(1.0, 0.10, edge);
    vec3 c = vec3(0.0), ws = vec3(0.0);
    float ca = 0.80*edge;
    for(int i=0;i<15;i++){ float s = float(i)/14.0;
        vec3 w = clamp(1.0-abs(vec3(s*2.0)-vec3(0.0,1.0,2.0)), 0.0, 1.0);
        c += bg(p + D*(1.0+(s-0.5)*ca), frost)*w; ws += w; }
    c /= ws;

    float lum = dot(c, vec3(0.2126,0.7152,0.0722));
    c = max(mix(vec3(lum), c, 1.32), 0.0);
    // One tone curve for the whole body: vivid colour, highlights rolled off so white text stays
    // readable. It must not depend on the distance to the edge, or the centre turns into a dark patch.
    c *= 0.74/(1.0+0.95*lum);
    c += (1.0-c)*0.045;

    vec2 box = (p-uS[0].xy)/uS[0].zw;
    float sheen = 0.085*(1.0-smoothstep(-1.0,0.9,dot(box,-L)*0.7071));
    c += (1.0-c)*(sheen + fill);
    c += (1.0-c)*0.26*exp(d/(13.0*uDpr))*pow(lit(n),1.5);
    c += (1.0-c)*(0.34*max(spec,0.0) + 0.06*cf) - c*0.20*max(-spec,0.0);
    float line = smoothstep(1.7*uDpr,0.6*uDpr,abs(d+0.8*uDpr));
    c = mix(c, vec3(1.0), clamp(line*(0.16+0.80*pow(lit(n),1.5)) + rim, 0.0, 0.92));
    c += (fract(sin(dot(p,vec2(12.9898,78.233)))*43758.5453)-0.5)/255.0;   // no banding
    c = clamp(c,0.0,1.0);
    o = vec4(c*cov, al);
}
"""


class GlassRenderer:
    """Offscreen OpenGL renderer shared by every glass window."""
    _instance = None

    @classmethod
    def get(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        self.ok = False
        self._fbo = {}
        self._tex = {}
        self._shown = {}  # owner -> region the melted picture belongs to
        try:
            self._init_gl()
            self.ok = True
            print("[Glass] GPU renderer ready")
        except Exception as e:
            print(f"[Glass] GPU unavailable, using flat glass ({e})")

    def _init_gl(self):
        fmt = QSurfaceFormat()
        fmt.setVersion(4, 1)
        fmt.setProfile(QSurfaceFormat.OpenGLContextProfile.CoreProfile)
        self.ctx = QOpenGLContext()
        self.ctx.setFormat(fmt)
        if not self.ctx.create():
            raise RuntimeError("no OpenGL context")
        self.surface = QOffscreenSurface()
        self.surface.setFormat(self.ctx.format())
        self.surface.create()
        if not self.ctx.makeCurrent(self.surface):
            raise RuntimeError("makeCurrent failed")
        prof = QOpenGLVersionProfile()
        prof.setVersion(4, 1)
        prof.setProfile(QSurfaceFormat.OpenGLContextProfile.CoreProfile)
        self.gl = QOpenGLVersionFunctionsFactory.get(prof, self.ctx)
        if self.gl is None:
            raise RuntimeError("OpenGL 4.1 missing")
        # PyQt6's array uploads are unsafe (setUniformValueArray scrambles tuples, glUniform4fv
        # corrupts the heap), so these two go straight to the driver.
        i, ptr = ctypes.c_int, ctypes.c_void_p
        self._uniform4fv = ctypes.WINFUNCTYPE(None, i, i, ptr)(int(self.ctx.getProcAddress(b"glUniform4fv")))
        self._tex_sub_image = ctypes.WINFUNCTYPE(None, *[i] * 8, ptr)(int(self.ctx.getProcAddress(b"glTexSubImage2D")))
        self.vao = QOpenGLVertexArrayObject()
        self.vao.create()
        self.blur = self._program(_BLUR)
        self.copy = self._program(_COPY)
        self.glass = self._program(_GLASS)

    @staticmethod
    def _program(frag):
        prog = QOpenGLShaderProgram()
        if not (prog.addShaderFromSourceCode(QOpenGLShader.ShaderTypeBit.Vertex, _VERT)
                and prog.addShaderFromSourceCode(QOpenGLShader.ShaderTypeBit.Fragment, frag)
                and prog.link()):
            raise RuntimeError(prog.log())
        return prog

    def _target(self, key, w, h, fmt=0x8058):  # RGBA8
        f = self._fbo.get(key)
        if f is None or f.width() != w or f.height() != h:
            f = self._fbo[key] = QOpenGLFramebufferObject(w, h, QOpenGLFramebufferObject.Attachment.NoAttachment, 0x0DE1, fmt)
            self.gl.glBindTexture(0x0DE1, f.texture())
            for k, v in ((0x2801, 0x2601), (0x2800, 0x2601), (0x2802, 0x812F), (0x2803, 0x812F)):
                self.gl.glTexParameteri(0x0DE1, k, v)
        return f

    def _pass(self, fbo):
        fbo.bind()
        self.gl.glViewport(0, 0, fbo.width(), fbo.height())
        self.gl.glDrawArrays(0x0004, 0, 3)
        fbo.release()

    def upload(self, owner, pixels, w, h, dpr):
        """Upload a captured frame and blur it: almost clear for the rim, a light frost for the body."""
        self.ctx.makeCurrent(self.surface)
        tex = self._tex.get(owner)
        if tex is None or tex.width() != w or tex.height() != h:
            if tex is not None:
                tex.destroy()
            tex = QOpenGLTexture(QOpenGLTexture.Target.Target2D)
            tex.setSize(w, h)
            tex.setFormat(QOpenGLTexture.TextureFormat.RGBA8_UNorm)
            tex.setMinMagFilters(QOpenGLTexture.Filter.Linear, QOpenGLTexture.Filter.Linear)
            tex.setWrapMode(QOpenGLTexture.WrapMode.ClampToEdge)
            tex.allocateStorage()
            self._tex[owner] = tex
        tex.bind()
        self._tex_sub_image(0x0DE1, 0, 0, 0, w, h, 0x80E1, 0x1401, pixels.ctypes.data)
        self.vao.bind()
        self.blur.bind()
        self.blur.setUniformValue("uTex", 0)
        self.gl.glActiveTexture(0x84C0)
        for name, tw, th, sigma in (("sharp", w, h, 0.7 * dpr), ("soft", w, h, 1.7 * dpr)):
            a, b = self._target((owner, name, 0), tw, th), self._target((owner, name, 1), tw, th)
            self.blur.setUniformValue("uOut", QPointF(tw, th))
            self.blur.setUniformValue("uSigma", float(sigma))
            for src, dst, step in ((tex.textureId(), a, QPointF(1 / tw, 0)), (a.texture(), b, QPointF(0, 1 / th))):
                self.gl.glBindTexture(0x0DE1, src)
                self.blur.setUniformValue("uStep", step)
                self._pass(dst)
        self.blur.release()
        self.vao.release()

    def melt(self, owner, region, k):
        """Move the shown picture a step k (0..1) towards the newest one, so changes behind the glass flow in
        instead of jumping, whatever rate they are captured at."""
        self.ctx.makeCurrent(self.surface)
        if self._shown.get(owner) != region:
            self._shown[owner], k = region, 1.0  # another place, not another picture
        g = self.gl
        self.vao.bind()
        self.copy.bind()
        self.copy.setUniformValue("uTex", 0)
        g.glActiveTexture(0x84C0)
        for name in ("sharp", "soft"):
            src = self._fbo[(owner, name, 1)]
            dst = self._target((owner, name, "shown"), src.width(), src.height(), 0x881A)  # 16-bit: small steps add up
            self.copy.setUniformValue("uOut", QPointF(src.width(), src.height()))
            self.copy.setUniformValue("uK", float(k))
            g.glEnable(0x0BE2)
            g.glBlendFunc(0x0302, 0x0303)  # source alpha, one minus source alpha
            g.glBindTexture(0x0DE1, src.texture())
            self._pass(dst)
            g.glDisable(0x0BE2)
        self.copy.release()
        self.vao.release()

    def render(self, owner, size, dpr, offset, cap, shapes, inners, ripples, cursor, bevel, t, flow, level, slosh):
        """All geometry in design units; dpr = screen px per unit, returns a premultiplied QImage."""
        self.ctx.makeCurrent(self.surface)
        pw, ph = max(1, round(size[0] * dpr)), max(1, round(size[1] * dpr))
        g, prog = self.gl, self.glass
        self.vao.bind()
        prog.bind()
        for unit, name in enumerate(("sharp", "soft")):
            g.glActiveTexture(0x84C0 + unit)
            g.glBindTexture(0x0DE1, self._fbo[(owner, name, "shown")].texture())
        prog.setUniformValue("uSharp", 0)
        prog.setUniformValue("uSoft", 1)
        prog.setUniformValue("uOff", QPointF(*offset))
        prog.setUniformValue("uCap", QPointF(*cap))
        for k, v in (("uDpr", dpr), ("uBevel", bevel * dpr), ("uTime", t % 1000.0), ("uFlow", flow), ("uLevel", level)):
            prog.setUniformValue(k, float(v))

        prog.setUniformValue("uSlosh", QPointF(*slosh))

        def box(r):
            return (r.center().x() * dpr, r.center().y() * dpr, r.width() * dpr / 2, r.height() * dpr / 2)

        shapes, inners, ripples = shapes[:MAX_SHAPES], inners[:MAX_INNER], ripples[:MAX_RIPPLES]
        for k, v in (("uN", len(shapes)), ("uM", len(inners)), ("uR", len(ripples))):
            prog.setUniformValue(k, int(v))
        cx, cy, on, blob = cursor

        def vec4s(name, rows):
            if rows:
                data = np.array(rows, np.float32)
                self._uniform4fv(prog.uniformLocation(name), len(rows), data.ctypes.data)

        vec4s("uS", [box(r) for r, _, _ in shapes])
        vec4s("uSP", [(rad * dpr, k * dpr, 0, 0) for _, rad, k in shapes])
        vec4s("uI", [box(r) for r, *_ in inners])
        vec4s("uIP", [(rad * dpr, hov, k, a) for _, rad, hov, k, a in inners])
        vec4s("uW", [(x * dpr, y * dpr, age, amp) for x, y, age, amp in ripples])
        vec4s("uC", [(cx * dpr, cy * dpr, on, blob * dpr)])
        g.glActiveTexture(0x84C0)
        out = self._target((owner, "out", 0), pw, ph)
        self._pass(out)
        prog.release()
        self.vao.release()
        return out.toImage(False)


class GlassView:
    """Live glass for one top-level window: capture thread + renderer + screen-capture exclusion."""

    def __init__(self, win):
        self.win = win
        self.backdrop = LiveBackdrop()
        self.image = None
        self.excluded = False
        self._seq = -1
        self._cap = None
        self._melted = 0.0     # when the last melt step was made
        self._melting = 0.0    # keep drawing until then

    def _rect(self):
        w, dpr = self.win, self.win.devicePixelRatioF()
        if w.isVisible():
            r = wt.RECT()
            _u32.GetWindowRect(int(w.winId()), ctypes.byref(r))
            return r.left, r.top, r.right - r.left, r.bottom - r.top
        return tuple(round(v * dpr) for v in (w.x(), w.y(), w.width(), w.height()))

    def _forget(self):
        """The window was away: show what is behind it now, do not melt from an old picture."""
        GlassRenderer.get()._shown.pop(id(self), None)
        self._melting = time.perf_counter() + 0.1

    def prime(self):
        """Call before the window appears: the capture rule is in place and the first paint is already
        glass, so the window never catches a glimpse of itself."""
        self._apply_rule()
        self._forget()
        self.backdrop.set_window(*self._rect())
        self.backdrop.grab_now()

    def _apply_rule(self):
        # Either every capture misses the window, or our own capture looks through it
        self.excluded = apply_capture_rule(self.win) and _hide_from_capture
        self.backdrop.look_through = not self.excluded

    def start(self):
        self._apply_rule()
        self.backdrop.start()

    def stop(self):
        self.backdrop.stop()

    def update_capture_rule(self):
        """Switch live. The two protections overlap briefly, so the glass never catches itself."""
        if not self.win.isVisible():
            return
        if _hide_from_capture:
            self.excluded = apply_capture_rule(self.win)
            QTimer.singleShot(120, lambda: setattr(self.backdrop, "look_through", not self.excluded))
        else:
            self.excluded = False
            self.backdrop.look_through = True
            QTimer.singleShot(200, lambda: apply_capture_rule(self.win))

    @property
    def stale(self):
        return self.image is None or self.backdrop.seq != self._seq or time.perf_counter() < self._melting

    def render(self, shapes, inners=(), ripples=(), cursor=(0, 0, 0, 0), bevel=30.0, t=0.0, flow=0.0, level=0.0,
               slosh=(0.0, 0.0)):
        r = self._rect()
        self.backdrop.set_window(*r)
        real = self.win.devicePixelRatioF()
        size, dpr = (self.win.width() / _scale, self.win.height() / _scale), real * _scale
        gpu, frame = GlassRenderer.get(), self.backdrop.frame
        if not gpu.ok or frame is None:
            self.image = self._flat(size, dpr, shapes, inners)
            self.image.setDevicePixelRatio(real)
            return
        px, reg, seq = frame
        if seq != self._seq:
            gpu.upload(id(self), px, reg[2], reg[3], real)
            self._seq, self._cap = seq, reg
            self._melting = time.perf_counter() + 0.30
        now = time.perf_counter()
        if now < self._melting + 0.1:
            step = min(0.05, now - self._melted)
            self._melted = now
            gpu.melt(id(self), self._cap, 1.0 - math.exp(-step / 0.045))
        cx, cy, cw, ch = self._cap
        self.image = gpu.render(id(self), size, dpr, (r[0] - cx, r[1] - cy), (cw, ch), list(shapes), list(inners),
                                list(ripples), cursor, bevel, t, flow, level, slosh)
        self.image.setDevicePixelRatio(real)

    @staticmethod
    def _flat(size, dpr, shapes, inners):
        img = QImage(round(size[0] * dpr), round(size[1] * dpr), QImage.Format.Format_ARGB32_Premultiplied)
        img.setDevicePixelRatio(dpr)
        img.fill(0)
        p = QPainter(img)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        for r, rad, *_ in shapes:
            rad = min(rad, r.height() / 2, r.width() / 2)
            p.setPen(QPen(QColor(255, 255, 255, 110), 1))
            p.setBrush(QColor(20, 20, 22, 236))
            p.drawRoundedRect(r.adjusted(.5, .5, -.5, -.5), rad, rad)
        for r, rad, hov, _k, a in inners:
            rad = min(rad, r.height() / 2, r.width() / 2)
            p.setPen(QPen(QColor(255, 255, 255, int(60 * a)), 1))
            p.setBrush(QColor(255, 255, 255, int((16 + 40 * hov) * a)))
            p.drawRoundedRect(r.adjusted(.5, .5, -.5, -.5), rad, rad)
        p.end()
        return img


# --------------------------------------------------------------------------- controls
class GlassControl:
    """Mixin: hover/press springs for controls whose glass body is drawn by the window's shader."""
    refraction = 1.0
    corner = None  # None = fully rounded

    def init_glass(self):
        self.hover_sp = AppleSpring(0.0, 0.26, 0.86)
        self.press_sp = AppleSpring(0.0, 0.32, 0.42)
        self.glass_alpha = 1.0
        self.fade = 1.0

    def step(self, dt):
        on = self.isEnabled() and self.underMouse()
        self.hover_sp.set(1.0 if on else 0.0)
        self.press_sp.set(1.0 if (on and getattr(self, "isDown", lambda: False)()) else 0.0)
        moving = self.hover_sp.moving or self.press_sp.moving
        if moving:
            self.hover_sp.step(dt)
            self.press_sp.step(dt)
        return moving

    def glass(self, win):
        """(rect in window coords, radius, hover, refraction, alpha) for the shader."""
        r = ui_rect(self).translated(QPointF(self.mapTo(win, QPoint(0, 0))) / _scale)
        k = -2.6 * self.press_sp.value - 0.8 * self.hover_sp.value  # glass swells when touched
        r.adjust(k, k, -k, -k)
        rad = self.corner if self.corner is not None else r.height() / 2
        return r, rad, max(0.0, self.hover_sp.value), self.refraction, self.glass_alpha * self.fade

    def focus_ring(self, p):
        if self.hasFocus():
            r = ui_rect(self).adjusted(2.5, 2.5, -2.5, -2.5)
            rad = min(self.corner or 999, r.height() / 2)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(255, 255, 255, 190), 1, Qt.PenStyle.DotLine))
            p.drawRoundedRect(r, rad, rad)


class GlassDeck(GlassControl, QWidget):
    """A quiet inset card. Holds content, does not react to the pointer."""
    refraction = 0.0

    def __init__(self, parent=None, corner=26):
        QWidget.__init__(self, parent)
        self.corner = corner
        self.init_glass()

    def step(self, dt):
        return False


class PixelButton(GlassControl, QAbstractButton):
    """Fully rounded glass button with Geist Pixel text and an optional dot-matrix icon."""

    def __init__(self, text="", icon=None, parent=None, height=34, px=13, align="center", pad=14, color=None, icon_pitch=1.7):
        QAbstractButton.__init__(self, parent)
        self.icon_name, self.align, self.pad, self.icon_pitch = icon, align, pad, icon_pitch
        self.inverted = False
        self.color = color or QColor(255, 255, 255, 240)
        self.setFont(pixel_font(px))
        self.setText(text)
        self.setFixedHeight(ui(height))
        if not text:
            self.setFixedWidth(ui(height))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.init_glass()

    def _icon_w(self):
        return len(ICONS[self.icon_name][0]) * self.icon_pitch if self.icon_name else 0.0

    def sizeHint(self):
        w = self._icon_w() + 2 * self.pad
        if self.text():
            w += QFontMetricsF(self.font()).horizontalAdvance(self.text()) + (8 if self.icon_name else 0)
        return QSize(math.ceil(w * _scale), self.height())

    minimumSizeHint = sizeHint

    def paintEvent(self, _e):
        p = ui_painter(self)
        r = ui_rect(self)
        col = QColor(self.color)
        if self.inverted:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 240))
            p.drawRoundedRect(r.adjusted(1, 1, -1, -1), r.height() / 2, r.height() / 2)
            col = QColor(12, 12, 14)
        col.setAlphaF(col.alphaF() * self.glass_alpha * (1.0 if self.isEnabled() else 0.5))
        fm = QFontMetricsF(self.font())
        iw = self._icon_w()
        gap = 8 if self.icon_name and self.text() else 0
        text = fm.elidedText(self.text(), Qt.TextElideMode.ElideRight, r.width() - 2 * self.pad - iw - gap + 1)
        total = iw + gap + fm.horizontalAdvance(text)
        x = self.pad if self.align == "left" else (r.width() - total) / 2
        if self.icon_name:
            draw_icon(p, self.icon_name, QPointF(x + iw / 2, r.center().y()), self.icon_pitch, col)
            x += iw + gap
        p.setPen(col)
        p.setFont(self.font())
        p.drawText(QPointF(x, r.center().y() + fm.capHeight() / 2), text)
        self.focus_ring(p)


class RecordButton(PixelButton):
    """Dot-matrix mic / stop / spinner button."""

    def __init__(self, parent=None, size=58):
        super().__init__("", "mic", parent, height=size)
        self._listening = self._processing = False
        self.phase = 0.0
        self.setAccessibleName("Start listening")

    def set_state(self, listening=False, processing=False):
        if (listening, processing) != (self._listening, self._processing):
            self._listening, self._processing = listening, processing
            self.setEnabled(not processing)
            tip = "Stop listening" if listening else ("Thinking..." if processing else "Start listening")
            self.setToolTip(tip)
            self.setAccessibleName(tip)
            self.update()

    def paintEvent(self, _e):
        p = ui_painter(self)
        c = ui_rect(self).center()
        if self._processing:
            draw_dot_spinner(p, c, self.phase, 10, 3)
        elif self._listening:
            draw_icon(p, "stop", c, 3.4, RED)
        else:
            draw_icon(p, "mic", c, 2.7)
        self.focus_ring(p)


class PixelToggle(QAbstractButton):
    """Monochrome toggle with a springy knob."""

    def __init__(self, checked=True, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setFixedSize(ui(44), ui(24))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self._sp = AppleSpring(1.0 if checked else 0.0, 0.34, 0.68)
        self.setChecked(bool(checked))

    def sizeHint(self):
        return QSize(ui(44), ui(24))

    def step(self, dt):
        self._sp.set(1.0 if self.isChecked() else 0.0)
        moving = self._sp.moving
        self._sp.step(dt)
        return moving

    def paintEvent(self, _e):
        p = ui_painter(self)
        full = ui_rect(self)
        k = max(0.0, min(1.0, self._sp.value))
        r = full.adjusted(1, 1, -1, -1)
        p.setPen(QPen(QColor(255, 255, 255, int(110 + 145 * k)), 1))
        p.setBrush(QColor(255, 255, 255, int(20 + 220 * k)))
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        stretch = min(5.0, abs(self._sp.vel) * 0.55)
        d = 16.0
        x = 4 + (full.width() - 8 - d - stretch) * k
        g = int(235 - 223 * k)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(g, g, g))
        p.drawRoundedRect(QRectF(x, 4, d + stretch, d), d / 2, d / 2)
        if self.hasFocus():
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(255, 255, 255, 220), 1, Qt.PenStyle.DotLine))
            p.drawRoundedRect(full.adjusted(.5, .5, -.5, -.5), 12, 12)


class PixelCombo(GlassControl, QComboBox):
    """Glass pill select. Its list opens inside the window, so there is no square OS popup."""

    def __init__(self, parent=None, width=120, height=40, px=14):
        QComboBox.__init__(self, parent)
        self.setFont(pixel_font(px))
        self.setFixedSize(ui(width), ui(height))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.open_sp = AppleSpring(0.0, 0.34, 0.78)
        self._menu = None
        self.init_glass()

    def wheelEvent(self, e):
        e.ignore()

    def step(self, dt):
        self.open_sp.set(1.0 if self._menu else 0.0)
        moving = self.open_sp.moving
        self.open_sp.step(dt)
        return GlassControl.step(self, dt) or moving

    def showPopup(self):
        if self._menu is None and self.count():
            self._menu = PixelMenu(self)

    def hidePopup(self):
        if self._menu is not None:
            self._menu.dismiss()

    def paintEvent(self, _e):
        p = ui_painter(self)
        box = ui_rect(self)
        fm = QFontMetricsF(self.font())
        cy = box.center().y()
        p.setPen(QColor(255, 255, 255, 240))
        p.setFont(self.font())
        text = fm.elidedText(self.currentText(), Qt.TextElideMode.ElideRight, box.width() - 52)
        p.drawText(QPointF(18, cy + fm.capHeight() / 2), text)
        draw_icon(p, "chevron", QPointF(box.width() - 22, cy), 1.7, rot=180 * self.open_sp.value)
        self.focus_ring(p)


class PixelMenu(QWidget):
    """Rounded list that grows out of a PixelCombo. Fills the window to catch outside clicks."""
    ROW, PAD = 34, 6

    def __init__(self, combo):
        super().__init__(combo.window())
        self.combo = combo
        self.setFont(combo.font())
        self.setGeometry(combo.window().rect())
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.open_sp = AppleSpring(0.0, 0.36, 0.76)
        self.open_sp.set(1.0)
        self.hover = combo.currentIndex()
        self.hover_sp = AppleSpring(self.hover, 0.20, 0.86)
        self._closing = False
        fm = QFontMetricsF(self.font())
        cw, ch = combo.width() / _scale, combo.height() / _scale
        room_w, room_h = self.width() / _scale - 24, self.height() / _scale - 24
        w = min(room_w, max([cw] + [fm.horizontalAdvance(combo.itemText(i)) + 62 for i in range(combo.count())]))
        o = QPointF(combo.mapTo(combo.window(), QPoint(0, 0))) / _scale
        self.rows = max(1, min(combo.count(), int((room_h - 2 * self.PAD) // self.ROW)))  # more than fit: the list scrolls
        self.top = max(0, min(combo.count() - self.rows, combo.currentIndex() - self.rows // 2))
        h = self.rows * self.ROW + 2 * self.PAD
        self.box = QRectF(max(12, min(o.x() + cw - w, 12 + room_w - w)), min(o.y() + ch + 6, 12 + room_h - h), w, h)
        self._t = time.monotonic()
        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.timeout.connect(self._tick)
        self._timer.start(16)
        self.show()
        self.raise_()
        self.setFocus()

    def _tick(self):
        now = time.monotonic()
        dt, self._t = now - self._t, now
        self.hover_sp.set(self.hover)
        if not (self.open_sp.moving or self.hover_sp.moving):
            return
        self.open_sp.step(dt)
        self.hover_sp.step(dt)
        if self._closing and self.open_sp.value < 0.06:
            self._timer.stop()
            self.combo._menu = None
            self.deleteLater()
            return
        b = self.box.adjusted(-6, -6, 6, 32)
        self.update(QRectF(b.topLeft() * _scale, b.size() * _scale).toAlignedRect())

    def dismiss(self):
        self._closing = True
        self.open_sp.set(0.0, 0.22, 1.0)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def _row_at(self, pos):
        pos = pos / _scale
        if self.box.contains(pos):
            return self.top + max(0, min(self.rows - 1, int((pos.y() - self.box.y() - self.PAD) // self.ROW)))
        return -1

    def mouseMoveEvent(self, e):
        i = self._row_at(e.position())
        if i >= 0:
            self.hover = i

    def wheelEvent(self, e):
        step = -1 if e.angleDelta().y() > 0 else 1
        self.top = max(0, min(self.combo.count() - self.rows, self.top + step))
        self.hover = max(self.top, min(self.top + self.rows - 1, self.hover))
        self.update()

    def mousePressEvent(self, e):
        self._choose(self._row_at(e.position()))

    def _choose(self, i):
        if i >= 0:
            self.combo.setCurrentIndex(i)
        self.dismiss()

    def keyPressEvent(self, e):
        k = e.key()
        if k in (Qt.Key.Key_Down, Qt.Key.Key_Up):
            self.hover = (self.hover + (1 if k == Qt.Key.Key_Down else -1)) % self.combo.count()
            self.top = max(self.hover - self.rows + 1, min(self.top, self.hover))
            self.update()
        elif k in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self._choose(self.hover)
        elif k == Qt.Key.Key_Escape:
            self.dismiss()

    def focusOutEvent(self, _e):
        self.dismiss()

    def paintEvent(self, _e):
        k = max(0.0, min(1.06, self.open_sp.value))
        p = ui_painter(self)
        p.setOpacity(min(1.0, k * 1.6))
        r = QRectF(self.box.x(), self.box.y() - 6 * (1 - k), self.box.width(), max(24.0, self.box.height() * k))
        rad = min(22.0, r.height() / 2)
        rim = QLinearGradient(r.topLeft(), r.bottomRight())
        rim.setColorAt(0, QColor(255, 255, 255, 150))
        rim.setColorAt(0.5, QColor(255, 255, 255, 40))
        rim.setColorAt(1, QColor(255, 255, 255, 95))
        p.setPen(QPen(rim, 1))
        p.setBrush(QColor(10, 10, 12, 252))
        p.drawRoundedRect(r, rad, rad)
        p.setClipRect(r)
        hy = self.box.y() + self.PAD + (self.hover_sp.value - self.top) * self.ROW
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 34))
        p.drawRoundedRect(QRectF(r.x() + self.PAD, hy, r.width() - 2 * self.PAD, self.ROW), self.ROW / 2, self.ROW / 2)
        fm = QFontMetricsF(self.font())
        p.setFont(self.font())
        for i in range(self.top, self.top + self.rows):
            on = i == self.combo.currentIndex()
            cy = self.box.y() + self.PAD + (i - self.top + 0.5) * self.ROW
            p.setPen(QColor(255, 255, 255, 250 if on else 185))
            p.drawText(QPointF(r.x() + 20, cy + fm.capHeight() / 2), fm.elidedText(self.combo.itemText(i), Qt.TextElideMode.ElideRight, r.width() - 58))
            if on:
                draw_icon(p, "check", QPointF(r.right() - 22, cy), 1.5)


def snapshot(w):
    """Picture of a widget and its children on a clear background (grab() would paint a solid one)."""
    dpr = w.devicePixelRatioF()
    pm = QPixmap(round(w.width() * dpr), round(w.height() * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    w.render(pm, QPoint(0, 0), QRegion(), QWidget.RenderFlag.DrawChildren)
    return pm


# --------------------------------------------------------------------------- liquid windows
class _Tick(QObject):
    """A tiny sound when the mouse comes to a button."""
    def eventFilter(self, o, e):
        if e.type() == QEvent.Type.Enter and o.isEnabled():
            vixie_sounds.play("hover", 0, 0.8)
        return False


_tick = _Tick()


class LiquidWindow(QWidget):
    """Base for windows made of one liquid glass body.

    The window is larger than the glass by MARGIN and stays a fixed size; only the glass (and
    the `card` holding the content) grows and shrinks, so height changes never flicker.
    Fully transparent pixels let clicks through to whatever is behind.
    """
    MARGIN = 30
    CORNER = 46
    BEVEL = 58.0

    def init_liquid(self, card_w, card_h, max_h):
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.card_w, self.max_h = card_w, max_h
        self.card = QWidget(self)
        self.h_sp = AppleSpring(card_h, 0.50, 0.80)
        self.glass_view = GlassView(self)
        self.controls = []   # every widget with step(); those with glass() are drawn by the shader
        self.ripples = []
        self.voice_level = 0.0
        self.vel = [0.0, 0.0]    # smoothed window speed, design units per second
        self.held = 0.0          # seconds the mouse button has been down on the glass
        self.energy = 0.0        # how stirred up the liquid is; drains by itself
        self._lag = (AppleSpring(0, 0.46, 0.30), AppleSpring(0, 0.46, 0.30))
        self._cur = (AppleSpring(0, 0.20, 0.80), AppleSpring(0, 0.20, 0.80))
        self._cur_on = AppleSpring(0, 0.40, 1.0)
        self._touch = AppleSpring(0, 0.40, 0.42)
        self._last_pos = self._last_cur = None
        self._wake_t = self._pulse_t = 0.0
        self._flow_t = self._acc = 0.0
        self._stirred = self._t0 = time.monotonic()
        self._t = time.monotonic()
        self._drag = None
        self.calm = 1.0
        self._life = AppleSpring(1.0, 0.40, 0.82)  # 0 = gone, 1 = here
        self._ghost = None        # (picture of the content, its glass) while appearing or leaving
        self._after = None        # what to do once it has left
        self._sink = 0.0          # leaves downwards by this much (towards the taskbar)
        self._dirty = True
        self.apply_size()
        self._clock = QTimer(self)
        self._clock.setTimerType(Qt.TimerType.PreciseTimer)
        self._clock.timeout.connect(self._frame)

    def apply_size(self):
        self.setFixedSize(ui(self.card_w + 2 * self.MARGIN), ui(self.max_h + 2 * self.MARGIN))
        self._place_card()

    def add_control(self, w):
        self.controls.append(w)
        if hasattr(w, "pressed"):
            w.pressed.connect(self.ripple_at_cursor)
            if not isinstance(w, Robot):
                w.pressed.connect(lambda: vixie_sounds.play("press"))
        elif isinstance(w, QComboBox):
            w.installEventFilter(self)
        if isinstance(w, QWidget) and (hasattr(w, "pressed") or isinstance(w, QComboBox)) and not isinstance(w, Robot):
            w.installEventFilter(_tick)
        return w

    def eventFilter(self, o, e):
        if e.type() == QEvent.Type.MouseButtonPress:
            self.ripple_at_cursor()
            if isinstance(o, QComboBox):
                vixie_sounds.play("press")
        return super().eventFilter(o, e)

    def ripple_at_cursor(self, amp=1.0):
        from PyQt6.QtGui import QCursor
        p = QPointF(self.mapFromGlobal(QCursor.pos())) / _scale
        self.ripple(p.x(), p.y(), amp)

    def ripple(self, x, y, amp=0.8):
        self.ripples.append([float(x), float(y), 0.0, amp])
        if len(self.ripples) > MAX_RIPPLES:  # keep touches, drop the faintest wake
            self.ripples.remove(min(self.ripples, key=lambda r: r[3] * math.exp(-2.1 * r[2])))

    def _place_card(self):
        # While the window appears or leaves, a picture stands in for the card, which waits outside
        x = ui(self.MARGIN) if self._ghost is None else -4 * self.width()
        self.card.setGeometry(x, ui(self.MARGIN), ui(self.card_w), ui(self.h_sp.value))

    def body_shape(self):
        """Glass body: lifts while held, its trailing edge stretches behind a drag, then wobbles back."""
        lx, ly = (22.0 * math.tanh(s.value / 22.0) for s in self._lag)
        m = self.MARGIN
        up = 3.5 * self._touch.value
        sx, sy = 0.16 * abs(ly) - up, 0.16 * abs(lx) - up
        return QRectF(QPointF(m + min(lx, 0) + max(lx, 0) * 0.25 + sx, m + min(ly, 0) + max(ly, 0) * 0.25 + sy),
                      QPointF(m + self.card_w + max(lx, 0) + min(lx, 0) * 0.25 - sx,
                              m + self.h_sp.value + max(ly, 0) + min(ly, 0) * 0.25 - sy))

    def on_frame(self, dt):
        """Subclass hook. Return True to force a redraw."""
        return False

    def _frame(self):
        from PyQt6.QtGui import QCursor
        FrameClock.get().frame_done()
        if self.isMinimized() or not self.isVisible():
            self._pace(False)
            return
        now = time.monotonic()
        dt, self._t = min(0.05, now - self._t), now
        busy = self.on_frame(dt)
        busy |= self._live(dt)
        if not self.isVisible() or self.isMinimized():
            return

        pos = self.pos()
        d = (pos - self._last_pos) if self._last_pos is not None else QPoint(0, 0)
        self._last_pos = QPoint(pos)
        busy |= not d.isNull()
        for i, v in enumerate((d.x(), d.y())):
            self.vel[i] += (v / _scale / max(dt, 0.008) - self.vel[i]) * min(1.0, dt * 16.0)
            if abs(self.vel[i]) < 1.0:
                self.vel[i] = 0.0
            self._lag[i].set(max(-34.0, min(34.0, -self.vel[i] * 0.020)))
            busy |= self._lag[i].moving
            self._lag[i].step(dt)

        if self.h_sp.moving:
            busy = True
            self.h_sp.step(dt)
            self._place_card()

        local = QPointF(self.mapFromGlobal(QCursor.pos())) / _scale
        body = self.body_shape()
        inside = body.adjusted(-6, -6, 6, 6).contains(local) and self.underMouse()
        if inside and self._cur_on.value < 0.02:
            self._cur[0].snap(local.x())
            self._cur[1].snap(local.y())
        self._cur_on.set(1.0 if inside else 0.0)
        for s, v in zip(self._cur, (local.x(), local.y())):
            if inside:
                s.set(v)
            busy |= s.moving
            s.step(dt)
        self._cur_on.step(dt)

        # Fast pointer strokes leave a wake, like a finger through water
        stroke = 0.0
        if inside and self._last_cur is not None:
            step = local - self._last_cur
            stroke = math.hypot(step.x(), step.y()) / max(dt, 0.008)
            if stroke > 350 and now - self._wake_t > 0.09:
                self._wake_t = now
                self.ripple(local.x(), local.y(), min(0.42, stroke / 4500.0))
        self._last_cur = local if inside else None

        down = (inside or self._drag is not None) and bool(QApplication.mouseButtons() & Qt.MouseButton.LeftButton)
        self.held = self.held + dt if down else 0.0
        self._touch.set(1.0 + 0.8 * min(1.0, self.held / 0.9) if down else 0.0)  # presses deeper the longer you hold
        busy |= self._touch.moving
        self._touch.step(dt)
        if self.held > 0.45 and now - self._pulse_t > 0.55:
            self._pulse_t = now
            self.ripple(local.x(), local.y(), 0.55)

        speed = math.hypot(*self.vel)
        self.energy = min(1.0, self.energy * math.exp(-1.5 * dt) + dt * (speed / 260.0 + stroke / 1400.0))

        for r in self.ripples:
            r[2] += dt
        if self.ripples:
            busy = True
            self.ripples = [r for r in self.ripples if r[2] < 1.6]
        for w in self.controls:
            if w.isVisible():
                busy |= bool(w.step(dt))
        if self.voice_level > 0.004:
            busy = True

        # The liquid keeps moving while touched and for a while after, then settles and costs nothing
        self._acc += dt
        if busy or stroke > 5 or self.energy > 0.02:
            self._stirred = now
        self.calm = max(0.0, min(1.0, 1.0 - (now - self._stirred - 6.0) / 3.0))
        alive = self.energy > 0.02 or (self.calm > 0 and (inside or self.isActiveWindow()) and self._acc > 0.030)
        self._pace(self.calm > 0 or inside or busy)
        if busy or alive or self._dirty or self.glass_view.stale:
            self._flow_t += min(0.05, self._acc) * (1.0 + 2.2 * self.energy)
            self._acc = 0.0
            self._dirty = False
            self.render_glass()
            self.update()

    # -- appearing and leaving ----------------------------------------------------
    def _take_ghost(self):
        self._ghost = None
        self._place_card()
        self._ghost = (snapshot(self.card), self._inner_glass())
        self._place_card()

    def appear(self):
        """Grow softly into place. Also turns around a window that is just leaving."""
        self._after = None
        if self._life.target != 1.0 or self._life.value < 1.0:
            self._life.set(1.0, 0.40, 0.82)
            self._pace(True)

    def vanish(self, then=None, sink=0.0):
        """Shrink and fade away, then hide and call `then`."""
        if not self.isVisible() or self.isMinimized():
            self.hide()
            if then:
                then()
            return
        self._after = then or (lambda: None)
        self._sink = sink
        if self._ghost is None:
            self._take_ghost()
        self._life.set(0.0, 0.38, 1.0)
        self._pace(True)

    def _live(self, dt):
        """One step of appearing or leaving. True while the picture stands in for the content."""
        if self._life.target == 1.0 and self._ghost == "wanted":
            self._take_ghost()
        self._life.step(dt)
        if self._life.target == 0.0 and self._life.value < 0.03:
            then, self._after = self._after, None
            self._life.snap(0.0)
            self.repaint()  # leave nothing behind for the next time it is shown
            if not self._sink:
                self.hide()
            if then:
                then()
            return False
        if self._life.target == 1.0 and abs(self._life.value - 1.0) < 0.006 and abs(self._life.vel) < 0.12 and self._ghost is not None:
            self._life.snap(1.0)
            self._ghost, self._sink = None, 0.0
            self._place_card()
            self._dirty = True
        return self._ghost is not None

    def _shrunk(self, r):
        """A rect as it looks at the current moment of appearing or leaving."""
        k = self._life.value
        if self._ghost is None:
            return r
        s = 0.90 + 0.10 * k
        cx, cy = self.MARGIN + self.card_w / 2, self.MARGIN + self.h_sp.value / 2
        dy = (1.0 - k) * (self._sink or 10.0)
        return QRectF(cx + (r.x() - cx) * s, cy + (r.y() - cy) * s + dy, r.width() * s, r.height() * s)

    def _pace(self, lively):
        """Follow the screen refresh while anything moves, a slow timer while resting."""
        if lively:
            FrameClock.get().use(self, self._frame)
            self._clock.stop()
        else:
            FrameClock.get().leave(self, self._frame)
            if not self._clock.isActive():
                self._clock.start(40)

    def _inner_glass(self):
        inners = []
        for w in self.controls:
            if hasattr(w, "glass") and w.isVisible() and w.glass_alpha > 0.01 and not getattr(w, "inverted", False):
                inners.append(w.glass(self))
        return inners

    def render_glass(self):
        if self._ghost is None:
            inners = self._inner_glass()
        else:
            part = smooth(self._life.value, 0.2, 0.9)
            inners = [(self._shrunk(q), rad, hov, k, a * part) for q, rad, hov, k, a in (self._ghost[1] if self._ghost != "wanted" else ())]
        on = self._cur_on.value
        self.glass_view.render(
            [(self._shrunk(self.body_shape()), self.CORNER, 0.0)], inners, self.ripples,
            (self._cur[0].value, self._cur[1].value, on * (1.0 + 0.7 * self._touch.value), 13.0 * on),
            bevel=self.BEVEL, t=self._flow_t, flow=min(1.4, (0.38 + 0.25 * on) * self.calm + 0.9 * self.energy),
            level=min(1.0, self.voice_level + 0.55 * max(0.0, self.energy - 0.12)),
            slosh=tuple(-0.9 * s.value for s in self._lag))

    def paintEvent(self, _e):
        if self.glass_view.image is None:
            return
        p = QPainter(self)
        if self._ghost is None:
            p.drawImage(QPointF(0, 0), self.glass_view.image)
            return
        k = self._life.value
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.setOpacity(smooth(k, 0.0, 0.75))
        p.drawImage(QPointF(0, 0), self.glass_view.image)
        if self._ghost != "wanted":
            r = self._shrunk(QRectF(self.MARGIN, self.MARGIN, self.card_w, self.h_sp.value))
            p.setOpacity(smooth(k, 0.15, 0.95))
            p.drawPixmap(QRectF(r.topLeft() * _scale, r.size() * _scale), self._ghost[0], QRectF(self._ghost[0].rect()))

    def showEvent(self, e):
        super().showEvent(e)
        self.setFocus()  # keep keyboard focus rings hidden until Tab is used
        self.glass_view.start()
        if self._life.value < 0.5:  # new, or back from the taskbar
            self._ghost = "wanted"
            self._life.set(1.0, 0.40, 0.82)
        self._last_pos = self._last_cur = None
        self.vel[:] = [0.0, 0.0]
        self._t = time.monotonic()
        self._dirty = True  # controls were hidden during prime(); draw them on the first frame
        self._pace(True)

    def hideEvent(self, e):
        FrameClock.get().leave(self, self._frame)
        self._clock.stop()
        self.glass_view.stop()
        super().hideEvent(e)

    def setVisible(self, on):
        if on and not self.isVisible():
            self._ghost, self._sink, self._after = "wanted", 0.0, None
            self._life.snap(0.0)
            self._place_card()
            self.glass_view.prime()
            self.render_glass()
        super().setVisible(on)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.setFocus()  # leaving the text box, so hotkeys work again
            self._drag = e.globalPosition().toPoint() - self.pos()
            self.ripple(e.position().x() / _scale, e.position().y() / _scale, 1.0)

    def mouseMoveEvent(self, e):
        if self._drag is not None and e.buttons() & Qt.MouseButton.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag)

    def mouseReleaseEvent(self, _e):
        self._drag = None
