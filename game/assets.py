from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import pygame

from .settings import ASSET_RUNTIME_ROOT, SCREEN_HEIGHT


@dataclass
class Animation:
    frames: list[pygame.Surface]
    fps: float = 8.0

    def frame(self, timer: float) -> pygame.Surface:
        if not self.frames:
            return _placeholder((72, 56), (200, 60, 60))
        idx = int(timer * self.fps) % len(self.frames)
        return self.frames[idx]


def _placeholder(size: tuple[int, int], color: tuple[int, int, int]) -> pygame.Surface:
    surf = pygame.Surface(size, pygame.SRCALPHA)
    surf.fill((*color, 230))
    pygame.draw.rect(surf, (15, 15, 15, 255), surf.get_rect(), width=3)
    return surf


def _load_image(path: Path, scale: float = 1.0) -> pygame.Surface:
    if not path.exists():
        return _placeholder((72, 56), (130, 130, 130))
    image = pygame.image.load(path.as_posix()).convert_alpha()
    if scale != 1.0:
        w = max(1, int(round(image.get_width() * scale)))
        h = max(1, int(round(image.get_height() * scale)))
        image = pygame.transform.scale(image, (w, h))
    return image


def _load_frames(folder: Path, scale: float = 1.0) -> list[pygame.Surface]:
    if not folder.exists() or not folder.is_dir():
        return []
    paths = sorted(p for p in folder.iterdir() if p.is_file() and p.suffix.lower() == ".png")
    return [_load_image(p, scale=scale) for p in paths]


def _anim(folder: Path, scale: float, fps: float = 8.0) -> Animation:
    frames = _load_frames(folder, scale=scale)
    if not frames:
        frames = [_placeholder((88, 62), (170, 170, 170))]
    return Animation(frames=frames, fps=fps)


def _make_player_projectile_surface() -> pygame.Surface:
    surf = pygame.Surface((36, 22), pygame.SRCALPHA)
    pygame.draw.circle(surf, (62, 170, 255, 220), (12, 11), 8)
    pygame.draw.circle(surf, (138, 224, 255, 255), (12, 11), 5)
    pygame.draw.circle(surf, (234, 250, 255, 255), (11, 10), 2)
    pygame.draw.ellipse(surf, (72, 190, 255, 145), pygame.Rect(4, 5, 26, 12), width=2)
    return surf


@dataclass
class AssetLibrary:
    player_idle: Animation
    player_attack: Animation
    player_evolved: Animation
    player_evolved_attack: Animation
    enemy_anims: dict[str, Animation]
    item_frames: dict[str, pygame.Surface]
    background: pygame.Surface
    player_projectile: pygame.Surface

    @classmethod
    def load(cls, root: Path | None = None) -> "AssetLibrary":
        root = root or ASSET_RUNTIME_ROOT

        player_idle = _anim(root / "sprites" / "character" / "enemy_snail_pack" / "snail_idle", scale=0.72, fps=6)
        # Use electric attack frames instead of guard/transform-looking frames.
        player_attack = _anim(root / "sprites" / "character" / "enemy_pack_b" / "snail_shock", scale=0.72, fps=8)
        player_evolved = _anim(root / "sprites" / "character" / "enemy_snail_pack" / "snail_blue_move", scale=0.72, fps=8)
        player_evolved_attack = _anim(
            root / "sprites" / "character" / "enemy_snail_pack" / "snail_blue_shoot", scale=0.72, fps=8
        )

        enemy_anims = {
            "noise_spark": _anim(root / "sprites" / "character" / "enemy_pack_b" / "worm_attack", scale=0.62, fps=9),
            "trace_worm": _anim(root / "sprites" / "character" / "enemy_pack_a" / "crawler_move", scale=0.62, fps=7),
            # Avoid using snail-shaped sprites for enemies to keep player silhouette unique.
            "spike_blob": _anim(root / "sprites" / "character" / "enemy_pack_a" / "bat_fly", scale=0.68, fps=6),
        }

        item_dir = root / "sprites" / "item" / "electronics_item_pack" / "pickup_items"
        item_frames = {
            p.stem: _load_image(p, scale=0.58)
            for p in sorted(item_dir.iterdir())
            if p.is_file() and p.suffix.lower() == ".png"
        } if item_dir.exists() else {}

        bg_path = root / "backgrounds" / "circuit_board" / "full.png"
        bg = _load_image(bg_path, scale=SCREEN_HEIGHT / 1536.0)
        if bg.get_height() != SCREEN_HEIGHT:
            scale = SCREEN_HEIGHT / max(1, bg.get_height())
            bg = pygame.transform.scale(bg, (int(bg.get_width() * scale), SCREEN_HEIGHT))

        return cls(
            player_idle=player_idle,
            player_attack=player_attack,
            player_evolved=player_evolved,
            player_evolved_attack=player_evolved_attack,
            enemy_anims=enemy_anims,
            item_frames=item_frames,
            background=bg,
            player_projectile=_make_player_projectile_surface(),
        )


def resolve_item_surface(item_frames: dict[str, pygame.Surface], key: str) -> pygame.Surface:
    surf = item_frames.get(key)
    if surf is not None:
        return surf
    return _placeholder((48, 48), (96, 172, 255))


def cycle_background(surface: pygame.Surface, camera_x: float, parallax: float, out_width: int) -> list[tuple[pygame.Surface, tuple[int, int]]]:
    w = surface.get_width()
    if w <= 0:
        return []
    x0 = int(-camera_x * parallax) % w
    draws: list[tuple[pygame.Surface, tuple[int, int]]] = []
    draws.append((surface, (x0 - w, 0)))
    draws.append((surface, (x0, 0)))
    if x0 + w < out_width:
        draws.append((surface, (x0 + w, 0)))
    return draws
