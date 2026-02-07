from __future__ import annotations

from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]

SCREEN_WIDTH = 1280
SCREEN_HEIGHT = 720
FPS = 60
TITLE = "Seracon MaiMai - MVP"

LANE_Y = [300, 360, 420, 480, 540]
LANE_TOLERANCE = 52

STAGE_LENGTH = 5600
PLAYER_START_X = 140
PLAYER_START_Y = LANE_Y[2]

BG_SCROLL_FACTOR = 0.55

ASSET_RUNTIME_ROOT = ROOT_DIR / "asset" / "runtime" / "game_ready"

DEBUG_DRAW_DEFAULT = False
