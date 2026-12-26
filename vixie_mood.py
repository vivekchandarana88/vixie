# vixie. Copyright (C) 2026 Vivek Chandarana <https://vivekchandarana.in>
# SPDX-License-Identifier: GPL-3.0-only
# This notice must be preserved in all copies and modified versions. Additional terms: see NOTICE.
"""The mood of a sound in five numbers, for songs and for videos whose title does not say what they are.

valence  -1 sad .. 1 happy        arousal  -1 calm .. 1 excited        tension  0 .. 1 frightening
beat      0 .. 1 how much it drives: bass that lands on a steady beat   speech   0 .. 1 somebody talks, or did a moment ago

It knows nothing about vixie: it only takes scores and gives numbers. Measured with 29 mixed scenes (tests/mood.py):
music drowns crying almost completely, for the recogniser it is then singing. What tells a sad scene from a song to
dance to is the beat, so that decides, and crying counts only when it is clearly heard.
"""
import math

# sound: (valence, arousal, tension, how much it weighs, the score from which it counts, the score at which it is certain)
SOUNDS = {
    "cry": (-1.0, 0.1, 0.2, 4.0, 0.10, 0.40),
    "scream": (-0.7, 0.9, 1.0, 4.0, 0.12, 0.40),
    "laugh": (0.9, 0.5, 0.0, 3.0, 0.10, 0.40),
    "scary": (-0.4, 0.2, 0.9, 1.5, 0.05, 0.30),
    "boom": (-0.2, 0.8, 0.8, 1.5, 0.20, 0.60),
    "music": (0.15, 0.0, 0.0, 1.0, 0.20, 0.90),
}
GROUPS = {"cry": (19, 21, 22), "scream": (11,), "laugh": (13, 15, 16, 17, 18), "scary": (276,), "boom": (420, 424, 426, 427, 430)}
FULL = 0.34   # bass times steadiness of a real dance track


def _ease(v, to, dt, up, down):
    return v + (to - v) * (1.0 - math.exp(-dt / (up if to > v else down)))


class Mood:
    # Dancing begins above the first and ends below the second, so that it never flickers between the two
    DANCE, STILL = 0.60, 0.45
    TALKED = 0.30   # this much talk in the last half minute: a pause of the speaker is no song

    def __init__(self):
        self.fresh()

    def fresh(self):
        """Something else plays now."""
        self.valence = self.arousal = self.tension = self.beat = self.speech = 0.0
        self.drives = False   # a beat to dance to
        self._long = 0.0      # the beat of the last seconds: one strong passage in calm music is no dance
        self.sad = 0.0        # seconds of clear crying

    def hear(self, found, low, sure, level, dt, song=False):
        """found: scores by name. low, sure: bass and steadiness of the beat, 0..1. song: a music app or the title says that it is
        a song. Then a rough voice is singing and no distress, however much it sounds like it."""
        dt = min(dt, 1.0)
        total, sums = 0.6, [0.0, 0.0, 0.0]
        for name, (v, a, t, weight, begins, certain) in SOUNDS.items():
            k = weight * min(1.0, max(0.0, (found.get(name, 0.0) - begins) / (certain - begins)))
            total += k
            sums[0] += k * v
            sums[1] += k * a
            sums[2] += k * t
        v, a, t = (s / total for s in sums)
        if song:
            v, t = max(v, 0.15 * v), 0.15 * t
        music = min(1.0, max(0.0, (found.get("music", 0.0) - 0.1) / 0.25))
        self.beat = _ease(self.beat, min(1.0, low * sure / FULL) * music, dt, 1.6, 3.0)
        self._long = _ease(self._long, min(1.0, low * sure / FULL) * music, dt, 3.5, 4.5)
        self.drives = self._long > (self.STILL if self.drives else self.DANCE)
        # What frightens or saddens comes at once and goes slowly: it lasts over the pause between two sobs
        self.valence += (v - self.valence) * (1.0 - math.exp(-dt / (0.35 if v < self.valence and v < 0.0 else 2.5 if self.valence < 0.0 else 1.0)))
        self.tension = _ease(self.tension, t, dt, 0.35, 2.5)
        self.arousal = _ease(self.arousal, max(-1.0, min(1.0, a + 1.4 * self.beat - 0.5 * music)), dt, 1.0, 2.0)
        talk = found.get("speech", 0.0) * (1.0 - min(1.0, 2.0 * found.get("singing", 0.0)))
        self.speech = _ease(self.speech, talk, dt, 4.0, 25.0)
        self.sad = min(3.0, self.sad + dt) if found.get("cry", 0.0) > 0.35 and not song else max(0.0, self.sad - 0.25 * dt)

    @property
    def pep(self):
        """0: sways quietly. 1: dances with everything it has. Less when something sad or frightening happens."""
        x = max(0.0, min(1.0, (self.beat - 0.22) / 0.34))
        return x * x * (3.0 - 2.0 * x) * max(0.0, 1.0 + 1.6 * min(0.0, self.valence)) * (1.0 - self.tension)

    @property
    def song(self):
        """May this be a song, if nothing else says so?"""
        return self.drives and self.speech < self.TALKED and self.valence > -0.25

    def values(self):
        return self.valence, self.arousal, self.tension, self.beat, self.speech
