---
name: vixie design system
version: 1.4.4
made_for: vixie, its website, and anything that should look like it
color:
  ink: "#FFFFFF"            # text and icons, always with one of the alphas below
  ink-strong: 0.94          # titles, labels, active items
  ink-soft: 0.73            # hints, status, version numbers
  ink-soft-web: 0.78        # a little stronger, because a page can be brighter
  ink-off: 0.47             # disabled only, never for text people must read
  night: "#0A0A0C"          # solid dark: menus, tooltips, page base
  on-white: "#0C0C0E"       # text on the white button
  live: "#FF3B30"           # recording, right now
  ok: "#30DC62"             # ready, done
  wait: "#FFBE3C"           # working on something slow
  danger-text: "#FF9E96"    # quit, delete
scene:                      # what lies behind the glass
  black: "#050505"          # top
  gray: "#585858"           # bottom
  light: "#FFFFFF"          # one lit edge: 82% at the edge, fading to nothing
type:
  family: "Geist Pixel"     # SIL Open Font License 1.1
  weight: 400               # the only weight
  letter-spacing: -0.04em
  word-spacing: -0.12em
  app: {hint: 12, body: 13, control: 14, section: 16, hero: 22, name: 24}
  web: {small: 14, body: 17, lead: 21, section: 34, title: 56, giant: 96}
radius: {pill: 999, card: 26, small-window: 38, window: 46}
space: [2, 4, 6, 8, 10, 12, 14, 18, 24, 30, 48, 80, 128]
control: {small: 32, normal: 40, large: 44, record: 58, toggle: [44, 24]}
glass:
  light: {angle: -45, strength: 0.80}
  refraction: 100
  depth: 100
  dispersion: 100
  frost: 5
  splay: 100
  bevel: 58
  shadow: "0 5px 24px rgba(0,0,0,.24)"
motion:                     # response in seconds, damping (1 = no bounce)
  hover: {response: 0.26, damping: 0.86}
  press: {response: 0.32, damping: 0.42}
  toggle: {response: 0.34, damping: 0.68}
  slide: {response: 0.40, damping: 0.74}
  menu: {response: 0.36, damping: 0.76}
  appear: {response: 0.42, damping: 0.80}
  vanish: {response: 0.42, damping: 1.00}
  height: {response: 0.50, damping: 0.80}
  wobble: {response: 0.46, damping: 0.30}
  cross-fade: 0.30
icon: {dot: 0.92, pitch: 1.7}
message:                    # seconds a short message stays
  done: 1.2                 # the result is there to see
  your-turn: 4.0            # something is left to do, gone as soon as it is done
  problem: 4.0              # has to be read
sound: {default: on, switch: one for all, busy-with-itself: 0.4, played-with: 1.0}
---

# vixie design system

One look, from one idea: **a piece of liquid glass with a small pixel character living in it.**
The glass is soft and physical. Everything drawn on it is made of dots and pixels. That contrast is the style.

The block above holds the exact values. If a sentence below and a value above disagree, the value wins.

## 1. Five rules

1. **Glass is liquid, never foggy.** It bends what is behind it, most of all at the edge, and you still recognize it. A see-through pill that bends nothing is not our glass.
2. **One font, one weight.** Geist Pixel for every word. Make text bigger or softer to change its importance, never bold.
3. **Everything you can press is a pill.** Cards are rounded, buttons are fully round.
4. **Nothing appears or disappears suddenly.** Everything moves on a spring and can turn around halfway.
5. **One thing moves at a time.** When nothing happens, the screen is calm.

## 2. Color

Everything is black, gray and white. Depth comes from **light**, not from color.

| Use | Value |
|---|---|
| Titles, labels, icons | white, 94% |
| Hints, status | white, 73% in the app, 78% on the web |
| Main action | solid white pill, text `#0C0C0E` |
| Listening, recording | `#FF3B30` |
| Ready, done | `#30DC62` |
| Slow work | `#FFBE3C` |
| Quit, delete | text `#FF9E96`, no red background |

