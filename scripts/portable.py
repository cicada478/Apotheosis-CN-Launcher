"""Locate a Steam copy before GPUI reads game assets. Installed as app/portable.py."""
import json
from pathlib import Path
import sys
import tempfile

PICK_GAME = 3
GAME_JAR = "desktop-1.0.jar"
MODELS = ("pi3c10", "w_p3c10", "v_c10")
JARS = {
    "modthespire": "lib/ModTheSpire.jar",
    "basemod": "lib/BaseMod.jar",
    "communicationmod": "mods/CommunicationMod.jar",
}


def locate(config, libraries, selected=None):
    if selected is not None:
        if selected.name.lower() != GAME_JAR or not selected.is_file():
            raise ValueError(f"请选择游戏目录下的 {GAME_JAR}。")
        return selected.parent
    try:
        previous = Path(json.loads(config.read_bytes())["game_jar"])
        if previous.is_absolute() and previous.name.lower() == GAME_JAR and previous.is_file():
            return previous.parent
    except (OSError, KeyError, TypeError, ValueError):
        pass
    for library in libraries():
        folder = library / "common/SlayTheSpire"
        if (folder / GAME_JAR).is_file():
            return folder
    return None


def prepare(base, setup, gamedir, selected=None):
    root = base / "Apotheosis"
    config = root / "game.json"
    required = [*JARS.values(), "mods/BridgeLocal.jar", "Apotheosis/mod/SelfStsBridge.jar",
                "Apotheosis/mod/SelfStsLaunch.jar", "Apotheosis/setup_game.py"]
    required.extend(f"Apotheosis/models/{m}/agent.{ext}" for m in MODELS for ext in ("npz", "json"))
    for name in required:
        if not (base / name).is_file():
            raise ValueError(f"缺少 {name}，请将整个压缩包重新解压到新文件夹。")

    game = locate(config, setup.steam_libraries, selected)
    if game is None:
        return PICK_GAME
    java = setup.game_java(game)
    if not java.is_file():
        raise ValueError(f"找不到游戏自带的 Java。请在 Steam 中验证游戏文件完整性。\n{java}")
    version = gamedir.jar_version(game / GAME_JAR)
    if not version or version[0][:2] < gamedir.CHECKED_VERSION:
        raise ValueError("无法识别游戏版本或版本过旧。请在 Steam 中更新并验证《杀戮尖塔》。")
    files = {key: base / path for key, path in JARS.items()}
    if setup.commod_version(files["communicationmod"]) != setup.COMMOD_VERSION:
        raise ValueError(f"请从便携包恢复 CommunicationMod {setup.COMMOD_VERSION}。")
    files.update(game_jar=game / GAME_JAR, java=java)
    # Validate in the same directory before replacing a previous installation's paths.
    with tempfile.NamedTemporaryFile(dir=root, delete=False) as tmp:
        path = Path(tmp.name)
    try:
        gamedir.write_game_json(path, files)
        if not config.is_file() or path.read_bytes() != config.read_bytes():
            path.replace(config)
    finally:
        path.unlink(missing_ok=True)
    return 0


def main():
    import setup_game
    from sts_bridge import gamedir, launch
    from project_paths import BASE, PY
    if launch.spaced_path(PY):
        raise ValueError(r"当前磁盘无法为含空格的路径生成短文件名。请把整个启动器移到无空格的目录，例如 D:\Apotheosis。")
    return prepare(BASE, setup_game, gamedir, Path(sys.argv[1]) if len(sys.argv) > 1 else None)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, ImportError) as exc:
        sys.exit(str(exc))
