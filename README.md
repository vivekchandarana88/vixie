<p align="center"><img src="vixie_icon.png" width="96" alt="vixie icon"></p>
<h1 align="center">vixie<sup><sub>™</sub></sup></h1>
<p align="center">You speak, and clean text appears where your cursor is.<br>A small dictation app for Windows, made of live liquid glass, with a pixel robot that keeps you company.</p>
<p align="center"><a href="https://github.com/vivekchandarana88/vixie/releases/latest"><b>Download for Windows</b></a></p>
<p align="center"><a href="#you-speak-vixie-types">Speaking</a> · <a href="#the-partner">The partner</a> · <a href="#install">Install</a> · <a href="#shortcuts">Shortcuts</a> · <a href="#your-privacy">Privacy</a></p>

![The three pages of the vixie window, and the island while it listens, thinks, plays guitar and drums and eats a cookie](docs/vixie.png)

## You speak, vixie types

Hold **Alt** and press **Space**, speak, then press Alt and Space again. That is all.

<p align="center"><img src="docs/speak.gif" width="640" alt="Alt and Space are pressed, the island listens and thinks, and the clean sentence appears in the text field"></p>

- **In any app.** The text lands where your cursor is: a chat, a mail, a document.
- **What you meant, not every word.** vixie leaves out the "um" and understands "sorry, I mean".
- **English, Hindi and Gujarati**, mixed the way people really talk. Hinglish and Gujlish are written in Latin letters.
- **Out of the way.** A small island at the top of the screen, and a panel with your transcript, the raw text and a short history.

## The partner

When you are not speaking, a small robot lives in the island. It joins in with whatever you are doing, and changes within about a second when you do. There are four moments:

