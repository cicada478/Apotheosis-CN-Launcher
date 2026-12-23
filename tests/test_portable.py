import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from scripts import portable


class PortableTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name) / "便携版"
        self.config = self.base / "Apotheosis/game.json"
        self.game = self.base / "Steam Library/common/SlayTheSpire"
        self.setup = SimpleNamespace(
            steam_libraries=Mock(return_value=[self.base / "Steam Library"]),
            game_java=lambda game: game / "jre/bin/java.exe",
            COMMOD_VERSION="1.2.1", commod_version=Mock(return_value="1.2.1"),
        )
        self.gamedir = SimpleNamespace(
            jar_version=Mock(return_value=((2, 3), "Steam")), CHECKED_VERSION=(2, 2),
            write_game_json=lambda path, files: path.write_text(json.dumps(files, default=str), "utf8"),
        )
        for f in (*portable.JARS.values(), "mods/BridgeLocal.jar", "Apotheosis/setup_game.py",
                  "Apotheosis/mod/SelfStsBridge.jar", "Apotheosis/mod/SelfStsLaunch.jar",
                  *(f"Apotheosis/models/{m}/agent.{ext}" for m in portable.MODELS for ext in ("npz", "json"))):
            self.touch(self.base / f)

    def touch(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()

    def prepare(self, selected=None):
        return portable.prepare(self.base, self.setup, self.gamedir, selected)

    def test_manual_selection_persists_without_steam(self):
        self.assertEqual(self.prepare(), portable.PICK_GAME)
        self.assertFalse(self.config.exists())
        jar = self.base / "自定义目录/desktop-1.0.jar"
        self.touch(jar)
        self.touch(self.setup.game_java(jar.parent))
        self.assertEqual(self.prepare(jar), 0)
        self.setup.steam_libraries.reset_mock()
        self.assertEqual(self.prepare(), 0)
        self.setup.steam_libraries.assert_not_called()
        self.assertEqual(json.loads(self.config.read_bytes())["game_jar"], str(jar))

    def test_moved_game_and_launcher_rebuild_absolute_paths(self):
        self.touch(self.game / portable.GAME_JAR)
        self.touch(self.setup.game_java(self.game))
        self.config.write_text('{"game_jar":"old","modthespire":"old"}')
        self.assertEqual(self.prepare(), 0)
        files = json.loads(self.config.read_bytes())
        self.assertEqual(files["game_jar"], str(self.game / portable.GAME_JAR))
        for key, path in portable.JARS.items():
            self.assertEqual(files[key], str(self.base / path))

    def test_failed_validation_keeps_config(self):
        self.config.write_text("old")
        self.touch(self.game / portable.GAME_JAR)
        with self.assertRaisesRegex(ValueError, "Java"):
            self.prepare()
        self.touch(self.setup.game_java(self.game))
        self.setup.commod_version.return_value = "unknown"
        with self.assertRaisesRegex(ValueError, "CommunicationMod"):
            self.prepare()
        self.setup.commod_version.return_value = "1.2.1"
        self.gamedir.write_game_json = Mock(side_effect=OSError("full"))
        with self.assertRaises(OSError):
            self.prepare()
        self.assertEqual(self.config.read_text(), "old")

    def test_missing_bridge_is_reported_before_game_picker(self):
        (self.base / "mods/BridgeLocal.jar").unlink()
        with self.assertRaisesRegex(ValueError, "BridgeLocal.jar"):
            self.prepare()

    def test_runner_uses_selected_game_on_second_check(self):
        import run_ai
        self.config.write_text(json.dumps({"game_jar": str(self.game / portable.GAME_JAR)}))
        with patch.object(run_ai, "ROOT", self.config.parent), patch.object(run_ai, "PORTABLE", True), \
                patch.object(run_ai.subprocess, "call", return_value=0) as setup, \
                patch.object(run_ai, "supervise", return_value=0), patch.object(run_ai, "receipt"):
            run_ai.run_locked([])
        self.assertEqual(setup.call_args.args[0][-2:], ["--game", str(self.game)])
        self.assertEqual(setup.call_args.kwargs["env"]["SELFSTS_GAME_JSON"], str(self.config))
