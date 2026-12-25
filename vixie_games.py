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
        return GameMind(rate, self.kind)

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
ACTS = ("pad", "wheel", "sword", "bow", "wand", "gloves", "cover", "aim", "horse", "plane", "heli", "ball", "pick", "boat")
LIKELY = {
    "racing": ("wheel", {"wheel": 3.0}),
    "open": ("pad", {"wheel": 1.5, "cover": 1.2, "plane": 1.2, "heli": 1.5, "boat": 0.8, "gloves": 0.4, "ball": 0.3}),
    "western": ("pad", {"horse": 2.0, "cover": 1.4, "gloves": 0.4, "boat": 0.5}),
    "shooter": ("cover", {"cover": 2.5, "wheel": 0.9, "heli": 0.9, "plane": 0.7}),
    "sword": ("sword", {"sword": 2.5, "bow": 1.6, "horse": 1.6, "wand": 0.7}),
    "magic": ("wand", {"wand": 2.0, "sword": 1.2, "bow": 1.0, "horse": 0.8, "plane": 0.0}),
    "fight": ("gloves", {"gloves": 2.5, "sword": 0.5}),
    "sport": ("ball", {"ball": 3.0}),
    "build": ("pick", {"pick": 2.0, "sword": 0.6, "bow": 0.7, "boat": 0.6, "wheel": 0.5}),
    "flight": ("plane", {"plane": 3.0, "heli": 3.0, "cover": 0.4}),
    "boat": ("boat", {"boat": 2.5, "cover": 0.8, "sword": 0.6}),
    "archer": ("bow", {"bow": 2.5, "sword": 0.6}),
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
    "aim": {},
}
# Heavy steps and blows sound a little like arrows, hooves and fire too: a faint hint does not count
FAINT = {"bow": 0.50, "horse": 0.42, "wand": 0.36, "pick": 0.30}
STAYS = {"wheel": 7.5, "cover": 7.0, "horse": 4.0, "plane": 6.0, "heli": 5.0, "ball": 8.0}  # seconds an act outlasts its sound; else 5
# Things one sits in. Traffic, a passing helicopter or a river sound just the same from outside (measured in GTA), so in
# games where one also walks the player's hands have to say that they drive
SEATS = ("wheel", "plane", "heli", "boat")
ON_FOOT = ("open", "western", "shooter", "sword", "magic", "build", "any")
AIMS = {"open": "aim", "western": "aim", "shooter": "aim", "archer": "bow"}  # what holding the left trigger aims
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
        self._clicks, self._fire_t, self._held = None, 0.0, 0.0
        self._aimed = False
        self.shooting, self._shoot_left = False, 0.0  # the player fires, without looking through the sights

    def watch(self, scenes, dt):
        """scenes: what one look at the picture says, see vixie_eyes. Pictures decide where one is; sounds only help."""
        likely = LIKELY[self.kind][1]
        scenes = dict(scenes)
        scenes["menu"] = scenes.get("menu", 0.0) + scenes.pop("down", 0.0)
        if self.kind != "any":  # the kind of game is known: a knight's game has no aeroplanes
            for n in scenes:
                if likely.get(n, 0.0) <= 0.0 and n not in ("foot", "menu") and not (n == "aim" and (AIMS.get(self.kind) == "aim" or self.kind in ("build", "boat"))):
                    scenes[n] *= 0.03
            total = sum(scenes.values()) or 1.0
            scenes = {n: v / total for n, v in scenes.items()}
        k = 1.0 - math.exp(-min(dt, 3.0) / 1.1) if self.seen and self._place_age < 6.0 else 1.0
        self.seen = {n: self.seen.get(n, 0.0) + (v - self.seen.get(n, 0.0)) * k for n, v in scenes.items()}
        self._place_age = 0.0
        best = max(self.seen, key=self.seen.get)
        if self.seen[best] > 0.55:
            self.place = best
        elif self.seen.get(self.place, 0.0) < 0.30:
            self.place = ""
        here = "foot" if self.place == "aim" else self.place
        usual = LIKELY[self.kind][0]
        if here in self.proof and (likely.get(here, 0.0) > 0.0 or self.kind == "any") and not (self.aiming or self.shooting):
            if self.act != here and self.age > 0.8:
                self.act, self.age = here, 0.0
        elif here == "foot" and self.kind in ON_FOOT and self.act in SEATS:
            self.driving = 0.0
            self.act, self.age = usual, 0.0

    def _attack(self, hands, dt):
        """The robot strikes or fires in the moment the button goes down, not when the sound arrives."""
        self._fire_t += dt
        self._held = self._held + dt if hands.attack else 0.0
        new = 0 if self._clicks is None else hands.clicks - self._clicks  # all presses since the last picture, however short
        self._clicks = hands.clicks
        if self.place in ("menu", *SEATS) or self.act in SEATS or self.act not in ("aim", "gun", "cover", "sword", "gloves", "pick", "bow", "wand"):
            return
        # A gun goes on firing while the button is really held (a click takes up to 0.2 s), as long as the game is loud: an
        # empty one is silent
        burst = self._held > 0.24 and self.act in ("aim", "gun") and self._fire_t > 0.11 and (self.t == 0.0 or self.level > 0.18)
        if new > 0 or burst:
            self.hits, self.hit, self._fire_t, self._since_hit = self.hits + max(1, new), 1.0, 0.0, 0.0

    def play(self, hands, dt):
        """What the player's hands say, with every picture."""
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
        if self._gas_t > (0.6 if self.driving else 2.6):
            self.driving = 14.0
        if self._walk_t > 2.0:
            self.driving = 0.0
        what = AIMS.get(self.kind) or ("aim" if self.kind == "any" and self.proof["cover"] > 0.25 else None)
        if what is None:
            self.aiming = self.shooting = self._aimed = False
            self._aim_t = self._aim_left = self._shoot_left = 0.0
            if self.act in ("gun", "aim"):
                self.act, self.age = LIKELY[self.kind][0], 0.0
        else:
            if self.place:
                seated = self.place in SEATS or self.place == "menu"
            else:  # brake and aim are the same button: only who was on foot just now, or shoots, can aim
                seated = self.act in SEATS or self.driving > 0.0 and self.proof["wheel"] > 0.10 or self.pad and self._on_foot <= 0.0
            seated = seated or self.proof["heli"] > 0.6  # the triggers of a helicopter
            self._on_foot = 8.0 if self._walk_t > 0.5 or self.aiming or self.proof["cover"] > 0.25 else 0.0 if hands.raw_gas > 0.35 and self.proof["cover"] < 0.12 else max(0.0, self._on_foot - dt)
            # With the mouse the right button only aims. On a controller the same trigger is the brake of a car: look twice
            patience = 0.8 if what != "aim" else 0.28 if self.pad and self.kind != "shooter" else 0.0 if self.kind == "shooter" else 0.06
            self._aim_t = self._aim_t + dt if hands.aim and not seated and (what == "aim" or self.pad) else 0.0
            stays = 4.0 if what != "aim" else 1.4 if self.pad and self.kind != "shooter" else 0.30
            if self._aim_t > patience:
                self._aim_left, self._aimed = stays, True
            else:
                if self._aimed and hands.tapped and what == "aim":
                    self._aim_left = 1.2  # only a short tap: in many games the sights stay up then
                self._aimed, self._aim_left = False, max(0.0, self._aim_left - dt)
            self.aiming = self._aim_left > 0.0
            armed = what == "aim" and not seated and (self.kind == "shooter" or self.proof["cover"] > 0.20 or self.place == "aim")
            fires = hands.attack or self._clicks is not None and hands.clicks != self._clicks
            self._shoot_left = 0.9 if armed and fires else max(0.0, self._shoot_left - dt)
            self.shooting = self._shoot_left > 0.0 and not seated and not self.aiming
            if self.aiming and self.act != what:
                self.act, self.age = what, 0.0
            elif self.shooting and self.act != "gun":
                self.act, self.age = "gun", 0.0
            elif self.act == "aim" and not self.aiming or self.act == "gun" and not self.shooting:
                self.act, self.age = ("cover" if self.proof["cover"] > ENOUGH or self.kind == "shooter" else LIKELY[self.kind][0]), 0.0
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
        if self.place:
            for a in SEATS:
                if a != self.place and (self.kind in ON_FOOT or self.place in SEATS):
                    weight[a] = 0.0
            if self.place in weight and (likely.get(self.place, 0.0) > 0.0 or self.kind == "any"):
                weight[self.place] = max(weight[self.place], 1.5 * self.seen[self.place])
        self._relief(found, dt)
        best = max(weight, key=weight.get)
        now, clear = weight.get(self.act, 0.0), weight[best] > ENOUGH
        if self.aiming or self.shooting or self.place == "menu":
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
        fire = aim = None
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
        self._down = self._n = 0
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
        return None if found is None else self._scenes.scenes(found)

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
