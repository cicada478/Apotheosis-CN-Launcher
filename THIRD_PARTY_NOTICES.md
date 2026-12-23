# 第三方许可与版权声明

Apotheosis 中文启动器是社区独立维护的 Windows 界面与适配工具。本项目原创代码、文档和程序图标的许可见 [LICENSE](LICENSE)。第三方代码、依赖和游戏资源仍受各自的条款约束。

## 工坊版安装包

`scripts/build_installer.py` 生成的两个 Setup ZIP 使用下文所列的 V3 和 Python 运行依赖，放在 `program/` 子目录中。三个工坊模组来自玩家的 Steam 库。脚本仅在本地副本上应用本项目的改动。Java 桥接源码和模型对应 Apotheosis 1.6.0，SteamWorkshop 源码来自 ModTheSpire 3.30.3，适配改动见本仓库 `patches/`。

完整版随附 Eclipse Compiler for Java 3.26.0，联网版在安装时下载该编译器和三个模型。ECJ 的声明见 `program/build/ecj-3.26.0.jar` 中的 `about.html`，其中列明 [Eclipse Public License 2.0](https://www.eclipse.org/legal/epl-2.0/)。[对应版本的源码包](https://repo.maven.apache.org/maven2/org/eclipse/jdt/ecj/3.26.0/ecj-3.26.0-sources.jar)可从 Maven Central 获取。

安装包内的第三方说明位于 `program/` 下，以下路径相对于该目录。

- Apotheosis 模型、游戏桥接与引擎的声明见 `Apotheosis/LICENSE`、`Apotheosis/NOTICE.md`、`patches/` 及引擎的 `dist-info/licenses/`。本项目修改了桥接代码、中文提示、记录与恢复逻辑。
- CPython 的许可见 `runtime/LICENSE.txt`，NumPy 及随附库的许可见 `runtime/packages/numpy-*.dist-info/licenses/`。
- GPUI 许可见 `licenses/GPUI-LICENSE-APACHE.txt`。Rust 依赖的声明及补充许可见 `licenses/Rust.txt` 和 `licenses/Runtime-NOTICES.txt`。该清单也包含构建工具依赖。
- ECJ 的 EPL 2.0 全文见 `licenses/ECJ-EPL-2.0.txt`。ECJ 未经修改，随附或下载后在本地单独运行。
- 工坊模组授权分别见 `patches/ModTheSpire-LICENSE.txt`、`licenses/BaseMod-LICENSE.txt` 和 `licenses/CommunicationMod-LICENSE.txt`。游戏内容由用户本机读取。

## 程序图标

「星轨」以金色字母 A、青色弧线和星芒组成，包含[标准版](launcher/assets/apotheosis.svg)与[小尺寸版](launcher/assets/apotheosis-small.svg)。两份 SVG 由项目独立绘制，按 MIT 许可提供。[构建脚本](launcher/build.rs)仅使用这两份矢量源文件生成 Windows 图标，不读取或嵌入游戏图像、外部字体或第三方图标。

## 源码包中的上游补丁

以下补丁包含上游代码片段和本项目的修改。分发补丁或包含相应上游代码的版本时，请一并保留对应的版权声明和 MIT 许可全文。

### Apotheosis 1.6.0

Copyright (c) 2026 Kevin Kainan Li and contributors

[上游基准版本](https://github.com/StS-Apotheosis/Apotheosis/tree/df4348f0e94eaafabfbe32b413aed5c700b8daee) · [MIT 许可全文](patches/Apotheosis-LICENSE.txt) · [本地补丁](patches/Apotheosis.patch) · [上游声明](https://github.com/StS-Apotheosis/Apotheosis/blob/df4348f0e94eaafabfbe32b413aed5c700b8daee/NOTICE.md)

Apotheosis 提供 AI 模型、游戏模拟和桥接能力。本项目调整了 Python 与 Java 桥接代码，支持中文提示、控制权切换、决策记录、个人进度和对局恢复。GitHub 自动生成的源码包不附带模型权重、上游完整仓库或预编译 JAR。

### ModTheSpire 3.30.3

Copyright (c) 2018 Anthony Moore

[上游基准版本](https://github.com/kiooeht/ModTheSpire/tree/c6201995b8f5d97620cdb00f28a724a95b7742a6) · [MIT 许可全文](patches/ModTheSpire-LICENSE.txt) · [本地补丁](patches/ModTheSpire.patch)

ModTheSpire 负责加载游戏模组。补丁在本启动器启用 Steam 模式时跳过创意工坊自动扫描，使用本地指定的模组。

## 构建和运行时的外部依赖

下表列出主要直接依赖。源码包仅包含依赖声明、锁文件及相关许可说明，用户在配置环境时另行获取这些组件。

| 组件 | 用途 | 上游许可 |
| --- | --- | --- |
| [BaseMod](https://github.com/daviscook477/BaseMod) | 模组 API | MIT |
| [CommunicationMod 1.2.1](https://github.com/ForgottenArbiter/CommunicationMod) | 游戏进程与控制程序通信 | MIT |
| [GPUI 0.2.2](https://docs.rs/crate/gpui/0.2.2) | Windows 桌面界面 | [Apache-2.0 许可及 Zed Industries 版权声明](licenses/GPUI-LICENSE-APACHE.txt) |
| [zip 2.6.1](https://docs.rs/crate/zip/2.6.1) | 读取本机游戏资源包 | MIT |
| [serde_json 1.0.157](https://docs.rs/crate/serde_json/1.0.157)、[anyhow 1.0.105](https://docs.rs/crate/anyhow/1.0.105)、[async-channel 2.5.0](https://docs.rs/crate/async-channel/2.5.0) | JSON、错误处理和进程间消息传递 | MIT 或 Apache-2.0 |
| [resvg 0.45.1](https://docs.rs/crate/resvg/0.45.1) | 构建时渲染 SVG | MIT 或 Apache-2.0 |
| [image 0.25.10](https://docs.rs/crate/image/0.25.10) | 构建时缩放图标并编码为 ICO | MIT 或 Apache-2.0 |
| [Python 与 Tkinter](https://docs.python.org/3/license.html) | 启动管理和旧版界面 | Python 发行版及随附组件各自的许可 |
| [Pillow](https://github.com/python-pillow/Pillow) | 旧版战绩页的可选图片处理依赖 | 本地验证版本 13.0.0 标注为 MIT-CMU |

Rust 直接依赖见 [Cargo.toml](launcher/Cargo.toml)，解析版本见 [Cargo.lock](launcher/Cargo.lock)。如需另行分发 EXE、JAR 或整合包，请按实际包含的直接和间接依赖核对许可、版权和 NOTICE 要求。包含 GPUI 时应随附 [Apache-2.0 许可](licenses/GPUI-LICENSE-APACHE.txt)，并按[第 4 条](https://www.apache.org/licenses/LICENSE-2.0)保留适用声明。构建脚本生成的 `BridgeLocal.jar` 含有上游 Apotheosis 桥接代码，分发时应随附其 MIT 许可。

## 《杀戮尖塔》与游戏资源

《杀戮尖塔》（Slay the Spire）的游戏程序、名称、商标、美术、音频、文本和字体等权利归 Mega Crit 及相应权利人所有。本项目的 MIT 许可不授予这些资源的再分发权。使用者需要自行安装正版游戏。

- [界面资源加载代码](launcher/src/assets.rs)在运行时从本机游戏读取字体和图片。源码包不包含游戏 JAR、提取的图片、字体或可执行文件。
- 本项目与 Mega Crit 及 Apotheosis 上游团队无官方隶属关系，未获其官方背书。请遵守 [Mega Crit 内容政策](https://www.megacrit.com/content-policy/)及相关平台条款。该政策允许接受模组开发捐赠，同时限制其他模组变现方式，包括付费访问模组或其内容。

以上说明用于区分各方权利和分发范围，不改变任何原始许可证的条款。
