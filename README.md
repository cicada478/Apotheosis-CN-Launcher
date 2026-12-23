# <img src="launcher/assets/apotheosis.svg" alt="" width="42" height="42" align="absmiddle"> Apotheosis 中文启动器

Windows x64 上的非官方中文启动器。使用 [Apotheosis 1.6.0](https://github.com/StS-Apotheosis/Apotheosis) 辅助《杀戮尖塔》一代铁甲战士出牌、自动游玩和逐层复盘。

[快速开始](#-快速开始) · [安装与排错](docs/环境配置.md) · [使用说明](docs/使用说明.md) · [版本说明](https://github.com/cicada478/Apotheosis-CN-Launcher/releases/latest) · [从源码构建](docs/开发与构建.md)

## ✨ 项目简介

想练习选牌时，按 **F** 隐藏提示，想好后再看 AI 的首选。想看 AI 打一局，按 **P** 交出控制权。结算后可以回看每层的牌组、奖励和决策。

<a id="quick-start"></a>

## 🚀 快速开始

### 环境要求

安装 Steam 版《杀戮尖塔》一代，并在创意工坊订阅以下三个模组。

- [ModTheSpire](https://steamcommunity.com/sharedfiles/filedetails/?id=1605060445)
- [BaseMod](https://steamcommunity.com/sharedfiles/filedetails/?id=1605833019)
- [CommunicationMod 1.2.1](https://steamcommunity.com/sharedfiles/filedetails/?id=2131373661)

等 Steam 下载完成，启动游戏。看到主菜单后即可退出。

### 安装

**[v0.2.1 工坊一键安装版](https://github.com/cicada478/Apotheosis-CN-Launcher/releases/tag/v0.2.1)**

任选一个安装包下载。两版功能相同，均自带启动器运行库，无需另装 Python、JDK 或 Rust。

| 下载安装包 | 文件大小 | 首次安装 |
| --- | ---: | --- |
| **[📦 完整安装版（推荐）](https://github.com/cicada478/Apotheosis-CN-Launcher/releases/latest/download/Apotheosis-CN-Setup.zip)** | 约 180 MiB | 已包含模型和编译器，游戏和模组就绪后可离线安装 |
| [🌐 联网安装版](https://github.com/cicada478/Apotheosis-CN-Launcher/releases/latest/download/Apotheosis-CN-Setup-Web.zip) | 约 31 MiB | 首次运行自动下载约 149 MiB，下载失败会切换备用源 |

> [!IMPORTANT]
> 请下载上表中的 ZIP。GitHub 自动生成的 `Source code` 源码包不含启动器和运行环境。

1. 将 ZIP 完整解压到可写的新文件夹，保留其中的 `program` 文件夹。
2. 双击 **`一键安装并启动.cmd`**。
3. 等待脚本检查环境、准备依赖并编译模组。看到「已就绪」后，中文启动器会自动打开。

> [!TIP]
> 以后仍然双击 `一键安装并启动.cmd`。文件没有变化时，脚本会跳过下载和编译。

如果安装失败，请查看 `program/logs/install.log`，并按[安装排错表](docs/环境配置.md#trouble)检查。

### 首次运行

保留「独立模式」和「辅助决策」，建议先把进阶调到 0，再点击「启动游戏」。首次试用不会写回原版进度。

### 预期结果

游戏窗口打开后，进入对局即可看到 AI 的中文决策提示。

## 📖 使用方法

[启动器设置](#启动器设置) · [快捷键](#对局快捷键) · [历史战绩](#查看和收藏战绩) · [逐层复盘](#逐层复盘) · [个人生涯](#个人生涯)

<a id="launcher"></a>

### 启动器设置

![V3 启动器，顶部选择操作模式，左侧设置进阶、种子和运行环境，右下角启动游戏](docs/screenshots/launcher.jpg)

1. **选谁来操作。** 想自己出牌，保留「辅助决策 · 玩家操作」。想看 AI 打一局，选「自动游玩 · AI 操作」，把「操作间隔」调到 1 秒，方便跟上每一步。
2. **选难度和窗口。** 图中进阶为 20，刚上手可以改为 0。「游戏种子」留空会随机开局。窗口建议选比桌面小的 16∶9 分辨率，给标题栏和任务栏留出空间。
3. **确认存档设置。** 第一次建议用「独立模式」，保留「禁止主动 SL」，不写回原版进度。想用自己的解锁进度，请先备份存档并阅读[个人进度说明](docs/使用说明.md#personal-progress)。
4. **点击右下角「启动游戏」。** 首次加载模组需要一点时间。可以从左下角查看状态，或点「启动日志」查看加载进度。

<a id="hotkeys"></a>

### 对局快捷键

先点一下游戏窗口，让按键在游戏内生效。想练习独立判断，可以在手动操作时按 **F** 隐藏提示，想好出哪张牌或选哪份奖励，再按 **F** 对照 AI 的首选。

| 按键 | 在游戏中执行的操作 |
| --- | --- |
| **P** | 把操作交给 AI，或从 AI 手中接管 |
| **F** | 玩家操作时显示或隐藏 AI 建议，隐藏期间仍会记录决策 |
| **L** / **C** | 分别显示或隐藏近期记录、当前牌组 |
| `[` / `]` | 分别减慢、加快 AI 的操作速度 |

胜负结算后，游戏窗口默认再保留 30 秒，可以提前关闭。等启动器处理完本局结果和进度，再从启动器开下一局。

<a id="history"></a>

### 查看和收藏战绩

点击启动器下方的 **「战绩统计」**，进入「历史战绩」。这里显示本项目在本机记录的铁甲战士对局，不会导入 Steam 原版历史。窗口已经打开时，点右上角「刷新」加载刚结束的对局。

![历史战绩，上方按五个条件筛选，左侧选中 A6 击杀心脏的对局，右侧显示逐层生命和爬塔路线](docs/screenshots/history.jpg)

- **找一局。** 按运行环境、开局模式、进阶、类型和结果组合筛选。例如，选「辅助决策」和「阵亡」就能找出由自己开局、最终落败的对局。中途按 P 不改变开局分类。找不到中断的对局时，把「已结算」改成「所有记录」。
- **读详情。** 单击左侧对局，在右侧向下滚动，查看遗物、牌组、读档次数和决策摘要。新记录会按「隐藏提示」和「提示曾显示」分组，分别统计你的选择与 AI 首选一致的比例。
- **留着再看。** 点击详情右上角「☆ 收藏」，下次从「我的收藏」找回。收藏页沿用当前筛选条件，找不到时先放宽筛选范围。
- **用同一种子练习。** 在 V3 中双击种子全选，按 **Ctrl+C** 复制。回到启动器，点击「游戏种子」，按 **Ctrl+V** 粘贴并按 **Enter** 确认。选回相同进阶后重新开局。指定种子或开启主动 SL 都算练习局，不写回个人进度。

<a id="floor-review"></a>

### 逐层复盘

想知道一张牌是在哪一层拿到的？把鼠标移到「逐层生命」曲线或「爬塔路线」的房间图标上，两处会一起高亮。**单击曲线上的点或房间图标**，就能打开对应楼层。

试着点开上图第一幕的 **第 4 层**。这场战斗的三张奖励牌是「燃烧契约」「狂怒」和「暴走」，其中「燃烧契约」标为「已选」。往下看「选牌前牌组」，可以结合当时的 11 张牌、遗物和药水，想想自己会怎么选。

![第 4 层普通战斗的三张奖励牌，燃烧契约标为已选，下方显示选牌前的 11 张牌和当时的物品](docs/screenshots/floor-review.jpg)

继续向下滚动，对照「选牌前牌组」和「本层最后快照」。这一层的牌组从 **11 张变成 12 张**。把鼠标停在新增的「燃烧契约」上，就能查看费用和效果。悬停遗物也能查看说明。

![第 4 层选牌前后对比，最后快照新增燃烧契约，悬停后显示卡牌费用和效果](docs/screenshots/card-detail.jpg)

用 **← / →** 逐层浏览，或点「上次选牌」「下次选牌」直接跳到有选牌记录的楼层。按 **Esc** 或点击「返回战绩」回到刚才的对局。

> 如果只有战绩却看不到路线，可能是没有匹配到该局的 `.run` 结算文件。选牌前的牌组还需要本地通信日志，缺少可靠快照时会标明缺失。

<a id="career"></a>

### 个人生涯

在战绩窗口切到 **「个人生涯」**，可以按进阶比较胜负，查看打了几次精英、进了几次商店、在营火休息或升级了几次。继续向下滚动，还能看到牌组构成、常见非基础牌和遗物。

![个人生涯，按进阶区分击杀心脏、其他胜利和阵亡，下方汇总爬塔足迹和牌组构成](docs/screenshots/career.jpg)

顶部统计会随筛选条件更新。图中 7 局全部获胜，其中 6 局击杀心脏，另 1 局是其他胜利，因此胜率是 100%。**未结算局不计入胜率**。默认统计包含练习局和旧记录，想只看随机局时，把「全部类型」改成「随机」。

## ⚙️ 配置说明

| 运行环境 | 适用场景 | 原版进度 |
| --- | --- | --- |
| 独立模式（默认） | 首次试用、练习和复盘 | 不连接 Steam，不写回 |
| Steam 沙盒模式 | 登录 Steam 后使用独立的游戏配置 | 不写回 |
| Steam 个人进度模式 | 使用当前存档槽的解锁和进阶 | 符合条件的随机正式局可能写回 |

工坊版的战绩、进度备份和日志都在解压目录的 `program/` 下。升级前请保留旧目录。使用个人进度模式前请[备份存档](docs/使用说明.md#personal-progress)。

### 启动健康检查

安装失败时先看脚本窗口里的提示。启动器打不开时检查 `program/logs/launcher-error.log`。游戏未启动时点击「启动日志」。分享日志前请移除个人信息和本机路径。

## 📁 项目结构

| 路径 | 内容 |
| --- | --- |
| [app/](app/) | Python 运行入口、旧版界面、进程通信、恢复和战绩分析 |
| [launcher/](launcher/) | Rust 界面、构建脚本与依赖锁文件 |
| [launcher/assets/](launcher/assets/) | 「星轨」程序图标的标准版和小尺寸 SVG 源文件 |
| [java/](java/) | 本地 Java 桥接扩展 |
| [scripts/](scripts/) | 工坊安装、下载校验、模组编译及发布打包脚本 |
| [patches/](patches/) | 上游项目的本地修改及对应许可文本 |
| [tests/](tests/) | Python 测试和 Java 离线检查 |
| [docs/](docs/) | 玩家指南、源码构建和版本说明 |
| [licenses/](licenses/) | 随源码提供的第三方许可文本 |

`Apotheosis/`、`ModTheSpire/` 和可选的 `BaseMod/` 是独立仓库。`lib/`、`mods/`、`.tools/` 保存本机依赖。`logs/`、`个人进度/`、`local/` 和战绩收藏仅供本机使用。以上目录和数据均由 [.gitignore](.gitignore) 排除。

## 🛠️ 开发与测试

源码版入口和工具链见[开发与构建](docs/开发与构建.md)。开发者在项目根目录运行以下命令。

```powershell
python -X utf8 -m unittest discover
python -X utf8 scripts/build_installer.py
```

缺少上游仓库或历史记录时，部分测试会跳过。第二条命令需要完整构建环境，成功后在 `dist/` 生成两个工坊版 ZIP 及校验文件。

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
