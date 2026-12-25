"""Playing along in games: which game is in front, and what is happening in it.

It only uses what Windows tells every program: the name of the window in front, the sound the computer plays and
the game controller. Nothing is read from the game's memory, nothing is put into the game, and nothing is sent.

    front_game()   the game in front, or None
    GameMind       turns sound into an act (steering, sword, cover ...) and events (crash, siren, explosion ...)
    Hands          what the player does with the controller or the steering keys
"""
import ctypes
import ctypes.wintypes as wt
import math
import os
import re
import time

import numpy as np

# --------------------------------------------------------------------------- which game
# Part of the program's name -> kind of game. The kind only says what is likely; the sound decides.
KNOWN = {
    "racing": ("forza", "needforspeed", "nfs", "assettocorsa", "acc", "ac2-win64", "f1_", "dirtrally", "dirt5", "wrc", "beamng", "gran turismo", "thecrew",
               "ridge", "wreckfest", "trackmania", "projectcars", "pcars", "rfactor", "iracing", "raceroom", "motogp", "ride4", "ride5", "burnout",
               "grid", "hotwheels", "carx", "eurotrucks2", "amtrucks", "snowrunner", "mudrunner", "asphalt", "rocketleague"),
    "open": ("gta", "playgtav", "watchdogs", "watch_dogs", "sleepingdogs", "hkship", "saintsrow", "mafia", "justcause", "cyberpunk2077", "thedivision", "farcry", "dyinglight",
             "daysgone", "lapdnoire", "lanoire"),
    "western": ("rdr2", "rdr.exe", "redemption"),
    "shooter": ("cs2", "csgo", "valorant", "tslgame", "pubg", "cod", "callofduty", "modernwarfare", "blackops", "warzone", "r5apex", "apex", "fortnite", "overwatch", "rainbowsix",
                "bf4", "bf1", "bfv", "bf2042", "bf6", "battlefield", "halo", "doom", "doometernal", "doomthedarkages", "destiny2", "borderlands", "helldivers", "escapefromtarkov", "deltaforce", "squad", "hll-", "thefinals", "discovery-",
                "marvelrivals", "marvel-win64", "freefire", "hd-player", "left4dead", "payday", "deadlock", "crysis", "metro", "haloinfinite", "titanfall", "warframe"),
    "sword": ("eldenring", "nightreign", "darksouls", "sekiro", "ghostoftsushima", "ghostofyotei", "sotc", "witcher", "assassin", "acvalhalla", "acmirage", "acshadows", "acorigins", "acodyssey",
              "blackmyth", "b1-win64", "wukong", "phantomblade", "pbz", "nioh", "wolong", "liesofp", "lop-", "gow", "godofwar", "ragnarok", "devilmaycry", "dmc", "chivalry", "mordhau", "forhonor", "bannerlord", "kingdomcome",
              "monsterhunter", "stellarblade", "khazan", "crimsondesert", "lordsofthefallen", "hades", "nier", "ninjagaiden", "princeofpersia", "tombraider", "sottr", "horizonzerodawn", "horizonforbiddenwest", "avatarfop"),
    "magic": ("hogwarts", "skyrim", "oblivion", "bg3", "baldur", "diablo", "pathofexile", "dota2", "league of legends", "leagueclient", "wow", "worldofwarcraft", "ffxiv", "finalfantasy", "ff7r", "ff16", "genshin",
              "yuanshen", "starrail", "zenless", "wutheringwaves", "client-win64", "avowed", "dragonage", "divinity", "lostark", "persona", "metaphor", "expedition33", "smite"),
    "fight": ("tekken", "polaris-win64", "streetfighter", "mortalkombat", "mk1", "mk11", "mk12", "brawlhalla", "multiversus", "dbfighterz", "dragonball", "sparkingzero", "guiltygear", "wwe", "ufc", "undisputed", "spider-man", "spiderman", "milesmorales", "batman",
              "yakuza", "likeadragon", "sifu", "naruto", "kof", "granblue", "hulk", "avengers"),
    "sport": ("fifa", "fc24", "fc25", "fc26", "fc27", "pes20", "efootball", "nba2k", "madden", "cricket", "footballmanager", "fm2", "topspin", "nhl"),
    "build": ("minecraft", "javaw", "terraria", "valheim", "rust", "rustclient", "ark", "shootergame", "satisfactory", "factorio", "factorygame", "subnautica", "palworld", "sonsoftheforest", "theforest", "7daystodie", "stardew",
              "roblox", "noman", "nms", "astroneer", "raft", "enshrouded", "grounded", "conansandbox", "lego", "cities", "planetcoaster", "thesims", "ts4_", "simcity", "farmingsimulator", "anno"),
    "flight": ("flightsimulator", "msfs", "x-plane", "xplane", "dcs", "warthunder", "aces", "worldofwarplanes", "ace7game", "starcitizen", "elitedangerous", "elitedangerous64", "projectwingman", "everspace"),
    "boat": ("seaofthieves", "sotgame", "worldofwarships", "skullandbones", "uboat", "raftgame", "dredge"),
}
# Short names that could be part of anything only count when the whole name is the same
WHOLE = {"acc", "gow", "wow", "ark", "raft", "rust", "doom", "grid", "ufc", "wwe", "kof", "dmc", "dcs", "nms", "cod", "metro", "hades", "nier", "smite", "squad", "cities", "aces", "anno", "lego", "pbz", "apex", "wrc", "nfs",
         "halo", "sifu", "uboat", "crysis", "metaphor", "persona", "destiny2", "mk1", "mk11", "mk12", "fc24", "fc25", "fc26", "fc27", "cs2", "rdr2", "bg3", "ridge", "nhl", "javaw", "ride4", "ride5", "mafia", "naruto", "hulk", "avengers", "grounded", "cricket"}
