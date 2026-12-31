# -*- coding: utf-8 -*-
import os
import shutil
import sys

from PyInstaller.utils.hooks import collect_submodules

PACKAGING = SPECPATH
REPO = os.path.dirname(PACKAGING)
SRC = os.path.join(REPO, "src")
sys.path.insert(0, SRC)

import imageio_ffmpeg  # noqa: E402

stage = os.path.join(REPO, "build", "ffmpeg_stage")
os.makedirs(stage, exist_ok=True)
ffmpeg_exe = os.path.join(stage, "ffmpeg.exe")
shutil.copyfile(imageio_ffmpeg.get_ffmpeg_exe(), ffmpeg_exe)

hidden = (
    collect_submodules("pyatv")
    + collect_submodules("zeroconf")
    + collect_submodules("mirrorbridge.mirror")
    + collect_submodules("mirrorbridge.googlecast")
    + [
        "soundcard",
        "soundcard.mediafoundation",
        "mirrorbridge.vdisplay",
        "mirrorbridge.extended",
        "mirrorbridge.gui.extend",
        "mirrorbridge.gui.i18n_zh",
        "airplay_compat",
    ]
)

bridge_src = os.path.join(REPO, "launcher", "ideashare_bridge.py")

a = Analysis(
    [os.path.join(REPO, "launcher", "airplay_whiteboard.py")],
    pathex=[SRC, os.path.join(REPO, "launcher")],
    binaries=[(ffmpeg_exe, "ffmpeg")],
    datas=[(bridge_src, "ideashare")] if os.path.isfile(bridge_src) else [],
    hiddenimports=hidden,
    excludes=["tkinter", "imageio_ffmpeg", "matplotlib", "PIL", "pytest", "IPython"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="AirPlay白板投屏助手",
    console=False,
    icon=os.path.join(PACKAGING, "mirrorbridge.ico")
    if os.path.exists(os.path.join(PACKAGING, "mirrorbridge.ico"))
    else None,
    upx=False,
)
