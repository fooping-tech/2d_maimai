from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class EnemySpawn:
    enemy_type: str
    count: int


@dataclass(frozen=True)
class Wave:
    trigger_x: float
    enemies: list[EnemySpawn]


@dataclass(frozen=True)
class StageConfig:
    stage_name: str
    spawn_ahead: float
    waves: list[Wave]


@dataclass(frozen=True)
class GameConfig:
    player: dict[str, Any]
    enemies: dict[str, dict[str, Any]]
    items: dict[str, Any]
    stage: StageConfig


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def load_game_config(config_root: Path) -> GameConfig:
    player = _load_json(config_root / "player.json")
    enemies = _load_json(config_root / "enemies.json")
    items = _load_json(config_root / "items.json")
    stage_raw = _load_json(config_root / "stage_waves.json")

    waves: list[Wave] = []
    for w in stage_raw.get("waves", []):
        enemies_spawn = [EnemySpawn(enemy_type=e["type"], count=int(e["count"])) for e in w.get("enemies", [])]
        waves.append(Wave(trigger_x=float(w["trigger_x"]), enemies=enemies_spawn))

    stage = StageConfig(
        stage_name=str(stage_raw.get("stage_name", "pcb_line_01")),
        spawn_ahead=float(stage_raw.get("spawn_ahead", 860)),
        waves=waves,
    )
    return GameConfig(player=player, enemies=enemies, items=items, stage=stage)
