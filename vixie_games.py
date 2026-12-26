# vixie. Copyright (C) 2026 Vivek Chandarana <https://vivekchandarana.in>
# SPDX-License-Identifier: GPL-3.0-only
# This notice must be preserved in all copies and modified versions. Additional terms: see NOTICE.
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
import threading
import time

import numpy as np

from vixie_eyes import SIZE, SceneEyes, cover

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
BROWSERS = ("chrome", "msedge", "firefox", "brave", "opera", "opera_gx", "launcher_opera", "vivaldi", "arc", "zen", "chromium", "yandex", "whale", "maxthon", "waterfox", "librewolf", "duckduckgo", "samsunginternet")
# Small programs around a game that carry its name
HELPERS = ("launcher", "crash", "setup", "unlock", "trainer", "modengine", "modmanager", "modloader", "patcher", "updater", "savemanager", "saveeditor", "config", "uninstall", "cheat")
# Game sites, as they sign the title of their pages
SITES = re.compile(r"(?i)(\bpoki\b|\bcrazy ?games\b|\by8\b|\bminiclip\b|\bkongregate\b|\barmor ?games\b|\bnewgrounds\b|\bitch\.io\b|\bnow\.gg\b|\bcool ?math ?games\b|\bfriv\b|\bsilver ?games\b|"
                   r"\bgamepix\b|\bkizi\b|\baddicting ?games\b|\blagged\b|\bplayhop\b|\b1001 ?(free )?games\b|\bagame\b|\bunblocked games\b|\bgame ?jolt\b|\bpogo\b|\bplays\.org\b|\bgeforce now\b|\bxbox cloud gaming\b|"
                   r"\bamazon luna\b|\bboosteroid\b|\bkrunker|\bslither\.io|\bagar\.io|\bshell shockers\b|\b1v1\.lol|\bsmash karts\b|\bpaper\.io|\bdiep\.io|\bsurviv|\bzombs|\bvenge\.io|\bev\.io\b|"
                   r"\bplay (it |now |this game )?(online )?(for free|free)( online)?\b|\bplay online\b|\bfree online games?\b)")
# Pages about games are no games
PAGES = re.compile(r"(?i)(youtube|google (search|suche)|- (google|bing|search|suche)\b|\bbing\b|twitch|reddit|github|gmail|wikipedia|facebook|instagram|pinterest|whatsapp|discord|steam community|(?<!no )download\b|\breview|\bnews\b|walkthrough|gameplay)")
# What a title says about the kind of game. Whole words only
WORDS = (
    ("racing", "car cars drift drifting drifter race races racing racer rally moto motor motorbike motorcycle bike biker parking park truck trucks driving driver drive kart karts karting highway traffic stunt stunts taxi bus formula speed turbo nitro hill climb wheels vehicle"),
    ("sport", "football soccer basketball cricket penalty kick goal goals tennis golf volleyball hockey baseball bowling pool billiards striker league cup heads"),
    ("shooter", "shoot shooter shooting gun guns sniper strike war army warfare soldier zombie zombies fps commando bullet bullets shockers krunker tank tanks battle royale combat hitman"),
    ("archer", "archer archers archery arrow arrows bow bowmasters"),
    ("sword", "sword swords ninja knight knights samurai blade katana viking gladiator slash slice slicer"),
    ("fight", "boxing boxer fight fighter fighting fighters wrestling wrestle punch karate kungfu ragdoll slap brawl"),
    ("build", "craft crafting mine miner mining block blocks build builder building farm farming digger dig"),
    ("flight", "plane planes flight airplane aircraft helicopter pilot flying fly drone"),
    ("boat", "boat boats ship ships pirate pirates sailing sea fishing"),
    ("magic", "wizard wizards magic witch witches spell dragon"),
)
_WORDS = tuple((kind, frozenset(words.split())) for kind, words in WORDS)
FOLDERS = ("\\steamapps\\common\\", "\\epic games\\", "\\xboxgames\\", "\\riot games\\", "\\rockstar games\\", "\\ubisoft game launcher\\games\\", "\\ea games\\", "\\gog galaxy\\games\\", "\\gog games\\", "\\games\\", "\\battle.net games\\")
CLASSES = ("UnrealWindow", "UnityWndClass", "grcWindow", "sgaWindow", "Valve001", "SDL_app", "CryENGINE", "Respawn001", "GLFW30", "LWJGL")

_user, _kernel = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
_user.GetForegroundWindow.restype = wt.HWND
_user.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
_user.GetClassNameW.argtypes = _user.GetWindowTextW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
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


def browser_game(title):
    """The kind of game in the open tab, from its title; None when it is no game."""
    title = re.sub(r"\s[-\u2013\u2014]\s[^-\u2013\u2014|]*(chrome|edge|firefox|brave|opera|vivaldi)[^|]*$", "", title or "", flags=re.I)
    if not title or PAGES.search(title) or not SITES.search(title):
        return None
    words = re.findall(r"[a-z]+", title.lower())
    for kind, some in _WORDS:
        if any(w in some for w in words):
            return kind
    return "any"


def is_tool(name):
    base = os.path.splitext(name.lower())[0]
    return any(base == t or (len(t) > 4 and t in base) for t in NOT_GAMES)


def judge(path, window_class, covers, exclusive, windows_knows):
    """The kind of game this window is, or None. Everything it needs comes in, so every case can be tested."""
    name = os.path.basename(path or "").lower()
    if name:
        kind = kind_of(name)
        if kind and not any(w in name for w in HELPERS):
            return kind
        if is_tool(name) or kind:
            return None
        low = path.lower().replace("/", "\\")
        if covers and (windows_knows or any(f in low for f in FOLDERS)):
            return "any"
    if exclusive or (covers and window_class.startswith(CLASSES)):
        return "any"
    return None


