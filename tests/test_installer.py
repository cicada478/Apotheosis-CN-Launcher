"""Offline installer checks. No Steam account, compiler or network required."""
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from scripts import installer as setup


class InstallerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.libraries = [self.base / "第一库", self.base / "Other Library"]

    def workshop_files(self, version="1.2.1"):
        files = {}
        for i, (key, (item, name)) in enumerate(setup.ITEMS.items()):
            path = self.libraries[i % 2] / "workshop/content/646570" / item / name
            path.parent.mkdir(parents=True)
            with zipfile.ZipFile(path, "w") as z:
                z.writestr("ModTheSpire.json", json.dumps({"modid": key, "version": version}))
                z.writestr(setup.MTS_CLASS + ".class", b"old")
            files[key] = path
        return files

    def test_multiple_libraries_and_missing_subscription(self):
        files = self.workshop_files()
        self.assertEqual(setup.workshop(self.libraries), files)
        files["basemod"].unlink()
        with self.assertRaisesRegex(ValueError, "1605833019") as exc:
            setup.workshop(self.libraries)
        self.assertNotIn("1605060445", str(exc.exception))

    def test_wrong_communication_mod(self):
        self.workshop_files("1.2.0")
        with self.assertRaisesRegex(ValueError, "1.2.1"):
            setup.workshop(self.libraries)

    def test_retries_and_verified_cache(self):
        file = self.base / "models/agent.npz"
        sha = hashlib.sha256(b"valid").hexdigest()
        with patch.object(setup.urllib.request, "urlopen",
                          side_effect=[io.BytesIO(b"bad"), io.BytesIO(b"valid")]) as get:
            setup.fetch(file, sha, ["https://one", "https://two"])
            setup.fetch(file, sha, ["https://unused"])
        self.assertEqual(get.call_count, 2)
        self.assertEqual(file.read_bytes(), b"valid")

    def test_failed_download_preserves_original(self):
        file = self.base / "agent.npz"
        file.write_bytes(b"previous")
        with patch.object(setup.urllib.request, "urlopen", side_effect=TimeoutError), \
                self.assertRaisesRegex(ValueError, "下载失败"):
            setup.fetch(file, "invalid", ["https://one"])
        self.assertEqual(file.read_bytes(), b"previous")
        self.assertEqual(list(self.base.iterdir()), [file])

    def test_overlay_isolated_and_cached_until_input_changes(self):
        mods = self.workshop_files()
        original = self.base / "Apotheosis/mod/SelfStsBridge.jar"
        original.parent.mkdir(parents=True)
        with zipfile.ZipFile(original, "w") as z:
            z.writestr("keep", "ok")
        build = self.base / "build"
        build.mkdir()
        for source in setup.SOURCES:
            (build / f"{source}.java").touch()
        game = self.base / "desktop-1.0.jar"
        game.touch()

        def compile_classes(command, **kwargs):
            classes = command[command.index("-d") + 1]
            for key in (setup.MTS_CLASS, "selfsts/bridge/Advisor"):
                path = classes / (key + ".class")
                path.parent.mkdir(parents=True)
                path.write_bytes(b"new")
            return setup.subprocess.CompletedProcess(command, 0)

        def install():
            setup.compile_mods(self.base, game, "java", mods)

        with patch.object(setup, "compiler"), \
                patch.object(setup.subprocess, "run", side_effect=compile_classes) as compile:
            install()
            install()
            self.assertEqual(compile.call_count, 1)
            with zipfile.ZipFile(mods["modthespire"]) as jar:
                self.assertEqual(jar.read(setup.MTS_CLASS + ".class"), b"old")
            with zipfile.ZipFile(self.base / setup.BRIDGE) as jar:
                self.assertEqual(jar.read("keep"), b"ok")
                self.assertEqual(jar.read("selfsts/bridge/Advisor.class"), b"new")
                self.assertNotIn(setup.MTS_CLASS + ".class", jar.namelist())
            (self.base / setup.BRIDGE).write_bytes(b"corrupt")
            install()
            (build / "Advisor.java").write_text("updated")
            install()
            self.assertEqual(compile.call_count, 3)
