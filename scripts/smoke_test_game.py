#!/usr/bin/env python3
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import pygame

from game.core.game_loop import Game
from game.settings import STAGE_LENGTH


def main() -> None:
    game = Game()

    # idle update should not crash
    for _ in range(60):
        game._tick(1 / 60)

    # force clear condition
    game.player.x = STAGE_LENGTH + 5
    game.spawner.wave_index = len(game.cfg.stage.waves)
    game.enemies.clear()
    game._tick(1 / 60)
    assert game.game_state == "win", f"expected win, got {game.game_state}"

    # reset and force lose condition
    game.reset_world()
    game.player.hp = 0
    game.player.alive = False
    game._tick(1 / 60)
    assert game.game_state == "lose", f"expected lose, got {game.game_state}"

    pygame.quit()
    print("smoke_test_game: ok")


if __name__ == "__main__":
    main()
