# vixie. Copyright (C) 2026 Vivek Chandarana <https://vivekchandarana.in>
# SPDX-License-Identifier: GPL-3.0-only
# This notice must be preserved in all copies and modified versions. Additional terms: see NOTICE.
"""Videos, films and podcasts: what is being watched, and what happens in it.

vixie looks at three things: which program makes the sound, what the title of its window says, and what it sounds like.
A music player is always music. A film in VLC is always a film, also while its score plays. Only where the title does not
say it (a video page, for example) the sound decides, and slowly, so that a song in a film never turns into a dance.
"""
import ctypes
import ctypes.wintypes as wt
import math
import os
import re

import vixie_games
from vixie_games import BROWSERS, GameMind

MUSIC_APPS = ("spotify", "applemusic", "itunes", "foobar2000", "musicbee", "aimp", "winamp", "tidal", "deezer", "amazon music", "ytmdesktop",
              "youtube music", "youtube-music", "th-ch", "qobuz", "roon", "jiosaavn", "wynk", "gaana", "resso", "soundcloud", "mediamonkey", "strawberry", "cider", "music.ui")
PLAYERS = ("vlc", "mpc-hc", "mpc-hc64", "mpc-be", "mpc-be64", "potplayer", "potplayermini", "potplayermini64", "mpv", "mpvnet", "smplayer", "kmplayer", "kmplayer64",
           "gom", "gom64", "wmplayer", "video.ui", "microsoft.media.player", "plex", "plex htpc", "kodi", "stremio", "jellyfinmediaplayer", "5kplayer", "bsplayer", "zoomplayer", "iina", "realplay", "quicktimeplayer", "powerdvd", "haruna", "clapper")
FILM_APPS = ("netflix", "primevideo", "disneyplus", "disney+", "hotstar", "jiohotstar", "hulu", "max", "paramount", "crunchyroll", "appletv")
POD_APPS = ("podcasts", "applepodcasts", "pocketcasts", "pocket casts", "overcast", "gpodder", "audible", "castbox")
MEETINGS = ("teams", "ms-teams", "zoom", "webex", "slack", "discord", "skype", "ciscocollabhost", "gotomeeting", "whatsapp", "telegram")
FRAMES = ("applicationframehost",)  # shop apps live in this frame: their title says who they are

AUDIO_FILE = re.compile(r"(?i)\.(mp3|flac|wav|m4a|aac|ogg|opus|wma|aiff?|ape)\b")
VIDEO_FILE = re.compile(r"(?i)\.(mp4|mkv|avi|mov|webm|wmv|m4v|mpe?g|ts|m2ts|flv|3gp|vob|ogv|rmvb|divx)\b")
FILM_FILE = re.compile(r"(?i)(\b(19[3-9]\d|20[0-4]\d)\b.*\b(2160|1080|720|480)[pi]\b|\b(2160|1080|720)[pi]\b|blu-?ray|bdrip|brrip|web-?(dl|rip)|hdrip|dvdrip|x26[45]|h\.?26[45]|hevc|\bs\d{1,2}[ ._-]?e\d{1,3}\b|\b(imax|remux|yify|yts|extended cut|director'?s cut)\b|\(\s*(19[3-9]\d|20[0-4]\d)\s*\))")
FILM_SITES = re.compile(r"(?i)(\bnetflix\b|prime video|disney\s?(\+|plus)|\b(jio)?hotstar\b|\bjiocinema\b|\bsonyliv\b|\bzee5\b|\bhulu\b|\bhbo\b|\bmax\b(?= *$)|paramount\+|peacock|apple tv|crunchyroll|\bmubi\b|\btubi\b|pluto tv|rakuten tv|\bvoot\b|\bmxplayer\b|mx player|\bplex\b|jellyfin|stremio|\bviki\b)")
VIDEO_SITES = re.compile(r"(?i)(\byoutube\b(?! music)|\bvimeo\b|\btwitch\b|dailymotion|\bbilibili\b|\btiktok\b|\bted talks?\b|\brumble\b|\budemy\b|\bcoursera\b|\bskillshare\b|\bkhan academy\b|\bnebula\b|\bfacebook watch\b|\bfacebook live\b|\blive\b.*\| facebook\b|\bon kick\b|\bkick\b(?= *$)|\bkick\.com\b|\brooter\b|\bloco\b(?= *$)|\btrovo\b|\besports\b.*\b(live|watch|vods?)\b|\b(live|watch)\b.*\besports\b)")
FRIENDS = re.compile(r"(?i)[\u2019']s? (stream|screen)$")  # somebody shares a game or a film in Discord
MUSIC_SITES = re.compile(r"(?i)(youtube music|\bspotify\b|soundcloud|\bdeezer\b|\btidal\b|apple music|amazon music|jiosaavn|\bgaana\b|bandcamp|\bwynk\b|last\.fm|radio garden|\bmixcloud\b)")
POD_WORDS = re.compile(r"(?i)(\bpod-?casts?\b|\bpodcaster\b|\bjoe rogan\b|\bjre\b|\bhuberman\b|\blex fridman\b|\bthe ranveer show\b|\bepisode\s*#?\d+|\bep\.?\s*#?\d+\b.*\b(with|ft|feat|on)\b|\binterview\b|\bin conversation\b|\baudiobook\b|\btalk show\b)")
SONG_WORDS = re.compile(r"(?i)(official (\w+ )?(music )?(video|audio|visuali[sz]er|lyric)|\blyrics?\b|\blyrical\b|\bmusic video\b|\bfull (song|album)\b|\b(official|title|video) song\b|\bsongs?\b|\bremix\b|\bmashup\b|\bjukebox\b|\bplaylist\b|\bkaraoke\b|\bcover\b(?= (by|song|version)|\))|\blo-?fi\b|\b(live|unplugged) (at|in|from|session)\b|\bnon-?stop\b|\bdj (set|mix)\b|\binstrumental\b|\bvevo\b|\bfeat\.|\bft\.|\bbeats to\b|\bsoundtrack\b|\bost\b|\baudio\b(?= *(\)|\]|- youtube|$)))")
FILM_WORDS = re.compile(r"(?i)(\bfull (hd )?movie\b|\bmovie (scene|clip)s?\b|\b(official |teaser |final )?trailer\b|\bteaser\b|\bshort film\b|\bfilm\b|\bweb series\b|\bfull episode\b|\bseason \d+\b|\bdocumentary\b)")
TALKING = re.compile(r"(?i)(google meet|^meet [-–:]|zoom meeting|microsoft teams|\bwebex\b)")
SUFFIX = re.compile(r"(?i)\s*([-–—|]\s*)?(google chrome|microsoft\W*edge|mozilla firefox|brave|opera( gx)?|vivaldi|arc|personal|work|vlc media player|potplayer|mpv|media player( classic.*)?|windows media player legacy)\s*$")


