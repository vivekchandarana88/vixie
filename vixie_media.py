# vixie. Copyright (C) 2026 Vivek Chandarana <https://vivekchandarana.in>
# SPDX-License-Identifier: GPL-3.0-only
# This notice must be preserved in all copies and modified versions. Additional terms: see NOTICE.
"""What players say about themselves: "I am playing" or "I am paused".

Chrome, Edge, Spotify, Netflix, the Windows players and many others tell Windows, so that the media keys work. It is the
fastest and most honest sign that a film has been paused or closed. Read-only: vixie never presses play or pause.
Players that say nothing (VLC, for example) are judged by their sound session, see vixie_music.
"""
import ctypes
import time

_P = ctypes.c_void_p
_combase = ctypes.WinDLL("combase")
_combase.WindowsCreateString.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32, ctypes.POINTER(_P)]
_combase.WindowsDeleteString.argtypes = [_P]
_combase.WindowsGetStringRawBuffer.argtypes = [_P, ctypes.POINTER(ctypes.c_uint32)]
_combase.WindowsGetStringRawBuffer.restype = ctypes.c_wchar_p
_combase.RoGetActivationFactory.argtypes = [_P, _P, ctypes.POINTER(_P)]
_combase.RoInitialize.argtypes = [ctypes.c_int]

CLOSED, OPENED, CHANGING, STOPPED, PLAYING, PAUSED = range(6)


class _GUID(ctypes.Structure):
    _fields_ = [("a", ctypes.c_uint32), ("b", ctypes.c_uint16), ("c", ctypes.c_uint16), ("d", ctypes.c_ubyte * 8)]


_STATICS = _GUID(0x2050C4EE, 0x11A0, 0x57DE, (ctypes.c_ubyte * 8)(0xAE, 0xD7, 0xC9, 0x7C, 0x70, 0x33, 0x82, 0x45))
_ASYNC_INFO = _GUID(0x00000036, 0, 0, (ctypes.c_ubyte * 8)(0xC0, 0, 0, 0, 0, 0, 0, 0x46))
_NAME = "Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager"


def _call(this, slot, types=(), *args):
    table = ctypes.cast(this, ctypes.POINTER(ctypes.POINTER(_P))).contents
    hr = ctypes.WINFUNCTYPE(ctypes.c_long, _P, *types)(table[slot])(this, *args)
    if hr < 0:
        raise OSError(f"0x{hr & 0xFFFFFFFF:08X}")


def _get(this, slot, kind=_P, types=(), *args):
    out = kind()
    _call(this, slot, (*types, ctypes.POINTER(kind)), *args, ctypes.byref(out))
    return out


def _release(this):
    if this:
        table = ctypes.cast(this, ctypes.POINTER(ctypes.POINTER(_P))).contents
        ctypes.WINFUNCTYPE(ctypes.c_ulong, _P)(table[2])(this)


class Players:
    """All calls from one thread. look() gives {name of the app: True while it plays, False while it is paused}."""

    def __init__(self):
        self._manager = None
        _combase.RoInitialize(1)
        text, factory = _P(), _P()
        _combase.WindowsCreateString(_NAME, len(_NAME), ctypes.byref(text))
        try:
            hr = _combase.RoGetActivationFactory(text, ctypes.byref(_STATICS), ctypes.byref(factory))
        finally:
            _combase.WindowsDeleteString(text)
        if hr < 0:
            raise OSError(f"0x{hr & 0xFFFFFFFF:08X}")
        wait = info = None
        try:
            wait = _get(factory, 6)
            info = _get(wait, 0, _P, (_P,), ctypes.byref(_ASYNC_INFO))
            until = time.monotonic() + 5.0
            while _get(info, 7, ctypes.c_int).value == 0:
                if time.monotonic() > until:
                    raise OSError("no answer from Windows")
                time.sleep(0.01)
            self._manager = _get(wait, 8)
        finally:
            for one in (info, wait, factory):
                _release(one)

    def look(self):
        found = {}
        many = _get(self._manager, 7)
        try:
            for i in range(_get(many, 7, ctypes.c_uint32).value):
                one = info = None
                try:
                    one = _get(many, 6, _P, (ctypes.c_uint32,), i)
                    info = _get(one, 9)
                    state = _get(info, 7, ctypes.c_int).value
                    text = _get(one, 6)
                    name = _combase.WindowsGetStringRawBuffer(text, None) or ""
                    _combase.WindowsDeleteString(text)
                    found[name.lower()] = found.get(name.lower(), False) or state in (PLAYING, CHANGING)
                except OSError:
                    pass  # it closed at this moment
                finally:
                    _release(info)
                    _release(one)
        finally:
            _release(many)
        return found

    def close(self):
        _release(self._manager)
        self._manager = None