- Red, green and yellow are **signals**. Use them as a dot, an icon or one short word. Never as decoration.
- At most **one** solid white button per view. It is the thing you want people to do.
- **The scene** is what lies behind the glass on a web page or a poster. It is black at the top and gray at the bottom, with **one lit edge**: a line that starts almost white and fades out softly to one side, like light catching the rim of a dark sheet. The edge is out of focus at the top and gets sharp further down.
- One lit edge per view, two at most in a very wide picture. No colored gradients, no glow in the middle of nowhere.
- The scene must stay visible behind the glass. Glass over flat black looks dead, so let it cross the lit edge.
- Text never stands directly on the lit edge. Put glass under it.
- The app itself floats over the user's own screen, so it brings no scene of its own.
- Color may come from **content**: a photo, a client's work, a picture of a product.

## 3. Type

- Geist Pixel, weight 400, letter spacing -4%, word spacing -12%. No fake bold, no italics.
- Never smaller than 10 px on screen in the app, or 14 px on the web.
- Sentence case everywhere: "Check for updates". No capitals for whole words.
- Pixel type is tiring in long blocks. Keep lines under 60 characters and paragraphs under 4 lines.
- Geist Pixel has no Hindi or Gujarati letters. Let the system font take over for those: `"Geist Pixel", "Nirmala UI", system-ui`.

## 4. Shape and space

- Window corner 46, small window 38, card corner 26, everything pressable fully round.
- A window has 20 px of padding. Cards inside are 10 px apart. Card padding is 18 px left and 14 px on the other sides.
- A label sits on the left and its control on the right, on the same line.
- Group settings by topic, one card per topic, with a 16 px title.
- Cards never contain cards. A window holds cards, a card holds controls, and that is all.

## 5. Glass

Light comes from the **top left**. That decides everything else.

| Part | How it looks |
|---|---|
| Bend | The picture behind bends in the outer 58 px, strongest at the very edge, and fans out softly around corners |
| Color split | In the app a little rainbow where the glass bends most. On the web none, so pages stay black and white |
| Glow | A soft white light inside the left edge. Gone after 200 px |
| Frost | Almost none |
| Edge line | 1 px. Bright at top left (96%), nearly gone at the other two corners (16%), half bright at bottom right (49%) |
| Body | The picture keeps its color (+32% saturation), and bright areas are toned down so that white text stays readable |
| Shadow | One soft shadow, 5 px down, 24 px wide, 24% black |

- The toning is the same over the whole surface. A darker middle looks like a dirty patch.
- Cards inside a window do not bend the picture again. They are only a slightly lighter area with a thin edge line.
- Buttons do bend it, and swell by about 1 px on hover and 3 px on press.
- In the app the glass reacts: a drag makes the liquid lag behind, a click sends one ripple. On the web, use a ripple only for the main action.

## 6. Icons

Icons are drawn from round dots on a small grid. Nothing else: no lines, no filled shapes, no emoji.

- Dot size is 92% of the grid step. The step is 1.7 px in a 34 to 40 px button, and 2.7 px in the big round one.
- Use 5 to 9 dots per side. If it needs more, the idea is too complicated.
- An icon alone always needs a tooltip and an accessible name.
- Icons are written as text, `#` for a dot, so anyone can draw a new one:

```
mic          close        check        open         copy         refresh
..###..      #.....#      ........#    .######      ######..     ..###.#
..###..      .#...#.      .......#.    .....##      #....#..     .#...##
..###..      ..#.#..      ......#..    ....#.#      #.######     #...###
#.###.#      ...#...      #....#...    ...#..#      #.#....#     #......
#.###.#      ..#.#..      .#..#....    ..#...#      ###....#     #.....#
#.....#      .#...#.      ..##.....    .#.....      ..#....#     .#...#.
.#####.      #.....#                   #......      ..######     ..###..
...#...
..###..
```

## 7. Motion

Every movement is a spring: *response* is how fast, *damping* is how much it bounces.

