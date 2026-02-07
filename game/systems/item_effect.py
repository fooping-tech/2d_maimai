from __future__ import annotations

from game.entities.player import Player
from game.systems.item_drop import DropTable


class ItemEffectSystem:
    def __init__(self, table: DropTable):
        self.table = table

    def apply(self, player: Player, item_key: str) -> str:
        definition = self.table.definitions.get(item_key)
        if not definition:
            return f"{item_key}: no effect"
        player.apply_item(definition)
        evo = int(definition.get("evo_charge", 0))
        heal = int(definition.get("heal", 0))
        msg = f"{item_key} +evo {evo}"
        if heal > 0:
            msg += f", +hp {heal}"
        return msg
