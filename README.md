<p align="center"><img src="vixie_icon.png" width="96" alt="vixie icon"></p>
<h1 align="center">vixie</h1>
<p align="center">Speak, and clean text appears where your cursor is.<br>A small dictation app for Windows, made of live liquid glass.</p>
<p align="center"><a href="https://github.com/vivekchandarana88/vixie/releases/latest"><b>Download for Windows</b></a></p>

![The three pages of the vixie window, and the island while it listens, thinks, plays guitar and drums and eats a cookie](docs/vixie.png)

## What it does

<p align="center"><img src="docs/speak.gif" width="640" alt="Alt and Space are pressed, the island listens and thinks, and the clean sentence appears in the text field"></p>

- **Dictate anywhere.** Hold Alt and press Space, speak, then press Alt and Space again. vixie writes what you meant, without the "um" and the "sorry, I mean", and pastes it into the app you are using.
- **English, Hindi and Gujarati**, mixed the way people really talk. Hinglish and Gujlish are written in Latin letters.
- **An island that stays out of the way** at the top of your screen, and a panel with your transcript, the raw text and a short history.
- **A partner.** When music plays, a pixel robot dances to the beat. It hears whether someone sings and which instrument leads, then picks up the microphone, guitar, drums, keys or DJ desk. Without music it keeps you company: it watches your mouse, gets bored, has a cookie or falls asleep.
- **It watches with you.** Popcorn, 3D glasses, laughter and frights with films, videos and podcasts, also in full screen. See [with films](#with-films).
- **It plays along in games.** In a racing game it sits in a small car and steers with you, in a sword fight it swings a sword. It hears what happens, on your computer and without internet. See [in games](#in-games).
- **A character you can play with.** Click the robot and it laughs, dances or falls in love. Click it too often and it gets angry. See [what it does](#the-robot).

![The robot playing guitar, drums, keys and DJ desk, singing and jumping](docs/music-partner.gif)

## Install

1. Download `vixie_Setup` from the [latest release](https://github.com/vivekchandarana88/vixie/releases/latest) and open it. Windows 10 or 11, 64-bit.
2. Windows may say "Windows protected your PC", because vixie is new and not signed. Choose **More info**, then **Run anyway**.
   If it says **"Smart App Control blocked an app"** instead, see [below](#smart-app-control).
3. vixie asks for a Gemini API key. Its button opens [Google AI Studio](https://aistudio.google.com/api-keys), where you can create one for free.

vixie tells you when a new version is out. **Settings → Check for updates** installs it.

### Smart App Control

Some Windows 11 computers only run apps from publishers that Microsoft already knows. vixie is not signed yet, so it is blocked there, and Windows [has no way to allow a single app](https://support.microsoft.com/kb/5008908). You can wait for a signed version, or turn Smart App Control off for the whole computer in **Windows Security → App & browser control**. That lowers the protection against every unknown app, not only for vixie, so please do it only if you are comfortable with that.

## The robot

<p align="center"><img src="docs/moods.gif" width="840" alt="The robot watches, yawns, eats, drinks tea, laughs, is in love, angry, whistles, dances, plays, sneezes and sleeps"></p>

| When | What it does |
|---|---|
| Music plays | Plays the instrument that leads, sings along, or jumps to the beat |
| No music | Watches your mouse. Now and then, at random, it looks around, yawns, eats a cookie, drinks tea, laughs, sneezes, whistles, dances or plays something for itself |
| You click it | It is happy: it laughs, dances, plays or falls in love |
| Five quick clicks | It gets angry |
| You rush at it with the mouse | It gets a fright |
| You are away for some minutes | It sleeps, and wakes with a start when you come back |
| You drag it | A cross appears below it. Let go there and it is gone |
| vixie listens or thinks | The robot in the window listens and thinks along |

<p align="center"><img src="docs/cross.gif" width="480" alt="The robot is dragged onto the cross and is gone. Called again, it waves"></p>

### With films

Start a film, a video or a podcast, in the browser, VLC or another player. The partner notices by itself.

<p align="center"><img src="docs/films.gif" width="840" alt="The robot with a film: popcorn, a samosa, dancing, cheering, a bang, scary music, a sad scene, laughing, quiet, asleep, and with a video and a podcast"></p>

| It hears or sees | It does |
|---|---|
| A film | 3D glasses, popcorn, now and then a samosa |
| A song in the film | Dances in its seat |
| Laughter, applause, cheering | Laughs, claps, cheers |
| A bang, a scream | Jumps, the popcorn flies |
| Frightening music, a sad scene | Hides behind the bucket, cries |
| Nothing for a long time | Nods off |
| A video | Leans back with a drink |
| A podcast | Talks along into a microphone |

- vixie looks at the program that makes the sound and at the title of its window. Only where the title says nothing, the sound decides.
- Music stays music: with songs it only plays instruments and dances.
- It leaves the screen to presentations and to calls in full screen.

### In games

<p align="center"><img src="docs/drive.gif" width="600" alt="The robot sits in a small red car, leans into the bends, skids and crashes, and a road of dots bends beside it"></p>
<p align="center"><img src="docs/games.gif" width="840" alt="The robot in games: driving, sword, bow, magic, boxing, cover, riding, flying, football, building, sailing, with a gamepad, aiming, in a helicopter, knocked out and relieved"></p>

| You play | It |
|---|---|
| Racing, or you get into a car | Sits in a small car and steers with your controller or keys |
| Sword fights | Swings its sword on the blows, draws a bow, rides |
| Shooters | Takes cover, and ducks when shots fall |
| Magic, boxing, football, building, flying, sailing | Staff, gloves, ball, pickaxe, plane, boat |
| Aiming | Holds a rifle with a scope, one eye closed |
| Helicopters | Sits in its own helicopter |
| Anything else | Plays with a gamepad |

- The name of the game says what is likely, a small picture recogniser sees what is going on: driving, walking, aiming, flying, a menu. Your buttons set the moment, sounds add to it. Sirens, crashes, squealing tyres, explosions, cheering and roars get their own reaction.
- vixie listens to the sound of the computer, reads the game controller, the driving keys and the aim button, and looks at a small picture of the game about once a second. It reads nothing from the game's memory and puts nothing into the game. It works without internet.
- **Games in the browser** work too, on Poki, CrazyGames and other game sites. The title of the tab says which kind of game it is.
- It stays light: the glass looks at the screen at most 20 times a second beside a game, the robot is drawn 30 times a second, and every click goes to the game. On a slow computer the glass becomes clear and costs nothing.
- A game that is installed has to run as a **borderless window**. In exclusive full screen Windows shows nothing else on top.
- The hotkeys are **Ctrl + Alt** + Space, Esc or Backspace in games, so that Alt and Space don't start a recording while you play.
- When you lose a life it falls over, and after a long fight or a close call it wipes its forehead. vixie finds red messages like "WASTED" and "YOU DIED". Games that show it differently are not recognised yet.
- **Settings → Partner** says when it comes: **Music**, **Videos**, **Games**, **Free time**. Leave only Games on, and it comes only for games.
- To move it in a game, or to throw it onto the cross, hold **Ctrl + Alt** and drag. All other clicks go to the game.

Every movement has a small sound. **Settings → Sounds** turns them all off. They are never heard over your music or in a game, and not while another program uses the microphone, so your meetings stay quiet.

## Shortcuts

| Key | What happens |
|---|---|
| Alt + Space | Start and stop listening, in every app, also while you type |
| Alt + Esc | Show or hide the island |
| Alt + Backspace | Partner on or off. Dragging it onto the cross works too |
| Esc, Esc | Show the island |
| Space | Start and stop listening, while the island or panel is open |
| Tab | Next language |
| Esc | Cancel or hide |

All but Tab and the single Esc can be changed under Keys, also the key you hold.

<p align="center"><img src="docs/keys.png" width="420" alt="The page Keys in the vixie window"></p>

## Your privacy

- Your **voice** is recorded only between start and stop. The recording goes to Google's Gemini with your own key, and Google's terms apply to it. vixie does not store it.
- The **partner** listens to what your computer plays, never to the microphone. It works on your computer, and nothing is stored or sent.
- The **glass** needs a picture of what is behind it. It stays in memory. You can hide vixie from screenshots and recordings in Settings.
- The **update check** reads one small file from GitHub when vixie starts. You can turn it off in Settings.
- Your **API key** is stored on your computer in `%APPDATA%\vixie\config.json`, as plain text.

The full [privacy policy](PRIVACY.md) is short.

## Uninstall

Windows Settings → Apps → Installed apps → vixie. The uninstaller asks whether to delete your settings and key too.

## Design

The look of vixie is written down in [DESIGN.md](DESIGN.md): colours, glass, type, motion, icons and ready web code.

## Build it yourself

You need Python 3.11 and [Inno Setup](https://jrsoftware.org/isdl.php).

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python dynamic_island.py
```

`.\build.ps1` makes the installer.

| File | What is in it |
|---|---|
| `dynamic_island.py` | The app: island, panel, dictation |
| `vixie_keys.py` | What each key press means |
| `vixie_games.py` | Which game is in front, and what happens in it |
| `vixie_watch.py` | Films, videos and podcasts: what is watched, and what happens in it |
| `vixie_eyes.py` | What the picture of a game shows, on numpy |
| `vixie_sounds.py` | The small sounds, made from numbers |
| `vixie_ui.py` | Liquid glass, controls, icons, the robot |
| `vixie_music.py` | Beat, tempo and the sound your computer plays |
| `vixie_ears.py` | Recognises singing and instruments |
| `vixie_update.py` | Version number and updates |

## Made by

Designed by [Vivek Chandarana](https://vivekchandarana.in), built with [Claude Code](https://claude.com/claude-code).

vixie is free software under the [GNU GPL 3](LICENSE). It stands on the work of others, listed in [THIRD_PARTY.md](THIRD_PARTY.md).
