# 更新日志

## v0.1.2 — 2026-12-31

- 华为 IdeaHub 直连改为真实协议调用：集成 32 位 `ideashare_bridge.py`，通过 ctypes 调用华为公开 Windows C++ SDK 的 `Create / SetPolicy / Discover / Connect / StartSharing / StopSharing / Disconnect`，无需打开 Win+K 或 IdeaShare 客户端窗口。
- 保留 TCP 8099 `IdeaShareAdapter.exe` 通道，检测到新版 SDK 时优先使用。
- 打包内嵌 32 位桥接脚本；华为 SDK 二进制仅本机读取，不进 Release。

## v0.1.1 — 2026-12-31

- 新增「华为 IdeaHub 通道」入口：一键打开 Windows 无线显示（Win+K / Miracast）、启动或下载 IdeaShare 客户端。
- 新增网络自检：本机 IPv4、mDNS 组播探测、防火墙端口核查、白板 IP 网段与连通性、端口探测及白板端设置清单。
- 适配 HUAWEI IdeaHub B3（无 AirPlay 接收）的投屏路径与文档说明。

## v0.1.0 — 2026-12-29

- 基于 MirrorBridge v0.3.0 拆分出独立仓库结构。
- 新增简体中文界面与中文启动入口。
- 新增国产会议白板 AirPlay `features` 字段大写前缀兼容补丁。
- 新增首次启动防火墙端口自动放行（TCP 7878、UDP 7010/319/320）。
- 新增单文件 exe 打包脚本与 GitHub Actions 自动构建发布。
