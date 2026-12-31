"""32-bit bridge for Huawei IdeaShare Windows C++ SDK (ctypes, no compiler needed).

Run with a 32-bit Python interpreter. Protocol on stdin/stdout is one JSON object
per line. SDK binaries are loaded from the local ideashare_sdk folder only and
are never redistributed with this repository.
"""

from __future__ import annotations

import ctypes
import json
import os
import struct
import sys
import threading
import time
from ctypes import wintypes

u32 = ctypes.windll.kernel32
u32.VirtualAlloc.restype = ctypes.c_void_p
u32.VirtualAlloc.argtypes = [ctypes.c_void_p, ctypes.c_size_t, wintypes.DWORD, wintypes.DWORD]

SLOT_COUNT = 40
EVENTS: dict[str, threading.Event] = {}
RESULTS: dict[str, object] = {}
LOG: list[str] = []
WRAP = None


def emit(obj: dict) -> None:
    sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def log(msg: str) -> None:
    LOG.append(msg)
    emit({"event": "log", "text": msg})


def exec_mem(code: bytes) -> int:
    mem = u32.VirtualAlloc(None, len(code), 0x1000, 0x40)
    if not mem:
        raise OSError("VirtualAlloc failed")
    ctypes.memmove(mem, code, len(code))
    return mem


def thiscall_thunk(target: int) -> int:
    """Call __thiscall target when invoked as cdecl/stdcall(self, *args)."""
    code = (
        b"\x8b\x4c\x24\x04"
        b"\x8b\x44\x24\x00"
        b"\x89\x44\x24\x04"
        b"\x83\xc4\x04"
        b"\xb8" + struct.pack("<I", target) + b"\xff\xe0"
    )
    return exec_mem(code)


def callback_thunk(py_cb: int) -> int:
    """Forward __thiscall virtual callback to a cdecl Python function.

    Entry: [esp]=ret, ECX=this, [esp+4]=arg1...
    After: [esp]=ret, [esp+4]=this, [esp+8]=arg1...
    """
    code = (
        b"\x8b\x14\x24"          # mov edx, [esp]
        b"\x89\x0c\x24"          # mov [esp], ecx
        b"\x52"                  # push edx
        b"\xb8" + struct.pack("<I", py_cb) + b"\xff\xe0"
    )
    return exec_mem(code)


def msvc_string(ptr: int) -> str:
    if not ptr:
        return ""
    try:
        buf = ctypes.string_at(ptr, 24)
        size, cap = struct.unpack_from("<II", buf, 16)
        if size > 1024 or cap > 4096 or size > cap:
            return ""
        data = ctypes.string_at(struct.unpack_from("<I", buf, 0)[0], size) if cap >= 16 else buf[:size]
        return data.decode("utf-8", "replace")
    except Exception:
        return ""


class StdString(ctypes.Structure):
    """MSVC x86 std::string (SSO <= 15 chars), passed by value in __thiscall."""
    _fields_ = [("buf", ctypes.c_ubyte * 16), ("size", ctypes.c_uint32), ("cap", ctypes.c_uint32)]


class StdList(ctypes.Structure):
    """MSVC x86 std::list header, passed by value in __thiscall."""
    _fields_ = [("head", ctypes.c_void_p), ("tail", ctypes.c_void_p), ("count", ctypes.c_uint32)]


_KEEP: list = []


def make_string(text: str) -> StdString:
    raw = text.encode("utf-8")[:4095] + b"\0"
    s = StdString()
    if len(raw) <= 16:
        s.buf = (ctypes.c_ubyte * 16)(*raw.ljust(16, b"\0"))
        s.size, s.cap = len(raw) - 1, 15
    else:
        heap = ctypes.create_string_buffer(raw)
        _KEEP.append(heap)
        struct.pack_into("<I", s.buf, 0, ctypes.addressof(heap))
        s.size, s.cap = len(raw) - 1, len(raw) + 16
    return s


def read_string_list(list_ptr: int) -> list[str]:
    """MSVC x86 std::list<std::string>: head->_Next at +4, node = prev(4)+next(4)+value(24)."""
    out = []
    if not list_ptr:
        return out
    try:
        node = struct.unpack_from("<I", ctypes.string_at(list_ptr, 8), 4)[0]
        for _ in range(32):
            if not node or node == list_ptr:
                break
            data = ctypes.string_at(node, 32)
            val = msvc_string(node + 8)
            if val:
                out.append(val)
            nxt = struct.unpack_from("<I", data, 4)[0]
            if nxt == node:
                break
            node = nxt
    except Exception:
        pass
    return out


def parse_discover(ptr: int) -> dict:
    if not ptr:
        return {}
    try:
        data = ctypes.string_at(ptr, 40)
        return {
            "result": struct.unpack_from("<i", data, 0)[0],
            "password": msvc_string(ptr + 4),
            "addresses": read_string_list(struct.unpack_from("<I", data, 28)[0]),
        }
    except Exception as exc:
        return {"parse_error": str(exc)}


