"""Build a local Windows x64 portable test archive from a configured checkout."""
import configparser
import csv
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import tempfile
import tomllib
import zipfile

from portable import JARS, MODELS

BASE = Path(__file__).resolve().parents[1]
LAUNCHER = BASE / "launcher"
UPSTREAM = BASE / "Apotheosis"
VENV = UPSTREAM / ".venv"
DIST = BASE / "dist"
NAME = "Apotheosis-CN"
APP_MODULES = """
    battle_history decision_stats floor_review history_art history_bridge launcher_bridge
    personal practice project_paths recovery_info run_ai run_guard run_receipt supervisor
""".split()


def cargo_home():
    local = BASE / ".tools/cargo"
    return local if local.is_dir() else Path(os.environ.get("CARGO_HOME", Path.home() / ".cargo"))


def build_launcher():
    env = os.environ.copy()
    env["CARGO_HOME"] = str(cargo_home())
    if (BASE / ".tools/rustup").is_dir():
        env["RUSTUP_HOME"] = str(BASE / ".tools/rustup")
    if env.get("RUSTUP_HOME"):
        bin_dir = Path(env["RUSTUP_HOME"]) / "toolchains/stable-x86_64-pc-windows-msvc/bin"
        env["PATH"] = str(bin_dir) + os.pathsep + env["PATH"]
    env["CARGO_ENCODED_RUSTFLAGS"] = "\x1f".join(
        f"--remap-path-prefix={path}={label}" for path, label in (
            (Path.home(), "home"), (BASE, "project"), (cargo_home(), "cargo"),
        )
    )
    env["CARGO_TARGET_DIR"] = str(LAUNCHER / "target")
    cargo = shutil.which("cargo", path=env["PATH"]) or "cargo"
    subprocess.run([cargo, "build", "--locked"], cwd=LAUNCHER, env=env, check=True)
    exe = LAUNCHER / "target/debug/apotheosis.exe"
    binary = exe.read_bytes()
    if b"DXBC" not in binary or str(Path.home()).encode() in binary:
        raise ValueError("请检查 GPUI 着色器是否内嵌，以及构建路径是否已移除。")
    return exe


def rust_notices():
    """Collect available license texts from the locked crates in the local registry."""
    registry = list((cargo_home() / "registry/src").glob("index.crates.io-*"))
    for dep in tomllib.loads((LAUNCHER / "Cargo.lock").read_text("utf8"))["package"]:
        name = f"{dep['name']}-{dep['version']}"
        folder = next((r / name for r in registry if (r / name / "Cargo.toml").is_file()), None)
        if folder:
            info = tomllib.loads((folder / "Cargo.toml").read_text("utf8"))["package"]
            yield f"\n\n=== {name} · {info.get('license', '')} ===\n"
            for f in sorted(folder.iterdir()):
                if f.name.upper().startswith(("LICENSE", "LICENCE", "NOTICE", "COPYING")) and f.is_file():
                    yield f.read_text("utf8", errors="replace") + "\n"


def runtime_files():
    # Use the interpreter matching the installed native wheels, never copy a non-relocatable venv.
    cfg = configparser.ConfigParser(interpolation=None)
    cfg.read_string("[venv]\n" + (VENV / "pyvenv.cfg").read_text("utf8"))
    home = Path(cfg["venv"]["home"])
    tag = subprocess.check_output([home / "python.exe", "-I", "-c",
        "import sys,sysconfig; print(sys.winver.replace('.',''),sysconfig.get_platform())"],
        text=True).split()
    version, platform = tag
    if platform != "win-amd64":
        raise ValueError("需要 Windows x64 版 CPython")
    prefix = "python" + version
    for name in ("python.exe", "python3.dll", prefix + ".dll", "vcruntime140.dll",
                 "vcruntime140_1.dll", "LICENSE.txt"):
        yield name, home / name
    for f in (home / "DLLs").iterdir():
        if f.suffix in (".dll", ".pyd") and "test" not in f.name and not f.name.startswith(("_tkinter", "tk8", "tcl8")):
            yield f.name, f
    # Isolate from system site-packages, registry paths, and development PYTHONPATH.
    yield prefix + "._pth", f"{prefix}.zip\n.\npackages\n../app\n../Apotheosis\n../Apotheosis/python\n".encode()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as lib:
        for source in (home / "Lib").rglob("*.py"):
            rel = source.relative_to(home / "Lib")
            if rel.parts[0] not in {"site-packages", "test", "tkinter", "turtledemo", "idlelib",
                                    "venv", "ensurepip", "sitecustomize.py", "usercustomize.py"}:
                lib.write(source, rel.as_posix())
    yield prefix + ".zip", buf.getvalue()

    packages = VENV / "Lib/site-packages"
    for dist, roots in (("numpy", {"numpy", "numpy.libs"}), ("self_sts_engine", {"sts_env"})):
        info, = packages.glob(dist + "-*.dist-info")
        with (info / "RECORD").open(encoding="utf8", newline="") as records:
            for name, _, _ in csv.reader(records):
                rel = PurePosixPath(name)
                if ".." in rel.parts or "tests" in rel.parts or "\\" in name or ":" in name:
                    continue
                if (rel.parts[0] in roots and rel.suffix in (".py", ".pyd", ".dll")) or (
                    rel.parts[0] == info.name and ("licenses" in rel.parts or rel.name == "METADATA")
                ):
                    yield "packages/" + name, packages / rel


