"""First run and repair for the Windows Workshop package. No system installs."""
from contextlib import redirect_stdout, redirect_stderr
from datetime import datetime
import hashlib
from http.client import HTTPException
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import traceback
from urllib.parse import urlsplit
import urllib.request
import zipfile

if __package__:
    from . import portable
else:
    import portable

ITEMS = {
    "modthespire": ("1605060445", "ModTheSpire.jar"),
    "basemod": ("1605833019", "BaseMod.jar"),
    "communicationmod": ("2131373661", "CommunicationMod.jar"),
}
MTS_CLASS = "com/evacipated/cardcrawl/modthespire/steam/SteamWorkshop"
RUNTIME_DLLS = ("vcruntime140.dll", "vcruntime140_1.dll")
BRIDGE = "mods/BridgeLocal.jar"
COMPILER = "build/ecj-3.26.0.jar"
ECJ_PATH = "org/eclipse/jdt/ecj/3.26.0/ecj-3.26.0.jar"
COMMIT = "df4348f0e94eaafabfbe32b413aed5c700b8daee"
WEIGHTS = {
    "pi3c10": "c2013b6a9f78f9ae303b4f5d781064c20a7915caa0cbe88c8f6d22eff7f91a65",
    "w_p3c10": "ada7f1b2aa89c7a0f372dacf009a5b7210c752bd063176decd56af7b41f828e0",
    "v_c10": "9931d046bd5697b9e247a0b8a2473b7d5de78d3720b35dd230c6f2e714daaffb",
}
ECJ_SHA = "ac0ba5876eaf7ebb47749a0d1be179c51f194b9dd0b875d1c09e1b530f5a2db5"
SOURCES = ("SteamWorkshop", "LocalAwards", "PersonalRun", "Advisor", "DeckPanel",
           "RngStatePatch", "HudOverlay")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check_launcher(base):
    exe = base / "ApotheosisLauncher.exe"
    manifest = base / "build/native.json"
    if not manifest.is_file():
        raise ValueError("缺少启动器校验清单，请完整解压同一版本的 ZIP。")
    expected = json.loads(manifest.read_bytes())
    if not isinstance(expected, dict) or not exe.is_file() or digest(exe) != expected.get(exe.name):
        raise ValueError("启动器缺失或损坏，请完整解压同一版本的 ZIP。")
    for name in RUNTIME_DLLS:
        target = base / name
        if target.is_file() and digest(target) == expected.get(name):
            continue
        source = base / "runtime" / name
        if not source.is_file() or digest(source) != expected.get(name):
            raise ValueError(f"运行库 {name} 缺失或损坏，请重新完整解压 ZIP。")
        with tempfile.TemporaryDirectory(dir=base) as tmp:
            staged = Path(tmp) / name
            shutil.copyfile(source, staged)
            staged.replace(target)
        print(f"  已恢复启动器运行库 {name}")
    try:
        result = subprocess.run([exe, "--check-runtime"], cwd=base, timeout=15)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ValueError(f"无法加载启动器，请检查 Windows x64 环境和解压目录权限。{exc}") from exc
    if result.returncode:
        raise ValueError(f"启动器依赖检查失败（0x{result.returncode & 0xffffffff:08X}），"
                         "请重新解压，检查系统组件和安全软件的隔离记录。")


def model_urls(name):
    path = f"models/{name}/agent.npz"
    return [
        f"https://raw.githubusercontent.com/StS-Apotheosis/Apotheosis/{COMMIT}/{path}",
        f"https://api.github.com/repos/StS-Apotheosis/Apotheosis/contents/{path}?ref={COMMIT}",
    ]


def fetch(path, expected, urls):
    """Only publish a complete, verified file. Keep the old file until replacement."""
    if path.is_file() and digest(path) == expected:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    for index, url in enumerate(urls, 1):
        host = urlsplit(url).hostname
        source = "主源" if index == 1 else "切换备用源"
        print(f"  {source} {index}/{len(urls)} · {host} · {path.parent.name}/{path.name}")
        request = urllib.request.Request(url)
        if host == "api.github.com":
            request.add_header("Accept", "application/vnd.github.raw+json")
        try:
            with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
                part = Path(tmp) / "download"
                with urllib.request.urlopen(request, timeout=20) as response, part.open("wb") as out:
                    count = 0
                    while block := response.read(1024 * 1024):
                        count += len(block)
                        if count > 64 * 1024 * 1024:
                            raise ValueError("文件长度异常")
                        out.write(block)
                        print(f"\r  已接收 {count / 2**20:.1f} MiB", end="", flush=True)
                print()
                if digest(part) != expected:
                    raise ValueError("SHA-256 校验失败")
                part.replace(path)
                return
        except (OSError, ValueError, HTTPException) as exc:
            print(f"\n  {host} 下载未完成：{exc}")
    raise ValueError(f"{path.parent.name}/{path.name} 下载失败。请检查网络和磁盘空间，再双击重试。"
                     "已校验的文件将保留，也可将完整安装版解压到新目录。")