def _base(exe):
    return os.path.splitext(os.path.basename(exe or "").lower())[0]


def _named(base, names):
    return any(base == n or (len(n) > 4 and base.startswith(n)) for n in names)


def clean(title):
    """Without the name of the browser, unread counters and the like."""
    t = re.sub(r"^\(\d+\+?\)\s*", "", (title or "").replace("\u200b", "").strip())
    for _ in range(3):
        t = SUFFIX.sub("", t).strip()
    return t


def kind_of(exe, title):
    """song, movie, video, podcast, talk (a meeting: leave it alone), or None. 'video?' and 'song?' may still be changed by the sound."""
    base, t = _base(exe), clean(title)
    if base.startswith("discord") and FRIENDS.search((title or "").strip()):
        return "video"
    if _named(base, MEETINGS) or TALKING.search(t):
        return "talk"
    if _named(base, POD_APPS):
        return "podcast"
    if _named(base, MUSIC_APPS) and re.fullmatch(r"(?i)\W*(advertisement|spotify( free| premium)?|werbung|anuncio|publicité)\W*", title or ""):
        return "song"  # an advert between two songs, however much somebody talks
    if _named(base, MUSIC_APPS):
        return "song?"  # Spotify has podcasts as well: long talk without music gives them away
    if _named(base, FILM_APPS):
        return "movie"
    if _named(base, PLAYERS) or base in FRAMES:
        if base in FRAMES and not (VIDEO_FILE.search(t) or AUDIO_FILE.search(t) or FILM_SITES.search(t) or re.search(r"(?i)(media player|movies & tv|films & tv)", title or "")):
            return None
        if POD_WORDS.search(t):
            return "podcast"
        if AUDIO_FILE.search(t):
            return "song?"
        if FILM_SITES.search(t) or FILM_FILE.search(t) or FILM_WORDS.search(t):
            return "movie"
        if SONG_WORDS.search(t):
            return "song?"
        return "video?" if t else None
    if base in BROWSERS:
        if MUSIC_SITES.search(t):
            return "podcast" if POD_WORDS.search(t) else "song?"
        if VIDEO_SITES.search(t):
            if POD_WORDS.search(t):
                return "podcast"
            if SONG_WORDS.search(t):
                return "song?"
            return "movie" if FILM_WORDS.search(t) else "video?"
        if FILM_SITES.search(t):
            return "movie"
        if POD_WORDS.search(t) and re.search(r"(?i)(podcast|episode)", t):
            return "podcast"
    return None


