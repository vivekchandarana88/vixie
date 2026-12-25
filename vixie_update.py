# vixie. Copyright (C) 2026 Vivek Chandarana <https://vivekchandarana.in>
# SPDX-License-Identifier: GPL-3.0-only
# This notice must be preserved in all copies and modified versions. Additional terms: see NOTICE.
"""vixie's version number and its updater.

The repository holds version.json: {"version": "1.6.0", "url": "https://github.com/.../vixie_Setup_1.6.0.exe",
"sha256": "..."}. An installer is only started when it comes from this repository's releases and its
fingerprint matches, so a broken or swapped download is never run.
"""
import ctypes
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from urllib.request import Request, urlopen

APP_VERSION = "1.9.6"
REPO = "vivekchandarana88/vixie"

FEED = f"https://raw.githubusercontent.com/{REPO}/main/version.json"
DOWNLOADS = f"https://github.com/{REPO}/releases/download/"
ISSUES = f"https://github.com/{REPO}/issues/new"
FOLDER = "vixie-update-"  # in the temp folder, one for each download


def _from_store():
    """True inside a Microsoft Store package. The Store then does the updates."""
    size = ctypes.c_uint32(0)
    return ctypes.windll.kernel32.GetCurrentPackageFullName(ctypes.byref(size), None) != 15700  # no package


IN_STORE = _from_store()


def number(version):
    try:
        return tuple(int(x) for x in str(version).strip().lstrip("v").split("."))
    except ValueError:
        return (0,)


def _open(url, timeout):
    return urlopen(Request(url, headers={"User-Agent": "vixie-updater", "Cache-Control": "no-cache"}), timeout=timeout)


def check():
    """The published update as a dict, or None when this is the newest version. Raises without internet."""
    with _open(FEED, 8) as resp:
        info = json.loads(resp.read(20000).decode("utf-8"))
    ok = str(info.get("url", "")).startswith(DOWNLOADS) and len(str(info.get("sha256", ""))) == 64
    return info if ok and number(info.get("version")) > number(APP_VERSION) else None


def install(info):
    """Download, verify and start the installer. vixie then closes, and the installer opens the new one."""
    if not str(info["url"]).startswith(DOWNLOADS):
        raise ValueError("update does not come from vixie's releases")
    path = os.path.join(tempfile.mkdtemp(prefix=FOLDER), "vixie_Setup.exe")
    seen = hashlib.sha256()
    with _open(info["url"], 60) as resp, open(path, "wb") as f:
        while chunk := resp.read(1 << 16):
            seen.update(chunk)
            f.write(chunk)
    if seen.hexdigest() != str(info["sha256"]).lower():
        os.remove(path)
        raise ValueError("the downloaded file does not match the published one")
    subprocess.Popen([path, "/SILENT", "/NORESTART"], close_fds=True)


def tidy():
    """Delete the installers of earlier updates. One that is still running is locked and stays."""
    for folder in Path(tempfile.gettempdir()).glob(FOLDER + "*"):
        shutil.rmtree(folder, ignore_errors=True)
