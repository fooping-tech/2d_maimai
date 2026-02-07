from __future__ import annotations

import math
from pathlib import Path

import pygame

from game.audio import AudioManager
from game.assets import AssetLibrary, cycle_background, resolve_item_surface
from game.combat.hitbox import AttackZone
from game.content.stages import load_game_config
from game.entities.enemy import Enemy
from game.entities.item import ItemDrop
from game.entities.player import Player
from game.entities.projectile import Projectile
from game.settings import BG_SCROLL_FACTOR, DEBUG_DRAW_DEFAULT, FPS, PLAYER_START_X, PLAYER_START_Y, SCREEN_HEIGHT, SCREEN_WIDTH, STAGE_LENGTH, TITLE
from game.systems.item_drop import DropTable, drop_item_from_enemy
from game.systems.item_effect import ItemEffectSystem
from game.systems.spawn import SpawnSystem
from game.ui.hud import draw_hud


class Game:
    def __init__(self) -> None:
        pygame.init()
        pygame.display.set_caption(TITLE)
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        self.clock = pygame.time.Clock()

        config_root = Path(__file__).resolve().parents[1] / "content" / "config"
        self.cfg = load_game_config(config_root)
        self.assets = AssetLibrary.load()
        self.audio = AudioManager()

        self.drop_table = DropTable.from_config(self.cfg.items)
        self.item_effects = ItemEffectSystem(self.drop_table)
        self.spawner = SpawnSystem(stage=self.cfg.stage, enemy_configs=self.cfg.enemies)

        self.running = True
        self.debug_draw = DEBUG_DRAW_DEFAULT
        self.reset_world()
        self.audio.start_bgm()

    def reset_world(self) -> None:
        self.player = Player(entity_id=1, x=PLAYER_START_X, y=PLAYER_START_Y, config=self.cfg.player)
        self.enemies: list[Enemy] = []
        self.items: list[ItemDrop] = []
        self.projectiles: list[Projectile] = []
        self.attack_zones: list[AttackZone] = []

        self.next_item_id = 1
        self.next_projectile_id = 1
        self.elapsed = 0.0
        self.score = 0
        self.camera_x = 0.0
        self.game_state = "playing"
        self.message = ""
        self.message_timer = 0.0
        self.spawner.reset()

    def set_message(self, text: str, duration: float = 1.2) -> None:
        self.message = text
        self.message_timer = duration

    def run(self) -> None:
        while self.running:
            dt = self.clock.tick(FPS) / 1000.0
            self._tick(dt)
        self.audio.shutdown()
        pygame.quit()

    def _tick(self, dt: float) -> None:
        attack_pressed = False
        dash_pressed = False
        evolve_pressed = False
        restart_pressed = False

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
                return
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    self.running = False
                    return
                if event.key in (pygame.K_SPACE, pygame.K_j):
                    attack_pressed = True
                if event.key in (pygame.K_LSHIFT, pygame.K_k):
                    dash_pressed = True
                if event.key == pygame.K_e:
                    evolve_pressed = True
                if event.key == pygame.K_r:
                    restart_pressed = True
                if event.key == pygame.K_F1:
                    self.debug_draw = not self.debug_draw
                if event.key == pygame.K_m:
                    muted = self.audio.toggle_mute()
                    self.set_message("AUDIO MUTED" if muted else "AUDIO ON", duration=1.0)

        if self.game_state != "playing":
            if restart_pressed:
                self.reset_world()
                self.audio.play("restart")
                self.audio.start_bgm()
            self._render()
            return

        self.elapsed += dt
        self.message_timer = max(0.0, self.message_timer - dt)
        if self.message_timer <= 0:
            self.message = ""

        keys = pygame.key.get_pressed()
        input_x = (1.0 if keys[pygame.K_d] or keys[pygame.K_RIGHT] else 0.0) + (
            -1.0 if keys[pygame.K_a] or keys[pygame.K_LEFT] else 0.0
        )
        input_y = (1.0 if keys[pygame.K_s] or keys[pygame.K_DOWN] else 0.0) + (
            -1.0 if keys[pygame.K_w] or keys[pygame.K_UP] else 0.0
        )
        if abs(input_x) > 0 and abs(input_y) > 0:
            input_x *= 0.707
            input_y *= 0.707

        was_evolved = self.player.evolved
        was_dash = self.player.dash_timer > 0
        new_zones, fire_evolved_projectile = self.player.update(
            dt=dt,
            stage_length=STAGE_LENGTH,
            input_x=input_x,
            input_y=input_y,
            attack_pressed=attack_pressed,
            dash_pressed=dash_pressed,
            evolve_pressed=evolve_pressed,
        )
        self.attack_zones.extend(new_zones)
        if fire_evolved_projectile:
            self._spawn_evolved_projectile()
        if new_zones:
            self.audio.play("attack")
        if (not was_dash) and self.player.dash_timer > 0:
            self.audio.play("dash")
        if (not was_evolved) and self.player.evolved:
            self.audio.play("evolve")

        self.enemies.extend(self.spawner.maybe_spawn(player_x=self.player.x, player_y=self.player.y))

        for zone in self.attack_zones:
            zone.update(dt)
        self.attack_zones = [z for z in self.attack_zones if not z.expired]

        for enemy in self.enemies:
            enemy.update(dt, self.player.x, self.player.y)

        hit_enemy = self._resolve_player_attacks()
        hit_enemy = self._update_projectiles(dt) or hit_enemy
        if hit_enemy:
            self.audio.play("hit_enemy")
        self._resolve_enemy_contacts()
        dead_count = self._resolve_enemy_deaths()
        if dead_count > 0:
            self.audio.play("enemy_down")
        self._update_items(dt)

        self.camera_x = max(0.0, min(STAGE_LENGTH - SCREEN_WIDTH, self.player.x - 280.0))

        if not self.player.alive:
            self.game_state = "lose"
            self.set_message("DOWN - PRESS R TO RETRY", duration=9999)
            self.audio.play("lose")
        elif self.player.x >= STAGE_LENGTH and self.spawner.finished and not self.enemies:
            self.game_state = "win"
            self.set_message("STAGE CLEAR - PRESS R TO RESTART", duration=9999)
            self.audio.play("win")

        self._render()

    def _resolve_player_attacks(self) -> bool:
        hit_any = False
        for zone in self.attack_zones:
            for enemy in self.enemies:
                if not enemy.alive:
                    continue
                if zone.can_hit(enemy.entity_id, enemy.x, enemy.y, enemy.radius):
                    zone.mark_hit(enemy.entity_id)
                    enemy.hit(zone.damage, self.player.facing)
                    hit_any = True
        return hit_any

    def _spawn_evolved_projectile(self) -> None:
        direction = 1 if self.player.facing >= 0 else -1
        dmg_mul = self.player.buff_value("damage_mul", 1.0)
        dmg_mul *= float(self.player.cfg["evolution_multipliers"]["damage"])
        projectile_damage = float(self.player.cfg["attack_damage"]) * 0.85 * dmg_mul
        self.projectiles.append(
            Projectile(
                projectile_id=self.next_projectile_id,
                x=self.player.x + direction * 56,
                y=self.player.y - 18,
                vx=direction * 560.0,
                vy=0.0,
                damage=projectile_damage,
                radius=16.0,
                ttl=1.0,
            )
        )
        self.next_projectile_id += 1

    def _update_projectiles(self, dt: float) -> bool:
        hit_any = False
        kept: list[Projectile] = []
        for projectile in self.projectiles:
            projectile.update(dt)
            if not projectile.alive:
                continue
            if projectile.x < -60 or projectile.x > STAGE_LENGTH + 60:
                continue

            consumed = False
            for enemy in self.enemies:
                if not enemy.alive:
                    continue
                dx = abs(projectile.x - enemy.x)
                dy = abs(projectile.y - enemy.y)
                if dx <= (enemy.radius + projectile.radius) and dy <= 56:
                    facing = 1 if projectile.vx >= 0 else -1
                    enemy.hit(projectile.damage, facing)
                    hit_any = True
                    consumed = True
                    break
            if not consumed:
                kept.append(projectile)
        self.projectiles = kept
        return hit_any

    def _resolve_enemy_contacts(self) -> None:
        for enemy in self.enemies:
            if not enemy.alive:
                continue
            if enemy.can_contact_hit(self.player.x, self.player.y, self.player.radius):
                if self.player.take_hit(float(enemy.cfg["contact_damage"])):
                    self.set_message(f"HIT -{int(enemy.cfg['contact_damage'])}", duration=0.5)
                    self.audio.play("hit_player")
                enemy.apply_contact_hit_cooldown()

    def _resolve_enemy_deaths(self) -> int:
        survivors: list[Enemy] = []
        down_count = 0
        for enemy in self.enemies:
            if enemy.alive:
                survivors.append(enemy)
                continue
            down_count += 1

            self.score += int(enemy.cfg.get("score", 100))
            dropped = drop_item_from_enemy(
                next_item_id=self.next_item_id,
                enemy_x=enemy.x,
                enemy_y=enemy.y,
                enemy_cfg=enemy.cfg,
                table=self.drop_table,
            )
            if dropped is not None:
                self.next_item_id += 1
                self.items.append(dropped)
        self.enemies = survivors
        return down_count

    def _update_items(self, dt: float) -> None:
        pickup_mul = self.player.buff_value("pickup_radius_mul", 1.0)
        pickup_r = 70.0 * pickup_mul

        kept: list[ItemDrop] = []
        for item in self.items:
            item.update(dt)
            if not item.alive:
                continue

            dx = self.player.x - item.x
            dy = self.player.y - item.y
            dist = math.hypot(dx, dy)
            if dist < pickup_r:
                if dist > 0.001:
                    pull = min(520.0 * dt, dist)
                    item.x += dx / dist * pull
                    item.y += dy / dist * pull

            if math.hypot(self.player.x - item.x, self.player.y - item.y) < 34:
                msg = self.item_effects.apply(self.player, item.item_key)
                self.set_message(msg)
                self.audio.play("pickup")
                continue

            kept.append(item)
        self.items = kept

    def _draw_entity(self, image: pygame.Surface, world_x: float, world_y: float, facing: int = 1) -> None:
        if facing < 0:
            image = pygame.transform.flip(image, True, False)
        sx = int(world_x - self.camera_x - image.get_width() // 2)
        sy = int(world_y - image.get_height() + 8)
        self.screen.blit(image, (sx, sy))

    def _player_image(self) -> pygame.Surface:
        if self.player.evolved:
            if self.player.attack_timer > 0:
                return self.assets.player_evolved_attack.frame(self.player.anim_timer)
            return self.assets.player_evolved.frame(self.player.anim_timer)
        if self.player.attack_timer > 0:
            return self.assets.player_attack.frame(self.player.anim_timer)
        return self.assets.player_idle.frame(self.player.anim_timer)

    def _render(self) -> None:
        self.screen.fill((10, 16, 22))

        for surf, pos in cycle_background(self.assets.background, self.camera_x, BG_SCROLL_FACTOR, SCREEN_WIDTH):
            self.screen.blit(surf, pos)

        finish_x = int(STAGE_LENGTH - self.camera_x)
        if -40 <= finish_x <= SCREEN_WIDTH + 40:
            pygame.draw.line(self.screen, (255, 214, 92), (finish_x, 220), (finish_x, 620), width=6)
            pygame.draw.line(self.screen, (255, 214, 92), (finish_x + 26, 220), (finish_x + 26, 620), width=6)

        for y in (300, 360, 420, 480, 540):
            pygame.draw.line(self.screen, (42, 58, 66), (0, y + 6), (SCREEN_WIDTH, y + 6), width=1)

        drawables: list[tuple[float, str, object]] = []
        drawables.extend((item.y, "item", item) for item in self.items)
        drawables.extend((proj.y, "projectile", proj) for proj in self.projectiles)
        drawables.extend((enemy.y, "enemy", enemy) for enemy in self.enemies)
        drawables.append((self.player.y, "player", self.player))
        drawables.sort(key=lambda it: it[0])

        for _, typ, obj in drawables:
            if typ == "item":
                item = obj
                image = resolve_item_surface(self.assets.item_frames, item.item_key)
                bob = math.sin(item.bob) * 4.0
                self._draw_entity(image, item.x, item.y + bob)
            elif typ == "projectile":
                projectile = obj
                image = self.assets.player_projectile
                facing = 1 if projectile.vx >= 0 else -1
                self._draw_entity(image, projectile.x, projectile.y, facing=facing)
            elif typ == "enemy":
                enemy = obj
                image = self.assets.enemy_anims.get(enemy.enemy_type)
                frame = image.frame(enemy.anim_timer) if image else pygame.Surface((64, 48), pygame.SRCALPHA)
                self._draw_entity(frame, enemy.x, enemy.y, facing=enemy.facing)
            else:
                image = self._player_image()
                self._draw_entity(image, self.player.x, self.player.y, facing=self.player.facing)

        if self.debug_draw:
            for enemy in self.enemies:
                r = enemy.body_rect()
                rr = pygame.Rect(r.x - int(self.camera_x), r.y, r.w, r.h)
                pygame.draw.rect(self.screen, (255, 80, 80), rr, width=1)
            pr = self.player.body_rect()
            pr = pygame.Rect(pr.x - int(self.camera_x), pr.y, pr.w, pr.h)
            pygame.draw.rect(self.screen, (80, 255, 120), pr, width=1)
            for zone in self.attack_zones:
                rect = zone.rect()
                rect = pygame.Rect(rect.x - int(self.camera_x), rect.y, rect.w, rect.h)
                pygame.draw.rect(self.screen, (245, 196, 60), rect, width=2)
            for projectile in self.projectiles:
                px = int(projectile.x - self.camera_x)
                py = int(projectile.y)
                pygame.draw.circle(self.screen, (120, 220, 255), (px, py), int(projectile.radius), width=1)

        stage_progress = min(1.0, self.player.x / STAGE_LENGTH)
        draw_hud(
            self.screen,
            self.player,
            elapsed=self.elapsed,
            score=self.score,
            stage_progress=stage_progress,
            message=self.message,
        )

        if self.game_state != "playing":
            overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
            overlay.fill((10, 10, 10, 150))
            self.screen.blit(overlay, (0, 0))

            font = pygame.font.SysFont("consolas", 48)
            sub = pygame.font.SysFont("consolas", 28)
            title = "STAGE CLEAR" if self.game_state == "win" else "SYSTEM FAILURE"
            txt = font.render(title, True, (255, 240, 140))
            tip = sub.render("Press R to Restart / ESC to Exit", True, (230, 230, 230))
            self.screen.blit(txt, (SCREEN_WIDTH // 2 - txt.get_width() // 2, 290))
            self.screen.blit(tip, (SCREEN_WIDTH // 2 - tip.get_width() // 2, 350))

        pygame.display.flip()


def run_game() -> None:
    Game().run()
