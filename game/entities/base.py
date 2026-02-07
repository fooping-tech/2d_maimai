from __future__ import annotations

from dataclasses import dataclass

import pygame


@dataclass
class Entity:
    entity_id: int
    kind: str
    x: float
    y: float
    radius: float
    hp: float
    max_hp: float
    facing: int = 1
    alive: bool = True
    hit_timer: float = 0.0

    def update_timers(self, dt: float) -> None:
        self.hit_timer = max(0.0, self.hit_timer - dt)

    def take_damage(self, damage: float) -> None:
        self.hp -= damage
        if self.hp <= 0:
            self.hp = 0
            self.alive = False

    def screen_pos(self, camera_x: float) -> tuple[int, int]:
        return int(self.x - camera_x), int(self.y)

    def body_rect(self) -> pygame.Rect:
        r = int(self.radius)
        return pygame.Rect(int(self.x - r), int(self.y - r), r * 2, r * 2)
