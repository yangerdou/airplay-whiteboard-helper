# 更新日志

## v0.1.3 — 2026-12-31

- 移除华为 IdeaHub 通道及 IdeaShare SDK 集成，回归纯 AirPlay / Cast 投屏。
- 删除本机 IdeaShare 桥接脚本与运行库依赖。

## v0.1.0 — 2026-12-29

- 基于 MirrorBridge v0.3.0 拆分出独立仓库结构。
- 新增简体中文界面与中文启动入口。
- 新增国产会议白板 AirPlay `features` 字段大写前缀兼容补丁。
- 新增首次启动防火墙端口自动放行（TCP 7878、UDP 7010/319/320）。
- 新增单文件 exe 打包脚本与 GitHub Actions 自动构建发布。