class Show:
    """What is being watched. For the rest of vixie it looks like a game that leaves everything else alone."""
    __slots__ = ("name", "kind", "full", "exclusive", "soft")
    show = True

    def __init__(self, name, kind, full=False):
        self.name, self.kind, self.full, self.exclusive, self.soft = name, kind, full, False, True

    def mind(self, rate):
        return WatchMind(rate, self.kind)

    def __eq__(self, other):
        return isinstance(other, Show) and (self.name, self.kind, self.full) == (other.name, other.kind, other.full)

    def __hash__(self):
        return hash((self.name, self.kind))


FRAME_APPS = ("netflix", "zunevideo", "zunemusic", "primevideo", "disney", "hotstar", "appletv", "hulu")
ALIAS = {"firefox": "308046b0af4a39cb"}  # Firefox introduces itself to Windows with a number


def says(base, players):
    """What the program itself tells Windows: True plays, False paused, None nothing."""
    names = FRAME_APPS if base in FRAMES else (base, ALIAS.get(base, base))
    told = [on for name, on in (players or {}).items() if any(n in name for n in names)]
    return any(told) if told else None


class Watcher:
    """Decides a few times a second. Keeps its answer while the same thing plays on, also when another window is in front,
    and lets go at once when it is paused or closed. A silent scene is neither: the program still plays."""
    GRACE = 0.7    # seconds after a pause or the end: the next episode may start
    SILENT = 100.0, 40.0, 8.0  # the longest silent scene: the program says it plays, its sound is open, nothing is known

    def __init__(self):
        self.show = None
        self._silent = self._gone = 0.0
        self._spoke = False  # the program tells Windows when it plays
        self._sure = {}      # (program, title) -> what the sound said about it
        self._talk_t = self._tune_t = 0.0
        self._last = None
        self.known_song = False  # a music app plays, or the title says that it is a song

    def _alive(self, here, loud, running, players):
        """Does this program still play, even if nothing is to be heard at the moment?"""
        if here in loud:
            return True
        word = says(here, players)
        if word is not None:
            return word
        if self._spoke:
            return False  # it spoke before and is silent now: the tab or the player was closed
        if running is None:
            return not loud
        return bool(running - set(BROWSERS)) if here in FRAMES else here in running

    def _still_on(self, loud, running, players, dt):
        here = self.show.name
        word = says(here, players)
        if self._alive(here, loud, running, players):
            self._gone = 0.0
            self._spoke = self._spoke or word is not None
        else:
            self._gone += dt
        longest = self.SILENT[0 if word else 1 if running is not None else 2]
        if self._gone > self.GRACE or self._silent > longest:
            self.show, self._gone, self._spoke = None, 0.0, False

    def look(self, windows, sources, sounding, tune, talk, in_call, dt, running=None, players=None, mood=None):
        """windows: (program, title, covers the screen, in front) from front to back. sources: programs that make a sound now.
        tune, talk: how much music and how much speech the last seconds held, 0..1. running: programs whose sound is open, even
        if silent. players: what programs say about themselves (vixie_media). mood: a vixie_mood.Mood. Returns a Show or None."""
        self._silent = 0.0 if sounding else self._silent + dt
        loud = {_base(s) for s in sources}
        running = None if running is None else {_base(s) for s in running}
        if self.show is not None:
            self._still_on(loud, running, players, dt)
        found = None
        for exe, title, covers, front in windows:
            kind = kind_of(exe, title)
            if kind is None:
                continue
            if kind == "talk":
                if front and in_call:
                    self.show = None
                    return None
                continue
            here = _base(exe)
            hears = here in loud or here in FRAMES and bool(loud - set(BROWSERS)) or running is None and not loud
            if not hears and not (self.show is not None and self.show.name == here):
                continue
            if front or here in loud or found is None:
                found = (here, clean(title), kind, covers and front)
            if front or here in loud:
                break
        if found is None:
            self.known_song = any(_named(s, MUSIC_APPS) for s in loud)
            if self.show is not None and (loud or sounding or running is not None):
                return self.show  # another tab or window is in front, it plays on
            if self._silent > 6.0:
                self.show = None
            # Nothing says what it is, but somebody talks and talks, and it is no call
            self._talk_t = self._talk_t + dt if sounding and talk > 0.55 and tune < 0.20 and not in_call else 0.0
            if self.show is None and self._talk_t > 12.0:
                self.show = Show(next(iter(loud), "voice"), "podcast")
            return self.show
        here, title, kind, full = found
        key = (here, title)
        if key != self._last:
            self._last, self._talk_t, self._tune_t = key, 0.0, 0.0
            if mood is not None:
                mood.fresh()  # what was said in the last video says nothing about this one
        self.known_song = kind.startswith("song")
        if kind.endswith("?") and sounding:
            self._tune_t = self._tune_t + dt if tune > 0.55 and talk < 0.25 else max(0.0, self._tune_t - dt)
            self._talk_t = self._talk_t + dt if talk > 0.50 and tune < 0.25 else max(0.0, self._talk_t - dt)
            if kind == "video?" and mood is not None and mood.sad > 0.6 and self._sure.get(key) != "movie":
                self._sure[key] = "movie"  # somebody cries: that is a story
            elif kind == "video?" and self._tune_t > 6.0 and self._sure.get(key) != "movie" and (mood is None or mood.song):
                self._sure[key] = "song"
            elif kind == "song?" and self._talk_t > 16.0:
                self._sure[key] = "podcast"
            elif self._sure.get(key) == "song" and kind == "video?" and self._talk_t > 8.0 or self._sure.get(key) == "podcast" and self._tune_t > 12.0:
                self._sure.pop(key)
            if len(self._sure) > 60:
                self._sure.pop(next(iter(self._sure)))
        kind = self._sure.get(key, kind.rstrip("?"))
        if kind == "song" or (self.show is None and not sounding):
            self.show, self._gone, self._spoke = None, 0.0, False
        else:
            self.show = Show(here, kind, full)
        return self.show


