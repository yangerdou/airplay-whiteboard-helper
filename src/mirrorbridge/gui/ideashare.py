"""Direct IdeaHub casting through Huawei's official IdeaShare Windows SDK adapter.

The SDK ships IdeaShareAdapter.exe, which listens on TCP 8099. Messages are
2-byte length-prefixed UTF-8 JSON (per Huawei "Windows SDK / JavaScript" docs):
  Create      ["IdeaShare", "SDK"]
  Discover    [cast_code, "", "0"]          -> ["0", "0", "ip1,ip2", "auth_code"]
  Connect     [ip_list, auth_code]          -> ["0", "dev_ip", "dev_name", "remote"]
  StartSharing []
  StopSharing  []
  Disconnect   []
Huawei SDK binaries are NOT redistributed with this app; the user installs them locally.
"""

from __future__ import annotations

import json
import os
import queue
import socket
import struct
import subprocess
import sys
import threading
import time
from typing import Optional

PORT = 8099
NO_WINDOW = 0x08000000


def sdk_dirs() -> list[str]:
    """Candidate folders where the user may have extracted the Huawei SDK."""
    dirs = []
    base = os.path.dirname(os.path.abspath(sys.argv[0]))
    local = os.environ.get("LOCALAPPDATA", "")
    for d in (
        os.path.join(base, "ideashare_sdk"),
        os.path.join(os.path.dirname(base), "ideashare_sdk"),
        os.path.join(local, "AirPlayBoard", "ideashare_sdk"),
        os.path.join(os.path.expanduser("~"), "ideashare_sdk"),
    ):
        if d and d not in dirs:
            dirs.append(d)
    return dirs


def find_adapter() -> Optional[str]:
    for d in sdk_dirs():
        if not os.path.isdir(d):
            continue
        for root, _subdirs, files in os.walk(d):
            if root.lower().count(os.sep) > d.lower().count(os.sep) + 3:
                continue
            for name in files:
                if name.lower() == "ideashareadapter.exe":
                    return os.path.join(root, name)
    return None


def port_open() -> bool:
    try:
        with socket.create_connection(("127.0.0.1", PORT), timeout=0.4):
            return True
    except Exception:
        return False


def ensure_adapter() -> tuple[bool, str]:
    """Start IdeaShareAdapter.exe if needed, wait until TCP 8099 answers."""
    exe = find_adapter()
    if port_open():
        return True, "SDK 服务已在运行"
    if not exe:
        return False, "未找到 IdeaShareAdapter.exe。请从华为官网下载 Windows IdeaShare SDK，解压到程序同级的 ideashare_sdk 文件夹。"
    try:
        subprocess.Popen([exe], cwd=os.path.dirname(exe), creationflags=NO_WINDOW)
    except Exception as exc:
        return False, f"启动 SDK 服务失败：{exc}"
    for _ in range(30):
        if port_open():
            return True, "SDK 服务已启动：" + exe
        time.sleep(0.3)
    return False, "SDK 服务未在 9 秒内监听 8099 端口，请手动运行 " + exe


