#!/usr/bin/env python3
"""Night Shift Operator - retro-futuristic mission patch.

Stdlib-only renderer: a small scanline / distance-field rasterizer
plus a hand-rolled PNG encoder (zlib + struct). No third-party
imports, no external fonts or files, no network. Writes
$MAKEFUN_OUTPUT_DIR/entry.png (default /output), 1024x1024.
"""
import math
import os
import struct
import zlib

W = H = 1024
CX = CY = 512.0

BG = (238, 226, 196)
NAVY = (16, 36, 62)
FIELD = (23, 52, 84)
CREAM = (244, 233, 208)
SCREEN = (10, 24, 42)
AMBER = (242, 168, 29)
CORAL = (228, 87, 46)
TEAL = (29, 120, 116)
MINT = (127, 200, 188)

buf = bytearray(bytes(BG) * (W * H))


def blend(x, y, color, cov):
    if cov <= 0.0 or x < 0 or x >= W or y < 0 or y >= H:
        return
    i = (y * W + x) * 3
    if cov >= 1.0:
        buf[i:i + 3] = bytes(color)
    else:
        inv = 1.0 - cov
        buf[i] = int(buf[i] * inv + color[0] * cov + 0.5)
        buf[i + 1] = int(buf[i + 1] * inv + color[1] * cov + 0.5)
        buf[i + 2] = int(buf[i + 2] * inv + color[2] * cov + 0.5)


def span(y, x0f, x1f, color):
    """Fill horizontal span [x0f, x1f] on row y with edge AA."""
    if y < 0 or y >= H or x1f <= 0 or x0f >= W:
        return
    x0 = max(0, int(math.floor(x0f)))
    x1 = min(W - 1, int(math.ceil(x1f)) - 1)
    if x1 < x0:
        return
    # interior (fully covered) via slice assignment
    ix0 = max(x0, int(math.ceil(x0f - 0.5)))
    ix1 = min(x1, int(math.floor(x1f - 0.5)))
    if ix1 >= ix0:
        i = (y * W + ix0) * 3
        buf[i:i + (ix1 - ix0 + 1) * 3] = bytes(color) * (ix1 - ix0 + 1)
    for x in range(x0, x1 + 1):
        if ix0 <= x <= ix1:
            continue
        cov = min(x + 0.5, x1f) - max(x - 0.5, x0f)
        blend(x, y, color, max(0.0, min(1.0, cov + 0.5)) if cov > 0 else 0.0)


def circle(cx, cy, r, color, cut=None):
    """Filled circle; optional cut=(cx,cy,r) subtracted (crescent)."""
    y0 = max(0, int(cy - r - 1))
    y1 = min(H - 1, int(cy + r + 1))
    for y in range(y0, y1 + 1):
        dy = y + 0.5 - cy
        if abs(dy) >= r:
            continue
        dx = math.sqrt(r * r - dy * dy)
        a, b = cx - dx, cx + dx
        if cut is not None:
            ccx, ccy, cr = cut
            cdy = y + 0.5 - ccy
            if abs(cdy) < cr:
                cdx = math.sqrt(cr * cr - cdy * cdy)
                ca, cb = ccx - cdx, ccx + cdx
                if ca > a:
                    span(y, a, min(b, ca), color)
                if cb < b:
                    span(y, max(a, cb), b, color)
                continue
        span(y, a, b, color)


def ring(cx, cy, r_out, r_in, color):
    y0 = max(0, int(cy - r_out - 1))
    y1 = min(H - 1, int(cy + r_out + 1))
    for y in range(y0, y1 + 1):
        dy = y + 0.5 - cy
        if abs(dy) >= r_out:
            continue
        dx = math.sqrt(r_out * r_out - dy * dy)
        if abs(dy) < r_in:
            idx = math.sqrt(r_in * r_in - dy * dy)
            span(y, cx - dx, cx - idx, color)
            span(y, cx + idx, cx + dx, color)
        else:
            span(y, cx - dx, cx + dx, color)


def rrect(x0, y0, x1, y1, rad, color):
    for y in range(max(0, int(y0)), min(H - 1, int(y1)) + 1):
        yy = y + 0.5
        if yy < y0 or yy > y1:
            continue
        inset = 0.0
        if yy < y0 + rad:
            d = y0 + rad - yy
            inset = rad - math.sqrt(max(0.0, rad * rad - d * d))
        elif yy > y1 - rad:
            d = yy - (y1 - rad)
            inset = rad - math.sqrt(max(0.0, rad * rad - d * d))
        span(y, x0 + inset, x1 - inset, color)


