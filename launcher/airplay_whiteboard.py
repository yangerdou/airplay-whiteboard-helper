# -*- coding: utf-8 -*-
"""Windows 走 AirPlay 通道向会议白板无线投屏。"""

from __future__ import annotations

import ctypes
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(os.path.dirname(ROOT), "src")
for _p in (SRC, ROOT):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import airplay_compat

airplay_compat.install()

RULE_TCP = "AirPlayBoard-TCP7878"
RULE_UDP = "AirPlayBoard-UDP7010"


def _msgbox(text: str, caption: str, flags: int = 0x40) -> int:
    return ctypes.windll.user32.MessageBoxW(None, text, caption, flags)


def _rule_exists(name: str) -> bool:
    try:
        out = subprocess.check_output(
            ["netsh", "advfirewall", "firewall", "show", "rule", f"name={name}"],
            stderr=subprocess.STDOUT,
            creationflags=0x08000000,
            timeout=10,
        )
        text = out.decode("gbk", "ignore")
        return name in text and "Enable" in text or name in text and "启用" in text
    except Exception:
        return False


def _add_rules() -> bool:
    cmd = (
        'advfirewall firewall add rule name="{0}" dir=in action=allow '
        'protocol=TCP localport=7878 profile=private,domain & '
        'advfirewall firewall add rule name="{1}" dir=in action=allow '
        'protocol=UDP localport=7010,319,320 profile=private,domain'
    ).format(RULE_TCP, RULE_UDP)
    rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", "cmd.exe", "/c netsh " + cmd, None, 0)
    if int(rc) <= 32:
        return False
    for _ in range(60):
        if _rule_exists(RULE_TCP) and _rule_exists(RULE_UDP):
            return True
        time.sleep(0.5)
    return False


def ensure_firewall() -> None:
    if sys.platform != "win32":
        return
    if _rule_exists(RULE_TCP) and _rule_exists(RULE_UDP):
        return
    answer = _msgbox(
        "首次使用需要放行本机端口，白板才能取到画面与时钟同步。\n"
        "点击「确定」后请在 Windows 权限弹窗中选择「是」。\n"
        "也可点「取消」跳过，稍后手动放行 TCP 7878 与 UDP 7010。",
        "AirPlay 白板投屏助手",
        0x41,
    )
    if answer == 1:
        _add_rules()


def prepare_settings() -> None:
    from mirrorbridge.config import Settings, app_data_dir

    path = app_data_dir() / "settings.json"
    first = not path.exists()
    settings = Settings.load(path)
    if first:
        settings.language = "zh"
        settings.mirror_apple_tv = True
        settings.mirror_latency = "low"
        settings.mirror_sound = True
        settings.capture_audio = True
        settings.save(path)
    elif settings.language == "en":
        settings.language = "zh"
        settings.save(path)


def main() -> int:
    if sys.platform == "win32":
        ensure_firewall()
    prepare_settings()
    from mirrorbridge.gui.app import run_gui

    return run_gui(open_window=True)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:  # pylint: disable=broad-except
        _msgbox(f"启动失败：{exc}", "AirPlay 白板投屏助手", 0x10)
        raise
