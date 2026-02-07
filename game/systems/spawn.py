from __future__ import annotations

import random
from dataclasses import dataclass

from game.content.stages import StageConfig
from game.entities.enemy import Enemy


@dataclass
class SpawnSystem:
    stage: StageConfig
    enemy_configs: dict[str, dict]
    next_entity_id: int = 1000
    wave_index: int = 0

    def _alloc_id(self) -> int:
        i = self.next_entity_id
        self.next_entity_id += 1
        return i

    def reset(self) -> None:
        self.wave_index = 0

    def maybe_spawn(self, player_x: float, player_y: float) -> list[Enemy]:
        spawned: list[Enemy] = []
        while self.wave_index < len(self.stage.waves):
            wave = self.stage.waves[self.wave_index]
            if player_x < wave.trigger_x:
                break

            cursor_x = player_x + self.stage.spawn_ahead
            for group in wave.enemies:
                cfg = self.enemy_configs[group.enemy_type]
                for _ in range(group.count):
                    y = player_y + random.choice([-90, -50, 0, 50, 90])
                    x = cursor_x + random.uniform(-120, 220)
                    spawned.append(
                        Enemy(
                            entity_id=self._alloc_id(),
                            enemy_type=group.enemy_type,
                            x=x,
                            y=y,
                            config=cfg,
                        )
                    )
                    cursor_x += random.uniform(40, 85)
            self.wave_index += 1
        return spawned

    @property
    def finished(self) -> bool:
        return self.wave_index >= len(self.stage.waves)
