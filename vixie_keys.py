# vixie. Copyright (C) 2026 Vivek Chandarana <https://vivekchandarana.in>
# SPDX-License-Identifier: GPL-3.0-only
# This notice must be preserved in all copies and modified versions. Additional terms: see NOTICE.
"""What each key press means to vixie. No Windows calls in here, so every situation can be tested.

The main idea: hold one key (Alt), then press another. That works in every app, also in the middle of typing,
because the app in front never gets to see the second key. The older ways (Esc twice, plain Space while the
bubble is open) stay for people who know them.
"""

HOLD_OPTIONS = [
    ("alt", "Alt (Default)"),
    ("ralt", "Right Alt"),
    ("rctrl", "Right Ctrl"),
    ("ctrl_alt", "Ctrl + Alt"),
    ("off", "No hold key"),
]
SHOW_OPTIONS = [
    ("double_esc", "Esc x2 (Default)"),
    ("double_ctrl", "Ctrl x2"),
    ("double_alt", "Alt x2"),
    ("double_shift", "Shift x2"),
    ("alt_space", "Alt + Space"),
    ("none", "Only with hold key"),
]
LISTEN_OPTIONS = [
    ("space", "Space (Default)"),
    ("enter", "Enter"),
    ("f8", "F8"),
    ("f9", "F9"),
    ("f10", "F10"),
    ("ralt", "Right Alt"),
]
MUSIC_OPTIONS = [
    ("backspace", "Backspace (Default)"),
    ("f6", "F6"),
    ("f7", "F7"),
    ("insert", "Insert"),
]
DEFAULTS = {"hold_key": "alt", "show_hotkey": "double_esc", "listen_hotkey": "space", "music_hotkey": "backspace"}

ESC, SPACE, TAB, ENTER, BACK = 0x1B, 0x20, 0x09, 0x0D, 0x08
CTRL, ALT, SHIFT, WIN = {0x11, 0xA2, 0xA3}, {0x12, 0xA4, 0xA5}, {0x10, 0xA0, 0xA1}, {0x5B, 0x5C}
RCTRL, LALT, RALT = 0xA3, 0xA4, 0xA5
LISTEN_VK = {"space": SPACE, "enter": ENTER, "f8": 0x77, "f9": 0x78, "f10": 0x79, "ralt": RALT}
MUSIC_VK = {"backspace": BACK, "insert": 0x2D, "f6": 0x75, "f7": 0x76}

TWICE = 0.40   # seconds between the two presses of a double press
REPEAT = 1.2   # a key held down reports itself again sooner than this; later it is a new press


def options(rows, hold):
    """The choices that make sense with this hold key."""
    if hold == "off":
        return [r for r in rows if r[0] != "none"]
    return [r for r in rows if r[0] not in ("alt_space", "ralt") or rows is HOLD_OPTIONS]


def label(rows, key_id):
    return next((text for k, text in rows if k == key_id), rows[0][1]).replace(" (Default)", "")


def hint(settings):
    """One line that says how to dictate right now."""
    hold = settings["hold_key"]
    if hold == "off":
        return f"{label(SHOW_OPTIONS, settings['show_hotkey'])} to show  •  {label(LISTEN_OPTIONS, settings['listen_hotkey'])} to speak"
    k, listen = label(HOLD_OPTIONS, hold), settings["listen_hotkey"]
    return f"{k} + {label(LISTEN_OPTIONS, 'space' if listen == 'ralt' else listen)} to speak  •  {k} + Esc for the bubble"