| Name | For | Response | Damping | On the web |
|---|---|---|---|---|
| hover | Pointer comes near | 0.26 | 0.86 | `var(--t-hover) var(--s-hover)` |
| press | Finger or mouse down | 0.32 | 0.42 | `var(--t-press) var(--s-press)` |
| toggle | Switches | 0.34 | 0.68 | `var(--t-toggle) var(--s-toggle)` |
| slide | Tabs, highlights | 0.40 | 0.74 | `var(--t-slide) var(--s-slide)` |
| menu | Lists that open | 0.36 | 0.76 | `var(--t-menu) var(--s-menu)` |
| appear | Windows and cards arriving | 0.42 | 0.80 | `var(--t-appear) var(--s-appear)` |
| vanish | Everything that leaves | 0.42 | 1.00 | `var(--t-vanish) var(--s-vanish)` |
| height | Something grows or shrinks | 0.50 | 0.80 | `var(--t-height) var(--s-height)` |
| wobble | Glass after a drag | 0.46 | 0.30 | `var(--t-wobble) var(--s-wobble)` |

- **Appear:** from 90% size and 10 px lower, to full size, while fading in. **Leave:** the same way back, without a bounce.
- **On the web, glass stands still.** Only what is inside it glides in, from 36 px lower, while fading in. A browser works out the whole bending again for every step of a glass that grows or fades, and scrolling freezes.
- **Change of content:** the old picture melts into the new one in 0.30 s. Never cut.
- **Idle:** at most one quiet movement, such as a breathing dot or vixie blinking.
- If the person asked for less motion (`prefers-reduced-motion`), use fades only: no sliding, no bounce, no ripple.

## 8. Components

| Component | Rules |
|---|---|
| **Button** | Pill, 40 high (44 on touch screens). Icon and text 8 px apart. Text says what happens: "Copy", not "OK" |
| **Main button** | The same pill in solid white with dark text. One per view |
| **Icon button** | A circle, 32 to 44 |
| **Toggle** | 44 x 24. Off: clear with a white knob. On: white with a dark knob. No green. The knob stretches while it moves |
| **Tabs** | Two or three words in one pill. A second glass pill slides behind the active word |
| **Dropdown** | A pill that opens a rounded dark list. Rows are 34 high, the highlight follows the pointer |
| **Card** | Corner 26, title 16, light edge line |
| **Status** | A 7 px dot and one lowercase word: "ready", "listening 0:04" |
| **Wave** | A grid of dots, 9 high. Resting: one breathing line. Listening: follows the voice. Thinking: a bump sweeping from side to side. With films every scene has its own: a film strip, an equalizer for a song, fireworks for cheering, a blast, a racing heartbeat, rain |
| **Island** | A black-glass pill at the top center for things happening right now. It grows for more content and shrinks away when done |
| **Message** | A small pill with an icon and two or three words. The more there is left to do, the longer it stays: done 1.2 s, your turn 4 s, a problem 4 s. It waits while the mouse is on it |
| **Cross** | A round drop of glass with a cross. It comes up below something that is being dragged and swells when it is close. Letting go there puts the thing away |
| **Sound switch** | One icon: a note. Off, the note is dimmed and a bright line crosses it |
| **Focus** | A dotted white ring inside the control, for keyboard users |

## 9. The character

It is called vixie, and nothing else (see [TONE.md](TONE.md)). It is a small white pixel figure with a black visor, two pill-shaped eyes and two antenna knobs. It shows the state, so people don't have to read it.

```
.WWS.....WWS.        W  shell          #FAFAFC
.WWS.....WWS.        S  shaded shell   #C8CAD0
..DDD...DDD..        D  seams, slot    #80838C
..WWWWWWWWW..        K  visor          #0D0D10
.WWWWWWWWWWS.        E  eyes           #FFFFFF
WWKKKKKKKKKSS
WKKEEKKKEEKKS        The arms are separate, so they can move.
WKKEEKKKEEKKS        This is the simple standing picture for
WKKEEKKKEEKKS        logos and web pages.
DKKKKKKKKKKKD
WWKKKKKKKKKSS
WWWWWWWWWWWSS
WWWWDDDDDWWSS
WWWWWWWWWWWSS
WWWWWW.WWWSSS
.WWWW...WWSS.
```

