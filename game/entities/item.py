from __future__ import annotations

from dataclasses import dataclass


@dataclass
class ItemDrop:
    item_id: int
    item_key: str
    x: float
    y: float
    ttl: float = 16.0
    bob: float = 0.0

    @property
    def alive(self) -> bool:
        return self.ttl > 0

    def update(self, dt: float) -> None:
        self.ttl -= dt
        self.bob += dt * 3.6
