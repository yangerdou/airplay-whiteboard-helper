# 开源许可与来源说明

## 上游项目

- MirrorBridge v0.3.0 — https://github.com/draczer01/mirrorbridge
- 许可：MIT，Copyright (c) 2026 MirrorBridge contributors，全文见 `LICENSE`。
- 使用范围：`src/mirrorbridge/` 下的 AirPlay、Google Cast、FairPlay、镜像捕获与 GUI 内核。

## 本项目改动

1. `src/mirrorbridge/gui/i18n_zh.py`：新增简体中文语言包。
2. `src/mirrorbridge/gui/i18n.py`：接入中文语言与默认语言切换。
3. `src/airplay_compat.py`：新增国产白板 `features=0X...` 大写前缀解析兼容。
4. `launcher/airplay_whiteboard.py`：新增中文入口、首次启动防火墙放行、默认中文设置。
5. `packaging/AirPlayBoard.spec`、`packaging/build_exe.py`：新增单文件 exe 打包配置，内置 FFmpeg。
6. `README.md`、`docs/`、`CHANGELOG.md`、`.github/workflows/`：中文文档与自动构建配置。

## 随附第三方许可文本

- `packaging/licenses/GPL-3.0.txt`
- `packaging/licenses/LGPL-3.0.txt`
- `src/mirrorbridge/fairplay/LICENSE`、`src/mirrorbridge/fairplay/COPYING.GPL`

其余运行依赖（pyatv、srptools、aiohttp、mss、numpy、soundcard、PySide6-Essentials、imageio-ffmpeg）按各自项目声明的许可证使用；pip 安装时会一并获取其许可文件。
