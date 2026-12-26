# vixie. Copyright (C) 2026 Vivek Chandarana <https://vivekchandarana.in>
# SPDX-License-Identifier: GPL-3.0-only
# This notice must be preserved in all copies and modified versions. Additional terms: see NOTICE.
"""What kind of moment a game shows: driving, a gun, a knife, on foot, a sword in the hand, a menu ...

A small picture recogniser (DINOv2 small, Meta, Apache 2.0 licence, taught with pictures of games) on numpy alone. It gets
one tiny picture of the game, 168 x 168 dots, about twice a second, in memory only. It works offline.
"""
import math
import os
import sys

import numpy as np

SIZE = 168


def _model_path():
    here = os.path.dirname(os.path.abspath(__file__))
    for base in (getattr(sys, "_MEIPASS", here), here):
        path = os.path.join(base, "models", "eyes.npz")
        if os.path.exists(path):
            return path
    return None


class SceneEyes:
    HEADS, PATCH, LAYERS = 6, 14, 12

    def __init__(self):
        path = _model_path()
        if path is None:
            raise FileNotFoundError("models/eyes.npz")
        with np.load(path) as z:
            # The big tables are stored as whole numbers from -127 to 127, with one scale for each column
            self.w = {k: z[k].astype(np.float32) * (z[k + "_scale"] if k + "_scale" in z.files else 1.0)
                      for k in z.files if k != "names" and not k.endswith("_scale")}
            self.names = [str(n) for n in z["names"]]

    def _norm(self, x, p):
        d = x - x.mean(-1, keepdims=True)
        return d / np.sqrt((d * d).mean(-1, keepdims=True) + 1e-6) * self.w[p + "w"] + self.w[p + "b"]

    def _line(self, x, p):
        return x @ self.w[p + "w"] + self.w[p + "b"]

    def picture(self, a):
        """a: 168 x 168 x 3, 0..255 -> 768 numbers that say what is on it."""
        g, w = SIZE // self.PATCH, self.w
        x = (a.astype(np.float32) - w["mean"]) / w["std"]
        x = self._line(x.reshape(g, self.PATCH, g, self.PATCH, 3).transpose(0, 2, 4, 1, 3).reshape(g * g, -1), "patch_")
        x = np.concatenate((w["first"][None], x)) + w["place"]
        n = len(x)
        for i in range(self.LAYERS):
            q, k, v = self._line(self._norm(x, f"{i}_n1_"), f"{i}_qkv_").reshape(n, 3, self.HEADS, -1).transpose(1, 2, 0, 3)
            a = q @ k.transpose(0, 2, 1) / math.sqrt(q.shape[-1])
            a = np.exp(a - a.max(-1, keepdims=True))
            a /= a.sum(-1, keepdims=True)
            x = x + self._line((a @ v).transpose(1, 0, 2).reshape(n, -1), f"{i}_o_") * w[f"{i}_s1"]
            y = self._line(self._norm(x, f"{i}_n2_"), f"{i}_f1_")
            x = x + self._line(0.5 * y * (1.0 + np.tanh(0.7978846 * (y + 0.044715 * y * y * y))), f"{i}_f2_") * w[f"{i}_s2"]
        x = self._norm(x, "post_")
        return np.concatenate((x[0], x[1:].mean(axis=0)))

    def scenes(self, a):
        """{scene: 0..1}, together 1."""
        s = self._line(self.picture(a), "scenes_")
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