class Game:
    """soft: a game in a browser tab. It leaves the computer free, and the hotkeys and clicks stay as they are."""
    __slots__ = ("name", "kind", "exclusive", "soft")
    show = full = False

    def __init__(self, name, kind, exclusive=False, soft=False):
        self.name, self.kind, self.exclusive, self.soft = name, kind, exclusive, soft

    def mind(self, rate):
        return GameMind(rate, self.kind, vehicles_in(self.name, self.kind))

    def __eq__(self, other):
        return isinstance(other, Game) and (self.name, self.kind, self.exclusive, self.soft) == (other.name, other.kind, other.exclusive, other.soft)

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
    return path_of_process(pid.value) if pid.value else ""


def path_of_process(number):
    if number in _paths:
        return _paths[number]
    path, h = "", _kernel.OpenProcess(0x1000, False, number)  # may only ask for the name, nothing else
    if h:
        buf, size = ctypes.create_unicode_buffer(600), wt.DWORD(600)
        if _kernel.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
            path = buf.value
        _kernel.CloseHandle(h)
    if len(_paths) > 200:
        _paths.clear()
    _paths[number] = path
    return path


def front_game(covers_screen, exclusive):
    """The game in front right now, or None. covers_screen(hwnd) and exclusive() come from vixie_music."""
    hwnd = _user.GetForegroundWindow()
    if not hwnd:
        return None
    path, cls = _path_of(hwnd), ctypes.create_unicode_buffer(64)
    _user.GetClassNameW(hwnd, cls, 64)
    if os.path.splitext(os.path.basename(path).lower())[0] in BROWSERS:
        title = ctypes.create_unicode_buffer(300)
        _user.GetWindowTextW(hwnd, title, 300)
        kind = browser_game(title.value)
        return Game("browser", kind, False, True) if kind else None
    alone = exclusive()
    kind = judge(path, cls.value, covers_screen(hwnd), alone, path.lower() in _windows_list())
    return Game(os.path.basename(path).lower() or cls.value, kind, alone) if kind else None


# --------------------------------------------------------------------------- what is happening
# How likely each act is in each kind of game, and what it does when nothing special is heard
ACTS = ("pad", "wheel", "sword", "bow", "wand", "gloves", "cover", "aim", "horse", "plane", "heli", "ball", "pick", "boat", "knife", "swing", "swim", "bike", "board")
LIKELY = {
    "racing": ("wheel", {"wheel": 3.0, "bike": 3.0}),
    "open": ("pad", {"wheel": 1.5, "cover": 1.2, "plane": 1.2, "heli": 1.5, "boat": 0.8, "gloves": 0.4, "ball": 0.3, "bike": 1.5, "swim": 1.0, "swing": 1.0, "knife": 0.8}),
    "western": ("pad", {"horse": 2.0, "cover": 1.4, "gloves": 0.4, "boat": 0.5, "swim": 0.8, "knife": 0.8}),
    "shooter": ("cover", {"cover": 2.5, "wheel": 0.9, "heli": 0.9, "plane": 0.7, "knife": 2.0, "bike": 0.6, "swim": 0.6, "swing": 0.4}),
    "sword": ("sword", {"sword": 2.5, "bow": 1.6, "horse": 1.6, "wand": 0.7, "swim": 0.8, "swing": 0.8}),
    "magic": ("wand", {"wand": 2.0, "sword": 1.2, "bow": 1.0, "horse": 0.8, "plane": 0.0, "swim": 0.8, "swing": 0.6}),
    "fight": ("gloves", {"gloves": 2.5, "sword": 0.5, "swing": 2.0, "swim": 0.8}),
    "sport": ("ball", {"ball": 3.0, "board": 2.0, "bike": 1.0}),
    "build": ("pick", {"pick": 2.0, "sword": 0.6, "bow": 0.7, "boat": 0.6, "wheel": 0.5, "swim": 1.0, "swing": 0.4, "knife": 0.8}),
    "flight": ("plane", {"plane": 3.0, "heli": 3.0, "cover": 0.4}),
    "boat": ("boat", {"boat": 2.5, "cover": 0.8, "sword": 0.6, "swim": 1.0, "knife": 0.8}),
    "archer": ("bow", {"bow": 2.5, "sword": 0.6, "swim": 0.8, "swing": 0.8}),
    "any": ("pad", {a: 1.0 for a in ACTS[1:] if a != "aim"}),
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
    "heli": {"heli": 1.0},
    "ball": {"crowd": 1.0, "referee": 0.8},
    "pick": {"tools": 1.2},
    "boat": {"water": 0.9},
    "bike": {"engine": 1.0, "skid": 1.0},
    "knife": {}, "swing": {}, "swim": {}, "board": {},
    "aim": {},
}
SEEN_ONLY = ("knife", "swing", "swim", "bike", "board")  # no sound tells these from others: the picture has to show them
SAME = {"aim": "gun", "down": "menu", "none": "foot", "climb": "foot"}  # scenes that mean the same for vixie
# Heavy steps and blows sound a little like arrows, hooves and fire too: a faint hint does not count
FAINT = {"bow": 0.50, "horse": 0.42, "wand": 0.36, "pick": 0.30}
STAYS = {"wheel": 7.5, "cover": 7.0, "horse": 4.0, "plane": 6.0, "heli": 5.0, "ball": 8.0}  # seconds an act outlasts its sound; else 5
# Things one sits in. Traffic, a passing helicopter or a river sound just the same from outside (measured in GTA), so in
# games where one also walks the player's hands have to say that they drive
SEATS = ("wheel", "bike", "plane", "heli", "boat")
ON_FOOT = ("open", "western", "shooter", "sword", "magic", "build", "any")
# What one can sit in, game by game. A big gun near the camera looks like a dashboard, and W with taps on A and D is how one
# walks: so a game without cars must never show one. Games that are not listed can have everything their kind has
VEHICLES = {
    (): ("valorant", "cs2", "csgo", "rainbowsix", "overwatch", "doom", "doometernal", "doomthedarkages", "marvelrivals", "marvel-win64", "left4dead", "payday", "deadlock", "escapefromtarkov", "titanfall", "thedivision",
         "terraria", "stardew", "planetcoaster", "thesims", "ts4_", "simcity", "cities", "anno", "theforest", "7daystodie"),
    ("wheel",): ("r5apex", "apex", "destiny2", "borderlands", "helldivers", "metro", "thefinals", "discovery-", "freefire", "cyberpunk2077", "mafia", "lapdnoire", "lanoire", "daysgone", "dyinglight", "satisfactory",
                 "factorygame", "factorio", "farmingsimulator", "enshrouded", "astroneer", "noman", "nms"),
    ("wheel", "boat"): ("tslgame", "pubg", "sleepingdogs", "hkship", "saintsrow", "watchdogs", "watch_dogs", "crysis"),
    ("wheel", "heli"): ("squad", "hll-", "deltaforce"),
    ("plane",): ("warframe",),
    ("boat",): ("minecraft", "javaw", "valheim", "raft", "sonsoftheforest", "subnautica", "rdr2", "rdr.exe", "redemption", "conansandbox"),
}