def project_files(exe):
    yield "ApotheosisLauncher.exe", exe
    yield "启动说明.txt", BASE / "docs/便携版.txt"
    yield "app/portable.py", BASE / "scripts/portable.py"
    for module in APP_MODULES:
        yield f"app/{module}.py", BASE / f"app/{module}.py"
    for name in (*JARS.values(), "mods/BridgeLocal.jar", "LICENSE", "THIRD_PARTY_NOTICES.md",
                 "patches/Apotheosis-LICENSE.txt", "patches/ModTheSpire-LICENSE.txt",
                 "licenses/GPUI-LICENSE-APACHE.txt", "licenses/BaseMod-LICENSE.txt",
                 "licenses/CommunicationMod-LICENSE.txt"):
        yield name, BASE / name
    yield "licenses/Rust.txt", "".join(rust_notices()).encode()
    manifest = json.loads((UPSTREAM / "RELEASE.json").read_bytes())["files"]
    for name in ("LICENSE", "NOTICE.md", "setup_game.py", "mod/SelfStsBridge.jar",
                 "mod/SelfStsLaunch.jar", "data/profile/profile.json", "data/profile/profile.sha256",
                 "data/profile/jar.sha256", *(f"models/{m}/agent.{ext}" for m in MODELS for ext in ("json", "npz"))):
        source = UPSTREAM / name
        if name.startswith(("models/", "data/", "mod/")):
            data = source.read_bytes()
            if source.suffix in (".json", ".sha256"):
                data = data.replace(b"\r\n", b"\n")
            if hashlib.sha256(data).hexdigest() != manifest[name]:
                raise ValueError(f"上游文件与 RELEASE.json 不匹配：{name}")
        yield "Apotheosis/" + name, source
    # Patched modules added to the upstream checkout are not in RELEASE.json.
    extra = {f"python/sts_bridge/{n}.py" for n in ("continuity", "decision_journal", "overlay_text")}
    for name in sorted(set(manifest) | extra):
        if name.startswith(("python/sts_bridge/", "python/sts_train/")) and name.endswith(".py") and "/tests/" not in name:
            yield "Apotheosis/" + name, UPSTREAM / name


def build():
    exe = build_launcher()
    DIST.mkdir(exist_ok=True)
    output = DIST / f"{NAME}-Windows-x64.zip"
    with tempfile.TemporaryDirectory(dir=DIST) as temp:
        archive = Path(temp) / output.name
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=5) as z:
            for folder, entries in (("", project_files(exe)), ("runtime/", runtime_files())):
                for name, source in entries:
                    if ".." in PurePosixPath(name).parts or "\\" in name or ":" in name:
                        raise ValueError(f"无效的归档路径：{name}")
                    path = f"{NAME}/{folder}{name}"
                    if isinstance(source, bytes):
                        z.writestr(path, source)
                    else:
                        z.write(source, path)
        with zipfile.ZipFile(archive) as z:
            z.extractall(temp)
        smoke_test(Path(temp) / NAME)
        archive.replace(output)
    checksum = hashlib.sha256(output.read_bytes()).hexdigest()
    output.with_suffix(".zip.sha256").write_text(f"{checksum}  {output.name}\n", "ascii")
    print(f"{output} ({output.stat().st_size / 2**20:.1f} MiB)")


def smoke_test(folder):
    env = dict(os.environ, PATH=str(Path(os.environ["SystemRoot"]) / "System32"), OPENBLAS_NUM_THREADS="1")
    python = folder / "runtime/python.exe"
    subprocess.run([python, "-X", "utf8", "-c", """
import sys, pathlib, numpy as np
import portable, setup_game, launcher_bridge, history_bridge, run_ai, sts_env._native
from project_paths import BASE, PY, ROOT
from sts_bridge import agent, launch, net
assert PY == pathlib.Path(sys.executable)
assert all(pathlib.Path(p).is_relative_to(BASE) for p in sys.path), sys.path
for model in portable.MODELS:
    network = net.Net.load(ROOT / "models" / model)
    with np.load(pathlib.Path(sys.argv[1]) / model / "parity.npz") as vectors:
        # Exercise inference against a small sample of the upstream reference outputs.
        logits = vectors["logits"]
        tables = {k[4:]: vectors[k] for k in vectors if k.startswith("obs.")}
        for i in (0, len(logits) // 2, len(logits) - 1):
            obs = {k: v[i] for k, v in tables.items()}
            result, _ = network.forward(obs, obs["mask"])
            assert net.greedy_action(result) == net.greedy_action(logits[i]), (model, i)
""", UPSTREAM / "models"], cwd=folder, env=env, check=True, timeout=120)


if __name__ == "__main__":
    build()