| Moment | It comes when | In short |
|---|---|---|
| [Music](#music) | A song plays, in any player or on any website | Plays the instrument that leads |
| [Videos](#videos) | A film, a video or a podcast plays | Watches with you |
| [Games](#games) | You play, also in the browser | Does what you do |
| [Free time](#free-time) | Nothing else is going on | Passes the time beside you |

### Music

Turn on a song and it gets its instruments out.

<p align="center"><img src="docs/pill-music.gif" width="600" alt="The robot plays guitar, then drums, then sings, and a wave of dots follows the song"></p>
<p align="center"><img src="docs/music.gif" width="840" alt="The robot with guitar, drums, keys, DJ desk and microphone, jumping, and waving when a song starts and ends"></p>

| It notices | It does |
|---|---|
| A song starts | Waves hello |
| A guitar, drums, keys or electronic sounds lead | Picks up the same instrument, on the beat |
| Somebody sings | Takes the microphone, and its mouth follows the voice |
| Only the beat | Jumps to it |
| The song is paused or ends | Waves goodbye |

**How it knows.** A sound recogniser tells singing and instruments apart, and a beat tracker keeps it in time with the band.

**Good to know.** A song stays a song: here it only plays and dances, it never brings the popcorn.

### Videos

Start a film and it sits down next to you, also in full screen.

<p align="center"><img src="docs/pill-videos.gif" width="600" alt="The robot with popcorn and 3D glasses laughs, gets a fright and dances, and the wave of dots changes with every scene"></p>
<p align="center"><img src="docs/videos.gif" width="840" alt="The robot with a film: popcorn, a samosa, dancing, cheering, a bang, scary music, a sad scene, laughing, quiet, asleep, and with a video and a podcast"></p>

| It notices | It does |
|---|---|
| A film | Puts on 3D glasses and eats popcorn, now and then a samosa |
| A song in the film | Dances in its seat |
| Laughter, applause, cheering | Laughs, claps, cheers |
| A bang, a scream | Jumps, and the popcorn flies |
| Frightening music, a sad scene | Hides behind the bucket, cries |
| Nothing for a long time | Nods off |
| A video | Leans back with a drink |
| A podcast | Talks along into its own microphone |
| You pause or close it | Puts everything away |

**How it knows.** vixie looks at which program plays and at the title of its window. Only where the title says nothing, the sound decides. It knows browsers, streaming sites, VLC and most other players.

**Good to know.** A silent scene is no pause: it keeps watching. It leaves the screen to presentations and to calls in full screen.

### Games

Start a game and it takes part. You drive, it drives. You aim, it aims.

<p align="center"><img src="docs/pill-games.gif" width="600" alt="The robot sits in a small red car, leans into the bends, skids and crashes, and a road of dots bends beside it"></p>
<p align="center"><img src="docs/games.gif" width="840" alt="The robot in games: driving, sword, bow, magic, boxing, cover, riding, flying, football, building, sailing, with a gamepad, aiming, in a helicopter, knocked out and relieved"></p>

| It notices | It does |
|---|---|
| You drive | Sits in a small car and steers with your controller or keys |
| You aim | Holds a rifle with a scope, one eye closed |
| You fly | Sits in its own helicopter or plane |
| A fight | Swings its sword, draws a bow, boxes, or takes cover when shots fall |
| Magic, football, building, riding, sailing | Staff, ball, pickaxe, horse, boat |
| Skids, crashes, sirens, explosions, cheering | Reacts to each of them |
| You lose a life | Falls over |
| A close call | Wipes its forehead |
| Any other game | Plays with a gamepad |

**How it knows.** The name of the game says what is likely, a small picture recogniser sees what is going on, your buttons set the moment, and sounds add to it. vixie reads nothing from the memory of the game and puts nothing into it.

**Good to know.** A few things are different while you play:

- An installed game has to run as a **borderless window**. In exclusive full screen Windows shows nothing else on top.
- The hotkeys are **Ctrl + Alt** + Space, Esc or Backspace, so that nothing starts by accident. Hold Ctrl + Alt to drag the robot as well. All other clicks go to the game.
- It stays light: the glass looks at the screen at most 20 times a second, and the robot is drawn 30 times a second.
- Losing a life is recognised by red messages like "WASTED" and "YOU DIED". Games that show it differently are not recognised yet.

### Free time

No music, no film, no game? Then it has free time, just like you.

<p align="center"><img src="docs/pill-free.gif" width="600" alt="The robot eats a cookie, falls in love and yawns in its small bubble"></p>
<p align="center"><img src="docs/free.gif" width="840" alt="The robot watches, yawns, eats, drinks tea, laughs, is in love, angry, whistles, dances, plays, sneezes and sleeps"></p>

| It notices | It does |
|---|---|
| Your mouse | Follows it with its eyes |
| Nothing in particular | Now and then looks around, yawns, eats a cookie, drinks tea, sneezes, whistles or dances |
| You click it | Laughs, dances, plays or falls in love |
| Five quick clicks | Gets angry |
| You rush at it with the mouse | Gets a fright |
| You are away for some minutes | Sleeps, and wakes with a start when you come back |

**How it knows.** It only looks at your mouse and at how long the computer has been idle. Its moods come at random, never the same one twice in a row.

**Good to know.** It stays where you put it, and it is the quietest of the four: no wave, only the robot.

### Move it, send it away, choose when it comes

<p align="center"><img src="docs/cross.gif" width="480" alt="The robot is dragged onto the cross and is gone. Called again, it waves"></p>

This works the same in all four moments:

| You | What happens |
|---|---|
| Drag it | It stays where you let go |
| Drag it onto the cross | It is gone. **Alt + Backspace** brings it back |
| Right-click it, or open **Settings → Partner** | Each moment has its own switch. Leave only Games on, and it comes only for games |
| **Settings → Sounds** | Turns off the small sounds it makes |

Its sounds are never heard over your music, your film or your game, and not while another program uses the microphone, so your meetings stay quiet.

Everything the partner recognises, it recognises **on your computer, without internet**.

## Install

1. Download `vixie_Setup` from the [latest release](https://github.com/vivekchandarana88/vixie/releases/latest) and open it. Windows 10 or 11, 64-bit.
2. Windows may say "Windows protected your PC", because vixie is new and not signed. Choose **More info**, then **Run anyway**.
   If it says **"Smart App Control blocked an app"** instead, see [below](#smart-app-control).
3. vixie asks for a Gemini API key. Its button opens [Google AI Studio](https://aistudio.google.com/api-keys), where you can create one for free.

vixie tells you when a new version is out. **Settings → Check for updates** installs it.

### Smart App Control

Some Windows 11 computers only run apps from publishers that Microsoft already knows. vixie is not signed yet, so it is blocked there, and Windows [has no way to allow a single app](https://support.microsoft.com/kb/5008908). You can wait for a signed version, or turn Smart App Control off for the whole computer in **Windows Security → App & browser control**. That lowers the protection against every unknown app, not only for vixie, so please do it only if you are comfortable with that.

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
| `vixie_media.py` | What players tell Windows: playing or paused |
| `vixie_eyes.py` | What the picture of a game shows, on numpy |
| `vixie_sounds.py` | The small sounds, made from numbers |
| `vixie_ui.py` | Liquid glass, controls, icons, the robot |
| `vixie_music.py` | Beat, tempo and the sound your computer plays |
| `vixie_ears.py` | Recognises singing and instruments |
| `vixie_update.py` | Version number and updates |

## Made by

Concept, design and character by [Vivek Chandarana](https://vivekchandarana.in). Built with [Claude Code](https://claude.com/claude-code). First released on 24 December 2026.

## License

Copyright © 2026 Vivek Chandarana. vixie is released under the [GNU General Public License 3.0](LICENSE), with the additional terms in [NOTICE](NOTICE). You are free to use, study, modify and distribute it under these conditions:

- **Attribution.** Retain all copyright notices and credit the original work: "Based on vixie by Vivek Chandarana", with a link to this repository.
- **Modified versions.** Mark them clearly as modified and release them under the same license.
- **Name and logo.** The license does not cover the vixie name, logo or character. Modified versions require their own name and icon.

vixie is a trademark of Vivek Chandarana. Third-party components are listed in [THIRD_PARTY.md](THIRD_PARTY.md).