# Never a game, whatever Windows thinks: browsers, players, launchers, tools
NOT_GAMES = ("chrome", "msedge", "firefox", "brave", "opera", "vivaldi", "explorer", "vlc", "wmplayer", "mpc-", "potplayer", "mpv", "spotify", "steam", "steamwebhelper", "epicgameslauncher", "eadesktop", "ealauncher", "origin",
             "battle.net", "riotclient", "galaxyclient", "ubisoftconnect", "upc", "playnite", "rockstarlauncher", "launcher", "socialclubhelper", "discord", "obs64", "obs32", "teams", "ms-teams", "zoom", "powerpnt", "winword", "excel", "acrobat",
             "photoshop", "illustrator", "afterfx", "adobe", "figma", "blender", "resolve", "code", "claude", "cursor", "devenv", "unityhub", "unity", "unrealeditor", "godot", "wallpaper", "nvidia", "shadowplay", "applicationframehost",
             "searchhost", "shellexperiencehost", "startmenuexperiencehost", "lockapp", "mstsc", "anydesk", "teamviewer", "vmware", "virtualbox", "pythonw", "python", "vixie", "whatsapp", "telegram", "overlord", "crashhandler", "setup", "installer")
FOLDERS = ("\\steamapps\\common\\", "\\epic games\\", "\\xboxgames\\", "\\riot games\\", "\\rockstar games\\", "\\ubisoft game launcher\\games\\", "\\ea games\\", "\\gog galaxy\\games\\", "\\gog games\\", "\\games\\", "\\battle.net games\\")
CLASSES = ("UnrealWindow", "UnityWndClass", "grcWindow", "sgaWindow", "Valve001", "SDL_app", "CryENGINE", "Respawn001", "GLFW30", "LWJGL")

_user, _kernel = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
_user.GetForegroundWindow.restype = wt.HWND
_user.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
_user.GetClassNameW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
_user.GetAsyncKeyState.argtypes, _user.GetAsyncKeyState.restype = [ctypes.c_int], ctypes.c_short
_kernel.OpenProcess.argtypes, _kernel.OpenProcess.restype = [wt.DWORD, wt.BOOL, wt.DWORD], wt.HANDLE
_kernel.QueryFullProcessImageNameW.argtypes = [wt.HANDLE, wt.DWORD, wt.LPWSTR, ctypes.POINTER(wt.DWORD)]
_kernel.CloseHandle.argtypes = [wt.HANDLE]


def kind_of(name):
    """'forzahorizon6.exe' -> 'racing'; None when the name says nothing."""
    base = os.path.splitext(name.lower())[0]
    packed = base.replace(" ", "").replace("_", "").replace("-", "")
    for kind, parts in KNOWN.items():
        for part in parts:
            if part in WHOLE:
                if re.fullmatch(re.escape(part) + r"r?(2k)?\d*", packed):  # and its later parts: GoWR, DMC5, WWE2K24
                    return kind
            elif base.startswith(part) or (len(part) > 5 and (part in base or part.replace("_", "").replace("-", "").replace(" ", "") in packed)):
                return kind
    return None


