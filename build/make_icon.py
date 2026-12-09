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
    g.rounded_rectangle([32 * u, 32 * u, 992 * u, 992 * u], radius=216 * u, fill="#16181d")
    g.rounded_rectangle([332 * u, 192 * u, 692 * u, 832 * u], radius=64 * u, fill="#ffd84d")  # 9:16 reel, centred
    tri = [(408 * u, 392 * u), (408 * u, 632 * u), (616 * u, 512 * u)]  # box centred on 512, 512
    g.polygon(tri, fill="#16181d")
    return img.resize((size, size), Image.LANCZOS)


draw(1024).save(os.path.join(HERE, "icon.png"))
sizes = [16, 24, 32, 48, 64, 128, 256]
frames = [draw(n) for n in sizes]
frames[-1].save(os.path.join(HERE, "icon.ico"), sizes=[(n, n) for n in sizes], append_images=frames[:-1])
print("icon.png, icon.ico")
