from __future__ import annotations

import math
import random
from array import array

import pygame

SAMPLE_RATE = 44100


class AudioManager:
    def __init__(self) -> None:
        self.enabled = False
        self.muted = False
        self.master_volume = 0.5
        self.bgm_volume = 0.20
        self.sfx_volume = 0.65
        self.sfx: dict[str, pygame.mixer.Sound] = {}
        self._bgm_channel: pygame.mixer.Channel | None = None
        self._sfx_channel: pygame.mixer.Channel | None = None

        try:
            if pygame.mixer.get_init() is None:
                pygame.mixer.init(frequency=SAMPLE_RATE, size=-16, channels=2, buffer=512)
            self._bgm_channel = pygame.mixer.Channel(0)
            self._sfx_channel = pygame.mixer.Channel(1)
            self.enabled = True
        except pygame.error:
            self.enabled = False
            return

        self._build_bank()
        self._apply_volume()

    def _apply_volume(self) -> None:
        if not self.enabled:
            return
        m = 0.0 if self.muted else self.master_volume
        if self._bgm_channel is not None:
            self._bgm_channel.set_volume(self.bgm_volume * m)
        if self._sfx_channel is not None:
            self._sfx_channel.set_volume(self.sfx_volume * m)

    def toggle_mute(self) -> bool:
        self.muted = not self.muted
        self._apply_volume()
        return self.muted

    def start_bgm(self) -> None:
        if not self.enabled or self._bgm_channel is None:
            return
        bgm = self.sfx.get("bgm_loop")
        if bgm is None:
            return
        if not self._bgm_channel.get_busy():
            self._bgm_channel.play(bgm, loops=-1)

    def stop_bgm(self) -> None:
        if not self.enabled or self._bgm_channel is None:
            return
        self._bgm_channel.stop()

    def play(self, name: str) -> None:
        if not self.enabled or self.muted:
            return
        snd = self.sfx.get(name)
        if snd is None:
            return
        if self._sfx_channel is not None:
            self._sfx_channel.play(snd)
        else:
            snd.play()

    def shutdown(self) -> None:
        if not self.enabled:
            return
        pygame.mixer.stop()

    def _tone(
        self,
        freq: float,
        duration: float,
        volume: float,
        wave: str = "square",
        attack: float = 0.01,
        release: float = 0.03,
        vibrato_hz: float = 0.0,
        vibrato_depth: float = 0.0,
    ) -> array:
        length = max(1, int(SAMPLE_RATE * duration))
        attack_n = max(1, int(SAMPLE_RATE * attack))
        release_n = max(1, int(SAMPLE_RATE * release))

        pcm = array("h")
        for i in range(length):
            t = i / SAMPLE_RATE
            f = freq
            if vibrato_hz > 0 and vibrato_depth > 0:
                f = freq * (1.0 + math.sin(2 * math.pi * vibrato_hz * t) * vibrato_depth)

            phase = 2 * math.pi * f * t
            if wave == "square":
                value = 1.0 if math.sin(phase) >= 0 else -1.0
            elif wave == "triangle":
                value = (2 / math.pi) * math.asin(math.sin(phase))
            elif wave == "noise":
                value = random.uniform(-1.0, 1.0)
            else:
                value = math.sin(phase)

            env = 1.0
            if i < attack_n:
                env = i / attack_n
            elif i > length - release_n:
                env = max(0.0, (length - i) / release_n)

            sample = int(max(-1.0, min(1.0, value * env * volume)) * 32767)
            pcm.append(sample)
            pcm.append(sample)
        return pcm

    def _sequence(self, notes: list[tuple[float, float, str]], volume: float) -> pygame.mixer.Sound:
        pcm = array("h")
        for freq, dur, wave in notes:
            if freq <= 0:
                silence = array("h", [0] * int(SAMPLE_RATE * dur) * 2)
                pcm.extend(silence)
                continue
            pcm.extend(self._tone(freq=freq, duration=dur, volume=volume, wave=wave))
        return pygame.mixer.Sound(buffer=pcm.tobytes())

    def _chord(self, freqs: list[float], duration: float, volume: float, wave: str = "triangle") -> array:
        if not freqs:
            return array("h", [0] * int(SAMPLE_RATE * duration) * 2)
        length = max(1, int(SAMPLE_RATE * duration))
        attack_n = max(1, int(SAMPLE_RATE * 0.01))
        release_n = max(1, int(SAMPLE_RATE * 0.04))

        pcm = array("h")
        for i in range(length):
            t = i / SAMPLE_RATE
            mixed = 0.0
            for f in freqs:
                phase = 2 * math.pi * f * t
                if wave == "square":
                    value = 1.0 if math.sin(phase) >= 0 else -1.0
                elif wave == "triangle":
                    value = (2 / math.pi) * math.asin(math.sin(phase))
                else:
                    value = math.sin(phase)
                mixed += value
            mixed /= len(freqs)

            env = 1.0
            if i < attack_n:
                env = i / attack_n
            elif i > length - release_n:
                env = max(0.0, (length - i) / release_n)

            sample = int(max(-1.0, min(1.0, mixed * env * volume)) * 32767)
            pcm.append(sample)
            pcm.append(sample)
        return pcm

    def _chord_sequence(self, chords: list[tuple[list[float], float, str]], volume: float) -> pygame.mixer.Sound:
        pcm = array("h")
        for freqs, dur, wave in chords:
            if not freqs:
                pcm.extend(array("h", [0] * int(SAMPLE_RATE * dur) * 2))
                continue
            pcm.extend(self._chord(freqs=freqs, duration=dur, volume=volume, wave=wave))
        return pygame.mixer.Sound(buffer=pcm.tobytes())

    def _build_bank(self) -> None:
        self.sfx["bgm_loop"] = self._chord_sequence(
            chords=[
                ([196.00, 246.94, 293.66], 0.36, "triangle"),  # G
                ([220.00, 261.63, 329.63], 0.36, "triangle"),  # A minor
                ([246.94, 293.66, 369.99], 0.36, "triangle"),  # B diminished flavor
                ([196.00, 246.94, 293.66], 0.30, "triangle"),  # G
                ([174.61, 220.00, 261.63], 0.36, "triangle"),  # F
                ([196.00, 246.94, 293.66], 0.36, "triangle"),  # G
                ([146.83, 220.00, 293.66], 0.36, "triangle"),  # D sus
                ([], 0.12, "triangle"),
            ],
            volume=0.14,
        )

        self.sfx["attack"] = pygame.mixer.Sound(
            buffer=self._tone(freq=640, duration=0.08, volume=0.52, wave="square", release=0.05).tobytes()
        )
        self.sfx["dash"] = pygame.mixer.Sound(
            buffer=self._tone(freq=380, duration=0.1, volume=0.46, wave="triangle", release=0.06).tobytes()
        )
        self.sfx["hit_enemy"] = pygame.mixer.Sound(
            buffer=self._tone(freq=180, duration=0.07, volume=0.42, wave="square", release=0.05).tobytes()
        )
        self.sfx["hit_player"] = pygame.mixer.Sound(
            buffer=self._tone(freq=120, duration=0.11, volume=0.5, wave="noise", release=0.08).tobytes()
        )
        self.sfx["enemy_down"] = pygame.mixer.Sound(
            buffer=self._tone(freq=110, duration=0.16, volume=0.45, wave="triangle", release=0.12).tobytes()
        )
        self.sfx["pickup"] = pygame.mixer.Sound(
            buffer=self._tone(freq=880, duration=0.1, volume=0.40, wave="triangle", release=0.08).tobytes()
        )
        self.sfx["evolve"] = self._sequence(
            notes=[(392.0, 0.1, "square"), (523.25, 0.1, "square"), (659.25, 0.14, "square")],
            volume=0.38,
        )
        self.sfx["win"] = self._sequence(
            notes=[(523.25, 0.14, "triangle"), (659.25, 0.14, "triangle"), (783.99, 0.24, "triangle")],
            volume=0.38,
        )
        self.sfx["lose"] = self._sequence(
            notes=[(220.0, 0.16, "square"), (174.61, 0.2, "square"), (130.81, 0.26, "square")],
            volume=0.36,
        )
        self.sfx["restart"] = pygame.mixer.Sound(
            buffer=self._tone(freq=720, duration=0.09, volume=0.34, wave="triangle", release=0.06).tobytes()
        )