def is_tool(name):
    base = os.path.splitext(name.lower())[0]
    return any(base == t or (len(t) > 4 and t in base) for t in NOT_GAMES)


def judge(path, window_class, covers, exclusive, windows_knows):
    """The kind of game this window is, or None. Everything it needs comes in, so every case can be tested."""
    name = os.path.basename(path or "").lower()
    if name:
        kind = kind_of(name)
        if kind and not ("launcher" in name or "crash" in name or "setup" in name):
            return kind
        if is_tool(name):
            return None
        low = path.lower().replace("/", "\\")
        if covers and (windows_knows or any(f in low for f in FOLDERS)):
            return "any"
    if exclusive or (covers and window_class.startswith(CLASSES)):
        return "any"
    return None


class Game:
    __slots__ = ("name", "kind", "exclusive")

    def __init__(self, name, kind, exclusive=False):
        self.name, self.kind, self.exclusive = name, kind, exclusive

    def __eq__(self, other):
        return isinstance(other, Game) and (self.name, self.kind, self.exclusive) == (other.name, other.kind, other.exclusive)

    def __hash__(self):
        return hash((self.name, self.kind))


_paths = {}     # process id -> path of its program
_known_to_windows = (-999.0, frozenset())


def _windows_list():
    """Windows keeps its own list of games on this computer, for its game bar."""
    global _known_to_windows
    now = time.monotonic()
    if now - _known_to_windows[0] < 120.0:
        return _known_to_windows[1]
    import winreg
    found = set()
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"System\GameConfigStore\Children") as root:
            for i in range(winreg.QueryInfoKey(root)[0]):
                try:
                    with winreg.OpenKey(root, winreg.EnumKey(root, i)) as key:
                        found.add(str(winreg.QueryValueEx(key, "MatchedExeFullPath")[0]).lower())
                except OSError:
                    pass
    except OSError:
        pass
    _known_to_windows = (now, frozenset(found))
    return _known_to_windows[1]


def _path_of(hwnd):
    pid = wt.DWORD(0)
    _user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if not pid.value:
        return ""
    if pid.value in _paths:
        return _paths[pid.value]
    path, h = "", _kernel.OpenProcess(0x1000, False, pid.value)  # may only ask for the name, nothing else
    if h:
        buf, size = ctypes.create_unicode_buffer(600), wt.DWORD(600)
        if _kernel.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
            path = buf.value
        _kernel.CloseHandle(h)
    if len(_paths) > 200:
        _paths.clear()
    _paths[pid.value] = path
    return path


def front_game(covers_screen, exclusive):
    """The game in front right now, or None. covers_screen(hwnd) and exclusive() come from vixie_music."""
    hwnd = _user.GetForegroundWindow()
    if not hwnd:
        return None
    path, cls = _path_of(hwnd), ctypes.create_unicode_buffer(64)
    _user.GetClassNameW(hwnd, cls, 64)
    alone = exclusive()
    kind = judge(path, cls.value, covers_screen(hwnd), alone, path.lower() in _windows_list())
    return Game(os.path.basename(path).lower() or cls.value, kind, alone) if kind else None


# --------------------------------------------------------------------------- what is happening
# How likely each act is in each kind of game, and what it does when nothing special is heard
ACTS = ("pad", "wheel", "sword", "bow", "wand", "gloves", "cover", "horse", "plane", "ball", "pick", "boat")
LIKELY = {
    "racing": ("wheel", {"wheel": 3.0}),
    "open": ("pad", {"wheel": 1.5, "cover": 1.2, "plane": 0.9, "boat": 0.8, "gloves": 0.4}),
    "western": ("pad", {"horse": 2.0, "cover": 1.4, "gloves": 0.4, "boat": 0.5}),
    "shooter": ("cover", {"cover": 2.5, "wheel": 0.7}),
    "sword": ("sword", {"sword": 2.5, "bow": 1.6, "horse": 1.6, "wand": 0.7}),
    "magic": ("wand", {"wand": 2.0, "sword": 1.2, "bow": 1.0, "horse": 0.8, "plane": 0.0}),
    "fight": ("gloves", {"gloves": 2.5, "sword": 0.5}),
    "sport": ("ball", {"ball": 3.0}),
    "build": ("pick", {"pick": 2.0, "sword": 0.6, "bow": 0.7, "boat": 0.6, "wheel": 0.5}),
    "flight": ("plane", {"plane": 3.0, "cover": 0.4}),
    "boat": ("boat", {"boat": 2.5, "cover": 0.8, "sword": 0.6}),
    "any": ("pad", {a: 1.0 for a in ACTS[1:]}),
}
# Which sounds speak for which act, and how much
SPEAKS = {
    "wheel": {"engine": 1.0, "skid": 1.0},
    "cover": {"shot": 1.0, "boom": 0.4},
    "sword": {"blade": 1.6, "swing": 1.2},
    "bow": {"arrow": 1.6},
    "wand": {"fire": 0.8, "swing": 0.3},
    "gloves": {"punch": 1.0},
    "horse": {"horse": 1.2},
    "plane": {"air": 1.0},
    "ball": {"crowd": 1.0, "referee": 0.8},
    "pick": {"tools": 1.2},
    "boat": {"water": 0.9},
}
STAYS = {"wheel": 7.5, "cover": 7.0, "horse": 4.0, "plane": 6.0, "ball": 8.0}  # seconds an act outlasts its sound; else 5
ENOUGH = 0.16   # evidence an act needs
HOLD = 2.5      # seconds an act lasts at least
# Events: sound, how clear it must be, seconds until the same can happen again
EVENTS = {"siren": (("siren",), 0.30, 3.0), "boom": (("boom",), 0.35, 1.6), "crash": (("crash",), 0.25, 1.6), "skid": (("skid",), 0.22, 0.9),
          "cheer": (("crowd",), 0.45, 5.0), "roar": (("roar",), 0.35, 5.0)}


