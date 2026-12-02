"""Draws build/icon.png (1024) and build/icon.ico (16-256) from the same geometry as icon.svg, pixel-snapped per size."""
import os
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))


def draw(size):
    k = 4  # supersample, then shrink: smooth corners, crisp bars
    s = size * k
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    g = ImageDraw.Draw(img)
    u = s / 1024
    g.rounded_rectangle([32 * u, 32 * u, 992 * u, 992 * u], radius=232 * u, fill="#16181d")
    bw = max(2 * k, round(140 * size / 1024) * k)  # bars stay at least 2 px wide at 16 px
    for x in (300, 584):
        x0 = round(x * size / 1024) * k
        g.rounded_rectangle([x0, 212 * u, x0 + bw, 812 * u], radius=min(22 * u, bw / 3), fill="#ffd84d")
    return img.resize((size, size), Image.LANCZOS)


draw(1024).save(os.path.join(HERE, "icon.png"))
sizes = [16, 24, 32, 48, 64, 128, 256]
frames = [draw(n) for n in sizes]
frames[-1].save(os.path.join(HERE, "icon.ico"), sizes=[(n, n) for n in sizes], append_images=frames[:-1])
print("icon.png, icon.ico")
