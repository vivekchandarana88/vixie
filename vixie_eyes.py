# vixie. Copyright (C) 2026 Vivek Chandarana <https://vivekchandarana.in>
# SPDX-License-Identifier: GPL-3.0-only
# This notice must be preserved in all copies and modified versions. Additional terms: see NOTICE.
"""What kind of moment a game shows: driving, aiming, on foot, a sword in the hand, a menu ...

A small picture recogniser (the image half of TinyCLIP, Microsoft, MIT licence) on numpy alone. It gets one tiny
picture of the game, 224 x 224 dots, about once a second, in memory only. It works offline.
"""
import math
import os
import sys

import numpy as np

SIZE = 224
_MEAN = np.array([0.48145466, 0.4578275, 0.40821073], np.float32) * 255
_STD = np.array([0.26862954, 0.26130258, 0.27577711], np.float32) * 255


def _model_path():
    here = os.path.dirname(os.path.abspath(__file__))
    for base in (getattr(sys, "_MEIPASS", here), here):
        path = os.path.join(base, "models", "eyes.npz")
        if os.path.exists(path):
            return path
    return None


class SceneEyes:
    HEADS, PATCH, LAYERS = 4, 16, 10

    def __init__(self):
        path = _model_path()
        if path is None:
            raise FileNotFoundError("models/eyes.npz")
        with np.load(path) as z:
            self.w = {k: z[k].astype(np.float32) for k in z.files if k != "names"}
            self.names = [str(n) for n in z["names"]]

    def _norm(self, x, p):
        d = x - x.mean(-1, keepdims=True)
        return d / np.sqrt((d * d).mean(-1, keepdims=True) + 1e-5) * self.w[p + "w"] + self.w[p + "b"]

    def _line(self, x, p):
        return x @ self.w[p + "w"] + self.w[p + "b"]

    def picture(self, a):
        """a: 224 x 224 x 3, 0..255 -> 512 numbers that say what is on it."""
        g = SIZE // self.PATCH
        x = (a.astype(np.float32) - _MEAN) / _STD
        x = x.reshape(g, self.PATCH, g, self.PATCH, 3).transpose(0, 2, 4, 1, 3).reshape(g * g, -1) @ self.w["patch"]
        x = np.concatenate((self.w["first"][None], x)) + self.w["place"]
        x = self._norm(x, "pre_")
        n = len(x)
        for i in range(self.LAYERS):
            y = self._norm(x, f"{i}_n1_")
            q, k, v = (self._line(y, f"{i}_{c}_").reshape(n, self.HEADS, -1).transpose(1, 0, 2) for c in "qkv")
            a = q @ k.transpose(0, 2, 1) / math.sqrt(q.shape[-1])
            a = np.exp(a - a.max(-1, keepdims=True))
            a /= a.sum(-1, keepdims=True)
            x = x + self._line((a @ v).transpose(1, 0, 2).reshape(n, -1), f"{i}_o_")
            y = self._line(self._norm(x, f"{i}_n2_"), f"{i}_f1_")
            x = x + self._line(0.5 * y * (1.0 + np.tanh(0.7978846 * (y + 0.044715 * y * y * y))), f"{i}_f2_")
        e = self._norm(x[:1], "post_")[0] @ self.w["out"]
        return e / np.linalg.norm(e)

    def scenes(self, a):
        """{scene: 0..1}, together 1."""
        s = self.w["scenes"] @ self.picture(a) + self.w["scenes_b"]
        s = np.exp(s - s.max())
        return dict(zip(self.names, (s / s.sum()).tolist()))


def cover(a, box):
    """Paints over vixie's own bubble, box in 0..1 of the picture, so that the robot never looks at itself."""
    x0, y0, x1, y1 = box
    h, w = a.shape[:2]
    left, right = max(0, int(x0 * w)), min(w, int(math.ceil(x1 * w)))
    top, bottom = max(0, int(y0 * h)), min(h, int(math.ceil(y1 * h)))
    if left < right and top < bottom:
        a[top:bottom, left:right] = a[min(h - 1, bottom), left:right][None]
    return a
