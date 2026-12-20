"""Project paths shared by both launchers and the game runner."""
from pathlib import Path

APP = Path(__file__).resolve().parent
BASE = APP.parent
ROOT = BASE / "Apotheosis"
PY = ROOT / ".venv/Scripts/python.exe"
RUNNER = APP / "run_ai.py"
LOG = BASE / "logs/启动日志.txt"
