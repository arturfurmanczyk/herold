# /// script
# requires-python = ">=3.11"
# dependencies = ["pillow"]
# ///
"""Draws the plugin icon: a herald's trumpet with a banner. Own drawing, no third-party artwork.

    uv run --script assets/icon.py
"""

from pathlib import Path

from PIL import Image, ImageDraw

SIZE = 1024
SCALE = 4  # drawn large, then reduced, for smooth edges
NAVY, GOLD, RED = (27, 36, 64), (242, 190, 66), (196, 62, 62)
OUT = Path(__file__).resolve().parent.parent / "plugins" / "herold" / ".claude-plugin" / "icon.png"

image = Image.new("RGB", (SIZE * SCALE, SIZE * SCALE), NAVY)
draw = ImageDraw.Draw(image)


def points(*pairs):
    return [(x * SCALE, y * SCALE) for x, y in pairs]


def box(x0, y0, x1, y1):
    return [x0 * SCALE, y0 * SCALE, x1 * SCALE, y1 * SCALE]


# banner hanging from the tube, with a swallowtail
draw.polygon(points((250, 390), (610, 390), (610, 830), (430, 720), (250, 830)), fill=RED)
# mouthpiece
draw.rounded_rectangle(box(90, 306, 150, 434), radius=24 * SCALE, fill=GOLD)
# tube
draw.rounded_rectangle(box(120, 336, 700, 404), radius=34 * SCALE, fill=GOLD)
# bell
draw.polygon(points((600, 336), (700, 322), (790, 280), (880, 170), (880, 570), (790, 460), (700, 418), (600, 404)),
             fill=GOLD)
draw.rounded_rectangle(box(852, 150, 934, 590), radius=41 * SCALE, fill=GOLD)

image.resize((SIZE, SIZE), Image.LANCZOS).save(OUT, optimize=True)
print(OUT)
