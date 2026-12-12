# 希沃轻白板 · 视频展台快捷按键

为**希沃轻白板（EasiNote5C）**书写界面增加一个与原生风格一致的「视频展台」快捷按键。单击启动/唤起希沃视频展台（EasiCamera），逻辑与希沃白板 5 的展台按钮一致。

> 这是**独立悬浮窗**方案：**不注入、不修改任何希沃软件文件**。希沃白板 5 / 轻白板 / 视频展台均保持原样，随时可整体回滚。

## 功能

- **显示规则**：仅当「希沃轻白板处于前台」时显示；轻白板最小化或切到其他程序时自动隐藏。
- **单击**：启动希沃视频展台（参数 `-from en5`）；若展台已运行则用 `PostMessage(WM_APP+2, 1, 0)` 唤起到前台——与白板 5 的展台按钮逻辑一致。
- **长按 1.2 秒**：退出本按键程序。

## 安装（一键部署自启动）

1. 确保已安装 **Python 3**（安装时勾选 “Add Python to PATH”）。
2. 双击 **`install.cmd`**。它会：
   - 自动探测可用的 `pythonw.exe`；
   - 写入开机自启动项 `HKCU\Software\Microsoft\Windows\CurrentVersion\Run\SeewoCameraQuickButton`；
   - 立即运行一次按键程序。

也可命令行操作：

```bat
python install.py            :: 安装自启动并立即运行
python install.py --status   :: 查看自启动项与进程状态
python install.py --remove   :: 移除自启动并结束进程
```

> 只想临时运行、不写自启动：双击 `start.cmd`。

## 找不到按钮？

1. 确认按键程序在运行：任务管理器搜 `pythonw`，或用 `python install.py --status` 查看。
2. 确认**希沃轻白板处于前台**——被最小化时按键会自动隐藏（这是设计行为）。

## 卸载 / 回滚

双击 **`uninstall.cmd`**（结束进程 + 删除自启动项），然后删除本目录即可。希沃原软件从未被修改，无需其他步骤。

> 安装脚本只新增一条 `SeewoCameraQuickButton` 自启动项，不改动其他自启动项；如需手工核对，可在“任务管理器 → 启动”或注册表 `HKCU\Software\Microsoft\Windows\CurrentVersion\Run` 查看。本仓库不附带任何注册表/配置备份，以避免包含本机隐私信息。

## 零依赖设计（重要）

运行期只用 Python 标准库 + `ctypes`/Win32，**不依赖 Pillow 或任何 pip 包**。按钮外观已预渲染为 `btn_normal.bin` / `btn_press.bin`（预乘 BGRA 位图），主程序用 `-S` 启动以禁用 site-packages，因此任何 pip 包被卸载/升级都不会影响本程序。若 `.bin` 资源意外丢失，主程序会用纯代码绘制一个圆角药丸兜底，按钮仍可用。

所有异常（含 import 失败）都会写入 `log.txt`，不再静默退出。

## 文件说明

| 文件 | 作用 |
| --- | --- |
| `SeewoCameraQuickButton.py` | 主程序（标准库 + ctypes，零第三方依赖） |
| `btn_normal.bin` / `btn_press.bin` | 按钮常态/按下态位图资源（192×168 预乘 BGRA） |
| `make_assets.py` | 位图资源生成脚本（仅调整外观时需要，依赖 Pillow） |
| `install.py` / `install.cmd` | 一键安装：部署自启动并立即运行 |
| `start.cmd` | 仅临时启动一次，不写自启动 |
| `uninstall.cmd` | 卸载：删除自启动并结束进程 |
| `log.txt` | 运行日志（首次运行后生成） |

## 视觉样式来源

取自轻白板实测截图：药丸常态 `#25313D`、按下 `#3D4751`、图标白 `#F6FEFF`；以 1920×1080 为基准逻辑尺寸 96×84、圆角 20、底边距 14，位置紧随「插入文件」药丸之后。

## 许可与说明

本项目为个人学习/工具记录，界面元素与交互逻辑参考希沃软件；相关商标与知识产权归原作者所有。使用者应自行确认符合所在环境的使用条款。
