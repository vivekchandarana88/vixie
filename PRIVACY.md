Privacy policy of vixie

vixie has no accounts, no advertising and no usage statistics. Its author receives no data from it.

What leaves your computer

1. Your voice. When you start listening, vixie records the microphone until you stop. The recording, and
   then the text made from it, are sent to Google's Gemini service with your own API key, to turn
   speech into clean text. vixie uses it for nothing else. Google's terms apply: https://ai.google.dev/gemini-api/terms
   Important: with a free key, Google may use what you send to improve its products, and people at Google may
   review it, without your name. Don't dictate anything secret with a free key. With a paid key, and in the
   European Economic Area, Switzerland and the UK, Google says it does not use it to improve its products.
   Without an API key nothing is sent. With a key, vixie also sends the word "ok" to Gemini when you connect
   the key and each time it starts, to check the key and to be ready faster.
   You can end this at any time: Settings > API key > Remove key.
2. The update check. When vixie starts, and every six hours if it installs updates by itself, it reads one small file from GitHub to see whether there is a newer
   version. No information about you is added to the request; like every website, GitHub sees your internet
   address. You can turn this off in Settings > Updates. The version from the Microsoft Store does not do
   this check, because the Store keeps it up to date.

What stays on your computer

- Recordings are kept in memory only, and are gone after the text has arrived. Without internet vixie keeps
  the last ones for about three minutes and sends them when the connection is back.
- While the window "Mic and speaker" is open, vixie opens the microphone to show how loud it is. That stays in memory, and
  nothing is recorded or sent.
- To join in with music, videos and games, vixie listens to the sound your computer plays, never to the microphone. The sound is
  examined in memory. It is not stored and not sent.
- In games vixie looks at the name of the program in front, and in a browser at the title of the open tab, listens to the sound of the computer in the same way,
  and notices the game controller, the arrow keys, W A S D, Shift, Esc and both mouse buttons, to see whether you
  drive, walk, aim or attack. About twice a second, and when you press fire or aim, it looks at a small picture of the
  game's window (168 x 168 dots) to see what is going on: driving, walking, a gun, a knife, a menu. In a browser it does this
  only while the open tab is a game. In installed games it also looks about once a second at an even smaller picture
  (96 x 54 dots), for the message of a lost life and for red edges of the screen. All of this stays in memory. Nothing is stored or sent, and it never reads the
  game's files or memory.
- To tell movies, videos, podcasts and music apart, vixie looks at which program makes a sound, at the window
  titles of browsers, media players and meeting apps, and at what players tell Windows: playing or paused. It keeps them in memory for as long as they play. Nothing
  is stored or sent. It does not look at the picture of what you watch, apart from the glass effect.
- To keep quiet in your calls, vixie looks in Windows whether another program is using the microphone right now.
  It does not learn what is said.
- The glass effect uses a picture of the screen area behind vixie. It stays in memory.
- vixie notices its own shortcuts while other apps are in front. It does not record what you type.
- The last few dictations are listed in the panel until vixie is closed.
- Your settings, your API key (as plain text) and an error log are in %APPDATA%\vixie.

Removing vixie

Uninstall it in Windows Settings > Apps > Installed apps. The uninstaller asks whether to delete your
settings and API key as well. The Microsoft Store version removes its settings and key by itself.

Questions: https://github.com/vivekchandarana88/vixie/issues
