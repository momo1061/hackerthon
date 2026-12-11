"""Filesystem locations shared by the policy adapter and the simulated tools."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEMO_ROOT = (PROJECT_ROOT / "demo_data").resolve()
SCENARIOS_PATH = PROJECT_ROOT / "demo" / "scenarios.json"
UI_DIR = PROJECT_ROOT / "src" / "ui" / "static"