- Ready: it looks around and blinks. Listening: the knobs bounce and the slot glows red with the voice. Thinking: it looks up. Done: smiling eyes, green slot.
- In pictures and on pages, draw it with sharp square pixels, at whole-number sizes. Only in the small bubble it is scaled down softly. Never outline or recolor it.
- One vixie per view. It is a character, not a pattern. The exception is a picture that shows all its moves.
- It moves on springs of its own, a little different for a jump, a lean and the knobs. The knobs swing on longest.

### When it joins in

vixie joins in with **Music, Videos, Games** and in your **Free time**. The same four words, in this order, everywhere: in the settings, the right-click menu and on the website. Each has its own switch.

| When | What it does |
|---|---|
| Music | Plays the instrument that leads, or dances. Calm music: it sways. Nothing else |
| Videos | 3D glasses and popcorn. It feels what the scene feels: one scene, one thing (tissue, cushion, flag, blanket). A microphone for podcasts |
| Games | Does what the player does, when the game confirms it: drives, shoots, aims, flies, swims, falls over. It has to see it or hear it: a key alone changes nothing |
| Free time | Its moods, see below |

- The same gestures everywhere: drag moves it, the X switches it off, a click plays with it, a right-click shows the switches.
- Speaking is separate. That bubble always sits at the top center.
- It changes with the person, within about a second. A pause, a closed window or a new song never leaves the old move standing.
- They never mix: a song never brings popcorn, and a film score never brings a guitar.

### Its moods

With nothing to do it stands still and looks at the mouse. Now and then it does something small. That keeps it alive without getting in the way.

| When | What |
|---|---|
| Every 11 to 34 seconds, at random | Looks around, yawns, stretches, nods off, eats, drinks tea, laughs, falls in love, is angry, sneezes, whistles, wonders |
| Every 1.5 to 4 minutes | Dances, or plays with a ball or an instrument |
| Somebody clicks it | Always something happy. Five quick clicks: angry |
| The mouse rushes at it | A fright: wide eyes, a hop, arms out |
| Nobody there | It sleeps, and wakes with a start |

- Never the same mood twice in a row, never a fixed order.
- Work comes first: while it listens or thinks there are no moods.
- A mood is 1.3 to 7 seconds long. Eyes, lean and arms tell it; props are one or two colors, small signs (z, ?, a heart, a note) are white and fade while they rise.

### Its sounds

- Every sound belongs to a movement and starts on it: the crunch on the bite, the stomp when the foot lands.
- Short and dry, made from simple tones and breath. Effects only, never a tune.
- Soft when it is busy with itself, clearer when somebody plays with it.
- Never over music, never in a call, and one switch turns off everything at once.
- On a web page there is no sound before the first click, and none from things that are out of view.

## 10. Words

The full tone of voice is in [TONE.md](TONE.md). In short:

- State the fact, then stop. "Hold Alt, press Space and talk."
- vixie is always lowercase, also at the start of a sentence.
- Say what happened and what to do next. "No speech. Try again a little closer."
- Never blame the person, never use technical words they don't need, no exclamation marks.

## 11. Can everyone use it?

- White text on glass must reach a contrast of 4.5 to 1 **on the brightest thing that can be behind it**. Test it over plain white.
- Never show a state by color alone. The red dot always comes with "listening".
- Everything works with the keyboard, and the focus ring is visible.
- Touch targets are at least 44 px.
- If the browser can't bend the picture, it gets plain toned glass. The page must still look finished.

## 12. Never

- Milky or gray glass, or a dark patch in the middle
- Bold text, a second font, capitals or wide letter spacing
- Square corners on anything pressable
- Two white buttons next to each other
- Colored gradients, rainbow borders, neon glow or colored shadows
- Animations that loop only to look busy
- Sound that can't be switched off, or that starts by itself in a meeting
- A message that takes keys away from somebody who is typing

## 13. Web starter

Load the font from your own site. This CSS works on its own; the script adds the real bend.