def compiler(path):
    fetch(path, ECJ_SHA, [base + ECJ_PATH for base in (
        "https://maven-central.storage-download.googleapis.com/maven2/",
        "https://repo.maven.apache.org/maven2/",
        "https://maven.aliyun.com/repository/central/",
    )])


def workshop(libraries):
    found = {}
    missing = []
    for key, (item, name) in ITEMS.items():
        for lib in libraries:
            folder = lib / "workshop/content/646570" / item
            hit = next((file for file in (folder / name, *folder.glob("*/" + name)) if file.is_file()), None)
            if hit:
                found[key] = hit
                break
        else:
            missing.append(f"  {name[:-4]}  https://steamcommunity.com/sharedfiles/filedetails/?id={item}")
    if missing:
        raise ValueError("缺少以下创意工坊模组：\n" + "\n".join(missing) +
                         "\n请订阅并等待 Steam 下载完成，再双击本脚本。")
    for key, path in found.items():
        try:
            with zipfile.ZipFile(path) as jar:
                if key == "modthespire":
                    jar.getinfo(MTS_CLASS + ".class")
                else:
                    info = json.loads(jar.read("ModTheSpire.json"))
                    if not isinstance(info, dict) or str(info.get("modid", "")).lower() != key:
                        raise ValueError("模组标识不匹配")
                    if key == "communicationmod" and info.get("version") != "1.2.1":
                        raise ValueError(f"需要 CommunicationMod 1.2.1，当前版本为 {info.get('version')}。")
        except (OSError, KeyError, zipfile.BadZipFile, json.JSONDecodeError) as exc:
            raise ValueError(f"{path.name} 不完整或不兼容，请在 Steam 重新下载。") from exc
        print(f"  已找到 {path.name}")
    return found


def overlay(original, output, classes, prefix):
    updates = {p.relative_to(classes).as_posix(): p for p in classes.rglob("*.class")
               if p.relative_to(classes).as_posix().startswith(prefix)}
    if not updates:
        raise ValueError(f"编译没有生成 {output.name} 所需的类。")
    with zipfile.ZipFile(original) as src, zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as dst:
        for entry in src.infolist():
            if entry.filename not in updates:
                dst.writestr(entry, src.read(entry))
        for name, path in updates.items():
            dst.write(path, name)


def compile_mods(base, game, java, mods):
    original = base / "Apotheosis/mod/SelfStsBridge.jar"
    sources = [base / f"build/{name}.java" for name in SOURCES]
    outputs = [*portable.JARS.values(), BRIDGE]
    state = base / "build/installed.json"
    inputs = [digest(path) for path in [original, *sources, *(mods[k] for k in ITEMS), Path(__file__)]]
    inputs.extend([game.stat().st_size, game.stat().st_mtime_ns])
    try:
        saved = json.loads(state.read_bytes())
        if saved == [inputs, [digest(base / path) for path in outputs]]:
            print("  本地模组已就绪，跳过编译。")
            return
    except (OSError, ValueError):
        pass
    compiler(base / COMPILER)
    with tempfile.TemporaryDirectory(dir=base / "build") as temp:
        stage = Path(temp)
        classes = stage / "classes"
        classes.mkdir()
        for key, dest in portable.JARS.items():
            (stage / dest).parent.mkdir(exist_ok=True)
            if key != "modthespire":
                shutil.copyfile(mods[key], stage / dest)
        cp = os.pathsep.join(map(str, [original, *mods.values(), game]))
        print("  使用游戏自带的 Java 编译中文桥接和 ModTheSpire 补丁…")
        result = subprocess.run([java, "-jar", base / COMPILER, "-1.8", "-nowarn", "-proc:none",
                                 "-encoding", "UTF-8", "-cp", cp, "-d", classes, *sources],
                                capture_output=True, timeout=180)
        if result.returncode:
            log = base / "build/compile.log"
            log.write_bytes(result.stdout + result.stderr)
            raise ValueError(f"编译失败，请确认游戏和模组版本。详情见 {log}")
        overlay(original, stage / BRIDGE, classes, "selfsts/bridge/")
        overlay(mods["modthespire"], stage / portable.JARS["modthespire"], classes, MTS_CLASS)
        record = [inputs, [digest(stage / path) for path in outputs]]
        (stage / state.name).write_text(json.dumps(record), "ascii")
        for dest in outputs:
            (base / dest).parent.mkdir(exist_ok=True)
            (stage / dest).replace(base / dest)
        (stage / state.name).replace(state)


