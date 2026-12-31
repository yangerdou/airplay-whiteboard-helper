"""Huawei IdeaHub channel: Miracast (Win+K), IdeaShare client and network self-check.

IdeaHub B3 does not advertise AirPlay; its Windows/Mac projection paths are Miracast and
IdeaShare (projection code). This module keeps those paths one click away and reports why
discovery fails on a given LAN.
"""

from __future__ import annotations

import ctypes
import os
import re
import socket
import subprocess
import time
import webbrowser
from typing import Optional

IDEA_SHARE_URL = "https://www.huaweicloud.com/product/ideahub/ideashare.html"
IDEA_SHARE_PORTS = (1444, 4999, 2222)
NO_WINDOW = 0x08000000


def local_ipv4() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        try:
            return socket.gethostbyname(socket.gethostname())
        except Exception:
            return ""


def find_ideashare() -> Optional[str]:
    """Return the installed IdeaShare.exe path, or None."""
    candidates = []
    roots = []
    try:
        import winreg
        for hive, key in (
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
            (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
        ):
            with winreg.OpenKey(hive, key) as root:
                i = 0
                while True:
                    try:
                        sub = winreg.EnumKey(root, i)
                    except OSError:
                        break
                    i += 1
                    try:
                        with winreg.OpenKey(root, sub) as item:
                            name = str(winreg.QueryValueEx(item, "DisplayName")[0])
                            if "ideashare" not in name.lower():
                                continue
                            for field in ("DisplayIcon", "InstallLocation"):
                                try:
                                    value = str(winreg.QueryValueEx(item, field)[0])
                                except OSError:
                                    continue
                                value = value.split(",")[0].strip('"')
                                if value.lower().endswith(".exe"):
                                    candidates.append(value)
                                elif os.path.isdir(value):
                                    candidates.append(os.path.join(value, "IdeaShare.exe"))
                    except OSError:
                        continue
    except Exception:
        pass
    for base in (
        os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
        os.environ.get("ProgramFiles", r"C:\Program Files"),
        os.environ.get("LOCALAPPDATA", ""),
    ):
        if base:
            candidates.append(os.path.join(base, "IdeaShare", "IdeaShare.exe"))
            candidates.append(os.path.join(base, "Huawei", "IdeaShare", "IdeaShare.exe"))
    for path in candidates:
        if path and os.path.isfile(path):
            return path
    return None


def open_miracast() -> str:
    """Open Windows' wireless display / Connect panel (same page as Win+K)."""
    if os.name == "nt":
        try:
            os.startfile("ms-settings:connecting")
            return "miracast_opened"
        except Exception:
            try:
                u = ctypes.windll.user32
                u.keybd_event(0x5B, 0, 0, 0)  # Win down
                u.keybd_event(0x4B, 0, 0, 0)  # K down
                u.keybd_event(0x4B, 0, 2, 0)  # K up
                u.keybd_event(0x5B, 0, 2, 0)  # Win up
                return "miracast_opened"
            except Exception:
                pass
    return "miracast_failed"


def open_ideashare() -> str:
    exe = find_ideashare()
    if exe:
        try:
            subprocess.Popen([exe], creationflags=NO_WINDOW)
            return "ideashare_started"
        except Exception:
            pass
    webbrowser.open(IDEA_SHARE_URL)
    return "ideashare_download"


def _ping(ip: str) -> bool:
    try:
        out = subprocess.check_output(
            ["ping", "-n", "1", "-w", "1000", ip],
            stderr=subprocess.STDOUT,
            creationflags=NO_WINDOW,
            timeout=5,
        )
        text = out.decode("gbk", "ignore")
        return bool(re.search(r"TTL=|ttl=", text))
    except Exception:
        return False


def _port_open(ip: str, port: int, timeout: float = 0.35) -> bool:
    try:
        with socket.create_connection((ip, port), timeout=timeout):
            return True
    except Exception:
        return False


def _firewall_status() -> str:
    if os.name != "nt":
        return "非 Windows 系统，跳过"
    try:
        out = subprocess.check_output(
            ["netsh", "advfirewall", "firewall", "show", "rule", "name=all"],
            stderr=subprocess.STDOUT,
            creationflags=NO_WINDOW,
            timeout=20,
        )
        text = out.decode("gbk", "ignore")
    except Exception as exc:
        return f"读取失败：{exc}"
    active = []
    for block in re.split(r"\r?\n\r?\n", text):
        if not re.search(r"启用\s*:\s*是|Enabled\s*:\s*Yes", block):
            continue
        m = re.search(r"本地端口\s*:\s*(.+)", block) or re.search(r"LocalPort\s*:\s*(.+)", block)
        if not m:
            continue
        ports = m.group(1)
        for p in ("5353", "1444", "4999", "2222"):
            if re.search(rf"\b{p}\b", ports) and p not in active:
                active.append(p)
    missing = [p for p in ("5353", "1444", "4999", "2222") if p not in active]
    if not missing:
        return "UDP 5353 与 TCP/UDP 1444、4999、2222 均有入站放行规则"
    return "未在启用的入站规则中发现端口：" + "、".join(missing) + "（建议放行 UDP 5353、TCP/UDP 1444/4999/2222）"


def _mdns_peers(seconds: float = 3.0) -> list[str]:
    try:
        from zeroconf import ServiceBrowser, Zeroconf
    except Exception:
        return []
    seen = set()
    own = local_ipv4()

    class _Listener:
        def add_service(self, zc, service_type, name):
            try:
                info = zc.get_service_info(service_type, name)
                if not info or not info.addresses:
                    return
                for addr in info.addresses:
                    ip = ".".join(map(str, addr))
                    if ip != own and ip not in seen:
                        seen.add(ip)
            except Exception:
                pass

        def remove_service(self, *_args):
            pass

        def update_service(self, *_args):
            pass

    zc = Zeroconf()
    try:
        ServiceBrowser(zc, "_services._dns-sd._udp.local.", _Listener())
        time.sleep(seconds)
    finally:
        zc.close()
    return sorted(seen)


def diagnose(board_ip: str = "") -> str:
    """Produce a plain-Chinese diagnostic report for an IdeaHub on the LAN."""
    ip = local_ipv4()
    exe = find_ideashare()
    lines = [
        "【本机】",
        f"IPv4：{ip or '未获取到'}",
        f"IdeaShare 客户端：{'已安装 ' + exe if exe else '未安装（点「IdeaShare 客户端」可下载）'}",
        f"防火墙：{_firewall_status()}（Miracast 与 Wi-Fi P2P 直连不依赖这些端口）",
        "",
        "【局域网发现】",
    ]
    peers = _mdns_peers(3.0)
    if peers:
        lines.append("mDNS 发现其他设备：" + "、".join(peers[:12]))
        lines.append("→ 组播正常；若列表里没有 IdeaHub，说明该白板未发布 AirPlay 服务（B3 本身不支持 AirPlay）。")
    else:
        lines.append("mDNS 3 秒内未收到任何其他设备应答")
        lines.append("→ 当前 Wi-Fi 可能开启了 AP/客户端隔离或组播过滤；请改用 Miracast 或 IdeaShare 的 Wi-Fi P2P 直连。")
    lines.append("")
    lines.append("【白板连通性】")
    board = board_ip.strip()
    if board:
        if ip and board.count(".") == 3 and ip.rsplit(".", 1)[0] != board.rsplit(".", 1)[0]:
            lines.append(f"⚠ {board} 与本机不同网段，不是同一个局域网（无线投屏会找不到设备）。")
        ok = _ping(board)
        lines.append(f"Ping {board}：{'通' if ok else '不通'}")
        opened = [str(p) for p in IDEA_SHARE_PORTS if _port_open(board, p)]
        lines.append("IdeaShare 端口 " + "/".join(map(str, IDEA_SHARE_PORTS)) + "：" +
                     ("开放 " + "、".join(opened) if opened else "未探测到开放（可能未启用客户端投屏或被防火墙拦截）"))
    else:
        lines.append("未填写白板 IP。可在白板「设置 > 设备信息」查看后填入再测。")
    lines.append("")
    lines.append("【白板端必开】")
    lines.append("1. 投屏 → 右上角「高级设置」→ 开「多屏互动」+「Miracast 投屏」，核对「投屏网络」")
    lines.append("2. 设置 > 高级设置 > 网络连接 > Wi-Fi → 开「Wi-Fi」和「WLAN 直连」")
    lines.append("3. 设置 > 高级设置 > 界面显示 > 状态栏显示 → 开「显示投屏码」")
    lines.append("4. Web 后台 > 应用 > 无线投屏 > 参数配置 → 开「使用客户端投屏」，核对白名单")
    lines.append("")
    lines.append("【推荐】点「Windows 无线显示」按 Win+K 选白板；或点「IdeaShare 客户端」输入白板投屏码。")
    return "\n".join(lines)