class WatchMind(GameMind):
    """Fed with the sound of a film, a video or a podcast. Loudness and wave are the same as in a game."""
    # sound, how clear, seconds until the same can happen again
    MOMENTS = {"laugh": ("laugh", 0.30, 5.0), "clap": ("clap", 0.40, 6.0), "scare": ("scream", 0.35, 7.0), "boom": ("boom", 0.55, 5.0), "cry": ("cry", 0.35, 14.0),
               "cheer": ("crowd", 0.45, 8.0)}

    def __init__(self, rate, kind):
        super().__init__(rate, "any")
        self.kind = self.act = kind
        self.tense = 0.0   # scary music
        self.talk = 0.0    # somebody speaks
        self.tune = 0.0
        self.song = 0.0    # seconds a song has been playing in the film
        self.slow = 0.0    # seconds without anything happening
        self.pulse = None  # a video may turn out to be a song: then its beat says so
        if kind == "video":
            from vixie_music import MusicMind
            self.pulse = MusicMind(rate)

    def feed(self, x):
        super().feed(x)
        if self.pulse is not None and len(x):
            self.pulse.feed(x)

    def play(self, hands, dt):
        pass

    def watch(self, scenes, dt):
        pass

    def see(self, down, hurt):
        pass

    def hear(self, found, dt):
        dt = min(dt, 1.5)
        self.age += dt
        k = lambda tau: 1.0 - math.exp(-dt / tau)
        self.tense += (min(1.0, 2.0 * found.get("scary", 0.0)) - self.tense) * k(1.8)
        self.talk += (found.get("speech", 0.0) - self.talk) * k(0.5)
        self.tune += (found.get("music", 0.0) - self.tune) * k(1.0)
        self.song = self.song + dt if self.tune > 0.55 and self.talk < 0.30 and self.tense < 0.25 and self.level > 0.15 else max(0.0, self.song - 2.5 * dt)
        self.song = min(self.song, 12.0)
        self.slow = self.slow + dt if self.level < 0.45 and self.song < 3.0 else 0.0
        for name in list(self._waits):
            self._waits[name] -= dt
            if self._waits[name] <= 0:
                del self._waits[name]
        for name, (sound, clear, pause) in self.MOMENTS.items():
            if name not in self._waits and found.get(sound, 0.0) >= clear:
                self._waits[name] = pause
                self.slow = 0.0
                self._tell(name)
                break


# --------------------------------------------------------------------------- what is on the screen
_user = ctypes.WinDLL("user32")
_ENUM = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
_user.EnumWindows.argtypes = [_ENUM, wt.LPARAM]
_user.GetForegroundWindow.restype = wt.HWND
_user.GetWindowTextW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
_user.IsWindowVisible.argtypes = _user.IsIconic.argtypes = _user.GetWindowTextLengthW.argtypes = [wt.HWND]


def windows(covers):
    """Players and browsers that are open, from front to back: (program, title, covers the screen, in front)."""
    front, found = _user.GetForegroundWindow(), []

    def one(hwnd, _):
        if _user.IsWindowVisible(hwnd) and _user.GetWindowTextLengthW(hwnd):
            path = vixie_games._path_of(hwnd)
            base = _base(path)
            if base in BROWSERS or base in FRAMES or any(_named(base, g) for g in (MUSIC_APPS, PLAYERS, FILM_APPS, POD_APPS, MEETINGS)):
                title = ctypes.create_unicode_buffer(400)
                _user.GetWindowTextW(hwnd, title, 400)
                found.append((base, title.value, covers(hwnd), hwnd == front))
        return len(found) < 24

    _user.EnumWindows(_ENUM(one), 0)
    return found