def install(base, setup, gamedir, launch, selected=None):
    print("Apotheosis 中文启动器  |  安装与检查\n[1/4] 检查游戏和三个创意工坊模组")
    print("  正在检查启动器及运行库")
    check_launcher(base)
    if ";" in str(base) or launch.spaced_path(base / "runtime/python.exe"):
        raise ValueError(r"请将整个文件夹移到无空格和分号的短路径，如 D:\Apotheosis-CN。")
    libraries = setup.steam_libraries()
    game = portable.locate(base / "Apotheosis/game.json", lambda: libraries, selected)
    if not game:
        raise ValueError("未找到 Steam 版《杀戮尖塔》。请先安装并运行一次，或将 desktop-1.0.jar 拖到本脚本上。")
    if game.parent.name.lower() == "common" and game.parent.parent not in libraries:
        libraries.append(game.parent.parent)
    jar, java = game / portable.GAME_JAR, setup.game_java(game)
    version = gamedir.jar_version(jar)
    if not java.is_file() or not version or version[0][:2] < gamedir.CHECKED_VERSION:
        raise ValueError("未找到游戏自带的 Java 或游戏版本不兼容。请在 Steam 验证游戏完整性。")
    print(f"  {game}  {version[1]}")
    mods = workshop(libraries)
    if any(";" in str(path) for path in (jar, *mods.values())):
        raise ValueError("Java 无法读取含分号的类路径，请检查 Steam 库目录名称。")
    print("[2/4] 检查 AI 引擎和模型，已校验的文件无需重新下载")
    import numpy
    import sts_env._native
    for name, sha in WEIGHTS.items():
        rel = f"models/{name}/agent.npz"
        fetch(base / "Apotheosis" / rel, sha, model_urls(name))
    print("[3/4] 准备本地模组，不改动 Steam 和创意工坊文件")
    compile_mods(base, jar, java, mods)
    print("[4/4] 检查本机配置")
    if portable.prepare(base, setup, gamedir, jar) != 0:
        raise ValueError("游戏路径无效，请重新打开安装脚本。")
    print("已就绪。下次仍可双击同一个入口。")


class SetupOutput:
    def __init__(self, console, log):
        self.console = console
        self.log = log

    def write(self, text):
        if not text.startswith("\r"):  # Do not log every MiB progress refresh.
            self.log.write(text)
        return self.console.write(text)

    def flush(self):
        self.log.flush()
        self.console.flush()


def main():
    log = Path(__file__).resolve().parents[1] / "logs/install.log"
    try:
        from run_guard import reserve
        with reserve():
            log.parent.mkdir(exist_ok=True)
            with log.open("w", encoding="utf8", buffering=1) as stream, \
                    redirect_stdout(SetupOutput(sys.stdout, stream)), \
                    redirect_stderr(SetupOutput(sys.stderr, stream)):
                stream.write(f"{datetime.now().isoformat(timespec='seconds')}\n")
                try:
                    import setup_game
                    from sts_bridge import gamedir, launch
                    from project_paths import BASE
                    args = [Path(arg).resolve() for arg in sys.argv[1:] if arg != "--check"]
                    install(BASE, setup_game, gamedir, launch, args[0] if args else None)
                except Exception as exc:
                    traceback.print_exc(file=stream)
                    print(f"\n安装未完成：{exc}\n详细日志：{log}", file=sys.stderr)
                    return 1
    except (OSError, ImportError) as exc:
        print(f"无法开始安装：{exc}\n请关闭已有对局，确认 ZIP 已完整解压到可写目录。", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