def bind_handler() -> tuple[int, ctypes.Array]:
    """Clone SDK's IShareEventHandler vtable (preserving RTTI) and hook result slots."""
    cb_type = ctypes.WINFUNCTYPE(None, ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int)

    def on_event(slot: int, a1: int, a2: int, a3: int):
        name = SLOT_NAMES.get(slot, f"slot{slot}")
        if name == "OnDiscoverResult":
            info = parse_discover(a1)
            log(f"DiscoverResult {info}")
            RESULTS["discover"] = info
            EVENTS["discover"].set()
        elif name == "OnConnectResult":
            log("已连接 IdeaHub")
            EVENTS["connect"].set()
        elif name == "OnDisconnectResult":
            log("已断开连接")
            EVENTS["disconnect"].set()
        elif name == "OnSharePlayResult":
            log("已开始投屏")
            EVENTS["share"].set()
        elif name == "OnShareStopResult":
            log("已停止投屏")
            EVENTS["stop"].set()
        elif name in ("OnDiscoverFailed", "OnConnectFailed", "OnSharePlayFailed", "OnError"):
            log(f"{name} error={a1}")
            EVENTS["failed"].set()
            EVENTS["failed_code"] = a1  # type: ignore[attr-defined]

    orig_vt = ctypes.addressof(ctypes.c_void_p.in_dll(WRAP, "??_7IShareEventHandler@Idea@Huawei@@6B@"))
    rtti = ctypes.c_void_p.from_address(orig_vt - 4).value
    count = 34
    vt_buf = ctypes.create_string_buffer(4 + count * 4)
    struct.pack_into("<I", vt_buf, 0, rtti)
    keepalive = []
    for i in range(count):
        addr = ctypes.c_void_p.from_address(orig_vt + i * 4).value or 0
        if i in SLOT_NAMES:
            fn = cb_type(lambda a1, a2, a3, a4, s=i: on_event(s, a2, a3, a4))
            keepalive.append(fn)
            addr = callback_thunk(ctypes.cast(fn, ctypes.c_void_p).value)
        struct.pack_into("<I", vt_buf, 4 + i * 4, addr)
    obj = ctypes.create_string_buffer(4)
    struct.pack_into("<I", obj, 0, ctypes.addressof(vt_buf) + 4)
    obj._keepalive = keepalive  # type: ignore[attr-defined]
    obj._vt = vt_buf  # type: ignore[attr-defined]
    return ctypes.addressof(obj), obj


SLOT_NAMES = {
    1: "OnDiscoverResult",
    2: "OnDiscoverFailed",
    3: "OnConnectResult",
    4: "OnConnectFailed",
    5: "OnDisconnectResult",
    6: "OnDisconnectFailed",
    7: "OnSharePlayResult",
    8: "OnSharePlayFailed",
    9: "OnShareStopResult",
    10: "OnShareStopFailed",
}


def sym(name: str) -> int:
    fn = getattr(WRAP, name)
    return ctypes.cast(fn, ctypes.c_void_p).value


def call(name: str, *args) -> int:
    types = [ctypes.c_int if isinstance(a, int) else type(a) for a in args]
    fn = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, *types)(thiscall_thunk(sym(name)))
    return fn(controller, *args)


def load_sdk(root: str) -> bool:
    global WRAP, controller
    dll_dir = os.path.join(root, "ideashare_sdk", "CSSDK_IdeaShare_Windows_1.0.006", "dll")
    if not os.path.isdir(dll_dir):
        log("未找到本地 IdeaShare SDK DLL 目录：" + dll_dir)
        return False
    os.add_dll_directory(dll_dir)
    WRAP = ctypes.WinDLL(os.path.join(dll_dir, "ideashare_wrapper.dll"))
    get_instance = ctypes.WINFUNCTYPE(ctypes.c_void_p)(sym("?GetInstance@ShareServiceController@Idea@Huawei@@SAPAV123@XZ"))
    controller = get_instance()
    if not controller:
        log("SDK GetInstance 失败")
        return False
    ver_fn = ctypes.WINFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p)(
        thiscall_thunk(sym("?GetSDKVersion@ShareServiceController@Idea@Huawei@@QAE?AV?$basic_string@DU?$char_traits@D@std@@V?$allocator@D@2@@std@@XZ"))
    )
    out = ctypes.create_string_buffer(64)
    ver_fn(controller, out)
    log("SDK 版本：" + msvc_string(ctypes.addressof(out)))
    return True


def wait_for(names: tuple[str, ...], timeout: float) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        for n in names:
            if EVENTS[n].is_set():
                return True
    return False


