# vixie. Copyright (C) 2026 Vivek Chandarana <https://vivekchandarana.in>
# SPDX-License-Identifier: GPL-3.0-only
# This notice must be preserved in all copies and modified versions. Additional terms: see NOTICE.
"""Recognises singing, instruments and the sounds of games with YAMNet, Google's small sound classifier.

Runs fully on this computer, on plain numpy: the network is a stack of 27 simple convolutions, so it needs
no AI runtime. Weights: YAMNet by the TensorFlow Authors, Apache License 2.0 (models/yamnet.npz holds the
layers and the sound classes vixie uses; made from huggingface.co/audiojs/yamnet).
"""
import os
import sys

import numpy as np

import vixie_mood

# What vixie cares about -> YAMNet classes (numbers from its class map)
GROUPS = {
    "singing": (24, 25, 26, 27, 28, 29, 30, 31, 32, 249, 250),  # singing, choir, chant, rapping, humming, vocal music
    "speech": (0, 1, 2, 3),
    "drums": (156, 157, 158, 159, 160, 161, 162, 163, 164, 166, 167),
    "guitar": (134, 135, 136, 137, 138, 139, 140, 141),
    "keys": (147, 148, 149, 150, 151, 152, 155),
    "dj": (153, 154, 212, 213, 234, 235, 236, 237, 238, 239, 240, 241, 242),
    "music": (132,),
}
# Usual score (log10) of each instrument group in any music. The network says "music" loudly and names
# instruments quietly, so an instrument counts by how far it rises above what it always scores.
USUAL = {"drums": -3.06, "guitar": -3.26, "keys": -2.82, "dj": -2.65}
# The sounds of games, only looked at while a game is in front
GAME_GROUPS = {
    "engine": (294, 300, 301, 309, 310, 320, 337, 338, 342, 343, 345, 346, 347),
    "skid": (306, 307),
    "crash": (463, 464, 472),
    "siren": (316, 317, 318, 319, 390),
    "shot": (421, 422, 423, 425),
    "boom": (420, 424, 426, 427, 430),
    "blade": (478, 434, 466),
    "swing": (453,),
    "arrow": (452,),
    "punch": (454, 461, 460),
    "horse": (82, 83),
    "crowd": (61, 62, 64),
    "referee": (35, 396),
    "air": (329, 330, 331, 332, 333, 334),
    "heli": (333,),
    "water": (282, 295, 298, 299, 439),
    "steps": (46, 48),
    "fire": (292, 293, 281),
    "roar": (74, 104, 105),
    "tools": (413, 414, 419, 431, 432, 360),
    "music": (132, 267, 276),
    "speech": (0, 1, 2, 3),
    # films, videos and podcasts
    "laugh": (13, 15, 16, 17, 18),
    "clap": (58, 62),
    "scream": (11,),
    "cry": (19, 21, 22),
    "scary": (276,),
}
# Asked together with GROUPS while music plays: what vixie_mood needs on top. All of it is in the model already
MOOD_GROUPS = {**GROUPS, **vixie_mood.GROUPS}
_CHOSEN = sorted({c for g in (*GROUPS.values(), *GAME_GROUPS.values()) for c in g})


def _model_path():
    here = os.path.dirname(os.path.abspath(__file__))
    for base in (getattr(sys, "_MEIPASS", here), here):
        path = os.path.join(base, "models", "yamnet.npz")
        if os.path.exists(path):
            return path
    return None