def vehicles_in(name, kind):
    """The seats this game has, or None when nothing is known about it."""
    if name == "browser":
        return {"racing": ("wheel",), "flight": ("plane", "heli"), "boat": ("boat",), "any": None}.get(kind, ())
    base = os.path.splitext((name or "").lower())[0]
    packed = base.replace(" ", "").replace("_", "").replace("-", "")
    hits = [(len(w), seats) for seats, games in VEHICLES.items() for w in games
            if (re.fullmatch(re.escape(w) + r"r?(2k)?\d*", packed) if w in WHOLE else base == w or w in name.lower())]
    return max(hits, key=lambda q: q[0])[1] if hits else None


AIMS = {"open": "aim", "western": "aim", "shooter": "aim", "archer": "bow"}  # what holding the left trigger aims
# How long after the press the game has to answer with a sound, seconds. A bow answers when the button is let go
ANSWERS = {"sword": 0.40, "knife": 0.30, "gloves": 0.35, "pick": 0.40, "bow": 0.35, "wand": 0.70}
ENOUGH = 0.16   # evidence an act needs
HOLD = 2.5      # seconds an act lasts at least
# Events: sound, how clear it must be, seconds until the same can happen again
EVENTS = {"siren": (("siren",), 0.30, 3.0), "boom": (("boom",), 0.35, 1.6), "crash": (("crash",), 0.25, 1.6), "skid": (("skid",), 0.22, 0.9),
          "cheer": (("crowd",), 0.45, 5.0), "roar": (("roar",), 0.35, 5.0)}