def poly(points, color):
    ys = [p[1] for p in points]
    for y in range(max(0, int(min(ys))), min(H - 1, int(max(ys))) + 1):
        yy = y + 0.5
        xs = []
        n = len(points)
        for i in range(n):
            x1, y1 = points[i]
            x2, y2 = points[(i + 1) % n]
            if (y1 <= yy < y2) or (y2 <= yy < y1):
                xs.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            span(y, xs[i], xs[i + 1], color)


def segment(x1, y1, x2, y2, width, color):
    """Thick round-capped segment via distance field in its bbox."""
    hw = width / 2.0
    pad = hw + 1.5
    bx0 = max(0, int(min(x1, x2) - pad))
    bx1 = min(W - 1, int(max(x1, x2) + pad))
    by0 = max(0, int(min(y1, y2) - pad))
    by1 = min(H - 1, int(max(y1, y2) + pad))
    vx, vy = x2 - x1, y2 - y1
    length2 = vx * vx + vy * vy or 1.0
    for y in range(by0, by1 + 1):
        for x in range(bx0, bx1 + 1):
            px, py = x + 0.5 - x1, y + 0.5 - y1
            t = max(0.0, min(1.0, (px * vx + py * vy) / length2))
            dx = px - t * vx
            dy = py - t * vy
            d = math.sqrt(dx * dx + dy * dy) - hw
            cov = 0.5 - d
            if cov > 0.0:
                blend(x, y, color, min(1.0, cov))


def star4(cx, cy, r, color, waist=0.22):
    pts = []
    for i in range(8):
        ang = -math.pi / 2 + i * math.pi / 4
        rad = r if i % 2 == 0 else r * waist
        pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
    poly(pts, color)


def clipped_stripe(y0, y1, color, clip_r):
    for y in range(int(y0), int(y1)):
        dy = y + 0.5 - CY
        if abs(dy) >= clip_r:
            continue
        dx = math.sqrt(clip_r * clip_r - dy * dy)
        span(y, CX - dx, CX + dx, color)


# ---- tiny stroke font (authored segment data, unit box, y down) ----
def _arc(cx, cy, rx, ry, a0, a1, steps=14):
    return [(cx + rx * math.cos(a0 + (a1 - a0) * i / steps),
             cy + ry * math.sin(a0 + (a1 - a0) * i / steps))
            for i in range(steps + 1)]


FONT = {
    "A": [[(0, 1), (0.5, 0), (1, 1)], [(0.24, 0.66), (0.76, 0.66)]],
    "E": [[(0.92, 0), (0.08, 0), (0.08, 1), (0.92, 1)],
          [(0.08, 0.5), (0.78, 0.5)]],
    "F": [[(0.92, 0), (0.08, 0), (0.08, 1)], [(0.08, 0.48), (0.74, 0.48)]],
    "G": [_arc(0.5, 0.5, 0.44, 0.5, -0.7, -5.58) + [(0.94, 0.56), (0.56, 0.56)]],
    "H": [[(0.08, 0), (0.08, 1)], [(0.92, 0), (0.92, 1)],
          [(0.08, 0.5), (0.92, 0.5)]],
    "I": [[(0.18, 0), (0.82, 0)], [(0.5, 0), (0.5, 1)],
          [(0.18, 1), (0.82, 1)]],
    "N": [[(0.08, 1), (0.08, 0), (0.92, 1), (0.92, 0)]],
    "O": [_arc(0.5, 0.5, 0.44, 0.5, 0, 2 * math.pi, 24)],
    "P": [[(0.1, 1), (0.1, 0), (0.55, 0)] +
          _arc(0.55, 0.26, 0.36, 0.26, -math.pi / 2, math.pi / 2) +
          [(0.1, 0.52)]],
    "R": [[(0.1, 1), (0.1, 0), (0.55, 0)] +
          _arc(0.55, 0.26, 0.36, 0.26, -math.pi / 2, math.pi / 2) +
          [(0.1, 0.52)], [(0.48, 0.52), (0.94, 1)]],
    "S": [[(0.86, 0.16), (0.62, 0.02), (0.34, 0.04), (0.14, 0.2),
           (0.16, 0.4), (0.38, 0.5), (0.66, 0.56), (0.86, 0.68),
           (0.84, 0.88), (0.6, 1.0), (0.3, 0.98), (0.12, 0.84)]],
    "T": [[(0.04, 0), (0.96, 0)], [(0.5, 0), (0.5, 1)]],
}


def letter(ch, cx, cy, w, h, rot, color, width):
    cosr, sinr = math.cos(rot), math.sin(rot)
    for stroke in FONT[ch]:
        pts = []
        for lx, ly in stroke:
            dx, dy = (lx - 0.5) * w, (ly - 0.5) * h
            pts.append((cx + dx * cosr - dy * sinr,
                        cy + dx * sinr + dy * cosr))
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            segment(x1, y1, x2, y2, width, color)


