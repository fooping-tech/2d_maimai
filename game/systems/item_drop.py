from __future__ import annotations

import random
from dataclasses import dataclass

from game.entities.item import ItemDrop


@dataclass
class DropTable:
    pool: list[str]
    weights: list[float]
    definitions: dict[str, dict]

    @classmethod
    def from_config(cls, cfg: dict) -> "DropTable":
        enabled = [str(x) for x in cfg.get("enabled_pool", [])]
        weight_map = {str(k): float(v) for k, v in cfg.get("weights", {}).items()}
        definitions = {str(k): v for k, v in cfg.get("definitions", {}).items()}
        weights = [max(0.0, weight_map.get(key, 1.0)) for key in enabled]
        return cls(pool=enabled, weights=weights, definitions=definitions)

    def roll(self) -> str:
        if not self.pool:
            return "electrolytic_capacitor_blue"
        total = sum(self.weights)
        if total <= 0:
            return random.choice(self.pool)
        r = random.uniform(0.0, total)
        acc = 0.0
        for key, w in zip(self.pool, self.weights):
            acc += w
            if r <= acc:
                return key
        return self.pool[-1]


def drop_item_from_enemy(
    next_item_id: int,
    enemy_x: float,
    enemy_y: float,
    enemy_cfg: dict,
    table: DropTable,
) -> ItemDrop | None:
    drop_chance = float(enemy_cfg.get("drop_chance", 0.9))
    if random.random() > drop_chance:
        return None
    key = table.roll()
    return ItemDrop(item_id=next_item_id, item_key=key, x=enemy_x, y=enemy_y)