class GameMind:
    """Fed with the sound of the game and, two or three times a second, with what the recogniser makes of it."""
    BARS, SIZE = 26, 1024

    def __init__(self, rate, kind="any", seats=None):
        """seats: what one can sit in in this game, see VEHICLES. None: everything its kind has."""
        from vixie_ears import SoundTagger
        self.rate, self.kind = rate, kind
        self.never = () if seats is None else tuple(a for a in SEATS if a not in seats and not (a == "bike" and "wheel" in seats))
        self.likely = {a: w for a, w in LIKELY[kind][1].items() if a not in self.never}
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
        self.pad = False                  # is it played with a controller?
        self.driving = 0.0                # seconds for which the player still counts as driving
        self.aiming = False
        self._gas_t = self._walk_t = self._aim_t = self._run_t = 0.0
        self._turns, self._turned = 0.0, False
        self._on_foot = 8.0
        self._aim_left = 0.0
        self.danger = 0.0                 # how much is going on: shots, bangs, crashes
        self._fight_t = self._calm_t = 0.0
        self._hurt = False
        self._safe_t = 99.0               # seconds since it was knocked out
        self._phew_wait = 0.0
        self.seen = {}                    # what the pictures show, each 0..1, calmed over the last looks
        self.place = ""                   # the clear winner: an act, "foot", "menu", or "" while unsure
        self._place_age = 99.0
        self._clicks, self._fire_t = None, 0.0
        # A press alone is no shot: with a knife in the hand, an empty gun, in a menu or knocked out nothing is fired.
        # So a shot is a press and, right after it, the bang of the game itself
        self.clock, self.wake = time.perf_counter, None  # wake: called when a bang is heard
        self.look, self._held, self._firing = None, False, False  # look: called when something is pressed. The press only says when to look, never what to do
        self.bang, self._bang_done, self._press, self._open = -9.0, -9.0, -9.0, False
        self.gun = 0.5                    # is there a gun in the player's hands? 0..1
        self._env = np.zeros(14, np.float32)
        self._half = None                 # a loud moment at the very end of a piece of sound
        self._loud = [(-9.0, 0.0)]        # the last second of loudness: (when, how loud)
        self._pressed = 0
        self._asks, self._was_held = [], False  # presses the game has not answered yet: (when, how loud it was before)
        self._aimed = self._plays = self._own = False
        self.shooting, self._shoot_left = False, 0.0  # the player fires, without looking through the sights

    def remember(self, old):
        """The same game on another speaker, or its first sound: what was seen so far still counts."""
        for name in ("seen", "place", "_place_age", "gun", "act", "age", "pad", "driving", "hits", "events", "event", "_safe_t"):
            setattr(self, name, getattr(old, name))
        self.seen = dict(old.seen)

    def watch(self, scenes, dt):
        """scenes: what one look at the picture says, see vixie_eyes. Pictures decide where one is; sounds only help."""
        likely = self.likely
        found, scenes = scenes, {}
        for n, v in found.items():
            n = SAME.get(n, n)
            scenes[n] = scenes.get(n, 0.0) + v
        for n in scenes:
            if n in self.never:
                scenes[n] = 0.0
            elif self.kind != "any" and likely.get(n, 0.0) <= 0.0 and n not in ("foot", "menu") and not (n in ("gun", "scope", "knife") and (AIMS.get(self.kind) == "aim" or self.kind in ("build", "boat"))):
                scenes[n] *= 0.03  # the kind of game is known: a knight's game has no aeroplanes
            elif n in SEATS and self.kind in ON_FOOT and self.proof[n] < 0.10 and not (self.driving and self.pad):
                scenes[n] *= 0.45  # it looks like a seat, but nothing of it is heard: only a very clear picture counts
        total = sum(scenes.values()) or 1.0
        scenes = {n: v / total for n, v in scenes.items()}
        fresh = not self.seen or self._place_age > 6.0
        for n in set(scenes) | set(self.seen):
            v, old = scenes.get(n, 0.0), self.seen.get(n, 0.0)
            # What is in the hands changes in a moment. Getting into a car takes longer, and one wrong look must not do it
            tau = 1.1 if v > old and (n in SEATS or n in SEEN_ONLY and n != "knife") else 0.45
            self.seen[n] = v if fresh else old + (v - old) * (1.0 - math.exp(-min(dt, 3.0) / tau))
        self._place_age = 0.0
        best = max(self.seen, key=self.seen.get)
        if self.seen[best] > 0.55:
            self.place = best
        elif self.seen.get(self.place, 0.0) < 0.30:
            self.place = ""
        armed = self.place in ("gun", "scope")
        here = "foot" if armed else self.place
        if armed:
            self.gun = 1.0
        elif self.place in ("knife", "foot", "menu", *SEATS):
            self.gun = 0.0  # it sees that there is none, whatever is pressed
        usual = LIKELY[self.kind][0]
        if here in self.proof and (likely.get(here, 0.0) > 0.0 or self.kind == "any") and not (self.aiming or self.shooting):
            if self.act != here and (self.age > 0.8 or here == "knife"):
                self.act, self.age = here, 0.0
        elif here == "foot" and (self.kind in ON_FOOT or self.act in SEEN_ONLY) and self.act in (*SEATS, *SEEN_ONLY):
            self.driving = 0.0
            self.act, self.age = usual, 0.0
        if armed and AIMS.get(self.kind, "aim") == "aim" and self.act not in ("gun", "aim"):
            self.act, self.age = "gun", 0.0  # it holds what the player holds

    def _instead(self, usual):
        """The gun is put away: straight to what is seen now, without anything in between."""
        here = self.place if self._place_age < 3.0 else ""
        return here if here in self.proof and (self.likely.get(here, 0.0) > 0.0 or self.kind == "any") else usual

    def _attack(self, hands, dt):
        """The robot strikes or fires in the moment the button goes down, not when the sound arrives."""
        self._fire_t += dt
        presses = hands.clicks + (getattr(hands, "others", 0) if self.act in ANSWERS and self.act != "bow" else 0)
        new = 0 if self._clicks is None else max(0, presses - self._pressed)  # all presses since the last picture, however short
        self._clicks, self._pressed = hands.clicks, presses
        if self.place in ("menu", *SEATS) or self.act in SEATS or self.act not in ("aim", "gun", "cover", "sword", "knife", "gloves", "pick", "bow", "wand"):
            return
        if self.act not in ANSWERS:
            self._asks, self._was_held = [], hands.attack
            return  # guns: see _shots
        now, wait = self.clock(), ANSWERS[self.act]
        went = self._was_held and not hands.attack if self.act == "bow" else new > 0
        self._was_held = hands.attack
        if went or self.act == "bow" and new > 0 and not hands.attack:
            before = [v for at, v in self._loud if now - 0.30 < at < now - 0.02]
            self._asks = (self._asks + [(now, float(np.median(before)) if before else 0.0)])[-6:]
        self._asks = [a for a in self._asks if now - a[0] < wait + 0.12]
        if self._asks:
            at, before = self._asks[0]
            answer = max((v for t, v in self._loud if at < t < at + wait), default=0.0)
            # Louder than just before. A game without any sound cannot answer: there it has to see the thing in the hands
            if answer > 1.45 * before + 0.03 * self._peak or (self.t == 0.0 or self.quiet > 8.0) and self.place == self.act:
                self._asks.pop(0)
                self.hits, self.hit, self._fire_t, self._since_hit = self.hits + 1, 1.0, 0.0, 0.0

    def _shots(self, hands, dt):
        """True in the moment the player's own gun goes off."""
        now, bang = self.clock(), self.bang
        if self._clicks is not None and hands.clicks != self._clicks:
            self._press, self._open = now, True
        if not hands.attack:
            self._own = False
        looks = self._place_age < 3.0
        if looks and self.place in ("knife", "menu", *SEATS):
            self._open, self._own, self._bang_done = False, False, bang
            return False  # somebody else fired
        if looks and self.place and self.place not in ("gun", "scope") and self.proof["cover"] < 0.25 and self.seen.get("gun", 0.0) + self.seen.get("scope", 0.0) < 0.15:
            if self._open and now - self._press > 0.45:
                self._open = False
            return False  # a thump, but neither the eyes nor the ears know of a gun. The next look may still find one
        if self.gun < 0.5 and not looks:
            self.gun = min(0.5, self.gun + dt / 8.0)
        soon = 0.17  # a gun answers at once; what bangs later belongs to somebody else
        if bang > self._bang_done and bang > self._press - 0.03 and (bang - self._press < soon or hands.attack and (self.gun >= 1.0 or self._own and self.proof["cover"] >= 0.25)) and now - bang < 0.4:
            self._bang_done, self._open, self.gun, self._own = bang, False, 1.0, True  # _own: a burst that began with the player's shot
            return True
        if self._open and now - self._press > 0.30:  # no bang at all: a knife, an empty gun, a menu, knocked out
            self._open, self.gun = False, self.gun if looks and self.place in ("gun", "scope") else max(0.0, self.gun - 0.5)
        return False

    def play(self, hands, dt):
        """What the player's hands say, with every picture."""
        if hands.aim != self._held or self._clicks is not None and hands.clicks != self._clicks:
            if self.look is not None:
                self.look()
        self._held, self._firing = hands.aim, hands.attack
        if hands.pad and (hands.raw_gas > 0.2 or hands.raw_brake > 0.2 or abs(hands.steer) > 0.2 or abs(hands.forward) > 0.3):
            self.pad = True
        elif hands.typing:
            self.pad = False
        if self.pad:
            # The gas is held for long, a gun is fired in bursts, and who walks pushes the stick forward
            shooting = self.proof["cover"] > 0.30
            self._gas_t = self._gas_t + dt if hands.raw_gas > 0.35 and not shooting else 0.0
            self._walk_t = self._walk_t + dt if abs(hands.forward) > 0.6 and hands.raw_gas < 0.15 and hands.raw_brake < 0.15 else max(0.0, self._walk_t - dt)
        else:
            # Who drives with the keys holds W and taps A and D. Who walks turns with the mouse, and sprints with shift
            turning = hands.keys_forward and hands.keys_turn
            self._turns = max(0.0, self._turns - dt / 6.0) + (1.0 if turning and not self._turned else 0.0)
            self._turned = turning
            self._gas_t = self._gas_t + dt if hands.keys_forward and not hands.sprint else 0.0
            self._run_t = self._run_t + dt if hands.keys_forward and hands.sprint else 0.0
            self._walk_t = 9.0 if self._run_t > 0.7 else max(0.0, self._walk_t - dt)
            if self._turns < 1.2 and not self.driving:
                self._gas_t = min(self._gas_t, 2.4)
        self.driving = max(0.0, self.driving - dt)
        self._place_age += dt
        self._plays = True
        self.age += dt
        if hands.paused:  # the next look says whether a menu opened or closed
            self.place, self._aim_t, self._aim_left = "menu", 0.0, 0.0
        if self._place_age > 6.0:
            self.place = ""
        if self.pad and self.place in SEATS and self._walk_t > 1.0 and self.kind in ON_FOOT and max(self.seen.get(a, 0.0) for a in SEATS) < 0.85:
            self.place = "foot"  # just got out, the car is still in the picture
            for a in SEATS:
                self.seen[a] = 0.4 * self.seen.get(a, 0.0)
            if self.act in SEATS:
                self.act, self.age = LIKELY[self.kind][0], 0.0
        if self.place in SEATS:
            self.driving = max(self.driving, 3.0)
        elif self.place not in ("", "menu"):
            self.driving = self._gas_t = 0.0
        if self._gas_t > (0.6 if self.driving else 2.6) and (self.pad or self.proof["wheel"] > 0.30 and self._place_age > 6.0):
            self.driving = 14.0  # the hands of somebody who drives. They only support what is seen or heard
        if self._walk_t > 2.0 or len(self.never) == len(SEATS):
            self.driving = 0.0
        what = AIMS.get(self.kind) or ("aim" if self.kind == "any" and self.proof["cover"] > 0.25 or self.kind in ("any", "build", "boat") and self.place in ("gun", "scope") else None)
        if what is None:
            self.aiming = self.shooting = self._aimed = False
            self._aim_t = self._aim_left = self._shoot_left = 0.0
            if self.act in ("gun", "aim"):
                self.act, self.age = self._instead(LIKELY[self.kind][0]), 0.0
        else:
            if self.place:
                seated = self.place in SEATS or self.place == "menu"
            else:  # brake and aim are the same button: only who was on foot just now, or shoots, can aim
                seated = self.act in SEATS or self.driving > 0.0 and self.proof["wheel"] > 0.10 or self.pad and self._on_foot <= 0.0
            seated = seated or self.proof["heli"] > 0.6  # the triggers of a helicopter
            self._on_foot = 8.0 if self._walk_t > 0.5 or self.aiming or self.proof["cover"] > 0.25 else 0.0 if hands.raw_gas > 0.35 and self.proof["cover"] < 0.12 else max(0.0, self._on_foot - dt)
            # With the mouse the right button only aims. On a controller the same trigger is the brake of a car: look twice
            patience = 0.8 if what != "aim" else 0.28 if self.pad and self.kind != "shooter" else 0.0 if self.kind == "shooter" else 0.06
            gun = what != "aim" or (self.gun >= 1.0 or self.proof["cover"] > 0.25 if self._place_age > 3.0 or not self.place else self.place in ("gun", "scope"))  # a knife has no sights
            self._aim_t = self._aim_t + dt if (hands.aim or self.place == "scope") and gun and not seated and (what == "aim" or self.pad) else 0.0
            stays = 4.0 if what != "aim" else 1.4 if self.pad and self.kind != "shooter" else 0.30
            if self._aim_t > patience:
                self._aim_left, self._aimed = stays, True
            else:
                if self._aimed and hands.tapped and what == "aim":
                    self._aim_left = 1.2  # only a short tap: in many games the sights stay up then
                self._aimed, self._aim_left = False, max(0.0, self._aim_left - dt)
            self.aiming = self._aim_left > 0.0
            fired = self._shots(hands, dt) and what == "aim" and not seated
            self._shoot_left = 0.9 if fired else max(0.0, self._shoot_left - dt)
            if fired:
                self.hits, self.hit, self._since_hit = self.hits + 1, 1.0, 0.0
            self.shooting = self._shoot_left > 0.0 and not seated and not self.aiming
            held = self.place in ("gun", "scope") and self._place_age < 3.0
            if self.aiming and self.act != what:
                self.act, self.age = what, 0.0
            elif self.shooting and self.act != "gun":
                self.act, self.age = "gun", 0.0
            elif held and what == "aim" and self.act in ("aim", "cover") and not self.aiming:
                self.act, self.age = "gun", 0.0
            elif not held and (self.act == "aim" and not self.aiming or self.act == "gun" and not self.shooting):
                self.act, self.age = self._instead("cover" if self.proof["cover"] > ENOUGH or self.kind == "shooter" else LIKELY[self.kind][0]), 0.0
        self._attack(hands, dt)

    def see(self, down, hurt):
        """What the screen says: the big red message of a lost life, and red edges when it is close to that."""
        if down:
            if self._safe_t > 9.0:
                self._tell("down")
            self._safe_t, self._hurt, self._fight_t, self.danger = 0.0, False, 0.0, 0.0
            self.driving = self._gas_t = self._aim_left = 0.0
            self.proof = {a: 0.0 for a in self.proof}
        elif hurt:
            self._hurt = True
            self._calm_t = 0.0

    def _tell(self, name):
        self.event, self.events = name, self.events + 1

    def _relief(self, found, dt):
        """After a long fight, or after nearly losing, and then a few quiet seconds alive."""
        self._safe_t += dt
        self._phew_wait = max(0.0, self._phew_wait - dt)
        loud = max(found.get("shot", 0.0), found.get("boom", 0.0), found.get("crash", 0.0), 0.7 * found.get("roar", 0.0))
        self.danger += (loud - self.danger) * (1.0 - math.exp(-dt / (1.2 if loud > self.danger else 5.0)))
        if self.danger > 0.30:
            self._fight_t += dt
        self._calm_t = self._calm_t + dt if loud < 0.12 else 0.0
        if self._calm_t > 3.5 and (self._hurt or self._fight_t > 14.0):
            if self._safe_t > 15.0 and self._phew_wait <= 0.0 and not self.aiming:
                self._phew_wait = 60.0
                self._tell("phew")
            self._hurt, self._fight_t = False, 0.0
        elif self._calm_t > 12.0:
            self._fight_t = 0.0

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
        self._listen(x, dt)
        if now > 0.5 and now > self.usual * 1.55 + 0.06 and self._since_hit > 0.22 and self.act not in ("aim", "gun", *ANSWERS):
            self.hits, self.hit, self._since_hit = self.hits + 1, min(1.0, now), 0.0
        self.usual += (now - self.usual) * (1.0 - math.exp(-dt / 0.9))
        self.level += (now - self.level) * (1.0 - math.exp(-dt / (0.04 if now > self.level else 0.18)))
        mag = np.abs(np.fft.rfft(self.recent[-self.SIZE:] * self._win))
        fall = math.exp(-dt / 0.16)
        for i, c in enumerate(self._cuts):
            db = 20.0 * math.log10(float(mag[c].max()) / (self._peak * self.SIZE * 0.25) + 1e-6) + 0.5 * i
            self.bars[i] = max(self.bars[i] * fall, min(1.0, max(0.0, (db + 36.0) / 40.0)) ** 1.5)

    def _listen(self, x, dt):
        """Is there a bang in the newest sound? Loud at once, and with a thump: the swish of a knife has none."""
        hop = max(1, int(self.rate * 0.004))
        n = len(x) // hop
        if not n:
            return
        new = np.sqrt((x[:n * hop].reshape(n, hop) ** 2).mean(axis=1) + 1e-12)
        env = np.concatenate((self._env, new)).astype(np.float32)
        end = self.clock()
        self._loud = [q for q in self._loud if q[0] > end - 1.1] + [(end - (n - i) * 0.004, float(v)) for i, v in enumerate(new) if i % 2 == 0]
        if self._asks and self.wake is not None and new.max() > 1.45 * self._asks[0][1] + 0.03 * self._peak:
            self._wake_up()
        half, self._half = self._half, None
        if half is not None and self._thump(np.concatenate((half[1], x))[:1024]):
            self.bang = half[0]
            self._bang_heard()
        for i in range(len(self._env), len(env)):
            when = end - (len(env) - i) * 0.004
            if when - self.bang < 0.055 or env[i] < 0.10 * self._peak or env[i] < 1.8 * env[i - 12:i - 1].mean() + 2e-3:  # silenced guns are quiet
                continue
            a = (i - len(self._env)) * hop
            if len(x) - a < 640:  # too little of it is here to judge: the next piece of sound decides
                self._half = when, x[a:].copy()
                break
            if self._thump(x[a:a + 1024]):
                self.bang = when
                self._bang_heard()
        self._env = env[-14:]

    def _thump(self, piece):
        """A shot has weight below 500 Hz, a blade in the air has none."""
        power = np.abs(np.fft.rfft(piece * np.hanning(len(piece)))) ** 2
        return power[:max(2, int(500 * len(piece) / self.rate))].sum() > 0.10 * power.sum()

    def _bang_heard(self):
        """Drawn at once only when the player may have fired it. In a loud fight every other bang would cost pictures for nothing."""
        if self._firing or self.clock() - self._press < 0.3:
            self._wake_up()

    def _wake_up(self):
        try:
            if self.wake is not None:
                self.wake()
        except RuntimeError:
            self.wake = None  # vixie is closing

    def hear(self, found, dt):
        """found: score 0..1 of each group in vixie_ears.GAME_GROUPS."""
        dt = min(dt, 1.5)
        if not self._plays:
            self.age += dt  # else play() counts, also while the game is silent
        if self.t > 2.0 and float(np.sqrt(np.mean(self.recent * self.recent))) < 0.10 * self._peak:
            found = {}  # a loading screen: the recogniser turns up the volume and would imagine things
        usual, likely = LIKELY[self.kind][0], self.likely
        for act in self.proof:
            now = max((found.get(s, 0.0) * w for s, w in SPEAKS[act].items() if found.get(s, 0.0) >= FAINT.get(act, 0.0) or act == usual), default=0.0)
            if act == "wheel":
                now *= 1.0 - found.get("air", 0.0)  # an aircraft counts as a vehicle too
            elif act == "plane":
                now = max(0.0, now - found.get("heli", 0.0))
            slow = act in SEATS and self.kind in ON_FOOT and not self.driving
            tau = (2.2 if slow else 0.45) if now > self.proof[act] else (3.0 if slow else STAYS.get(act, 5.0))
            self.proof[act] += (now - self.proof[act]) * (1.0 - math.exp(-dt / tau))
        self.engine += (max(found.get("engine", 0.0), found.get("skid", 0.0)) - self.engine) * (1.0 - math.exp(-dt / 0.8))
        self.siren += (found.get("siren", 0.0) - self.siren) * (1.0 - math.exp(-dt / 0.8))
        weight = {a: self.proof[a] * likely.get(a, 0.0) for a in self.proof}
        if self.kind in ON_FOOT:
            for a in SEATS:
                if not self.driving and (self.pad or self.proof[a] < (0.50 if a == "wheel" else 0.80)):
                    weight[a] = 0.0
            if self.act == "wheel" and self.proof["heli"] < 0.85:
                weight["heli"] = 0.0  # the police is above the car
        if self.kind == "shooter" and self.seen and self._place_age < 6.0:
            for a in SEATS:
                if self.seen.get(a, 0.0) < 0.20:
                    weight[a] = 0.0  # it sounds a little like an engine, but there is nothing of the kind to see
        for a in (*self.never, *SEEN_ONLY):
            weight[a] = 0.0
        if self.place:
            for a in SEATS:
                if a != self.place and (self.kind in ON_FOOT or self.place in SEATS):
                    weight[a] = 0.0
            if self.place in weight and (likely.get(self.place, 0.0) > 0.0 or self.kind == "any"):
                weight[self.place] = max(weight[self.place], 1.5 * self.seen[self.place])
        self._relief(found, dt)
        best = max(weight, key=weight.get)
        now, clear = weight.get(self.act, 0.0), weight[best] > ENOUGH
        if self.aiming or self.shooting or self.place in ("menu", "gun", "scope") or self.place == self.act and self._place_age < 3.0:
            pass  # the hands decide, and a menu changes nothing
        elif self.age > HOLD:
            if clear and best != self.act and (self.act == usual or weight[best] > 1.25 * now):
                self.act, self.age = best, 0.0
            elif not clear and self.act != usual and now < 0.6 * ENOUGH and not (self.act in SEATS and self.driving):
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
            if name in ("skid", "crash") and self.act not in SEATS:
                continue
            if name == "siren" and self.kind not in ("open", "racing", "shooter", "any"):
                continue
            self._waits[name] = pause
            if self._safe_t > 5.5:  # knocked out
                self._tell(name)
            break


