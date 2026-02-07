from __future__ import annotations

from game.entities.player import Player


def evolution_ready(player: Player) -> bool:
    required = int(player.cfg["evolution_required"])
    return player.evolution_gauge >= required


def evolution_ratio(player: Player) -> float:
    required = max(1, int(player.cfg["evolution_required"]))
    return min(1.0, player.evolution_gauge / required)


def evolution_seconds_left(player: Player) -> float:
    return max(0.0, player.evolution_timer)
