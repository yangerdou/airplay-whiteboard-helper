# 开发说明

## 环境

- Windows 10/11 + Python 3.10+
- 安装依赖：`pip install -r requirements.txt -r requirements-build.txt && pip install -e .`

## 目录职责

- `src/mirrorbridge/`：上游协议内核，含 AirPlay 1/2、Google Cast、镜像捕获、GUI。
- `src/mirrorbridge/gui/i18n_zh.py`：简体中文文案表，键与 `i18n.py` 的 `_STRINGS` 对齐；占位符 `{xxx}` 必须一致。
- `src/airplay_compat.py`：替换 `pyatv.protocols.airplay.utils.parse_features`，兼容大写 `0X` 与逗号分段高位无前缀写法；必须在导入 pyatv 前调用 `install()`。
- `launcher/airplay_whiteboard.py`：中文入口，负责防火墙放行与首启默认配置。
- `packaging/AirPlayBoard.spec`：PyInstaller 单文件配置，将 `imageio-ffmpeg` 的 ffmpeg.exe 复制到 `build/ffmpeg_stage/` 后打进 `ffmpeg/` 目录。

## 构建

```bash
python packaging/build_exe.py
```

产物在 `dist/AirPlay白板投屏助手.exe`。打包前确认没有正在运行的同名 exe 进程，避免文件占用。

## 发布

1. 更新 `CHANGELOG.md` 与 `pyproject.toml` 中的版本号。
2. 提交并打标签：`git tag v0.1.0 && git push origin v0.1.0`。
3. GitHub Actions 自动构建并把 exe 上传到对应 Release。

## 兼容补丁原理

部分白板广播 `features=0X527FFFF7,0x1E`。pyatv 0.18 的正则仅接受小写 `0x`，导致 `invalid feature string` 并使全部通道失败。`airplay_compat.parse_features` 用 `^0[xX]` 匹配并按逗号索引左移 32 位组装 `AirPlayFlags`，再由 `install()` 替换模块内已绑定的引用。
