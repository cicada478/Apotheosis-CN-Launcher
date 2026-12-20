"""Compile the local bridge overlay using the adjacent Apotheosis checkout."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

base = Path(__file__).resolve().parents[1]
upstream = base / "Apotheosis"
local_src = base / "java/selfsts/bridge"
upstream_src = upstream / "java/bridge-mod/src/selfsts/bridge"
sources = [
    local_src / "LocalAwards.java",
    local_src / "PersonalRun.java",
    upstream_src / "Advisor.java",
    upstream_src / "DeckPanel.java",
    upstream_src / "RngStatePatch.java",
    upstream_src / "HudOverlay.java",
]
original = upstream / "mod/SelfStsBridge.jar"
mods = base / "mods"
classpath = [original, *sorted((base / "lib").glob("*.jar")), mods / "CommunicationMod.jar"]


def build():
    javac = next((base / ".tools").glob("jdk*/bin/javac.exe"), None) or shutil.which("javac")
    if not javac:
        raise SystemExit("请在 .tools/jdk*/bin 或 PATH 中配置 JDK 8 的 javac。")
    # Keep old classes out of the overlay and publish only a complete jar.
    with tempfile.TemporaryDirectory(dir=mods) as tmp:
        classes = Path(tmp) / "classes"
        classes.mkdir()
        subprocess.run([
            javac, "-encoding", "UTF-8", "-proc:none", "-cp", os.pathsep.join(map(str, classpath)),
            "-d", classes, *sources,
        ], check=True)
        updates = {f.relative_to(classes).as_posix(): f for f in classes.rglob("*.class")}
        output = Path(tmp) / "BridgeLocal.jar"
        with zipfile.ZipFile(original) as src, zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as dst:
            for name in src.namelist():
                if name not in updates:
                    dst.writestr(name, src.read(name))
            for name, f in updates.items():
                dst.write(f, name)
        output.replace(mods / output.name)


if __name__ == "__main__":
    build()
