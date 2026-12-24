"""Draws the NagaDesk icon. Run after changing it: python make_icon.py"""
import io
import struct
from pathlib import Path

from PIL import Image, ImageDraw

from theme import BG, LILAC

SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)
SCALE = 8


def draw(size):
    """A lilac mouse on a charcoal tile. Small sizes drop the key grid."""
    img = Image.new("RGBA", (256 * SCALE,) * 2, (0, 0, 0, 0))
    pen = ImageDraw.Draw(img)

    def box(x0, y0, x1, y1, radius, fill, **extra):
        pen.rounded_rectangle([v * SCALE for v in (x0, y0, x1, y1)],
                              radius=radius * SCALE, fill=fill, **extra)

    box(4, 4, 252, 252, 56, BG)
    if size >= 48:
        box(58, 22, 198, 234, 68, LILAC)
        box(124, 22, 132, 112, 0, BG)    # split between the two main buttons
        box(58, 108, 198, 116, 0, BG)    # seam above the side keys
        box(114, 42, 142, 90, 14, BG)    # wheel surround
        box(121, 49, 135, 83, 7, LILAC)  # wheel
        for row in range(3):
            for column in range(4):
                x, y = 79 + column * 25, 134 + row * 24
                box(x, y, x + 20, y + 18, 5, BG)
    else:
        box(56, 24, 200, 232, 72, LILAC)
        box(108, 48, 148, 128, 20, BG)
    return img.resize((size, size), Image.Resampling.LANCZOS)


def save(path):
    # Written by hand because Pillow's ICO writer downscales one image for every size.
    frames = []
    for size in SIZES:
        data = io.BytesIO()
        draw(size).save(data, "PNG")
        frames.append(data.getvalue())
    offset = 6 + 16 * len(frames)
    header = struct.pack("<HHH", 0, 1, len(frames))
    for size, frame in zip(SIZES, frames):
        header += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(frame), offset)
        offset += len(frame)
    Path(path).write_bytes(header + b"".join(frames))


if __name__ == "__main__":
    save(Path(__file__).resolve().parent / "nagadesk.ico")
