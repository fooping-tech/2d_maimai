from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Projectile:
    projectile_id: int
    x: float
    y: float
    vx: float
    vy: float
    damage: float
    radius: float = 16.0
    ttl: float = 1.0

    @property
    def alive(self) -> bool:
        return self.ttl > 0

    def update(self, dt: float) -> None:
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.ttl -= dt