class GameMind:
    """Fed with the sound of the game and, two or three times a second, with what the recogniser makes of it."""
    BARS, SIZE = 26, 1024

    def __init__(self, rate, kind="any"):
        from vixie_ears import SoundTagger
        self.rate, self.kind = rate, kind
        self.recent = np.zeros(SoundTagger.need(rate), np.float32)  # the last second, for the recogniser
        self.t = 0.0
        self.quiet = 0.0
        self.level = self.usual = 0.0     # loudness now (0..1), and what is normal in this game
        self.bars = [0.0] * self.BARS
        self.hits, self.hit = 0, 0.0      # sudden loud moments, counted, and how strong the last one was
        self._peak = 1e-3
        self._since_hit = 9.0
        hz = np.fft.rfftfreq(self.SIZE, 1.0 / rate)
        at = np.searchsorted(hz, np.geomspace(45, 12000, self.BARS + 1))
        self._cuts = [slice(int(a), max(int(a) + 1, int(b))) for a, b in zip(at, at[1:])]
        self._win = np.hanning(self.SIZE).astype(np.float32)
        self.act, self.age = LIKELY[kind][0], 99.0
        self.proof = {a: 0.0 for a in ACTS[1:]}
        self.event, self.events = "", 0   # the last event and how many there were
        self.siren = 0.0
        self.engine = 0.0
        self._waits = {}

    def feed(self, x):
        """About 25 times a second. Cheap on purpose: one small transform each time."""
        if x.ndim == 2:
            x = x.mean(axis=1)
        if not len(x):
            return
        dt = len(x) / self.rate
        self.t += dt
        self._since_hit += dt
        self.recent = np.concatenate((self.recent, x))[-len(self.recent):]
        rms = float(np.sqrt(np.mean(x * x)))
        self.quiet = self.quiet + dt if rms < 1.5e-4 else 0.0
        self._peak = max(self._peak * 0.5 ** (dt / 12.0), rms, 1e-3)
        now = (rms / self._peak) ** 0.7
        if now > 0.5 and now > self.usual * 1.55 + 0.06 and self._since_hit > 0.22:
            self.hits, self.hit, self._since_hit = self.hits + 1, min(1.0, now), 0.0
        self.usual += (now - self.usual) * (1.0 - math.exp(-dt / 0.9))
        self.level += (now - self.level) * (1.0 - math.exp(-dt / (0.04 if now > self.level else 0.18)))
        mag = np.abs(np.fft.rfft(self.recent[-self.SIZE:] * self._win))
        fall = math.exp(-dt / 0.16)
        for i, c in enumerate(self._cuts):
            db = 20.0 * math.log10(float(mag[c].max()) / (self._peak * self.SIZE * 0.25) + 1e-6) + 0.5 * i
            self.bars[i] = max(self.bars[i] * fall, min(1.0, max(0.0, (db + 36.0) / 40.0)) ** 1.5)

    def hear(self, found, dt):
        """found: score 0..1 of each group in vixie_ears.GAME_GROUPS."""
        dt = min(dt, 1.5)
        self.age += dt
        if self.t > 2.0 and float(np.sqrt(np.mean(self.recent * self.recent))) < 0.10 * self._peak:
            found = {}  # a loading screen: the recogniser turns up the volume and would imagine things
        usual, likely = LIKELY[self.kind]
        for act in self.proof:
            now = max(found.get(s, 0.0) * w for s, w in SPEAKS[act].items())
            tau = 0.45 if now > self.proof[act] else STAYS.get(act, 5.0)
            self.proof[act] += (now - self.proof[act]) * (1.0 - math.exp(-dt / tau))
        self.engine += (max(found.get("engine", 0.0), found.get("skid", 0.0)) - self.engine) * (1.0 - math.exp(-dt / 0.8))
        self.siren += (found.get("siren", 0.0) - self.siren) * (1.0 - math.exp(-dt / 0.8))
        weight = {a: self.proof[a] * likely.get(a, 0.0) for a in self.proof}
        best = max(weight, key=weight.get)
        now, clear = weight.get(self.act, 0.0), weight[best] > ENOUGH
        if self.age > HOLD:
            if clear and best != self.act and (self.act == usual or weight[best] > 1.25 * now):
                self.act, self.age = best, 0.0
            elif not clear and self.act != usual and now < 0.6 * ENOUGH:
                self.act, self.age = usual, 0.0
        # Events. A quiet game with one clear sound counts as much as a loud one
        for name in list(self._waits):
            self._waits[name] -= dt
            if self._waits[name] <= 0:
                del self._waits[name]
        for name, (sounds, clear, pause) in EVENTS.items():
            if name in self._waits or max(found.get(s, 0.0) for s in sounds) < clear:
                continue
            if name == "cheer" and self.kind not in ("sport", "fight", "racing", "any"):
                continue
            if name in ("skid", "crash") and self.act not in ("wheel", "plane", "boat"):
                continue
            if name == "siren" and self.kind not in ("open", "racing", "shooter", "any"):
                continue
            self._waits[name] = pause
            self.event, self.events = name, self.events + 1
            break


