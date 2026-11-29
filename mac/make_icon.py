"""Draw the Live Album icon: a print-green record with one track pulled out of it as a mango wedge.

Read twice, it is a record and a cut: one slice of the show lifted out on its own.
Pure Python and numpy, no design tools.

    python3 make_icon.py out_folder      -> out_folder/LiveAlbum.iconset/*.png
"""
import os
import struct
import sys
import zlib

import numpy as np

GREEN = (0x13, 0x80, 0x3F)
MANGO = (0xFF, 0xD1, 0x00)
PAPER = (0xFA, 0xFA, 0xF7)


def _png(path, rgba):
    h, w, _ = rgba.shape
    raw = b"".join(b"\x00" + rgba[y].tobytes() for y in range(h))

    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))
    with open(path, "wb") as handle:
        handle.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def draw(size):
    scale = 4                                   # draw big, then shrink: smooth edges
    n = size * scale
    y, x = np.mgrid[0:n, 0:n].astype(np.float32) / n
    cx, cy, radius = 0.46, 0.54, 0.36
    r = np.hypot(x - cx, y - cy)
    angle = np.degrees(np.arctan2(cy - y, x - cx))      # 0 = right, 90 = up
    wedge = (angle > 8) & (angle < 82)
    disc = (r < radius) & ~wedge
    # The pulled-out track: the same wedge, moved up and right.
    shift = 0.07
    ox, oy = cx + shift, cy - shift
    r2 = np.hypot(x - ox, y - oy)
    a2 = np.degrees(np.arctan2(oy - y, x - ox))
    track = (r2 < radius) & (a2 > 14) & (a2 < 76) & (r2 > 0.07)
    hole = r < (0.05 if size >= 64 else 0.07)
    grooves = (np.abs(r - radius * 0.72) < 0.006) & disc & (size >= 128)
    rgba = np.zeros((n, n, 4), dtype=np.float32)
    rgba[disc] = (*GREEN, 255)
    rgba[grooves] = (0x1E, 0x9A, 0x50, 255)   # a lighter green groove
    rgba[hole] = (*PAPER, 255)
    rgba[track] = (*MANGO, 255)
    small = rgba.reshape(size, scale, size, scale, 4).mean(axis=(1, 3))
    alpha = small[..., 3:4] / 255.0
    colour = np.where(alpha > 0, small[..., :3] / np.maximum(alpha, 1e-6), 0)
    out = np.concatenate([colour, small[..., 3:4]], axis=-1)
    return np.clip(out + 0.5, 0, 255).astype(np.uint8)


def iconset(folder):
    target = os.path.join(folder, "LiveAlbum.iconset")
    os.makedirs(target, exist_ok=True)
    for base in (16, 32, 128, 256, 512):
        _png(os.path.join(target, f"icon_{base}x{base}.png"), draw(base))
        _png(os.path.join(target, f"icon_{base}x{base}@2x.png"), draw(base * 2))
    return target


if __name__ == "__main__":
    print(iconset(sys.argv[1] if len(sys.argv) > 1 else "."))
