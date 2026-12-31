# 使用说明

## 首次启动

1. 双击 `AirPlay白板投屏助手.exe`。
2. 弹窗提示放行本机端口时点「确定」，Windows 用户账户控制弹窗点「是」。
3. 若跳过放行，后续需手动在「Windows Defender 防火墙 > 入站规则」中允许 TCP 7878、UDP 7010/319/320。

## 投屏步骤

1. 在「步骤 1」设备列表中选择目标白板。
   - mDNS 扫描不到时，点「按 IP 地址添加」，输入白板局域网 IP（在白板网络设置中查看）。
2. 在「步骤 2」选择投屏内容：
   - 我的整个屏幕
   - 单个窗口
   - 扩展屏（首次使用会提示安装虚拟显示驱动）
3. 在「步骤 3」点「在白板上显示我的屏幕」。
4. 白板屏幕出现 4 位 PIN 后，在电脑弹窗中输入并确认。
5. 连接成功后白板显示电脑画面；可开启/关闭系统声音。

## 华为 IdeaHub（B3 等无 AirPlay 接收的白板）

窗口中部「华为 IdeaHub 通道」：

1. **本机运行库**：`%LOCALAPPDATA%\AirPlayBoard\ideashare_runtime\` 放 32 位 Python、华为 IdeaShare Windows SDK DLL 与 `ideashare_bridge.py`。新版 SDK 若含 `IdeaShareAdapter.exe` 则自动优先走 TCP 8099 接口；否则走 C++ SDK 桥接。运行库不随 Release 分发。
2. **一键直连**：在「白板投屏码」输入白板屏幕上的 6–8 位投屏码，点「一键连接并投屏」，软件自动完成 `Create → Discover → Connect → StartSharing`，全程不打开 Win+K 或 IdeaShare 客户端窗口。停止点「停止 IdeaHub 投屏」。
3. **网络自检**：可选填白板 IP，一键输出本机网段、mDNS 组播、防火墙端口、Ping 与 IdeaShare 端口探测结果及白板端设置清单。
4. **备用入口**：「Windows 无线显示」打开系统 Miracast 面板，「IdeaShare 客户端」启动或下载华为官方客户端。

## 停止与退出

- 停止投屏：再次点击「在白板上显示我的屏幕」按钮，或点托盘图标中的停止。
- 完全退出：托盘图标右键「退出」。

## 切换语言

托盘菜单或窗口菜单「语言 / Language」中选择「简体中文」。首次启动默认中文。

## 命令行

```bash
airplay-whiteboard --help
```

常用子命令包括设备扫描、探测与配对，详见上游 CLI 说明。