# --------------------------------------------------------------------------- the player's hands
class _Pad(ctypes.Structure):
    _fields_ = [("packet", wt.DWORD), ("buttons", wt.WORD), ("lt", ctypes.c_ubyte), ("rt", ctypes.c_ubyte),
                ("lx", ctypes.c_short), ("ly", ctypes.c_short), ("rx", ctypes.c_short), ("ry", ctypes.c_short)]


class Hands:
    """steer -1..1, gas 0..1, brake 0..1 from the controller, or from the arrow keys and WASD while steering."""
    def __init__(self):
        self.steer = self.gas = self.brake = 0.0
        self.pressed = 0       # how many buttons were pressed so far
        self.pad = False
        self._look = 0.0
        self._slot = None
        self._buttons = 0
        self._x = None
        for dll in ("xinput1_4", "xinput9_1_0"):
            try:
                self._x = ctypes.WinDLL(dll).XInputGetState
                break
            except OSError:
                pass

    def _controller(self):
        if self._x is None:
            return None
        p, now = _Pad(), time.monotonic()
        if self._slot is not None:
            if self._x(self._slot, ctypes.byref(p)) == 0:
                return p
            self._slot = None
        if now < self._look:
            return None
        self._look = now + 3.0  # asking for one that is not there is slow
        for i in range(4):
            if self._x(i, ctypes.byref(p)) == 0:
                self._slot = i
                return p
        return None

    def read(self, dt, steering):
        p = self._controller()
        self.pad = p is not None
        steer = gas = brake = 0.0
        if p is not None:
            raw = p.lx / 32767.0
            steer = 0.0 if abs(raw) < 0.18 else (raw - math.copysign(0.18, raw)) / 0.82
            gas, brake = p.rt / 255.0, p.lt / 255.0
            self.pressed += bin(p.buttons & ~self._buttons).count("1")
            self._buttons = p.buttons
        if steering and abs(steer) < 0.05 and gas < 0.05:
            down = lambda *keys: any(_user.GetAsyncKeyState(k) & 0x8000 for k in keys)
            steer = steer or float(down(0x44, 0x27)) - float(down(0x41, 0x25))
            gas, brake = max(gas, float(down(0x57, 0x26))), max(brake, float(down(0x53, 0x28)))
        k = 1.0 - math.exp(-dt / 0.09)
        self.steer += (max(-1.0, min(1.0, steer)) - self.steer) * k
        self.gas += (gas - self.gas) * k
        self.brake += (brake - self.brake) * k
