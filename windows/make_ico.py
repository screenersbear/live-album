"""Make windows/live-album.ico from the Mac icon's drawing (mac/make_icon.py): the same record and mango wedge.
A Windows icon file can hold PNG pictures, one per size.

    python3 windows/make_ico.py      -> windows/live-album.ico
"""
import os
import struct
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "mac"))
import make_icon  # noqa: E402

SIZES = (16, 24, 32, 48, 64, 128, 256)


def ico(path=HERE / "live-album.ico"):
    pictures = []
    with tempfile.TemporaryDirectory() as folder:
        for size in SIZES:
            png = os.path.join(folder, f"{size}.png")
            make_icon._png(png, make_icon.draw(size))
            pictures.append((size, Path(png).read_bytes()))
    head = struct.pack("<HHH", 0, 1, len(pictures))
    offset = 6 + 16 * len(pictures)
    entries, data = b"", b""
    for size, png in pictures:
        entries += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(png), offset + len(data))
        data += png
    Path(path).write_bytes(head + entries + data)
    return path


if __name__ == "__main__":
    print(ico())
