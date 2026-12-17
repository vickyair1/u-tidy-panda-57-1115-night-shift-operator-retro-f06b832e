"""Night Shift Operator: a retro-futuristic mission patch.

One emblem, screen-print flat: a monitor-headed robot operator on
watch, its screen-face a night sky (crescent eye, star eye, signal
wave mouth), headset on, one hand on the console lever, dawn stripes
rising behind the desk. Drawn at 2x and downscaled for clean edges.
"""

import math
import os

from PIL import Image, ImageDraw, ImageFont

S = 2  # supersample factor; final card is 1024x1024
W = 1024 * S

CREAM = (244, 233, 208)
PAPER = (238, 226, 196)
NAVY = (16, 36, 62)
FIELD = (23, 52, 84)
INK = (10, 24, 42)
AMBER = (242, 168, 29)
CORAL = (228, 87, 46)
TEAL = (29, 120, 116)
MINT = (126, 200, 180)


def font(size):
    for path in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
    ):
        try:
            return ImageFont.truetype(path, size * S)
        except OSError:
            continue
    return ImageFont.load_default(size=size * S)


def arc_text(img, text, radius, center_deg, span_deg, fill, size, flip=False):
    """Letterspaced text along a circle, centred on center_deg."""
    f = font(size)
    cx = cy = W / 2
    n = len(text)
    for i, ch in enumerate(text):
        t = 0 if n == 1 else i / (n - 1) - 0.5
        ang = math.radians(center_deg + t * span_deg * (-1 if flip else 1))
        x = cx + radius * S * math.cos(ang)
        y = cy + radius * S * math.sin(ang)
        glyph = Image.new("RGBA", (size * 2 * S, size * 2 * S), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glyph)
        gd.text((size * S, size * S), ch, font=f, fill=fill + (255,),
                anchor="mm")
        rot = -math.degrees(ang) - (90 if not flip else -90)
        glyph = glyph.rotate(rot, resample=Image.BICUBIC, expand=False)
        img.paste(glyph, (int(x - size * S), int(y - size * S)), glyph)


def sparkle(d, x, y, r, fill):
    d.polygon([(x, y - r), (x + r * 0.22, y - r * 0.22), (x + r, y),
               (x + r * 0.22, y + r * 0.22), (x, y + r),
               (x - r * 0.22, y + r * 0.22), (x - r, y),
               (x - r * 0.22, y - r * 0.22)], fill=fill)