# --------------------------------------------------------------------------- the player's hands
class _Pad(ctypes.Structure):
    _fields_ = [("packet", wt.DWORD), ("buttons", wt.WORD), ("lt", ctypes.c_ubyte), ("rt", ctypes.c_ubyte),
                ("lx", ctypes.c_short), ("ly", ctypes.c_short), ("rx", ctypes.c_short), ("ry", ctypes.c_short)]


class _Buttons(threading.Thread):
    """Looks at the two mouse buttons and the triggers about 250 times a second, so that not even the quickest click is
    missed, and calls `moved` in the same moment. Only while a game is in front: it ends a second after the last question."""

    def __init__(self, hands):
        super().__init__(daemon=True)
        self.hands, self.asked = hands, time.monotonic()
        self.start()

    def run(self):
        h, pad = self.hands, _Pad()
        fire, aim, faces = None, None, 0
        while time.monotonic() - self.asked < 1.0:
            down = _user.GetAsyncKeyState
            f, a, slot = bool(down(0x01) & 0x8000), bool(down(0x02) & 0x8000), h._slot
            if slot is not None and h._x(slot, ctypes.byref(pad)) == 0:
                f, a = f or pad.rt > 90 or bool(pad.buttons & 0x0200), a or pad.lt > 90
            if fire is None:
                fire, aim = f, a
            news = f != fire or a != aim
            if f and not fire:
                h.clicks += 1
            face = pad.buttons & 0xE000 if slot is not None else 0  # B, X, Y: every game uses them differently, its sound decides
            if face & ~faces:
                h.others += 1
                news = True
            faces = face
            if a and not aim:
                h._aim_at, h.tapped = time.monotonic(), False
            elif aim and not a:
                h.tapped = time.monotonic() - h._aim_at < 0.18
            fire, aim = f, a
            h._fire, h._aims = f, a
            if news and h.moved is not None:
                try:
                    h.moved()
                except RuntimeError:
                    return  # vixie is closing
            time.sleep(0.004)


