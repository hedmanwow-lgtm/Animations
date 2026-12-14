"""Generate the GS logo as a white-on-transparent PNG mask.

The colour is applied in the Blender material, so the same mask serves
the white hoodie logo and the black T-shirt/shirt logo.

The logo: an open "G" and an "S" whose lower tail sweeps back left
through the G and forms the G's crossbar. Constant stroke, flat ends.

    python tools/make_logo.py assets/gs_logo.png
"""
import math
import sys

from PIL import Image, ImageDraw

STROKE = 60          # stroke width in design units
SCALE = 3            # output pixels per design unit
BOX = (20, 20, 720, 440)  # design-space crop (x0, y0, x1, y1)


def ellipse_arc(cx, cy, rx, ry, a0, a1, n=120):
    pts = []
    for i in range(n + 1):
        a = math.radians(a0 + (a1 - a0) * i / n)
        pts.append((cx + rx * math.cos(a), cy - ry * math.sin(a)))
    return pts


def catmull(points, n=24):
    out = []
    p = [points[0]] + points + [points[-1]]
    for i in range(1, len(p) - 2):
        p0, p1, p2, p3 = p[i - 1], p[i], p[i + 1], p[i + 2]
        for k in range(n):
            t = k / n
            t2, t3 = t * t, t * t * t
            out.append(tuple(
                0.5 * (2 * p1[j] + (-p0[j] + p2[j]) * t
                       + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t2
                       + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t3)
                for j in range(2)))
    out.append(points[-1])
    return out


def stroke_polygon(pts, width):
    """Offset a centre line into a closed polygon with flat (butt) ends."""
    h = width / 2
    left, right = [], []
    for i, (x, y) in enumerate(pts):
        a = pts[max(i - 1, 0)]
        b = pts[min(i + 1, len(pts) - 1)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        ln = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / ln, dx / ln
        left.append((x + nx * h, y + ny * h))
        right.append((x - nx * h, y - ny * h))
    return left + right[::-1]


def dedupe(pts, eps=0.5):
    out = [pts[0]]
    for p in pts[1:]:
        if math.hypot(p[0] - out[-1][0], p[1] - out[-1][1]) > eps:
            out.append(p)
    return out


def logo_paths():
    # G: open oval from the upper-right end, round the left, to lower right.
    g = ellipse_arc(215, 225, 140, 145, 27, 320)

    # S: top bowl (counter-clockwise), lower bowl (clockwise), then the
    # tail sweeps up-left through the G and ends as its crossbar.
    top = ellipse_arc(546, 153, 105, 72, -5, 270)
    low = ellipse_arc(546, 302, 113, 77, 90, -118)
    tail = catmull([low[-1], (452, 330), (418, 268), (365, 240), (295, 250), (232, 287)])
    s = dedupe(top + low[1:] + tail[1:])
    return [g, s]


def main(path):
    x0, y0, x1, y1 = BOX
    w, h = (x1 - x0) * SCALE, (y1 - y0) * SCALE
    ss = 2
    mask = Image.new("L", (w * ss, h * ss), 0)
    d = ImageDraw.Draw(mask)
    for line in logo_paths():
        poly = stroke_polygon(line, STROKE)
        d.polygon([((x - x0) * SCALE * ss, (y - y0) * SCALE * ss) for x, y in poly], fill=255)
    mask = mask.resize((w, h), Image.LANCZOS)
    out = Image.new("RGBA", (w, h), (255, 255, 255, 0))
    out.putalpha(mask)
    out.save(path)
    print("wrote", path, out.size)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "assets/gs_logo.png")
