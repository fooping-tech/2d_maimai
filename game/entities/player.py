from __future__ import annotations

from dataclasses import dataclass

from game.combat.hitbox import AttackZone
from game.entities.base import Entity


@dataclass
class TimedBuff:
    name: str
    value: float
    remaining: float


class Player(Entity):
    def __init__(self, entity_id: int, x: float, y: float, config: dict):
        max_hp = float(config["max_hp"])
        super().__init__(entity_id=entity_id, kind="player", x=x, y=y, radius=44, hp=max_hp, max_hp=max_hp)
        self.cfg = config

        self.attack_cooldown = 0.0
        self.attack_timer = 0.0
        self.dash_cooldown = 0.0
        self.dash_timer = 0.0
        self.invuln_timer = 0.0
        self.evolution_gauge = 0
        self.evolution_timer = 0.0
        self.buff_map: dict[str, TimedBuff] = {}

        self.anim_timer = 0.0
        self.state = "idle"
        self.move_x = 0.0
        self.move_y = 0.0

    @property
    def evolved(self) -> bool:
        return self.evolution_timer > 0

    def buff_value(self, name: str, default: float) -> float:
        buff = self.buff_map.get(name)
        return buff.value if buff else default

    def add_buff(self, name: str, value: float, duration: float) -> None:
        current = self.buff_map.get(name)
        if current is None:
            self.buff_map[name] = TimedBuff(name=name, value=value, remaining=duration)
            return
        current.value = max(current.value, value)
        current.remaining = max(current.remaining, duration)

    def apply_item(self, definition: dict) -> None:
        self.evolution_gauge += int(definition.get("evo_charge", 0))
        heal = float(definition.get("heal", 0))
        if heal > 0:
            self.hp = min(self.max_hp, self.hp + heal)

        buffs = definition.get("buffs", {})
        for name, payload in buffs.items():
            self.add_buff(name=name, value=float(payload["value"]), duration=float(payload["duration"]))

    def try_evolve(self) -> bool:
        required = int(self.cfg["evolution_required"])
        if self.evolution_gauge < required:
            return False
        self.evolution_gauge -= required
        self.evolution_timer = float(self.cfg["evolution_duration"])
        self.state = "evolve"
        return True

    def take_hit(self, damage: float) -> bool:
        if self.invuln_timer > 0:
            return False
        reduction = self.buff_value("damage_reduction", 0.0)
        effective = max(1.0, damage * (1.0 - reduction))
        self.take_damage(effective)
        self.invuln_timer = float(self.cfg["invuln_after_hit"])
        self.hit_timer = 0.14
        self.state = "hit"
        return True

    def update(
        self,
        dt: float,
        stage_length: float,
        input_x: float,
        input_y: float,
        attack_pressed: bool,
        dash_pressed: bool,
        evolve_pressed: bool,
    ) -> tuple[list[AttackZone], bool]:
        self.anim_timer += dt
        self.update_timers(dt)

        self.attack_cooldown = max(0.0, self.attack_cooldown - dt)
        self.attack_timer = max(0.0, self.attack_timer - dt)
        self.dash_cooldown = max(0.0, self.dash_cooldown - dt)
        self.dash_timer = max(0.0, self.dash_timer - dt)
        self.invuln_timer = max(0.0, self.invuln_timer - dt)
        self.evolution_timer = max(0.0, self.evolution_timer - dt)

        expired = [name for name, buff in self.buff_map.items() if buff.remaining - dt <= 0]
        for buff in self.buff_map.values():
            buff.remaining -= dt
        for name in expired:
            self.buff_map.pop(name, None)

        if evolve_pressed:
            self.try_evolve()

        speed_mul = float(self.cfg["evolution_multipliers"]["speed"]) if self.evolved else 1.0
        move_speed = float(self.cfg["move_speed"]) * speed_mul
        lane_speed = float(self.cfg["lane_speed"]) * speed_mul

        zones: list[AttackZone] = []
        fire_evolved_projectile = False

        if dash_pressed and self.dash_cooldown <= 0 and self.dash_timer <= 0 and self.alive:
            self.dash_timer = float(self.cfg["dash_time"])
            self.dash_cooldown = float(self.cfg["dash_cooldown"])
            if abs(input_x) > 0.1:
                self.facing = 1 if input_x > 0 else -1

        if self.dash_timer > 0:
            dash_speed = float(self.cfg["dash_speed"]) * speed_mul
            self.x += self.facing * dash_speed * dt
            self.state = "dash"
        else:
            self.move_x = input_x * move_speed
            self.move_y = input_y * lane_speed
            self.x += self.move_x * dt
            self.y += self.move_y * dt
            if abs(input_x) > 0.1:
                self.facing = 1 if input_x > 0 else -1

        if attack_pressed and self.attack_cooldown <= 0 and self.alive:
            self.attack_cooldown = float(self.cfg["attack_cooldown"])
            self.attack_timer = float(self.cfg["attack_active_time"])
            base_damage = float(self.cfg["attack_damage"])
            damage_mul = self.buff_value("damage_mul", 1.0)
            if self.evolved:
                damage_mul *= float(self.cfg["evolution_multipliers"]["damage"])
                fire_evolved_projectile = True
            zones.append(
                AttackZone(
                    x=self.x,
                    y=self.y,
                    facing=self.facing,
                    damage=base_damage * damage_mul,
                    range_x=float(self.cfg["attack_range_x"]),
                    range_y=float(self.cfg["attack_range_y"]),
                    duration=float(self.cfg["attack_active_time"]),
                    owner="player",
                )
            )

        if self.hp <= 0:
            self.alive = False
            self.state = "down"
        elif self.hit_timer > 0:
            self.state = "hit"
        elif self.attack_timer > 0:
            self.state = "attack"
        elif self.dash_timer > 0:
            self.state = "dash"
        elif abs(input_x) > 0.1 or abs(input_y) > 0.1:
            self.state = "move"
        else:
            self.state = "idle"

        self.x = max(40.0, min(stage_length, self.x))
        self.y = max(230.0, min(610.0, self.y))
        return zones, fire_evolved_projectile