class Hands:
    """steer -1..1, gas 0..1, brake 0..1, aim from the controller, or from the arrow keys and WASD while steering."""
    def __init__(self):
        self.steer = self.gas = self.brake = 0.0
        self.pressed = 0       # how many buttons were pressed so far
        self.pad = self.aim = self.typing = self.attack = self.paused = False
        self._pause_down = False
        self.clicks = 0        # how often the attack was pressed so far
        self.others = 0        # B, X and Y of a controller
        self.tapped = False    # the last aiming was only a short tap
        self.moved = None      # called by the watcher the moment a button moves
        self._watch, self._fire, self._aims, self._aim_at = None, False, False, 0.0
        self.raw_gas = self.raw_brake = self.forward = 0.0
        self.keys_forward = self.keys_turn = self.sprint = False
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
        watch = self._watch  # it may end at any moment, so it is only asked once
        if watch is None or not watch.is_alive():
            self._fire = self._aims = False  # whatever was held before the player went away
            watch = self._watch = _Buttons(self)
        watch.asked = time.monotonic()
        p = self._controller()
        self.pad = p is not None
        steer = gas = brake = 0.0
        self.forward = 0.0
        if p is not None:
            self.forward = p.ly / 32767.0
            raw = p.lx / 32767.0
            steer = 0.0 if abs(raw) < 0.18 else (raw - math.copysign(0.18, raw)) / 0.82
            gas, brake = p.rt / 255.0, p.lt / 255.0
            self.pressed += bin(p.buttons & ~self._buttons).count("1")
            self._buttons = p.buttons
        down = lambda *keys: any(_user.GetAsyncKeyState(k) & 0x8000 for k in keys)
        self.raw_gas, self.raw_brake = gas, brake
        self.keys_forward, self.keys_turn, self.sprint = down(0x57, 0x26), down(0x41, 0x44, 0x25, 0x27), down(0x10)
        self.typing = self.keys_forward or self.keys_turn or down(0x53)
        self.aim = self._aims or brake > 0.5 or down(0x02)  # left trigger, right mouse button
        pause = down(0x1B) or p is not None and bool(p.buttons & 0x0010)  # Esc or Start
        self.paused, self._pause_down = pause and not self._pause_down, pause
        self.attack = self._fire or gas > 0.5 or down(0x01) or p is not None and bool(p.buttons & 0x0200)  # right trigger or bumper, left button
        if steering and abs(steer) < 0.05 and gas < 0.05:
            steer = steer or float(down(0x44, 0x27)) - float(down(0x41, 0x25))
            gas, brake = max(gas, float(down(0x57, 0x26))), max(brake, float(down(0x53, 0x28)))
        k = 1.0 - math.exp(-dt / 0.04)
        self.steer += (max(-1.0, min(1.0, steer)) - self.steer) * k
        self.gas += (gas - self.gas) * k
        self.brake += (brake - self.brake) * k


