"""Scrolling waveform. Each PCM block becomes one video frame."""
import math
from functools import lru_cache
from array import array
from collections import deque


def levels(stream, fps, gain_db):
    # FFmpeg resamples to 480 samples per video frame.
    level = 0.0
    while block := stream.read(480 * 2):
        samples = array("h", block)
        rms = math.sqrt(sum(x * x for x in samples) / len(samples)) / 32768
        db = 20 * math.log10(max(rms, 1e-8)) + gain_db
        target = min(1.0, max(0.0, (db + 52) / 42)) ** 1.6
        tau = 0.018 if target > level else 0.075
        level += (target - level) * (1 - math.exp(-1 / (fps * tau)))
        yield level


class Bars:
    def __init__(self, width, height, config):
        self.count = config["bars"]
        self.pitch = int(width * config["width"] / self.count)
        self.width = self.pitch * self.count
        self.height = int(height * config["height"]) // 2 * 2
        if self.pitch < 3 or self.height < 6:
            raise ValueError("Za mało miejsca na słupki. Zwiększ rozmiar lub zmniejsz ich liczbę.")
        self.radius = min(self.pitch * 0.24, self.height / 5)
        self.rgb = bytes.fromhex(config["color"][1:])
        self.cached_tile = lru_cache(maxsize=128)(self.tile)

    def tile(self, length):
        # Store columns consecutively. FFmpeg rotates the strip into place.
        pixels = bytearray()
        half = self.height / 2
        stem = length * (half - self.radius) / half
        for x in range(self.pitch):
            dx = x + 0.5 - self.pitch / 2
            for y in range(self.height):
                dy = max(0, abs(y + 0.5 - half) - stem)
                coverage = self.radius + 0.5 - math.hypot(dx, dy)
                pixels.extend(self.rgb)
                pixels.append(round(255 * min(1, max(0, coverage))))
        return bytes(pixels)

    def frames(self, values):
        # Look ahead by half the strip so the centre follows the current sound.
        values = iter(values)
        mid = self.count // 2
        window = deque([0] * mid, maxlen=self.count)
        window.extend(next(values, None) for _ in range(self.count - mid))
        while window[mid] is not None:
            yield b"".join(self.cached_tile(round((v or 0) * self.height / 2)) for v in window)
            window.append(next(values, None))
