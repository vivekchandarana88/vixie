# -*- mode: python ; coding: utf-8 -*-

ROOT = SPECPATH  # the folder of this file

# Product name and version inside vixie.exe
import sys
sys.path.insert(0, ROOT)
from vixie_update import APP_VERSION
from PyInstaller.utils.win32 import versioninfo as vi
_four = tuple(int(x) for x in APP_VERSION.split('.')) + (0,)
_info = vi.VSVersionInfo(
    ffi=vi.FixedFileInfo(filevers=_four, prodvers=_four),
    kids=[
        vi.StringFileInfo([vi.StringTable('040904B0', [
            vi.StringStruct('ProductName', 'vixie'),
            vi.StringStruct('ProductVersion', APP_VERSION),
            vi.StringStruct('FileDescription', 'vixie'),
            vi.StringStruct('FileVersion', APP_VERSION),
            vi.StringStruct('OriginalFilename', 'vixie.exe'),
            vi.StringStruct('CompanyName', 'Vivek Chandarana'),
            vi.StringStruct('LegalCopyright', 'Copyright 2026 Vivek Chandarana, GPL 3'),
            vi.StringStruct('LegalTrademarks', 'vixie is a trademark of Vivek Chandarana'),
        ])]),
        vi.VarFileInfo([vi.VarStruct('Translation', [1033, 1200])]),
    ],
)

a = Analysis(
    [ROOT + '/dynamic_island.py'],
    pathex=[ROOT],
    binaries=[],
    datas=[(ROOT + '/fonts/GeistPixel.ttf', 'fonts'), (ROOT + '/fonts/OFL.txt', 'fonts'), (ROOT + '/LICENSE', '.'), (ROOT + '/NOTICE', '.'), (ROOT + '/THIRD_PARTY.md', '.'), (ROOT + '/vixie_icon.ico', '.'),
           (ROOT + '/models/yamnet.npz', 'models'), (ROOT + '/models/eyes.npz', 'models'), (ROOT + '/models/NOTICE.txt', 'models'), (ROOT + '/models/LICENSE-APACHE-2.0.txt', 'models')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    # Speech models and Google's SDK are not used by the installed app; without this the build is 2.6 GB
    excludes=['torch', 'whisper', 'faster_whisper', 'ctranslate2', 'onnxruntime', 'av', 'numba', 'llvmlite', 'nvidia',
              'tokenizers', 'huggingface_hub', 'hf_xet', 'google', 'pydantic', 'pydantic_core', 'cryptography', 'httpx',
              'websockets', 'yaml', 'PIL', 'scipy', 'matplotlib', 'tkinter', 'setuptools', 'pip', 'IPython', 'pytest'],
    noarchive=False,
    optimize=0,
)
# Qt pieces vixie never loads
_unused = ('opengl32sw', 'qt6pdf', 'qt6quick', 'qt6qml', 'qt6virtualkeyboard', 'qt6network', 'd3dcompiler', 'translations')
a.binaries = [b for b in a.binaries if not any(u in b[0].lower() for u in _unused)]
a.datas = [d for d in a.datas if not any(u in d[0].lower() for u in _unused)]

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='vixie',
    version=_info,
    icon=ROOT + '/vixie_icon.ico',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='vixie',
)