def do_share(code: str) -> None:
    for k in ("discover", "connect", "share", "stop", "disconnect", "failed"):
        EVENTS[k] = threading.Event()
    handler, keep = bind_handler()
    app = ctypes.create_string_buffer(48)
    a1, a2 = make_string("AirPlayBoard"), make_string(os.path.abspath(sys.argv[0]))
    ctypes.memmove(app, ctypes.byref(a1), 24)
    ctypes.memmove(ctypes.byref(app, 24), ctypes.byref(a2), 24)
    _KEEP.extend((a1, a2, keep))

    rc = call("?Create@ShareServiceController@Idea@Huawei@@UAEHABUAppInfo@@PAVIEventHandler@@@Z", app, ctypes.c_void_p(handler))
    log(f"Create={rc}")
    if rc != 0:
        emit({"ok": False, "message": "SDK 初始化失败"})
        return

    policy = ctypes.create_string_buffer(12)
    struct.pack_into("<iii", policy, 0, 1, 1, 1)  # QUAITY_CLEAR_FIRST, audio, CBC compatibility
    rc_p = call("?SetPolicy@ShareServiceController@Idea@Huawei@@QAEHABUSharePolicy@@@Z", policy)
    log(f"SetPolicy={rc_p}")

    c_code, c_empty = make_string(code), make_string("")
    rc_d = call("?Discover@ShareServiceController@Idea@Huawei@@QAEHV?$basic_string@DU?$char_traits@D@std@@V?$allocator@D@2@@std@@0H@Z", c_code, c_empty, 0)
    log(f"Discover={rc_d}, waiting callback...")
    if not wait_for(("discover", "failed"), 12.0):
        emit({"ok": False, "message": "投屏码解析超时"})
        return
    if "discover" not in RESULTS or EVENTS["failed"].is_set():
        emit({"ok": False, "message": "投屏码解析失败，请核对白板投屏码与网络"})
        return
    info = RESULTS["discover"]
    addrs = info.get("addresses") or []
    password = info.get("password") or ""
    if not addrs or not password:
        emit({"ok": False, "message": "解析结果缺少设备地址或鉴权码"})
        return

    # std::list<std::string> by value: build MSVC list head + one node
    node = ctypes.create_string_buffer(32)
    p_addr = make_string(addrs[0])
    struct.pack_into("<I", node, 0, ctypes.addressof(node))
    struct.pack_into("<I", node, 4, ctypes.addressof(node))
    ctypes.memmove(ctypes.byref(node, 8), ctypes.byref(p_addr), 24)
    lst = StdList()
    lst.head = ctypes.addressof(node)
    lst.tail = ctypes.addressof(node)
    lst.count = 1
    _KEEP.extend((node, p_addr))

    p_pwd = make_string(password)
    rc_c = call("?Connect@ShareServiceController@Idea@Huawei@@QAEHV?$list@V?$basic_string@DU?$char_traits@D@std@@V?$allocator@D@2@@std@@V?$allocator@V?$basic_string@DU?$char_traits@D@std@@V?$allocator@D@2@@std@@@2@@std@@HV?$basic_string@DU?$char_traits@D@std@@V?$allocator@D@2@@5@@Z", lst, 0, p_pwd)
    log(f"Connect={rc_c}, waiting callback...")
    if not wait_for(("connect", "failed"), 15.0):
        emit({"ok": False, "message": "连接白板超时"})
        return
    if EVENTS["failed"].is_set():
        emit({"ok": False, "message": "连接白板失败"})
        return

    rc_s = call("?StartSharing@ShareServiceController@Idea@Huawei@@QAEHXZ")
    log(f"StartSharing={rc_s}, waiting callback...")
    if not wait_for(("share", "failed"), 15.0):
        emit({"ok": False, "message": "启动投屏超时"})
        return
    if EVENTS["failed"].is_set():
        emit({"ok": False, "message": "启动投屏失败"})
        return
    emit({"ok": True, "message": "已连接并投屏到 " + addrs[0]})


def do_stop() -> None:
    try:
        call("?StopSharing@ShareServiceController@Idea@Huawei@@QAEHXZ")
        time.sleep(0.3)
        call("?Disconnect@ShareServiceController@Idea@Huawei@@QAEHXZ")
        emit({"ok": True, "message": "已停止投屏"})
    except Exception as exc:
        emit({"ok": False, "message": str(exc)})


def main() -> None:
    root = os.path.dirname(os.path.abspath(sys.argv[0]))
    for p in sys.argv[1:]:
        if os.path.isdir(os.path.join(p, "ideashare_sdk")):
            root = p
            break
    if not load_sdk(root):
        emit({"ok": False, "message": "未找到华为 IdeaShare SDK 二进制"})
        return
    for line in sys.stdin:
        try:
            cmd = json.loads(line)
        except Exception:
            continue
        action = cmd.get("cmd")
        if action == "share":
            do_share(str(cmd.get("code", "")))
        elif action == "stop":
            do_stop()
            break
        elif action == "quit":
            break


if __name__ == "__main__":
    main()