class SoundTagger:
    """classify(mono samples, rate) -> {class number: 0..1} for about the last second of sound."""
    FRAMES, BANDS = 96, 64

    def __init__(self):
        path = _model_path()
        if path is None:
            raise FileNotFoundError("models/yamnet.npz")
        with np.load(path) as z:
            self.first = (z["w0"].astype(np.float32), z["b0"].astype(np.float32))
            self.blocks = []
            for i in range(1, 14):
                self.blocks.append((int(z["strides"][i - 1]), z[f"d{i}"].astype(np.float32), z[f"db{i}"].astype(np.float32),
                                    z[f"p{i}"].astype(np.float32), z[f"pb{i}"].astype(np.float32)))
            self.out = (z["out"].astype(np.float32), z["out_b"].astype(np.float32))
            self.classes = z["classes"].tolist()
        self._mel = {}

    # -- sound to picture ---------------------------------------------------------
    @staticmethod
    def need(rate):
        """Samples of sound one look needs."""
        return int(round(rate * 0.985)) + 1

    def _bank(self, rate):
        """Triangular mel filters (HTK scale, 125-7500 Hz) over a spectrum with 31.25 Hz steps."""
        if rate not in self._mel:
            n = rate // 16000
            hz = np.arange(257) * 31.25
            mel = lambda f: 1127.0 * np.log1p(np.asarray(f) / 700.0)
            edge = np.linspace(mel(125.0), mel(7500.0), self.BANDS + 2)
            m = mel(hz)[:, None]
            up, down = (m - edge[:-2]) / (edge[1:-1] - edge[:-2]), (edge[2:] - m) / (edge[2:] - edge[1:-1])
            bank = np.maximum(0.0, np.minimum(up, down))
            bank[0] = 0.0
            size = 400 * n
            window = 0.5 - 0.5 * np.cos(2 * np.pi * np.arange(size) / size)
            self._mel[rate] = (n, size, window.astype(np.float32), bank.astype(np.float32))
        return self._mel[rate]

    def picture(self, x, rate):
        if rate % 16000:  # 44.1 kHz and friends
            n = int(len(x) * 48000 / rate)
            x, rate = np.interp(np.arange(n) * (rate / 48000), np.arange(len(x)), x).astype(np.float32), 48000
        n, size, window, bank = self._bank(rate)
        hop = 160 * n
        x = x[-(size + (self.FRAMES - 1) * hop):]
        if len(x) < size + (self.FRAMES - 1) * hop:
            x = np.pad(x, (size + (self.FRAMES - 1) * hop - len(x), 0))
        at = np.arange(size)[None, :] + hop * np.arange(self.FRAMES)[:, None]
        # At n times 16 kHz an n times longer transform has the same 31.25 Hz steps, so no resampling is needed
        spec = np.abs(np.fft.rfft(x[at] * window, 512 * n, axis=1))[:, :257] / n
        return np.log(spec.astype(np.float32) @ bank + 0.001)

    # -- the network ----------------------------------------------------------------
    @staticmethod
    def _pad(x, stride):
        """Same padding as TensorFlow: with stride 2 only at the end."""
        return np.pad(x, ((0, 0), (0, 1), (0, 1)) if stride == 2 else ((0, 0), (1, 1), (1, 1)))

    def _depthwise(self, x, w, b, stride):
        c, h, k = x.shape
        q = self._pad(x, stride)
        oh, ow = (h + 1) // 2 if stride == 2 else h, (k + 1) // 2 if stride == 2 else k
        y = np.zeros((c, oh, ow), np.float32)
        for i in range(3):
            for j in range(3):
                y += q[:, i:i + oh * stride:stride, j:j + ow * stride:stride][:, :oh, :ow] * w[:, i, j, None, None]
        y += b[:, None, None]
        return np.maximum(y, 0, out=y)

    def run(self, picture):
        x = np.asarray(picture, np.float32)[None]
        w, b = self.first
        q = self._pad(x, 2)[0]
        oh, ow = 48, 32
        y = np.zeros((len(b), oh, ow), np.float32)
        for i in range(3):
            for j in range(3):
                y += w[:, i, j, None, None] * q[i:i + 2 * oh:2, j:j + 2 * ow:2][:oh, :ow]
        x = np.maximum(y + b[:, None, None], 0)
        for stride, dw, db, pw, pb in self.blocks:
            x = self._depthwise(x, dw, db, stride)
            c, h, k = x.shape
            y = pw @ x.reshape(c, -1)
            y += pb[:, None]
            x = np.maximum(y, 0, out=y).reshape(-1, h, k)
        w, b = self.out
        return 1.0 / (1.0 + np.exp(-np.clip(x.mean(axis=(1, 2)) @ w + b, -30, 30)))

    def groups(self, x, rate, which=None):
        """Best score of each group for the last second of sound, whatever volume it plays at."""
        table = which or GROUPS
        x = np.asarray(x, np.float32)
        x = x * min(20.0, 0.1 / (float(np.sqrt(np.mean(x * x))) + 1e-6))
        s = self.classify(x, rate)
        return {name: max(s[c] for c in classes) for name, classes in table.items()}

    def classify(self, x, rate):
        return dict(zip(self.classes, self.run(self.picture(x, rate)).tolist()))
