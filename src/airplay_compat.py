"""会议白板 AirPlay TXT 兼容补丁。

部分国产投屏白板广播 `features=0X527FFFF7,0x1E`（大写 0X / 高位段省略 0x 前缀），
pyatv 0.18 的正则只认小写 `0x`，会导致连接直接报 invalid feature string。
在导入 pyatv 之前调用 install() 即可兼容。
"""

from __future__ import annotations

import re
import sys

_PART = re.compile(r"^0[xX]([0-9A-Fa-f]{1,16})$")
_installed = False


def parse_features(features: str):
    from pyatv.protocols.airplay.utils import AirPlayFlags

    text = str(features).strip()
    if not text:
        raise ValueError("empty feature string")
    parts = [p.strip() for p in text.split(",") if p.strip()]
    value = 0
    for index, part in enumerate(parts):
        match = _PART.match(part)
        if match is None:
            raise ValueError(f"invalid feature string: {features}")
        # AirPlay TXT 的逗号分段为低 32 位在前，高 32 位在后
        value |= int(match.group(1), 16) << (32 * index)
    return AirPlayFlags(value)


def install() -> None:
    global _installed
    if _installed:
        return
    from pyatv.protocols.airplay import utils

    old = utils.parse_features
    utils.parse_features = parse_features
    for module in list(sys.modules.values()):
        if getattr(module, "parse_features", None) is old:
            module.parse_features = parse_features
    _installed = True
