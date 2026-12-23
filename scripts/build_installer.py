"""Build full and network-assisted Workshop installers from the same source tree."""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile
import tomllib
import zipfile

import build_portable as portable
import installer

BASE = portable.BASE
DIST = portable.DIST
PREFIX = "Apotheosis-CN/"
PROGRAM = PREFIX + "program/"


def sources():
    for name in installer.SOURCES:
        if name == "SteamWorkshop":
            path = BASE / "ModTheSpire/src/main/java" / (installer.MTS_CLASS + ".java")
            if '"APO_STEAM"' not in path.read_text("utf8"):
                raise ValueError("请先应用 ModTheSpire 补丁。")
        elif name in ("LocalAwards", "PersonalRun"):
            path = BASE / f"java/selfsts/bridge/{name}.java"
        else:
            path = portable.UPSTREAM / f"java/bridge-mod/src/selfsts/bridge/{name}.java"
        yield f"build/{name}.java", path


def files(exe):
    omit = {"启动说明.txt", installer.BRIDGE, *installer.portable.JARS.values()}
    for name, content in portable.project_files(exe):
        if name not in omit:
            yield name, content
    version = tomllib.loads((BASE / "launcher/Cargo.toml").read_text("utf8"))["package"]["version"]
    yield "VERSION.txt", f"Apotheosis CN Launcher v{version}\n".encode("ascii")
    yield "licenses/Runtime-NOTICES.txt", BASE / "licenses/Runtime-NOTICES.txt"
    yield "licenses/ECJ-EPL-2.0.txt", BASE / "licenses/ECJ-EPL-2.0.txt"
    yield "app/installer.py", BASE / "scripts/installer.py"
    yield from sources()
    native = {"ApotheosisLauncher.exe": installer.digest(exe)}
    for name, content in portable.runtime_files():
        if name in installer.RUNTIME_DLLS:
            yield name, content
            native[name] = installer.digest(content)
        yield "runtime/" + name, content
    if set(installer.RUNTIME_DLLS) - native.keys():
        raise ValueError("构建环境缺少 x64 VC++ 运行库。")
    yield "build/native.json", json.dumps(native, sort_keys=True).encode("ascii")


def publish(path):
    checksum = hashlib.sha256(path.read_bytes()).hexdigest()
    output = DIST / path.name
    path.replace(output)
    output.with_suffix(".zip.sha256").write_text(f"{checksum}  {output.name}\n", "ascii")
    print(f"{output} ({output.stat().st_size / 2**20:.1f} MiB)")


def build(exe):
    binary = exe.read_bytes()
    if b"DXBC" not in binary or str(Path.home()).encode() in binary:
        raise ValueError("请使用已内嵌着色器并移除开发机路径的启动器。")
    DIST.mkdir(exist_ok=True)
    compiler = DIST / ".cache" / Path(installer.COMPILER).name
    installer.compiler(compiler)
    with tempfile.TemporaryDirectory(dir=DIST) as temp:
        web = Path(temp) / "Apotheosis-CN-Setup-Web.zip"
        full = Path(temp) / "Apotheosis-CN-Setup.zip"
        with zipfile.ZipFile(web, "w", zipfile.ZIP_DEFLATED, compresslevel=5) as online, \
                zipfile.ZipFile(full, "w", zipfile.ZIP_DEFLATED, compresslevel=5) as offline:
            for z in (online, offline):
                z.write(BASE / "scripts/install.cmd", PREFIX + "一键安装并启动.cmd")
                z.write(BASE / "docs/工坊版.txt", PREFIX + "使用说明.txt")
            for name, content in files(exe):
                if ".." in Path(name).parts or "\\" in name or ":" in name or name.startswith("/"):
                    raise ValueError(name)
                targets = (offline,) if name.endswith("/agent.npz") else (online, offline)
                for z in targets:
                    if isinstance(content, bytes):
                        z.writestr(PROGRAM + name, content)
                    else:
                        z.write(content, PROGRAM + name)
            offline.write(compiler, PROGRAM + installer.COMPILER)
        with zipfile.ZipFile(full) as z:
            z.extractall(temp)
        program = Path(temp) / PROGRAM
        for name, expected in installer.WEIGHTS.items():
            if installer.digest(program / f"Apotheosis/models/{name}/agent.npz") != expected:
                raise ValueError(f"{name} 与联网版模型校验值不符")
        portable.smoke_test(program)
        with zipfile.ZipFile(web) as z:
            if bad := z.testzip():
                raise ValueError(bad)
        publish(full)
        publish(web)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--launcher", type=Path, help="使用已从当前版本编译的 V3 EXE")
    args = parser.parse_args()
    build(args.launcher or portable.build_launcher())