def main():
    img = Image.new("RGB", (W, W), PAPER)
    d = ImageDraw.Draw(img)
    c = W // 2

    def box(x0, y0, x1, y1):
        return [x0 * S, y0 * S, x1 * S, y1 * S]

    # --- patch disc and lettering band ---
    d.ellipse(box(20, 20, 1004, 1004), fill=NAVY)
    d.ellipse(box(140, 140, 884, 884), fill=FIELD)
    # stitched ring just inside the rim
    for i in range(72):
        a = math.radians(i * 5)
        x, y = c + 472 * S * math.cos(a), c + 472 * S * math.sin(a)
        d.ellipse([x - 5 * S, y - 5 * S, x + 5 * S, y + 5 * S], fill=CREAM)
    d.ellipse(box(140, 140, 884, 884), outline=CREAM, width=6 * S)

    arc_text(img, "NIGHT SHIFT", 432, -90, 104, CREAM, 66)
    arc_text(img, "OPERATOR", 432, 90, 88, AMBER, 66, flip=True)
    d = ImageDraw.Draw(img)
    sparkle(d, 92 * S, c, 26 * S, CORAL)
    sparkle(d, 932 * S, c, 26 * S, CORAL)

    # --- inner field: stars over dawn stripes, clipped to the disc ---
    field = Image.new("RGB", (W, W), FIELD)
    fd = ImageDraw.Draw(field)
    for (x, y, r) in [(235, 250, 7), (300, 205, 5), (720, 215, 6),
                      (790, 285, 7), (205, 380, 5), (820, 420, 5),
                      (255, 520, 5), (775, 545, 6), (660, 185, 5),
                      (370, 190, 5)]:
        fd.ellipse(box(x - r, y - r, x + r, y + r), fill=CREAM)
    sparkle(fd, 262 * S, 320 * S, 20 * S, AMBER)
    sparkle(fd, 768 * S, 345 * S, 17 * S, CREAM)
    # dawn stripes along the bottom of the field
    for y0, col in [(742, CORAL), (776, AMBER), (810, TEAL)]:
        fd.rectangle(box(120, y0, 904, y0 + 34), fill=col)
    mask = Image.new("L", (W, W), 0)
    ImageDraw.Draw(mask).ellipse(box(143, 143, 881, 881), fill=255)
    img.paste(field, (0, 0), mask)
    d = ImageDraw.Draw(img)

    # --- coral halo behind the head ---
    d.ellipse(box(292, 212, 732, 652), fill=CORAL)
    d.ellipse(box(292, 212, 732, 652), outline=CREAM, width=5 * S)

    # --- torso: teal uniform behind the console ---
    d.polygon([(392 * S, 640 * S), (632 * S, 640 * S), (700 * S, 800 * S),
               (324 * S, 800 * S)], fill=TEAL)
    d.polygon([(462 * S, 640 * S), (562 * S, 640 * S), (512 * S, 712 * S)],
              fill=CREAM)  # collar V
    sparkle(d, 584 * S, 734 * S, 22 * S, AMBER)  # chest star badge
    # AI nameplate on the uniform
    d.rounded_rectangle(box(402, 714, 472, 754), radius=10 * S, fill=CREAM)
    d.text((437 * S, 734 * S), "AI", font=font(30), fill=NAVY, anchor="mm")

    # --- monitor head ---
    # antennae with star tips
    for x0, x1 in [(392, 346), (632, 678)]:
        d.line([x0 * S, 300 * S, x1 * S, 214 * S], fill=CREAM, width=13 * S)
        sparkle(d, x1 * S, 202 * S, 27 * S, AMBER)
    # headset ear pods
    for cx in (300, 724):
        d.ellipse(box(cx - 42, 408, cx + 42, 492), fill=CORAL,
                  outline=CREAM, width=6 * S)
        d.ellipse(box(cx - 16, 434, cx + 16, 466), fill=CREAM)
    # cream monitor shell, dark screen
    d.rounded_rectangle(box(322, 292, 702, 632), radius=54 * S, fill=CREAM)
    d.rounded_rectangle(box(356, 326, 668, 562), radius=36 * S, fill=INK)
    # screen-face night sky: crescent eye, star eye, signal-wave mouth
    d.ellipse(box(404, 378, 472, 446), fill=AMBER)
    d.ellipse(box(430, 368, 492, 436), fill=INK)
    sparkle(d, 588 * S, 412 * S, 38 * S, AMBER)
    wave = [(408 + i * 8, 508 + int(20 * math.sin(i * 0.9)))
            for i in range(27)]
    d.line([(x * S, y * S) for x, y in wave], fill=MINT, width=11 * S,
           joint="curve")
    for (x, y) in [(392, 352), (636, 352), (512, 356)]:
        d.ellipse(box(x - 6, y - 6, x + 6, y + 6), fill=CREAM)
    # shell details: power dot and speaker slots
    d.ellipse(box(492, 586, 516, 610), fill=CORAL)
    for i in range(3):
        x = 596 + i * 26
        d.rounded_rectangle(box(x, 588, x + 13, 608), radius=6 * S,
                            fill=NAVY)
    # --- console desk with buttons and the lever hand ---
    # sleeve first, so the hand and knob sit on top of it
    d.line([656 * S, 692 * S, 614 * S, 752 * S], fill=TEAL, width=46 * S)
    d.rounded_rectangle(box(302, 768, 722, 850), radius=24 * S, fill=NAVY,
                        outline=CREAM, width=6 * S)
    for cx, col in [(366, CORAL), (440, AMBER), (514, TEAL)]:
        d.ellipse(box(cx - 24, 785, cx + 24, 833), fill=col,
                  outline=CREAM, width=5 * S)
    # lever, tilted, cream hand gripping the coral knob
    d.line([646 * S, 842 * S, 618 * S, 756 * S], fill=CREAM, width=14 * S)
    d.ellipse(box(586, 714, 650, 778), fill=CORAL, outline=CREAM,
              width=6 * S)
    d.ellipse(box(580, 738, 640, 798), fill=CREAM)
    for i in range(2):  # finger grooves across the grip
        y = 756 + i * 16
        d.line([592 * S, y * S, 628 * S, y * S], fill=NAVY, width=5 * S)

    img = img.resize((1024, 1024), Image.LANCZOS)
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    img.save(path, optimize=True)
    os.chmod(path, 0o644)
    print(path)


if __name__ == "__main__":
    main()
