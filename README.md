# AirPlay 白板投屏助手

Windows 电脑通过 AirPlay 通道向会议白板无线投屏。适用于只开放 Mac 无线投屏、没有 Windows 客户端的投屏白板。

基于开源项目 [MirrorBridge](https://github.com/draczer01/mirrorbridge) v0.3.0（MIT）二次封装，增加中文界面、国产白板 AirPlay TXT 兼容补丁和防火墙自动放行。

## 功能

- 中文图形界面，单文件 exe，内置 FFmpeg，免安装 Python。
- 整屏、单个应用窗口、扩展屏投屏，附带系统音频。
- 三条通道自动降级：AirPlay 2 低延迟镜像（PIN + FairPlay）、兼容投屏、Google Cast。
- 支持「按 IP 地址添加」设备，应对 mDNS 发现不到白板的情况。
- 华为 IdeaHub 通道：输入白板投屏码一键直连投屏（优先对接本机 IdeaShare SDK 的 TCP 8099 接口，否则调用华为公开 Windows C++ SDK 的 `Create → Discover → Connect → StartSharing`）；另备 Miracast / IdeaShare 客户端入口与网络自检。
- 首次启动自动申请放行本机防火墙端口。

## 下载与运行

1. 在 Releases 页面下载 `AirPlay白板投屏助手.exe`，放到任意目录（建议桌面）。
2. 双击运行。首次启动弹窗点「确定」，Windows 权限弹窗点「是」，放行 TCP 7878、UDP 7010/319/320。
3. 步骤 1 选择白板；扫不到时点「按 IP 地址添加」输入白板 IP。
4. 步骤 2 选择「我的整个屏幕 / 单个窗口 / 扩展屏」。
5. 步骤 3 点「在白板上显示我的屏幕」，按白板提示输入 4 位 PIN。

停止投屏：点同一按钮，或退出托盘图标。

详细步骤见 [docs/usage.md](docs/usage.md)，异常处理见 [docs/faq.md](docs/faq.md)。

## 已知限制

- 华为 IdeaHub B3 等机型官方不提供 AirPlay 接收，设备列表不会出现它们；请使用窗口中的「华为 IdeaHub 通道」输入投屏码直连。
- 华为 IdeaShare SDK 属华为软件，许可不允许随本项目再分发；Release 仅含本程序，不含华为 DLL。直连需本机 `%LOCALAPPDATA%\AirPlayBoard\ideashare_runtime\`（32 位 Python + 华为公开 Windows SDK DLL + `ideashare_bridge.py`）。新版 SDK 含 `IdeaShareAdapter.exe` 时自动优先走 8099 接口。
- 电脑与白板须在同一局域网；部分白板开启 AP 热点时须连其 Wi-Fi。
- AirPlay 2 配对依赖白板固件实现，个别白板在配对阶段返回 `Invalid file`，只能走兼容投屏通道（延迟约 3–7 秒）。
- 兼容投屏与白板协议实现相关，无法保证所有型号均可用；现场不兼容时可打开「技术详情」导出日志提 Issue。
- 扩展屏虚拟显示驱动仅在 Windows 下可用。

## 从源码运行

要求：Windows 10/11、Python 3.10+。

```bash
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m pip install -e .
.venv\Scripts\python.exe launcher/airplay_whiteboard.py
```

## 打包 exe

```bash
.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.venv\Scripts\python.exe packaging/build_exe.py
```

产物：`dist/AirPlay白板投屏助手.exe`。

推送 `main` 时 GitHub Actions 构建并产出 Artifact；推送 `v*` 标签时自动构建并发布对应 Release 附件。

## 目录结构

```text
launcher/           中文入口、防火墙放行与默认设置
src/airplay_compat.py   国产白板 features 字段兼容补丁
src/mirrorbridge/   上游 AirPlay / Cast 协议内核与中文语言包
packaging/          PyInstaller 配置、图标与构建脚本
docs/               使用说明、常见问题、开发说明
.github/workflows/  自动构建与发布
```

## 许可与致谢

- 上游内核 MirrorBridge：MIT，Copyright (c) 2026 MirrorBridge contributors，详见 `LICENSE` 与 `NOTICE.md`。
- 依赖组件许可见 `NOTICE.md` 与 `packaging/licenses/`。
