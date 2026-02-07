from __future__ import annotations

from dataclasses import dataclass, field

import pygame

from game.settings import LANE_TOLERANCE


@dataclass
class AttackZone:
    x: float
    y: float
    facing: int
    damage: float
    range_x: float
    range_y: float
    duration: float
    owner: str
    elapsed: float = 0.0
    hit_ids: set[int] = field(default_factory=set)

    @property
    def expired(self) -> bool:
        return self.elapsed >= self.duration

    def update(self, dt: float) -> None:
        self.elapsed += dt

    def rect(self) -> pygame.Rect:
        width = int(self.range_x)
        height = int(self.range_y * 2)
        x = int(self.x + (24 if self.facing >= 0 else -width - 24))
        y = int(self.y - self.range_y)
        return pygame.Rect(x, y, width, height)

    def can_hit(self, target_id: int, tx: float, ty: float, tradius: float) -> bool:
        if target_id in self.hit_ids:
            return False
        if abs(ty - self.y) > LANE_TOLERANCE:
            return False
        rect = self.rect()
        trect = pygame.Rect(int(tx - tradius), int(ty - tradius), int(tradius * 2), int(tradius * 2))
        return rect.colliderect(trect)

    def mark_hit(self, target_id: int) -> None:
        self.hit_ids.add(target_id)