class AdapterClient:
    """Length-prefixed JSON client for IdeaShareAdapter.exe on localhost:8099."""

    def __init__(self, timeout: float = 15.0) -> None:
        self.timeout = timeout
        self.sock: Optional[socket.socket] = None
        self.buffer = b""
        self.order = "<"  # tried first, flipped to ">" if needed

    def connect(self) -> None:
        if self.sock:
            return
        s = socket.create_connection(("127.0.0.1", PORT), timeout=self.timeout)
        s.settimeout(self.timeout)
        self.sock = s
        self.buffer = b""

    def close(self) -> None:
        if self.sock:
            try:
                self.sock.close()
            except Exception:
                pass
            self.sock = None

    def _read_exact(self, n: int) -> bytes:
        assert self.sock is not None
        while len(self.buffer) < n:
            chunk = self.sock.recv(max(4096, n - len(self.buffer)))
            if not chunk:
                raise ConnectionError("SDK 连接已断开")
            self.buffer += chunk
        out, self.buffer = self.buffer[:n], self.buffer[n:]
        return out

    def _read_message(self) -> dict:
        head = self._read_exact(2)
        length = struct.unpack(self.order + "H", head)[0]
        if length == 0 or length > 1024 * 1024:
            self.order = ">" if self.order == "<" else "<"
            length = struct.unpack(self.order + "H", head)[0]
            if length == 0 or length > 1024 * 1024:
                raise ValueError(f"SDK 消息长度异常：{length}")
        return json.loads(self._read_exact(length).decode("utf-8", "ignore"))

    def call(self, mess_id: str, params: Optional[list] = None) -> dict:
        self.connect()
        payload = json.dumps(
            {"messId": mess_id, "params": params if params is not None else []},
            ensure_ascii=False,
        ).encode("utf-8")
        if len(payload) > 65535:
            raise ValueError("消息过长")
        packet = struct.pack(self.order + "H", len(payload)) + payload
        assert self.sock is not None
        try:
            self.sock.sendall(packet)
        except OSError:
            self.order = ">" if self.order == "<" else "<"
            self.close()
            self.connect()
            self.sock.sendall(struct.pack(self.order + "H", len(payload)) + payload)
        # The adapter also pushes async events; read until the matching reply arrives.
        for _ in range(30):
            msg = self._read_message()
            if isinstance(msg, dict) and msg.get("messId") == mess_id:
                return msg
        raise TimeoutError(f"未收到 {mess_id} 的响应")

    @staticmethod
    def ok(msg: dict) -> tuple[bool, str]:
        resp = msg.get("response") or []
        code = str(resp[0]) if resp else "1"
        if code == "0" and (len(resp) < 2 or str(resp[1]) in ("0", "")):
            return True, "成功"
        if code != "0":
            return False, f"接口返回 {code}"
        return False, "调用失败：" + ",".join(map(str, resp[1:]))


def runtime_dirs() -> list[str]:
    base = os.path.dirname(os.path.abspath(sys.argv[0]))
    local = os.environ.get("LOCALAPPDATA", "")
    out = []
    for d in (
        os.path.join(local, "AirPlayBoard", "ideashare_runtime"),
        os.path.join(base, "ideashare_runtime"),
        os.path.join(os.path.dirname(base), "ideashare_runtime"),
    ):
        if d and d not in out:
            out.append(d)
    return out


def find_bridge() -> Optional[tuple[str, str]]:
    """Find local 32-bit Python + Huawei IdeaShare SDK DLL pair."""
    dll = os.path.join("ideashare_sdk", "CSSDK_IdeaShare_Windows_1.0.006", "dll", "ideashare_wrapper.dll")
    for d in runtime_dirs():
        py = os.path.join(d, "python.exe")
        if os.path.isfile(py) and os.path.isfile(os.path.join(d, dll)):
            return py, d
    return None


def bridge_script() -> Optional[str]:
    candidates = [
        os.path.join(getattr(sys, "_MEIPASS", ""), "ideashare", "ideashare_bridge.py"),
        os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))), "launcher", "ideashare_bridge.py"),
    ]
    for p in candidates:
        if p and os.path.isfile(p):
            return p
    return None


class BridgeSession:
    """Keep the 32-bit SDK bridge alive while mirroring."""

    def __init__(self, py: str, root: str, script: str) -> None:
        self.proc = subprocess.Popen(
            [py, script, root],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            creationflags=NO_WINDOW,
        )
        self.lines: queue.Queue[dict] = queue.Queue()
        threading.Thread(target=self._reader, daemon=True).start()

    def _reader(self) -> None:
        assert self.proc is not None and self.proc.stdout is not None
        for line in self.proc.stdout:
            try:
                self.lines.put(json.loads(line))
            except Exception:
                pass
        self.lines.put({"event": "exit"})

    def request(self, obj: dict, timeout: float = 45.0) -> tuple[bool, str]:
        assert self.proc is not None and self.proc.stdin is not None
        try:
            self.proc.stdin.write(json.dumps(obj, ensure_ascii=False) + "\n")
            self.proc.stdin.flush()
        except Exception as exc:
            return False, f"SDK 桥写入失败：{exc}"
        logs = []
        end = time.time() + timeout
        while time.time() < end:
            try:
                msg = self.lines.get(timeout=max(0.1, end - time.time()))
            except queue.Empty:
                break
            if msg.get("event") == "exit":
                return False, "\n".join(logs + ["SDK 进程异常退出"])
            if msg.get("event") == "log":
                logs.append(str(msg.get("text", "")))
                continue
            return bool(msg.get("ok")), "\n".join(logs + [str(msg.get("message", ""))])
        return False, "\n".join(logs + ["SDK 响应超时"])

    def close(self) -> None:
        try:
            if self.proc and self.proc.poll() is None:
                self.proc.stdin.write('{"cmd":"quit"}\n')  # type: ignore[union-attr]
                self.proc.stdin.flush()  # type: ignore[union-attr]
                self.proc.wait(timeout=3)
        except Exception:
            try:
                self.proc.kill()  # type: ignore[union-attr]
            except Exception:
                pass