```css
@font-face {
  font-family: "Geist Pixel";
  src: url("fonts/GeistPixel.ttf") format("truetype");
  font-display: swap;
}

:root {
  --ink: rgb(255 255 255 / .94);
  --ink-soft: rgb(255 255 255 / .78);
  --ink-off: rgb(255 255 255 / .47);
  --night: #0A0A0C;
  --on-white: #0C0C0E;
  --live: #FF3B30;
  --ok: #30DC62;
  --wait: #FFBE3C;
  --danger-text: #FF9E96;

  --scene-black: #050505;
  --scene-gray: #585858;
  --edge-at: 46%;            /* where the lit edge crosses the page */
  --lit-edge: linear-gradient(59deg, transparent var(--edge-at),
    rgb(255 255 255 / .82) calc(var(--edge-at) + .1%), rgb(255 255 255 / .60) calc(var(--edge-at) + 4%),
    rgb(255 255 255 / .40) calc(var(--edge-at) + 9%), rgb(255 255 255 / .22) calc(var(--edge-at) + 16%),
    rgb(255 255 255 / .09) calc(var(--edge-at) + 26%), transparent calc(var(--edge-at) + 40%));
  --glow: linear-gradient(100deg, rgb(255 255 255 / .28), rgb(255 255 255 / .10) 20px, rgb(255 255 255 / .04) 90px, transparent 200px);

  --r-card: 26px;
  --r-small-window: 38px;
  --r-window: 46px;

  --t-hover: 284ms;
  --s-hover: linear(0, 0.005 1.5%, 0.023 3.3%, 0.051 5.1%, 0.1 7.5%, 0.189 11.1%, 0.495 22.3%, 0.59 26.3%, 0.668 30.0%, 0.729 33.2%, 0.785 36.8%, 0.833 40.4%, 0.874 44.1%, 0.911 48.4%, 0.943 53.3%, 0.968 58.7%, 0.985 64.6%, 1.003 79.8%, 1);
  --t-press: 608ms;
  --s-press: linear(0, 0.01 1.2%, 0.037 2.3%, 0.086 3.7%, 0.156 5.1%, 0.309 7.6%, 0.654 12.6%, 0.782 14.6%, 0.902 16.6%, 1.007 18.6%, 1.085 20.5%, 1.149 22.5%, 1.192 24.3%, 1.221 26.4%, 1.233 29.2%, 1.215 32.5%, 1.176 35.6%, 1.06 42.9%, 1.011 46.5%, 0.972 50.5%, 0.951 54.5%, 0.946 57.7%, 0.95 61.3%, 0.996 75.0%, 1.01 82.0%, 1.011 90.8%, 1);
  --t-toggle: 377ms;
  --s-toggle: linear(0, 0.007 1.7%, 0.027 3.5%, 0.061 5.4%, 0.114 7.8%, 0.23 11.8%, 0.59 23.2%, 0.688 26.7%, 0.769 30.0%, 0.838 33.3%, 0.894 36.4%, 0.941 39.7%, 0.979 43.0%, 1.011 46.8%, 1.033 50.8%, 1.047 55.1%, 1.054 60.0%, 1.048 68.9%, 1);
  --t-slide: 464ms;
  --s-slide: linear(0, 0.006 1.6%, 0.026 3.3%, 0.057 5.1%, 0.106 7.2%, 0.211 10.9%, 0.557 21.9%, 0.654 25.4%, 0.736 28.7%, 0.805 32.0%, 0.861 35.2%, 0.909 38.5%, 0.947 41.8%, 0.98 45.8%, 1.004 49.9%, 1.02 54.4%, 1.029 59.6%, 1.029 70.2%, 1);
  --t-menu: 422ms;
  --s-menu: linear(0, 0.008 1.7%, 0.028 3.4%, 0.059 5.1%, 0.107 7.2%, 0.21 10.8%, 0.544 21.4%, 0.644 25.1%, 0.727 28.5%, 0.793 31.6%, 0.851 35.0%, 0.896 38.1%, 0.935 41.5%, 0.97 45.6%, 0.995 49.9%, 1.012 54.4%, 1.022 59.8%, 1.023 71.3%, 1);
  --t-appear: 496ms;
  --s-appear: linear(0, 0.006 1.5%, 0.023 3.1%, 0.056 4.9%, 0.1 6.9%, 0.197 10.4%, 0.53 21.2%, 0.623 24.7%, 0.707 28.2%, 0.773 31.5%, 0.829 34.7%, 0.875 38.0%, 0.915 41.5%, 0.95 45.6%, 0.977 50.1%, 0.997 54.9%, 1.009 60.5%, 1.015 73.9%, 1);
  --t-vanish: 515ms;
  --s-vanish: linear(0, 0.006 1.4%, 0.02 2.8%, 0.081 6.1%, 0.161 9.2%, 0.449 19.7%, 0.54 23.4%, 0.617 27.0%, 0.683 30.6%, 0.738 34.1%, 0.788 37.8%, 0.83 41.6%, 0.871 46.3%, 0.905 51.4%, 0.932 56.8%, 0.954 63.0%, 0.981 76.7%, 1);
  --t-height: 591ms;
  --s-height: linear(0, 0.007 1.6%, 0.026 3.3%, 0.057 5.0%, 0.102 7.0%, 0.198 10.4%, 0.529 21.2%, 0.622 24.7%, 0.704 28.1%, 0.771 31.4%, 0.829 34.8%, 0.877 38.2%, 0.916 41.6%, 0.951 45.8%, 0.979 50.3%, 0.997 55.1%, 1.009 60.6%, 1.015 73.9%, 1);
  --t-wobble: 1285ms;
  --s-wobble: linear(0, 0.012 0.9%, 0.048 1.8%, 0.106 2.8%, 0.186 3.8%, 0.269 4.6%, 0.368 5.6%, 0.767 9.0%, 0.919 10.4%, 1.051 11.7%, 1.159 13.0%, 1.24 14.2%, 1.304 15.5%, 1.345 16.6%, 1.368 17.9%, 1.372 18.8%, 1.368 19.7%, 1.354 20.6%, 1.331 21.6%, 1.259 23.7%, 1.05 28.6%, 0.961 31.1%, 0.923 32.5%, 0.894 33.8%, 0.875 35.1%, 0.864 36.5%, 0.863 38.4%, 0.877 40.4%, 0.904 42.5%, 1.013 49.7%, 1.038 52.4%, 1.05 55.0%, 1.046 59.2%, 0.996 68.3%, 0.982 73.2%, 0.983 77.8%, 1.006 91.0%, 1.005 98.1%, 1);
}

* { box-sizing: border-box; }

body {
  margin: 0;
  color: var(--ink);
  font: 400 17px/1.5 "Geist Pixel", "Nirmala UI", system-ui, sans-serif;
  font-synthesis: none;
  letter-spacing: -.04em;
  word-spacing: -.12em;
  background: var(--scene-black);
}

/* The scene stays still while the page scrolls: sharp below, out of focus above */
body::before, body::after {
  content: "";
  position: fixed;
  inset: 0;
  z-index: -2;
  background: var(--lit-edge), linear-gradient(200deg, var(--scene-black) 25%, #1C1C1C 60%, var(--scene-gray));
}
body::after {
  inset: -40px;
  background: var(--lit-edge), var(--scene-black);
  filter: blur(16px);
  -webkit-mask: linear-gradient(#000 25%, transparent 55%);
  mask: linear-gradient(#000 25%, transparent 55%);
}

/* Glass */
.glass {
  position: relative;
  border-radius: var(--r-window);
  background: var(--glow), rgb(10 10 12 / .20);
  -webkit-backdrop-filter: blur(3px) saturate(1.32) brightness(.36);
  backdrop-filter: blur(3px) saturate(1.32) brightness(.36);
  box-shadow: 0 5px 24px rgb(0 0 0 / .24);
}
.glass.bends { background: var(--glow); }

/* The edge line, lit from the top left */
.glass::before, .card::before, .btn::before {
  content: "";
  position: absolute;
  inset: 0;
  padding: 1px;
  border-radius: inherit;
  background: linear-gradient(135deg, rgb(255 255 255 / .96), rgb(255 255 255 / .16) 45%, rgb(255 255 255 / .16) 60%, rgb(255 255 255 / .49));
  -webkit-mask: linear-gradient(#000 0 0) content-box, linear-gradient(#000 0 0);
  -webkit-mask-composite: xor;
  mask: linear-gradient(#000 0 0) content-box exclude, linear-gradient(#000 0 0);
  pointer-events: none;
}

.card {
  position: relative;
  padding: 14px 14px 14px 18px;
  border-radius: var(--r-card);
  background: rgb(255 255 255 / .035);
}
.card::before { opacity: .5; }

/* Buttons */
.btn {
  position: relative;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  min-height: 44px;
  padding: 0 20px;
  border: 0;
  border-radius: 999px;
  color: var(--ink);
  background: rgb(255 255 255 / .08);
  font: inherit;
  font-size: 15px;
  letter-spacing: inherit;
  word-spacing: inherit;
  text-decoration: none;
  cursor: pointer;
  transition: scale var(--t-press) var(--s-press), background-color var(--t-hover) var(--s-hover);
}
.btn:hover { background-color: rgb(255 255 255 / .16); scale: 1.015; }
.btn:active { scale: 1.05; }
.btn svg { display: block; }  /* as a letter in a line it would sit 3px too high */
.btn.main { color: var(--on-white); background: rgb(255 255 255 / .94); }
.btn.main:hover { background: #fff; }
.btn.main::before { content: none; }
.btn:focus-visible { outline: 1px dotted currentColor; outline-offset: -5px; }

.soft { color: var(--ink-soft); }

/* Status dot */
.dot { display: inline-block; width: 7px; height: 7px; border-radius: 50%; background: var(--ok); }

/* What is inside comes into view with class "here". The glass itself stands still: never scale or fade it */
.rise > * { opacity: 0; transform: translateY(36px); }
.rise.here > * {
  opacity: 1;
  transform: none;
  transition: opacity .7s cubic-bezier(.2, .7, .2, 1), transform 1s cubic-bezier(.16, 1, .3, 1);
}

@media (prefers-reduced-motion: reduce) {
  .rise > * { transform: none; }
  .btn, .btn:hover, .btn:active { scale: none; transition: background-color .2s; }
}
```

