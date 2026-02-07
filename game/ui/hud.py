from __future__ import annotations

import pygame

from game.entities.player import Player
from game.settings import SCREEN_WIDTH
from game.systems.evolution import evolution_ratio, evolution_ready, evolution_seconds_left


def _bar(surface: pygame.Surface, rect: pygame.Rect, ratio: float, fg: tuple[int, int, int], label: str, font: pygame.font.Font) -> None:
    pygame.draw.rect(surface, (24, 26, 28), rect, border_radius=6)
    fill = rect.copy()
    fill.width = int(rect.width * max(0.0, min(1.0, ratio)))
    pygame.draw.rect(surface, fg, fill, border_radius=6)
    pygame.draw.rect(surface, (210, 210, 210), rect, width=2, border_radius=6)
    txt = font.render(label, True, (245, 245, 245))
    surface.blit(txt, (rect.x + 8, rect.y + 6))


def draw_hud(
    surface: pygame.Surface,
    player: Player,
    elapsed: float,
    score: int,
    stage_progress: float,
    message: str,
) -> None:
    font = pygame.font.SysFont("consolas", 22)
    small = pygame.font.SysFont("consolas", 18)

    hp_ratio = player.hp / max(1.0, player.max_hp)
    _bar(surface, pygame.Rect(24, 18, 340, 30), hp_ratio, (204, 56, 56), f"HP {int(player.hp)}/{int(player.max_hp)}", small)

    evo_ratio = evolution_ratio(player)
    evo_label = "EVOLUTION READY (E)" if evolution_ready(player) else f"EVOLUTION {player.evolution_gauge}/{player.cfg['evolution_required']}"
    _bar(surface, pygame.Rect(24, 56, 420, 28), evo_ratio, (66, 162, 255), str(evo_label), small)

    if player.evolved:
        secs = evolution_seconds_left(player)
        evo_txt = font.render(f"ALUMINUM MODE {secs:04.1f}s", True, (255, 220, 86))
        surface.blit(evo_txt, (470, 20))

    t_txt = small.render(f"TIME {elapsed:05.1f}", True, (240, 240, 240))
    s_txt = small.render(f"SCORE {score}", True, (240, 240, 240))
    surface.blit(t_txt, (SCREEN_WIDTH - 210, 20))
    surface.blit(s_txt, (SCREEN_WIDTH - 210, 44))

    prog = max(0.0, min(1.0, stage_progress))
    _bar(surface, pygame.Rect(24, 96, 520, 20), prog, (85, 214, 120), "STAGE", pygame.font.SysFont("consolas", 14))

    buff_lines = []
    for name, buff in sorted(player.buff_map.items()):
        buff_lines.append(f"{name}: {buff.remaining:0.1f}s")
    for i, line in enumerate(buff_lines[:4]):
        txt = small.render(line, True, (174, 226, 255))
        surface.blit(txt, (24, 126 + i * 20))

    if message:
        msg_txt = font.render(message, True, (255, 244, 150))
        surface.blit(msg_txt, (24, 640))