_BRIDGE: Optional[BridgeSession] = None


def connect_via_bridge(code: str) -> tuple[bool, str]:
    global _BRIDGE
    found = find_bridge()
    script = bridge_script()
    if not found or not script:
        return False, (
            "未找到本机 IdeaShare SDK 运行库（32 位 Python + 华为 DLL）。\n"
            "请将 ideashare_runtime 文件夹放在 %LOCALAPPDATA%\\AirPlayBoard\\ 下，或联系维护者获取。"
        )
    if _BRIDGE and _BRIDGE.proc and _BRIDGE.proc.poll() is None:
        _BRIDGE.close()
    _BRIDGE = BridgeSession(found[0], found[1], script)
    return _BRIDGE.request({"cmd": "share", "code": code}, timeout=45.0)


def connect_and_share(cast_code: str) -> tuple[bool, str]:
    """Full one-click sequence: 8099 adapter if available, else local C++ SDK bridge."""
    code = "".join(ch for ch in cast_code.strip() if ch.isalnum())
    if len(code) < 4:
        return False, "请输入白板屏幕上的 6–8 位投屏码"
    ready, _info = ensure_adapter()
    if ready:
        client = AdapterClient()
        steps = []
        try:
            ok, msg = client.ok(client.call("Create", ["IdeaShare", "SDK"]))
            steps.append("初始化：" + msg)
            if not ok:
                return False, "\n".join(steps)

            dmsg = client.call("Discover", [code, "", "0"])
            ok, msg = client.ok(dmsg)
            steps.append("投屏码解析：" + msg)
            if not ok:
                return False, "\n".join(steps)
            resp = dmsg.get("response") or []
            if len(resp) < 4 or not resp[2] or not resp[3]:
                return False, "\n".join(steps + ["解析结果缺少设备地址或鉴权码"])

            ip_list, auth = str(resp[2]), str(resp[3])
            steps.append(f"解析到设备：{ip_list}")
            ok, msg = client.ok(client.call("Connect", [ip_list, auth]))
            steps.append("连接：" + msg)
            if not ok:
                return False, "\n".join(steps)

            ok, msg = client.ok(client.call("StartSharing", []))
            steps.append("开始投屏：" + msg)
            return ok, "\n".join(steps)
        except Exception as exc:
            steps.append(f"异常：{type(exc).__name__}: {exc}")
            return False, "\n".join(steps)
        finally:
            client.close()
    return connect_via_bridge(code)


def stop_sharing() -> str:
    global _BRIDGE
    if _BRIDGE and _BRIDGE.proc and _BRIDGE.proc.poll() is None:
        ok, msg = _BRIDGE.request({"cmd": "stop"}, timeout=10.0)
        _BRIDGE.close()
        _BRIDGE = None
        return msg or "已停止投屏"
    if not port_open():
        return "当前未投屏"
    client = AdapterClient(timeout=6.0)
    lines = []
    try:
        for cmd in ("StopSharing", "Disconnect"):
            try:
                ok, msg = client.ok(client.call(cmd, []))
                lines.append(f"{cmd}：{msg}")
            except Exception as exc:
                lines.append(f"{cmd}：{type(exc).__name__}")
    finally:
        client.close()
    return "\n".join(lines) or "已停止"