```js
// Dot-matrix icons and vixie, drawn from the text grids in this file.
export function dots(rows, pitch = 1.7) {
  const w = rows[0].length, h = rows.length, r = pitch * .46;
  const c = rows.flatMap((row, y) => [...row].map((ch, x) => ch === "#"
    ? `<circle cx="${((x + .5) * pitch).toFixed(2)}" cy="${((y + .5) * pitch).toFixed(2)}" r="${r.toFixed(2)}"/>` : ""));
  return `<svg aria-hidden="true" width="${w * pitch}" height="${h * pitch}" viewBox="0 0 ${w * pitch} ${h * pitch}" fill="currentColor">${c.join("")}</svg>`;
}

export function pixels(rows, cell = 4) {
  const ink = { W: "#FAFAFC", S: "#C8CAD0", D: "#80838C", K: "#0D0D10", E: "#FFFFFF" };
  const c = rows.flatMap((row, y) => [...row].map((ch, x) => ink[ch]
    ? `<rect x="${x}" y="${y}" width="1" height="1" fill="${ink[ch]}"/>` : ""));
  return `<svg role="img" aria-label="vixie" width="${rows[0].length * cell}" height="${rows.length * cell}" viewBox="0 0 ${rows[0].length} ${rows.length}" shape-rendering="crispEdges">${c.join("")}</svg>`;
}

// Real bending glass for every .glass element. Only Chromium browsers can do this;
// the others keep the plain glass from the CSS.
export function bendGlass(root = document) {
  if (!navigator.userAgentData?.brands.some(b => b.brand === "Chromium")) return;
  const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
  const holder = document.createElement("div");
  holder.innerHTML = `<svg width="0" height="0" style="position:absolute" aria-hidden="true"></svg>`;
  const svg = document.body.appendChild(holder.firstChild);
  // Bright areas are toned down, dark ones keep their color
  const tone = Array.from({ length: 17 }, (_, i) => { const x = i / 16, y = x * .74 / (1 + 1.8 * x); return (y + (1 - y) * .045).toFixed(3); }).join(" ");
  let count = 0;

  function build(el) {
    const w = el.offsetWidth, h = el.offsetHeight;
    if (!w || !h) return;
    const radius = Math.min(parseFloat(getComputedStyle(el).borderTopLeftRadius) || 0, w / 2, h / 2);
    const bevel = Math.min(58, h / 2), reach = bevel * 1.75, step = bevel * .42;
    const edge = (x, y) => {
      const qx = Math.abs(x - w / 2) - w / 2 + radius, qy = Math.abs(y - h / 2) - h / 2 + radius;
      return Math.hypot(Math.max(qx, 0), Math.max(qy, 0)) + Math.min(Math.max(qx, qy), 0) - radius;
    };
    const slope = (x, y, s) => [edge(x + s, y) - edge(x - s, y), edge(x, y + s) - edge(x, y - s)];
    const cv = document.createElement("canvas");
    cv.width = Math.ceil(w / 2);
    cv.height = Math.ceil(h / 2);
    const cx = cv.getContext("2d"), img = cx.createImageData(cv.width, cv.height);
    for (let j = 0, k = 0; j < cv.height; j++) for (let i = 0; i < cv.width; i++, k += 4) {
      const x = i * 2 + 1, y = j * 2 + 1, d = edge(x, y);
      const t = clamp(1 + d / bevel, 0, 1), far = clamp(1 + d / (bevel * 2.6), 0, 1);
      let dx = 0, dy = 0;
      if (far > 0) {
        const n = slope(x, y, 1), len = Math.hypot(...n) || 1, wide = slope(x, y, step), m = t ** 3;
        const pull = (1 - Math.sqrt(1 - t * t)) * bevel * 1.25 + far ** 3 * bevel * .5;
        dx = -(wide[0] / (2 * step) * (1 - m) + n[0] / len * m) * pull;
        dy = -(wide[1] / (2 * step) * (1 - m) + n[1] / len * m) * pull;
      }
      img.data[k] = 128 + 127 * dx / reach;
      img.data[k + 1] = 128 + 127 * dy / reach;
      img.data[k + 2] = 128;
      img.data[k + 3] = 255;
    }
    cx.putImageData(img, 0, 0);

    const id = el.dataset.glass ||= `vixie-glass-${++count}`;
    document.getElementById(id)?.remove();
    svg.insertAdjacentHTML("beforeend", `<filter id="${id}" filterUnits="userSpaceOnUse" x="0" y="0" width="${w}" height="${h}" color-interpolation-filters="sRGB">
      <feGaussianBlur in="SourceGraphic" stdDeviation="1.6" result="soft"/>
      <feImage href="${cv.toDataURL()}" x="0" y="0" width="${w}" height="${h}" preserveAspectRatio="none" result="map"/>
      <feDisplacementMap in="soft" in2="map" scale="${(reach * 2.008).toFixed(1)}" xChannelSelector="R" yChannelSelector="G"/>
      <feColorMatrix type="saturate" values="1.32"/>
      <feComponentTransfer>${["R", "G", "B"].map(c => `<feFunc${c} type="table" tableValues="${tone}"/>`).join("")}</feComponentTransfer>
    </filter>`);
    el.style.backdropFilter = `url(#${id})`;
    el.classList.add("bends");
  }

  const watch = new ResizeObserver(list => list.forEach(e => build(e.target)));
  root.querySelectorAll(".glass").forEach(el => watch.observe(el));
}
```

Example:

```html
<main class="glass" style="max-width: 492px; padding: 20px">
  <h1 style="font-size: 24px; font-weight: 400; margin: 0">vixie</h1>
  <p class="soft" style="margin: 0"><span class="dot"></span> ready</p>
  <section class="card">
    <p>Speak, and the text appears where you type.</p>
    <a class="btn main" href="#">Download for Windows</a>
    <a class="btn" href="#">See the code</a>
  </section>
</main>
```

## 14. For AI tools

When you build something in this style:

1. Read the values at the top first. Use them by name. Don't invent new colors, sizes or timings.
2. Start from the CSS and script in section 13 and copy them without changes.
3. Before you finish, check: one font and one weight, one white button per view, every icon made of dots, no colored gradients, something visible behind the glass, text readable over plain white, keyboard and reduced motion working.
4. If something isn't covered here, choose the calmer option and say so.

## 15. License

The text and code in this file are part of vixie and use its license, GPL 3. Geist Pixel has its own license, the SIL Open Font License. The name vixie and its character belong to this project: please give your own product its own character.
