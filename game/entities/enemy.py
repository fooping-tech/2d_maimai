from __future__ import annotations

import random

from game.entities.base import Entity
from game.settings import LANE_TOLERANCE


class Enemy(Entity):
    def __init__(self, entity_id: int, enemy_type: str, x: float, y: float, config: dict):
        max_hp = float(config["hp"])
        super().__init__(entity_id=entity_id, kind=enemy_type, x=x, y=y, radius=42, hp=max_hp, max_hp=max_hp, facing=-1)
        self.enemy_type = enemy_type
        self.cfg = config

        self.contact_cooldown = 0.0
        self.special_timer = random.uniform(0.4, 1.3)
        self.special_active = 0.0
        self.knockback_vx = 0.0
        self.anim_timer = random.random() * 1.2

    def hit(self, damage: float, facing: int) -> None:
        self.take_damage(damage)
        if not self.alive:
            return
        self.hit_timer = 0.18
        kb = float(self.cfg.get("knockback", 140))
        self.knockback_vx = kb * facing

    def _seek_player(self, player_x: float, player_y: float, speed: float, dt: float) -> None:
        dx = player_x - self.x
        dy = player_y - self.y
        if abs(dx) > 6:
            move = speed * dt
            self.x += move if dx > 0 else -move
            self.facing = 1 if dx > 0 else -1
        if abs(dy) > 5:
            self.y += max(-speed * 0.6 * dt, min(speed * 0.6 * dt, dy))

    def update(self, dt: float, player_x: float, player_y: float) -> None:
        self.anim_timer += dt
        self.update_timers(dt)
        self.contact_cooldown = max(0.0, self.contact_cooldown - dt)
        self.special_timer = max(0.0, self.special_timer - dt)
        self.special_active = max(0.0, self.special_active - dt)

        if self.hit_timer > 0:
            self.x += self.knockback_vx * dt
            self.knockback_vx *= 0.78
            return

        base_speed = float(self.cfg["move_speed"])

        if self.enemy_type == "noise_spark":
            self._seek_player(player_x, player_y, base_speed * 1.1, dt)

        elif self.enemy_type == "trace_worm":
            if self.special_timer <= 0 and self.special_active <= 0 and abs(player_x - self.x) < 280:
                self.special_active = float(self.cfg.get("lunge_time", 0.38))
                self.special_timer = float(self.cfg.get("lunge_interval", 2.2))
            if self.special_active > 0:
                lunge_speed = float(self.cfg.get("lunge_speed", base_speed * 2.0))
                self._seek_player(player_x, player_y, lunge_speed, dt)
            else:
                self._seek_player(player_x, player_y, base_speed, dt)

        elif self.enemy_type == "spike_blob":
            if self.special_timer <= 0 and self.special_active <= 0 and abs(player_x - self.x) < 220:
                self.special_active = float(self.cfg.get("charge_time", 0.28))
                self.special_timer = float(self.cfg.get("charge_interval", 3.0))
            if self.special_active > 0:
                charge_speed = float(self.cfg.get("charge_speed", base_speed * 2.0))
                self._seek_player(player_x, player_y, charge_speed, dt)
            else:
                self._seek_player(player_x, player_y, base_speed * 0.72, dt)

    def can_contact_hit(self, player_x: float, player_y: float, player_radius: float) -> bool:
        if self.contact_cooldown > 0 or not self.alive:
            return False
        if abs(self.y - player_y) > LANE_TOLERANCE:
            return False
        reach = self.radius + player_radius - 8
        return abs(self.x - player_x) <= reach

    def apply_contact_hit_cooldown(self) -> None:
        self.contact_cooldown = float(self.cfg.get("contact_cooldown", 1.0))


def random_spawn_y(player_y: float) -> float:
    return player_y + random.choice([-92, -48, 0, 48, 92])
