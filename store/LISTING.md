# Microsoft Store page of vixie

Copy these texts into Partner Center. The order follows the submission pages there.

## Product name

vixie

If the name is taken, reserve one of these: **vixie dictation**, **vixie voice**, **vixie: speak and type**

## Pricing and availability

- Price: Free
- Markets: all
- Visibility: public

## Properties

- Category: Productivity
- Privacy policy: https://github.com/vivekchandarana88/vixie/blob/main/PRIVACY.md
- Website: https://vivekchandarana.in
- Support: https://github.com/vivekchandarana88/vixie/issues
- Does the app access, collect or transmit personal information? **Yes** (the voice recording goes to Google's Gemini, with the user's own key)
- Does the app use live generative AI? **Yes** (Google Gemini turns the recording into clean text)

## Age ratings

Answer truthfully. vixie has no violence, no gambling, no adult content, no chat between users, no location and no purchases. It does send the voice recording to Google when the user starts dictating.

## Description

> vixie needs a Google Gemini API key. You can create one for free at Google AI Studio, and vixie shows you how when it starts. An internet connection is needed for dictation.
>
> Speak, and clean text appears where your cursor is.
>
> Press Esc twice, press Space, speak, and press Space again. vixie writes what you meant into the app you are using, without the "um" and without the "sorry, I mean".
>
> It understands English, Hindi and Gujarati, mixed the way people really talk.
>
> vixie looks like a piece of clear glass that bends what is behind it on your screen, live. A small pixel robot lives in it. When you play music, it listens to what your computer plays and joins in on the guitar, drums, keys, DJ desk or microphone.
>
> How vixie uses AI: your recording is turned into text by Google Gemini, a generative AI. The text can contain mistakes, so please read it before you send it. If you see an unsuitable or wrong result, choose Settings, Report a problem.
>
> Your privacy: vixie records only between start and stop. The recording goes to Google with your own key and is not stored by vixie. There is no account, no advertising and no tracking. You can remove your key at any time in Settings, API key, Remove key.
>
> vixie is free and open source.

## What's new in this version

First version in the Microsoft Store.

## Product features

- Dictate into any app with two keys
- English, Hindi and Gujarati, also mixed
- Removes filler words and follows your corrections
- Copies or pastes the text by itself
- Live glass design, in five sizes
- A robot that plays along with your music
- Free, open source, without an account

## Short description

Speak, and clean text appears where your cursor is. A small dictation app made of live glass.

## Search terms

dictation, voice typing, speech to text, voice to text, Hindi dictation, Gujarati typing, transcribe

## Copyright

© 2026 Vivek Chandarana. Licensed under GPL 3.

## Pictures

`pictures` in this folder:

| File | Caption |
|---|---|
| 1-dictate.png | Speak, and read the clean text |
| 2-island.png | The island shows what vixie is doing |
| 3-music.png | The robot plays along with your music |
| 4-settings.png | Your keys, your size, your choice |
| store-logo.png | Store logo 1:1 (2160 x 2160) |
| store-poster.png | Poster 2:3 (1440 x 2160) |

## Submission options

### Why does vixie need runFullTrust?

> vixie is a Win32 desktop app written in Python and Qt, packaged as MSIX. It needs full trust to do what the user installs it for:
>
> 1. Global hotkeys. The user starts and stops dictation while another app is in front (Esc twice, then Space). vixie uses a low-level keyboard hook only to notice these keys. It does not record, store or send what is typed.
> 2. Writing the dictated text into the app the user is working in, by placing it on the clipboard and sending Ctrl+V.
> 3. The glass effect. vixie reads the screen area behind its own window through the Windows Magnification API to draw a live refraction. The picture stays in memory and is never stored or sent.
> 4. The music partner reads the sound the computer plays (WASAPI loopback) to move a small animated robot to the beat. The analysis runs in memory on the device. Nothing is stored or sent. It can be switched off.

### Notes for certification

> vixie turns speech into text with Google Gemini and the user's own free API key.
>
> To test: start vixie. The first window asks for a key. Choose "Get a free key from Google", create a key in Google AI Studio, copy it and choose "Paste", then "Connect". Open Notepad, press Esc twice, press Space, say a sentence and press Space again. The text is pasted into Notepad.
>
> Without a key all windows and settings can be opened, but dictation shows "Add API key".
>
> Consent: the key window says that the voice is sent to Google's Gemini before the user connects. The key can be removed again in Settings, API key, Remove key.
>
> Reporting content: Settings, Report a problem.
>
> The app does not install drivers or services, does not change Windows settings and does not start with Windows unless the user switches it on in Windows' startup list. Updates come only through the Store.
>
> Source code: https://github.com/vivekchandarana88/vixie
