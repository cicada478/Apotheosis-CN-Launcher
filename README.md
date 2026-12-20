# <img src="launcher/assets/apotheosis.svg" alt="" width="42" height="42" align="absmiddle"> Apotheosis 中文启动器

为 [Apotheosis](https://github.com/StS-Apotheosis/Apotheosis) 制作的非官方 Windows 中文界面，支持《杀戮尖塔》铁甲战士的 AI 自动游玩、辅助决策和逐层复盘。

**v0.1.0 源码预览版**需要自备 Steam 版游戏并配置依赖。压缩包不含可直接运行的 EXE。

[环境配置](docs/环境配置.md) · [使用说明](docs/使用说明.md) · [版本说明 / Release notes](docs/releases/v0.1.0.md) · [MIT 许可](LICENSE) · [第三方声明](THIRD_PARTY_NOTICES.md)

## ✨ 项目简介

Apotheosis 提供 AI 模型、游戏模拟和决策能力。本项目把对局设置、中文提示、进度备份和战绩查看集中在一个桌面界面中。

- **开局前**，选择进阶、种子、分辨率和运行环境。第一次使用建议选择独立模式。
- **对局中**，自己出牌并查看 AI 建议，或交给 AI 操作。随时按 P 切换控制权。
- **结算后**，在「战绩统计」中筛选历史对局、收藏战绩，按楼层查看当时记录的牌组、遗物和药水。

新版界面使用 Rust 和 GPUI，旧版使用 Tkinter。两者共用本机 Python 进程管理、进度备份和异常恢复逻辑。

## 🚀 快速开始

### 环境要求

- Windows x64、Steam 版《杀戮尖塔》和带 Tkinter 的 Python 3.14。确保 `python.exe` 和 `pythonw.exe` 在 PATH 中。
- 从源码配置时还需要 Git、uv、JDK 8 和 Maven。编译新版界面需要 Rust MSVC 工具链、C++ 构建工具和 Windows SDK。

### 安装

1. 解压源码包，在包含 `README.md` 的目录打开 PowerShell。
2. 按[环境配置](docs/环境配置.md)获取指定版本的上游项目、应用补丁，准备游戏依赖和虚拟环境。
3. 完成环境检测并构建 `mods/BridgeLocal.jar`。如需新版界面，再运行 `.\launcher\build.cmd`。

已有完整环境时可直接启动。请勿在已经应用补丁的仓库上重复执行安装步骤。

### 首次运行

双击根目录的 `中文启动器.cmd`。保留默认的「独立模式」和「辅助决策」，确认进阶等级与窗口大小后点击「启动游戏」。

### 预期结果

已构建新版时会出现 V3 主窗口，缺少可执行文件时会打开旧版窗口。启动对局后，`logs/启动日志.txt` 记录环境检查和游戏加载过程。

## 📖 使用方法

| 根目录入口 | 功能 |
| --- | --- |
| `中文启动器.cmd` | 打开图形界面，配置进阶、种子和运行环境 |
| `旧版启动器.cmd` | 直接使用 Tkinter 界面 |
| `A-自动游玩.cmd` | 由 AI 开始操作 |
| `B-辅助决策.cmd` | 由玩家操作，AI 提供建议 |

在游戏里按 P 切换控制权，玩家操作时按 F 显示或隐藏建议。关闭游戏窗口后，请等启动器完成结算再开始下一局。详情见[使用说明](docs/使用说明.md)。

### 启动健康检查

启动对局后查看窗口底部的状态和步数。若窗口未打开，检查 `logs/launcher-error.log`。若对局未开始，点击「启动日志」查看检测结果。日志可能包含本机路径和进度信息，请勿直接公开。

## ⚙️ 配置说明

| 运行环境 | 适用场景 | 原版进度 |
| --- | --- | --- |
| 独立模式（默认） | 首次试用、练习和复盘 | 不连接 Steam，不写回 |
| Steam 沙盒模式 | 登录 Steam 后使用独立的游戏配置 | 不写回 |
| Steam 个人进度模式 | 使用当前存档槽的解锁和进阶 | 符合条件的随机正式局可能写回 |

`Apotheosis/game.json` 由上游检测脚本生成，包含本机绝对路径。启动器从其中的 `game_jar` 读取图片和字体。移动整个项目后请重新检查虚拟环境和游戏路径。Python 端的公共路径集中在 [app/project_paths.py](app/project_paths.py)。

## 📁 项目结构

| 路径 | 内容 |
| --- | --- |
| [app/](app/) | Python 运行入口、旧版界面、进程通信、恢复和战绩分析 |
| [launcher/](launcher/) | Rust 界面、构建脚本与依赖锁文件 |
| [launcher/assets/](launcher/assets/) | 「星轨」程序图标的标准版和小尺寸 SVG 源文件 |
| [java/](java/) | 本地 Java 桥接扩展 |
| [scripts/](scripts/) | 命令行启动脚本与桥接模组构建脚本 |
| [patches/](patches/) | 上游项目的本地修改及对应许可文本 |
| [tests/](tests/) | Python 测试和 Java 离线检查 |
| [docs/](docs/) | 环境配置、操作说明和版本说明 |
| [licenses/](licenses/) | 随源码提供的第三方许可文本 |

`Apotheosis/`、`ModTheSpire/` 和可选的 `BaseMod/` 是独立仓库。`lib/`、`mods/`、`.tools/` 保存本机依赖。`logs/`、`个人进度/`、`local/` 和战绩收藏仅供本机使用。以上目录和数据均由 [.gitignore](.gitignore) 排除。

## 🛠️ 开发与测试

在完成环境配置后，从项目根目录运行以下命令。

```powershell
python -X utf8 -m unittest discover
python scripts/build_local.py
.\launcher\build.cmd
```

第一条命令也可在纯源码目录运行。缺少上游源码、虚拟环境或历史对局时，依赖对应资源的测试会跳过。使用 `python -X utf8 -m unittest discover -v` 可查看跳过原因。获取上游源码后请先应用补丁，再运行测试。后两条命令分别生成 `mods/BridgeLocal.jar` 和 `ApotheosisLauncher.exe`，重建前请先关闭游戏和启动器。

只编译 Windows 启动器时，可以单独运行 `.\launcher\build.cmd`。图标由项目内的 SVG 生成，构建过程无需游戏 JAR 或 `game.json`。运行启动器和构建桥接模组仍需按[环境配置](docs/环境配置.md)准备游戏依赖。

## ⚠️ 注意事项与局限性

- 使用 Steam 个人进度模式前，请先阅读[个人进度说明](docs/使用说明.md#personal-progress)并备份存档。指定种子或启用主动读档时按练习局处理。实验性 Steam 成就默认关闭，恢复存档无法撤销已解锁的成就。
- 上游游戏或模组更新后，AI 模拟状态可能与实际对局不同。请先使用[环境配置](docs/环境配置.md)列出的版本。
- 公开分发 EXE 或模组 JAR 前，请按[第三方声明](THIRD_PARTY_NOTICES.md)核对实际随包依赖的许可要求。

## 🤝 参与贡献

反馈问题时请说明启动器版本、运行模式和复现步骤，分享日志前先移除本机路径和个人进度信息。修改上游源码后，请同步更新 [patches/](patches/) 中对应的补丁，并在干净的基准版本上验证。请勿提交游戏文件、模型或个人存档。

## 📄 开源许可

本项目的原创代码、文档及[「星轨」程序图标](launcher/assets/apotheosis.svg)采用 [MIT License](LICENSE)。补丁中的上游代码保留各自的版权及许可声明。其他依赖、游戏资源和商标的权利归各自权利人所有，详见[第三方声明](THIRD_PARTY_NOTICES.md)。

本项目由社区独立维护，与 Mega Crit 及 Apotheosis 上游团队无官方隶属关系，未获其官方背书。涉及游戏模组的使用和分发，请遵守 [Mega Crit 内容政策](https://www.megacrit.com/content-policy/)及相关平台规则。

## 🙏 致谢

感谢 [Apotheosis](https://github.com/StS-Apotheosis/Apotheosis) 作者及贡献者提供的 AI 模型、模拟引擎与游戏桥接能力。感谢 [ModTheSpire](https://github.com/kiooeht/ModTheSpire)、[BaseMod](https://github.com/daviscook477/BaseMod) 和 [CommunicationMod](https://github.com/ForgottenArbiter/CommunicationMod) 提供模组与进程通信支持，感谢 [GPUI](https://docs.rs/gpui/0.2.2/gpui/) 提供桌面界面框架。
