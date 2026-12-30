# -*- coding: utf-8 -*-
"""一键打包 Windows 单文件 exe。"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SPEC = REPO / "packaging" / "AirPlayBoard.spec"
OUTPUT = REPO / "dist" / "AirPlay白板投屏助手.exe"


def main() -> int:
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", str(SPEC)]
    subprocess.check_call(cmd, cwd=str(REPO))
    print("EXE built successfully:", OUTPUT.exists(), "bytes:", OUTPUT.stat().st_size if OUTPUT.exists() else 0)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