def arc_text(text, radius, center_ang, step, w, h, color, width, flip):
    n = len(text)
    for i, ch in enumerate(text):
        if ch == " ":
            continue
        ang = center_ang + (i - (n - 1) / 2.0) * step
        x = CX + radius * math.cos(ang)
        y = CY + radius * math.sin(ang)
        rot = ang + (math.pi / 2 if not flip else -math.pi / 2)
        if flip:
            # bottom arc: letters' tops point to centre, read L->R
            rot = ang - math.pi / 2
            # mirror reading direction handled by negative step
        letter(ch, x, y, w, h, rot, color, width)


def draw():
    # patch body
    circle(CX, CY, 492, NAVY)
    # stitched dots near the rim
    for i in range(72):
        ang = i * 2 * math.pi / 72
        circle(CX + 468 * math.cos(ang), CY + 468 * math.sin(ang), 4.6, CREAM)
    # inner field with thin cream keyline
    circle(CX, CY, 400, CREAM)
    circle(CX, CY, 396, FIELD)

    # dawn stripes at the foot of the field
    clipped_stripe(746, 780, CORAL, 396)
    clipped_stripe(780, 810, AMBER, 396)

    # field stars + dust
    star4(255, 330, 23, AMBER)
    star4(776, 346, 19, CREAM)
    star4(94, 512, 25, CORAL)
    star4(930, 512, 25, CORAL)
    for x, y, r in [(205, 392, 6), (255, 528, 6), (822, 430, 6),
                    (772, 548, 6), (372, 196, 6), (655, 196, 6)]:
        circle(x, y, r, CREAM)

    # coral halo + headset ear pods
    circle(CX, 468, 235, CORAL)
    for ex in (302, 722):
        circle(ex, 468, 47, CREAM)
        circle(ex, 468, 42, CORAL)
        circle(ex, 468, 17, CREAM)

    # antennae with star tips
    segment(398, 308, 348, 198, 13, CREAM)
    segment(626, 308, 676, 198, 13, CREAM)
    star4(343, 188, 27, AMBER)
    star4(681, 188, 27, AMBER)

    # uniform torso
    poly([(398, 638), (626, 638), (692, 800), (332, 800)], TEAL)

    # monitor head
    rrect(322, 292, 702, 644, 50, CREAM)
    rrect(356, 326, 668, 558, 36, SCREEN)
    circle(512, 601, 13, CORAL)
    for sx in (598, 628, 658):
        rrect(sx, 590, sx + 15, 613, 7, NAVY)

    # night-sky face: crescent eye, star eye, signal-wave mouth
    circle(438, 426, 39, AMBER, cut=(460, 410, 35))
    star4(592, 426, 44, AMBER)
    for x in (392, 512, 634):
        circle(x, 362, 6.5, CREAM)
    wave = []
    for i in range(41):
        x = 408 + i * (208 / 40)
        y = 514 + 17 * math.sin(i / 40 * 6 * math.pi - math.pi / 2)
        wave.append((x, y))
    for (x1, y1), (x2, y2) in zip(wave, wave[1:]):
        segment(x1, y1, x2, y2, 11, MINT)

    # collar
    poly([(446, 640), (578, 640), (512, 700)], CREAM)

    # AI nameplate + chest star
    rrect(406, 700, 480, 748, 13, CREAM)
    letter("A", 429, 724, 26, 32, 0, NAVY, 6.5)
    letter("I", 458, 724, 22, 32, 0, NAVY, 6.5)
    star4(566, 718, 20, AMBER)

    # console with three big buttons
    rrect(296, 768, 728, 856, 27, CREAM)
    rrect(302, 774, 722, 850, 22, NAVY)
    for bx, col in [(368, CORAL), (450, AMBER), (532, TEAL)]:
        circle(bx, 812, 31, CREAM)
        circle(bx, 812, 26, col)

    # lever + gripping hand
    segment(646, 848, 616, 764, 14, CREAM)
    circle(614, 750, 35, CREAM)
    circle(614, 738, 31, CORAL)
    circle(614, 762, 30, CREAM)
    segment(592, 752, 636, 752, 7, NAVY)
    segment(594, 768, 634, 768, 7, NAVY)

    # arced lettering in the navy band
    arc_text("NIGHT SHIFT", 444, -math.pi / 2, 0.148, 46, 62, CREAM, 13,
             flip=False)
    arc_text("OPERATOR", 444, math.pi / 2, -0.152, 46, 62, AMBER, 13,
             flip=True)


def write_png(path):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += buf[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def main():
    draw()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    write_png(path)
    os.chmod(path, 0o644)


if __name__ == "__main__":
    main()