# --------------------------------------------------------------------------- the end of a life
# Own handles: other parts of vixie describe the same Windows functions differently, and that must not mix
_gdi = ctypes.WinDLL("gdi32")
_own_user = ctypes.WinDLL("user32")
_own_user.GetDC.restype = ctypes.c_void_p
for _f in (_gdi.CreateCompatibleDC, _gdi.CreateDIBSection, _gdi.SelectObject):
    _f.restype = ctypes.c_void_p


class Eye:
    """Looks at a tiny copy of the screen about once a second, in memory only: is there the big red message most games
    show when a life is lost ("WASTED", "YOU DIED"), or red edges because it is close to that?"""
    W, H = 96, 54
    bubble = None  # where vixie itself is on the screen: x, y, width, height

    def __init__(self):
        self._scenes = None
        self._down = self._n = self._black = 0
        self._usual = None

    def grab(self, whole=False, size=None):
        """The middle of the game's window, or the whole of it, as a tiny picture. None when that is not possible."""
        rect = wt.RECT()
        hwnd = _user.GetForegroundWindow()
        if not hwnd or not _user.GetWindowRect(wt.HWND(hwnd), ctypes.byref(rect)):
            return None
        x, y, w, h = rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top
        if w < 600 or h < 400:
            return None
        W, H = size or (self.W, self.H)
        gdi = _gdi
        screen = ctypes.c_void_p(_own_user.GetDC(None))
        mem = ctypes.c_void_p(gdi.CreateCompatibleDC(screen))
        head = (ctypes.c_int * 10)(40, W, -H, 1 | 32 << 16)
        bits = ctypes.c_void_p()
        bmp = ctypes.c_void_p(gdi.CreateDIBSection(mem, head, 0, ctypes.byref(bits), None, 0))
        try:
            if not bmp.value or not bits.value:
                return None
            old = ctypes.c_void_p(gdi.SelectObject(mem, bmp))
            px, py, pw, ph = (x, y, w, h) if whole else (x + w // 4, y + int(h * 0.36), w // 2, int(h * 0.28))
            gdi.SetStretchBltMode(mem, 3 if whole and not size else 4)  # 4 mixes all pixels, so thin letters are not lost
            ok = gdi.StretchBlt(mem, 0, 0, W, H, screen, px, py, pw, ph, 0x00CC0020)
            gdi.GdiFlush()
            raw = (ctypes.c_ubyte * (W * H * 4)).from_address(bits.value)
            found = np.frombuffer(raw, np.uint8).reshape(H, W, 4)[:, :, 2::-1].astype(np.float32) if ok else None
            gdi.SelectObject(mem, old)
            if found is not None and size and self.bubble:
                bx, by, bw, bh = self.bubble
                cover(found, ((bx - x) / w, (by - y) / h, (bx + bw - x) / w, (by + bh - y) / h))
            return found
        finally:
            if bmp.value:
                gdi.DeleteObject(bmp)
            gdi.DeleteDC(mem)
            _own_user.ReleaseDC(None, screen)

    @staticmethod
    def message(a):
        """a: the middle of the screen. Red letters in the centre of a dark or colourless stripe?"""
        r, m = a[..., 0], np.maximum(a[..., 1], a[..., 2])
        h, w = r.shape
        grey = a.mean(axis=2)
        # The thin kind: a black stripe over the whole width, with small red letters that slowly appear
        rows = grey.mean(axis=1)
        stripe = grey[h // 2 - 5:h // 2 + 6]
        around = min(rows[:8].mean(), rows[-8:].mean())
        striped = around > 22.0 and stripe.mean() < 0.62 * around and float(np.percentile(stripe, 90)) < 0.9 * around
        red = (r > 1.3 * m + 5) & (r > 28) if striped else (r > 62) & (r > 1.75 * m + 8)
        part = float(red.mean())
        if not (0.005 if striped else 0.012) < part < 0.30:
            return False
        ys, xs = np.nonzero(red)
        left, right = np.percentile(xs, (3, 97)) / w
        top, bottom = np.percentile(ys, (3, 97)) / h
        if abs((left + right) / 2 - 0.5) > 0.09 or not 0.14 < right - left < 0.95 or bottom - top > 0.62 or right - left < 0.9 * (bottom - top):
            return False
        columns = red[:, int(left * w):int(right * w) + 1].any(axis=0).mean()
        band = slice(int(top * h), int(bottom * h) + 1)
        rest = a[band][~red[band]]
        if len(rest) < 40 or columns < (0.4 if striped else 0.55):
            return False
        colour = float((rest.max(axis=1) - rest.min(axis=1)).mean())
        return colour < 26.0 and float(rest.mean()) < 120.0

    def edges(self, a):
        """a: the whole screen. Do its left and right edges turn red, compared with how this game usually looks?"""
        n = self.W // 12
        side = np.concatenate((a[8:-8, :n], a[8:-8, -n:]), axis=1)
        mid = a[14:-14, self.W // 3:-self.W // 3]
        red = lambda q: float((q[..., 0] - 0.5 * (q[..., 1] + q[..., 2])).mean())
        now = red(side) - red(mid)
        if self._usual is None:
            self._usual = now
        hurt = now > 34.0 and now > self._usual + 26.0
        self._usual += (now - self._usual) * (0.01 if hurt else 0.08)
        return hurt

    def scene(self):
        """What kind of moment the game shows, or None."""
        if self._scenes is None:
            self._scenes = SceneEyes()
        found = self.grab(True, (SIZE, SIZE))
        if found is None:
            return None
        self._black = self._black + 1 if float(found.std()) < 1.0 else 0
        if self._black >= 4:  # not a dark moment: Windows does not let anybody see this game
            return None
        return self._scenes.scenes(found)

    def look(self):
        """(lost a life, close to it). Every third look is for the edges."""
        self._n = (self._n + 1) % 3
        found = self.grab(self._n == 0)
        if found is None:
            return False, False
        if self._n == 0:
            return False, self.edges(found)
        self._down = self._down + 1 if self.message(found) else 0
        return self._down >= 2, False
