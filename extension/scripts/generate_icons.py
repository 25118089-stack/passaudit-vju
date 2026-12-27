"""Generate small, dependency-free PNG icons for the Manifest V3 extension."""
from __future__ import annotations

import struct
import zlib
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "public" / "icons"


def chunk(kind: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)


def inside_polygon(x: float, y: float, points: list[tuple[float, float]]) -> bool:
    result = False
    j = len(points) - 1
    for i, (xi, yi) in enumerate(points):
        xj, yj = points[j]
        if ((yi > y) != (yj > y)) and x < (xj - xi) * (y - yi) / ((yj - yi) or 1e-10) + xi:
            result = not result
        j = i
    return result


def make_icon(size: int) -> bytes:
    shield = [(0.5, 0.08), (0.86, 0.2), (0.82, 0.57), (0.68, 0.79), (0.5, 0.92), (0.32, 0.79), (0.18, 0.57), (0.14, 0.2)]
    pixels = bytearray()
    for y in range(size):
        pixels.append(0)
        for x in range(size):
            nx, ny = (x + 0.5) / size, (y + 0.5) / size
            if inside_polygon(nx, ny, shield):
                color = (31, 102, 194, 255)
                # White checkmark, with a stroke scaled to the icon size.
                scale = size
                segments = [((0.3, 0.5), (0.44, 0.64)), ((0.44, 0.64), (0.72, 0.35))]
                for (ax, ay), (bx, by) in segments:
                    px, py = nx - ax, ny - ay
                    vx, vy = bx - ax, by - ay
                    t = max(0.0, min(1.0, (px * vx + py * vy) / (vx * vx + vy * vy)))
                    if ((px - t * vx) ** 2 + (py - t * vy) ** 2) ** 0.5 < 2.2 / scale:
                        color = (255, 255, 255, 255)
            else:
                color = (0, 0, 0, 0)
            pixels.extend(color)
    raw = b"\x89PNG\r\n\x1a\n"
    raw += chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
    raw += chunk(b"IDAT", zlib.compress(bytes(pixels), 9))
    raw += chunk(b"IEND", b"")
    return raw


OUT.mkdir(parents=True, exist_ok=True)
for dimension in (16, 32, 48, 128):
    (OUT / f"icon{dimension}.png").write_bytes(make_icon(dimension))