class Keys:
    """Feed it every key; it returns True when the key belongs to vixie and must not reach the app in front.

    `say(event)` gets the wishes: toggle_listen, toggle_show, start_listen, stop_listen, cancel_listen, arm,
    esc_armed, cycle_mode, dismiss, toggle_music, toggle_music_if_free, used, cover_alt.
    """

    def __init__(self, settings, say):
        self.say = say
        self.last = 0.0         # when the last key came
        self._down = {}         # key -> when it was last reported down
        self._ours = set()      # keys whose press was ours: their repeats and their release are too
        self._tap = (None, 0.0) # the last first half of a double press
        self.use(settings)

    def use(self, settings):
        s = {**DEFAULTS, **{k: settings[k] for k in DEFAULTS if settings.get(k)}}
        self.hold, self.show, self.listen, self.music = s["hold_key"], s["show_hotkey"], s["listen_hotkey"], s["music_hotkey"]
        if self.hold != "off":
            if self.listen == "ralt":
                self.listen = "space"
            if self.show == "alt_space":
                self.show = "none"
        elif self.show == "none":
            self.show = "double_esc"  # there must be one way in

    def combos(self):
        """(event, key) of everything that works together with the hold key."""
        if self.hold == "off":
            return []
        return [("toggle_listen", LISTEN_VK[self.listen]), ("toggle_show", ESC), ("toggle_music", MUSIC_VK[self.music])]

    def _held(self, mods):
        """Is exactly the hold key down? AltGr reports itself as Ctrl + Alt, so writing @ or € never counts."""
        ctrl, alt, other = mods & CTRL, mods & ALT, mods & (SHIFT | WIN)
        if other:
            return False
        if self.hold == "alt":
            return bool(alt) and not ctrl
        if self.hold == "ralt":
            return RALT in alt and LALT not in alt
        if self.hold == "rctrl":
            return RCTRL in ctrl and len(ctrl & {0xA2, 0xA3}) == 1 and not alt
        return self.hold == "ctrl_alt" and bool(ctrl) and bool(alt)

    def _twice(self, vk, now):
        """True on the second quick press of the same key with nothing in between."""
        last, at = self._tap
        if last == vk and now - at <= TWICE:
            self._tap = (None, 0.0)
            return True
        self._tap = (vk, now)
        return False

    def press(self, vk, down, mods, now, state, *, typed=True, panel=False, hover=False, after_paste=False, menu=False):
        """mods: the Ctrl, Alt, Shift and Windows keys that are down besides this one.
        typed: False when a program sent the key (screen keyboard, key remapper, text expander)."""
        self.last = now
        if not down:
            self._down.pop(vk, None)
            if vk in self._ours:
                self._ours.discard(vk)
                return True
            return False
        again = now - self._down.get(vk, -9.0) < REPEAT
        # A release can get lost (locked screen, a Windows password prompt): forget keys that went silent
        self._down = {k: t for k, t in self._down.items() if now - t < 8.0}
        self._down[vk] = now
        if again:
            return vk in self._ours
        self._ours.discard(vk)
        if self._tap[0] is not None and self._tap[0] != vk:
            self._tap = (None, 0.0)  # Ctrl+C, Ctrl+V is not "Ctrl twice"
        if self._new(vk, mods - {vk}, now, state, typed, panel, hover, after_paste, menu):
            self._ours.add(vk)
            return True
        return False

    def reported(self, vk, now):
        """Windows itself reports a press of a hotkey (see _run_key_hook). True when it is news. The key may still be
        held: from now on it is ours, so that its repeats never count as a second press, which would stop a recording
        half a second after it began."""
        news = now - self._down.get(vk, -9.0) >= REPEAT
        self._down[vk] = now
        self._ours.add(vk)
        return news

    def _new(self, vk, mods, now, state, typed, panel, hover, after_paste, menu):
        if self.hold != "off" and self._held(mods):
            for event, key in self.combos():
                if vk == key:
                    if mods & ALT:
                        self.say("cover_alt")  # else the app opens its menu when Alt comes up, and the text field is lost
                    self.say(event)
                    return True

        if state == "copied" and vk == 0x56 and mods and not mods - CTRL:
            self.say("used")  # Ctrl + V: the app in front gets it as always
            return False
        plain = not mods
        if vk == ESC and plain:
            if state == "listening":
                self.say("cancel_listen")
                return True
            if state == "armed":
                self.say("esc_armed")
                return True

        if state != "listening" and self._show_wanted(vk, mods, now):
            if self.show == "alt_space":
                self.say("cover_alt")
                self.say("esc_armed" if state == "armed" else "arm")
            else:
                self.say("arm")
            return True

        # Without a hold key the music key is a double press, and typing always comes first
        if self.hold == "off" and vk == MUSIC_VK[self.music] and plain and typed:
            if state not in ("listening", "processing") and self._twice(vk, now):
                if self.music in ("f6", "f7") or panel or state == "armed" or (state in ("music", "note") and hover):
                    self.say("toggle_music")
                    return True
                self.say("toggle_music_if_free")
            return False

        # The bubble came back by itself: the next keys belong to the text
        writing = after_paste and self.hold != "off" and not panel
        alone = not (mods - ALT) if self.listen == "ralt" else plain
        if vk == LISTEN_VK[self.listen] and alone and not (writing and state == "armed"):
            if state == "listening":
                self.say("stop_listen")
                return True
            if state == "armed" or (panel and state != "processing"):
                self.say("start_listen")
                return True
        elif vk == TAB and plain and (state == "listening" or (state == "armed" and not writing)):
            self.say("cycle_mode")
            return True
        if state == "armed" and not menu and (0x30 <= vk <= 0x5A or vk == ENTER or (writing and vk in (SPACE, TAB, BACK))):
            self.say("dismiss")
        return False

    def _show_wanted(self, vk, mods, now):
        group = {"double_esc": {ESC}, "double_ctrl": CTRL, "double_alt": ALT, "double_shift": SHIFT}.get(self.show)
        if group is None:
            return self.show == "alt_space" and vk == SPACE and bool(mods & ALT) and not mods - ALT
        return vk in group and not mods - group and self._twice(vk, now)
