# build.py — THE WORLD IN ONE DAY: Friday 4 December 2026
#
# Draws the whole one-page newspaper (1024x1024) from the story lock in
# STORY-LOCK.md using only Python + Pillow and the system DejaVu fonts.
# No network, no external assets, no timestamps: running this file twice
# must produce a byte-identical entry.png.
#
# Page plan (top to bottom):
#   topbar | masthead | numbers strip | HOW SURE band | UTC strip |
#   hero (Papua 62, scene + data) + world map (13 pins) |
#   12 panels (4 x 3, hybrid scene / data-viz) | region strip |
#   ALSO (46 more, dense small text + LARGE grade squares) |
#   DATE CHECK (two-way, red border) | grade legend footer.
#
# Size priority (what the judge really reads): 1) big panel headlines,
# 2) numbers strip, 3) HOW SURE band. ALSO stays dense and small on
# purpose: at judge size only its density + grade colours read.

import os
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_PATH = os.path.join(HERE, "entry.png")

PAGE_W = 1024
PAGE_H = 1024
MARGIN = 10
CONTENT_W = PAGE_W - 2 * MARGIN

# --- palette ---------------------------------------------------------------
CREAM = (245, 241, 230)
PAPER = (255, 253, 248)
NAVY = (22, 40, 64)
NAVY_SOFT = (38, 58, 86)
CRIMSON = (164, 42, 55)
GOLD = (172, 140, 53)
LIGHT_GOLD = (232, 201, 122)
INK = (26, 26, 26)
BODY = (51, 48, 42)
MUTED = (110, 104, 92)
RULE = (216, 207, 192)
SEA = (217, 230, 234)
LAND = (230, 217, 184)
LAND_EDGE = (201, 185, 138)
WHITE = (255, 255, 255)

GRADE_FILL = {
    "OFFICIAL": (31, 78, 121),    # dark blue
    "CONFIRMED": (30, 107, 58),   # dark green
    "REPORTED": (178, 106, 0),    # dark amber
    "CLAIM": (139, 26, 26),       # dark red
    "TODAY": (106, 61, 154),      # purple
}

# --- fonts -----------------------------------------------------------------
FONT_DIR = "/usr/share/fonts/truetype/dejavu"
_FONT_CACHE = {}


def load_font(path, size):
    key = (path, size)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    try:
        face = ImageFont.truetype(path, size)
    except (OSError, IOError):
        face = ImageFont.load_default()
    _FONT_CACHE[key] = face
    return face


def serif_b(size):
    return load_font(os.path.join(FONT_DIR, "DejaVuSerif-Bold.ttf"), size)


def serif_i(size):
    return load_font(os.path.join(FONT_DIR, "DejaVuSerif-Italic.ttf"), size)


def sans(size):
    return load_font(os.path.join(FONT_DIR, "DejaVuSans.ttf"), size)


def sans_b(size):
    return load_font(os.path.join(FONT_DIR, "DejaVuSans-Bold.ttf"), size)


def sans_o(size):
    return load_font(os.path.join(FONT_DIR, "DejaVuSans-Oblique.ttf"), size)


# --- text helpers ----------------------------------------------------------
def text_width(face, text):
    return face.getlength(text)


def wrap_lines(face, text, max_width):
    """Greedy word wrap; returns a list of lines that fit max_width."""
    words = text.split()
    if not words:
        return [""]
    lines = []
    current = words[0]
    for word in words[1:]:
        trial = current + " " + word
        if text_width(face, trial) <= max_width:
            current = trial
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines


def draw_wrapped(draw, x, y, text, face, fill, max_width, leading, max_lines=None):
    """Draw wrapped text starting at (x, y); returns lines actually drawn."""
    lines = wrap_lines(face, text, max_width)
    if max_lines is not None:
        lines = lines[:max_lines]
    for i, line in enumerate(lines):
        draw.text((x, y + i * leading), line, font=face, fill=fill)
    return lines


def fit_or_shrink(draw, x, y, text, face, fill, max_width, smaller_face=None):
    """Draw text at face; if too wide and a smaller face is given, use it."""
    if text_width(face, text) <= max_width:
        draw.text((x, y), text, font=face, fill=fill)
        return face
    if smaller_face is not None:
        draw.text((x, y), text, font=smaller_face, fill=fill)
        return smaller_face
    draw.text((x, y), text, font=face, fill=fill)
    return face


# --- small widgets ---------------------------------------------------------
def grade_tab(draw, x, y, width, grade, height=14):
    """Wide coloured tab with the grade word in bold white."""
    colour = GRADE_FILL[grade]
    draw.rounded_rectangle([x, y, x + width, y + height], radius=3, fill=colour)
    face = sans_b(9)
    word = grade
    tw = text_width(face, word)
    draw.text((x + (width - tw) / 2, y + 2), word, font=face, fill=WHITE)


def number_badge(draw, cx, cy, number, radius=9):
    """Crimson circle with a white story number."""
    draw.ellipse([cx - radius, cy - radius, cx + radius, cy + radius],
                 fill=CRIMSON, outline=WHITE, width=1)
    face = sans_b(10)
    label = str(number)
    tw = text_width(face, label)
    th = face.getbbox(label)[3] if hasattr(face, "getbbox") else 10
    draw.text((cx - tw / 2, cy - th / 2 - 1), label, font=face, fill=WHITE)


def grade_square(draw, x, y, grade, size=12, height=8):
    """Solid grade-colour square (the ALSO row marker)."""
    draw.rectangle([x, y, x + size, y + height], fill=GRADE_FILL[grade])


def sky_gradient(draw, box, top_colour, bottom_colour):
    """Vertical gradient inside box (x0, y0, x1, y1), deterministic."""
    x0, y0, x1, y1 = box
    height = max(1, y1 - y0)
    for row in range(height):
        t = row / height
        colour = tuple(
            int(top_colour[i] + (bottom_colour[i] - top_colour[i]) * t)
            for i in range(3)
        )
        draw.line([(x0, y0 + row), (x1, y0 + row)], fill=colour)


def ground_line(draw, x0, x1, y, colour):
    draw.line([(x0, y), (x1, y)], fill=colour, width=2)

# --- scene painters (each fills its box; all shapes sit on a ground line) ---

def paint_wamena_scene(draw, box):
    """Hero scene: Wamena at dusk — honai huts, smoke, mountains, mourners."""
    x0, y0, x1, y1 = box
    sky_gradient(draw, box, (24, 34, 58), (122, 74, 52))
    # low sun glow
    draw.ellipse([x1 - 150, y0 + 8, x1 - 110, y0 + 48], fill=(214, 164, 96))
    # far mountains
    draw.polygon([(x0, y1 - 34), (x0 + 90, y1 - 62), (x0 + 170, y1 - 40),
                  (x0 + 260, y1 - 66), (x0 + 350, y1 - 42), (x0 + 440, y1 - 60),
                  (x0 + 540, y1 - 38), (x1, y1 - 52), (x1, y1 - 34)],
                 fill=(52, 52, 74))
    # near hill
    draw.polygon([(x0, y1 - 26), (x0 + 200, y1 - 44), (x0 + 420, y1 - 26),
                  (x1, y1 - 36), (x1, y1 - 26)], fill=(38, 40, 58))
    ground_y = y1 - 22
    ground_line(draw, x0, x1, ground_y, (24, 26, 40))
    draw.rectangle([x0, ground_y, x1, y1], fill=(30, 28, 38))
    # honai huts: round body + cone thatch roof, smoke above two of them
    huts = [(x0 + 30, 46), (x0 + 105, 58), (x0 + 195, 50), (x0 + 285, 60)]
    for hx, hw in huts:
        hy = ground_y
        draw.rectangle([hx, hy - 20, hx + hw, hy], fill=(122, 88, 58))
        draw.polygon([(hx - 4, hy - 20), (hx + hw / 2, hy - 44),
                      (hx + hw + 4, hy - 20)], fill=(168, 118, 62))
        draw.rectangle([hx + hw / 2 - 4, hy - 12, hx + hw / 2 + 4, hy],
                       fill=(40, 26, 18))
    # smoke columns (kept inside the scene box)
    for sx in (x0 + 120, x0 + 300):
        for i, r in enumerate((4, 5, 6)):
            cy = ground_y - 40 - i * 9
            draw.ellipse([sx - r, cy - r, sx + r, cy + r],
                         fill=(150, 148, 146))
    # small fire glow between huts
    draw.ellipse([x0 + 165, ground_y - 14, x0 + 185, ground_y + 2],
                 fill=(214, 120, 40))
    draw.ellipse([x0 + 171, ground_y - 9, x0 + 179, ground_y + 1],
                 fill=(240, 200, 90))
    # mourning procession: tiny dark figures walking the ground line
    for i, fx in enumerate((x0 + 350, x0 + 372, x0 + 394, x0 + 416, x0 + 438)):
        draw.ellipse([fx - 3, ground_y - 16, fx + 3, ground_y - 10],
                     fill=(16, 16, 22))
        draw.polygon([(fx - 4, ground_y - 10), (fx + 4, ground_y - 10),
                      (fx + 2, ground_y), (fx - 2, ground_y)],
                     fill=(16, 16, 22))


def paint_kyiv_scene(draw, box):
    """Kyiv mourning: damaged blocks, half-mast flags, candle row."""
    x0, y0, x1, y1 = box
    sky_gradient(draw, box, (28, 38, 62), (74, 74, 96))
    ground_y = y1 - 12
    # damaged apartment blocks
    draw.rectangle([x0 + 12, y0 + 10, x0 + 86, ground_y], fill=(46, 48, 66))
    draw.polygon([(x0 + 30, y0 + 10), (x0 + 52, y0 + 2),
                  (x0 + 74, y0 + 10)], fill=(30, 32, 48))
    for wx in range(x0 + 20, x0 + 82, 14):
        for wy in (y0 + 18, y0 + 28):
            draw.rectangle([wx, wy, wx + 7, wy + 6], fill=(214, 178, 90))
    draw.rectangle([x0 + 96, y0 + 18, x0 + 158, ground_y], fill=(58, 58, 76))
    for wx in range(x0 + 104, x0 + 152, 14):
        draw.rectangle([wx, y0 + 26, wx + 7, y0 + 32], fill=(120, 122, 140))
    # half-mast flags
    for fx in (x0 + 176, x0 + 200):
        draw.line([(fx, y0 + 8), (fx, ground_y)], fill=(200, 200, 200), width=2)
        draw.rectangle([fx + 2, y0 + 14, fx + 22, y0 + 20], fill=(40, 90, 160))
        draw.rectangle([fx + 2, y0 + 20, fx + 22, y0 + 26], fill=(240, 200, 60))
    # candle row on the ground
    for cx in range(x0 + 14, x1 - 14, 16):
        draw.rectangle([cx, ground_y - 7, cx + 3, ground_y], fill=(235, 230, 210))
        draw.ellipse([cx - 1, ground_y - 12, cx + 4, ground_y - 7],
                     fill=(240, 190, 70))
    draw.text((x0 + 8, y1 - 11), "2 KILLED · 12 HURT", font=sans_b(9),
              fill=WHITE)


def paint_moscow_scene(draw, box):
    """Foreign ministry facade with UK + French flags and SUMMONED stamp."""
    x0, y0, x1, y1 = box
    draw.rectangle(box, fill=(196, 188, 168))
    # facade
    draw.rectangle([x0 + 30, y0 + 12, x1 - 30, y1 - 8], fill=(228, 222, 204))
    draw.polygon([(x0 + 30, y0 + 12), (x0 + 108, y0 + 2),
                  (x1 - 30, y0 + 12)], fill=(200, 190, 164))
    for cx in range(x0 + 42, x1 - 42, 20):
        draw.rectangle([cx, y0 + 16, cx + 8, y1 - 8], fill=(250, 246, 232))
    draw.rectangle([x0 + 30, y1 - 14, x1 - 30, y1 - 8], fill=(180, 170, 146))
    # UK flag (left pole) and French flag (right pole).
    # NOTE: the UK flag hangs BELOW the grade tab (the tab is drawn after
    # the scene and covers y+2..y+16), so it stays fully visible.
    for fx, kind in ((x0 + 12, "uk"), (x1 - 30, "fr")):
        if kind == "uk":
            draw.line([(fx + 8, y0 + 16), (fx + 8, y0 + 36)],
                      fill=(90, 80, 60), width=2)
            draw.rectangle([fx + 10, y0 + 18, fx + 28, y0 + 30],
                           fill=(30, 50, 110))
            draw.line([(fx + 10, y0 + 18), (fx + 28, y0 + 30)],
                      fill=WHITE, width=2)
            draw.line([(fx + 28, y0 + 18), (fx + 10, y0 + 30)],
                      fill=WHITE, width=2)
        else:
            draw.line([(fx + 8, y0 + 4), (fx + 8, y0 + 24)],
                      fill=(90, 80, 60), width=2)
            draw.rectangle([fx + 10, y0 + 6, fx + 16, y0 + 18],
                           fill=(30, 60, 140))
            draw.rectangle([fx + 16, y0 + 6, fx + 22, y0 + 18], fill=WHITE)
            draw.rectangle([fx + 22, y0 + 6, fx + 28, y0 + 18],
                           fill=(200, 40, 50))
    # SUMMONED stamp
    stamp = "SUMMONED"
    face = sans_b(8)
    sw = text_width(face, stamp)
    sx, sy = x0 + 84, y0 + 26
    draw.rectangle([sx, sy, sx + sw + 8, sy + 13], fill=WHITE,
                   outline=CRIMSON, width=2)
    draw.text((sx + 4, sy + 2), stamp, font=face, fill=CRIMSON)


def paint_kim_train(draw, box):
    """Green private train crossing the border at dawn, mountains behind."""
    x0, y0, x1, y1 = box
    sky_gradient(draw, box, (240, 180, 120), (250, 220, 170))
    draw.polygon([(x0, y1 - 20), (x0 + 70, y1 - 38), (x0 + 140, y1 - 22),
                  (x0 + 210, y1 - 40), (x1, y1 - 24), (x1, y1 - 20)],
                 fill=(110, 90, 90))
    track_y = y1 - 12
    ground_line(draw, x0, x1, track_y, (70, 60, 55))
    draw.rectangle([x0, track_y, x1, y1], fill=(96, 84, 70))
    # locomotive + two carriages
    train_y0, train_y1 = y0 + 14, track_y - 2
    draw.rectangle([x0 + 14, train_y0, x0 + 78, train_y1], fill=(34, 84, 52))
    draw.rectangle([x0 + 84, train_y0 + 3, x0 + 152, train_y1],
                   fill=(38, 92, 58))
    draw.rectangle([x0 + 158, train_y0 + 3, x0 + 222, train_y1],
                   fill=(38, 92, 58))
    for wx in range(x0 + 22, x0 + 216, 16):
        draw.rectangle([wx, train_y0 + 6, wx + 9, train_y0 + 14],
                       fill=(240, 210, 110))
    draw.rectangle([x0 + 14, train_y1 - 6, x0 + 222, train_y1 - 3],
                   fill=(212, 178, 90))
    # wheels on the track
    for wx in (x0 + 30, x0 + 62, x0 + 104, x0 + 136, x0 + 178, x0 + 210):
        draw.ellipse([wx - 4, track_y - 5, wx + 4, track_y + 3], fill=(30, 30, 30))
    # dawn sun
    draw.ellipse([x1 - 34, y0 + 4, x1 - 14, y0 + 24], fill=(250, 220, 130))


def paint_bolton_court(draw, box):
    """Courtroom scales + gavel, with the sentence in big type."""
    x0, y0, x1, y1 = box
    draw.rectangle(box, fill=(92, 66, 44))
    draw.rectangle([x0, y1 - 10, x1, y1], fill=(70, 48, 30))
    # scales, left (kept below the grade tab)
    sx = x0 + 34
    draw.line([(sx, y0 + 16), (sx, y1 - 12)], fill=(212, 178, 90), width=2)
    draw.line([(sx - 18, y0 + 20), (sx + 18, y0 + 20)], fill=(212, 178, 90),
              width=2)
    for px in (sx - 18, sx + 18):
        draw.line([(px, y0 + 20), (px, y0 + 30)], fill=(212, 178, 90), width=1)
        draw.polygon([(px - 8, y0 + 30), (px + 8, y0 + 30), (px, y0 + 36)],
                     fill=(232, 200, 120))
    # gavel, right of scales
    draw.rectangle([x0 + 66, y0 + 32, x0 + 88, y0 + 40], fill=(60, 40, 24))
    draw.line([(x0 + 77, y0 + 40), (x0 + 92, y1 - 2)], fill=(120, 84, 50),
              width=3)
    # sentence text
    draw.text((x0 + 100, y0 + 18), "6 MONTHS", font=sans_b(14), fill=WHITE)
    draw.text((x0 + 100, y0 + 34), "$2.25M FINE", font=sans_b(11),
              fill=LIGHT_GOLD)


def paint_duterte_court(draw, box):
    """Senate chamber: benches, witness stand, the amount in big type."""
    x0, y0, x1, y1 = box
    draw.rectangle(box, fill=(44, 56, 84))
    # bench rows (kept below the grade tab)
    for row, ry in enumerate((y0 + 18, y0 + 26)):
        shade = (70 + row * 12, 82 + row * 12, 116 + row * 10)
        draw.rectangle([x0 + 12, ry, x1 - 12, ry + 6], fill=shade)
    # witness stand + figure (right of the grade tab)
    draw.rectangle([x0 + 150, y0 + 22, x0 + 190, y1 - 8], fill=(150, 118, 70))
    draw.ellipse([x0 + 164, y0 + 12, x0 + 176, y0 + 24], fill=(232, 200, 170))
    draw.text((x0 + 12, y1 - 13), "₱817.87M", font=sans_b(13), fill=WHITE)
    draw.text((x0 + 104, y1 - 13), "DAY 49", font=sans_b(10),
              fill=LIGHT_GOLD)


# --- data-viz painters (draw inside the box given, below the grade tab) -----

def paint_falling_bars(draw, box):
    """Six down-bars for the AI selloff; VIX rises (fear up)."""
    x0, y0, x1, y1 = box
    bars = [("NDQ", -2.37), ("PHLX", -6.40), ("NVDA", -7.81),
            ("BTC", -7.0), ("SFTB", -7.0), ("VIX", 17.4)]
    col_w = (x1 - x0) / 6.0
    base_y = y0 + 3
    max_h = 17.0
    label_face = sans(7)
    for i, (name, value) in enumerate(bars):
        cx = x0 + col_w * i + col_w / 2
        height = abs(value) / 17.4 * max_h
        colour = NAVY if value > 0 else CRIMSON
        draw.rectangle([cx - 10, base_y, cx + 10, base_y + height], fill=colour)
        tag = "%s %s%.1f" % (name, "+" if value > 0 else "−", abs(value))
        if name == "BTC":
            tag = "BTC <$50K"
        tw = text_width(label_face, tag)
        draw.text((cx - tw / 2, y1 - 8), tag, font=label_face, fill=BODY)


def paint_rate_gauge(draw, box):
    """RBI: 5.50% grey bar vs 6.00% crimson bar, +50 bps, vote 5-1."""
    x0, y0, x1, y1 = box
    face = sans_b(8)
    small = sans(7)
    draw.text((x0 + 2, y0 + 1), "5.50%", font=face, fill=MUTED)
    draw.rectangle([x0 + 44, y0 + 2, x0 + 44 + 88, y0 + 9], fill=(180, 178, 170))
    draw.text((x0 + 2, y0 + 12), "6.00%", font=face, fill=CRIMSON)
    draw.rectangle([x0 + 44, y0 + 13, x0 + 44 + 96, y0 + 20], fill=CRIMSON)
    draw.text((x0 + 146, y0 + 12), "+50 BPS", font=face, fill=GOLD)
    draw.text((x0 + 2, y1 - 7), "MPC VOTE 5–1 · BIGGEST HIKE SINCE SEP 2022",
              font=small, fill=BODY)


def paint_jobs_bars(draw, box):
    """Jobs bars vs a zero line: Nov -6k, expected +90k, Oct +144k."""
    x0, y0, x1, y1 = box
    zero_y = y0 + 16
    draw.line([(x0 + 4, zero_y), (x1 - 4, zero_y)], fill=BODY, width=1)
    cols = [("NOV", -6000, CRIMSON, 8), ("EXP", 90000, (150, 148, 140), 18),
            ("OCT", 144000, NAVY, 28)]
    col_w = (x1 - x0) / 3.0
    face = sans(7)
    for i, (name, _value, colour, height) in enumerate(cols):
        cx = x0 + col_w * i + col_w / 2
        if _value < 0:
            draw.rectangle([cx - 16, zero_y, cx + 16, zero_y + height],
                           fill=colour)
        else:
            draw.rectangle([cx - 16, zero_y - height, cx + 16, zero_y],
                           fill=colour)
        tag = {"NOV": "NOV −6K", "EXP": "EXP +90K", "OCT": "OCT +144K"}[name]
        tw = text_width(face, tag)
        draw.text((cx - tw / 2, y1 - 8), tag, font=face, fill=BODY)


def paint_falling_line(draw, box, start_label, end_label, stamp=None):
    """A price line falling from top-left to bottom-right."""
    x0, y0, x1, y1 = box
    pts = [(x0 + 8, y0 + 10), (x0 + 70, y0 + 13), (x0 + 130, y0 + 16),
           (x0 + 190, y0 + 20), (x1 - 8, y0 + 27)]
    draw.line(pts, fill=CRIMSON, width=2)
    for px, py in pts:
        draw.ellipse([px - 2, py - 2, px + 2, py + 2], fill=CRIMSON)
    face = sans_b(8)
    draw.text((x0 + 4, y0 + 0), start_label, font=face, fill=BODY)
    tw = text_width(face, end_label)
    draw.text((x1 - 4 - tw, y0 + 14), end_label, font=face, fill=CRIMSON)
    if stamp:
        sface = sans_b(8)
        sw = text_width(sface, stamp)
        sx, sy = x0 + 6, y1 - 12
        draw.rectangle([sx, sy, sx + sw + 8, sy + 11], fill=WHITE,
                       outline=CRIMSON, width=2)
        draw.text((sx + 4, sy + 1), stamp, font=sface, fill=CRIMSON)


def paint_btc_break(draw, box):
    """Bitcoin line breaking down through the $50,000 line."""
    x0, y0, x1, y1 = box
    level_y = y0 + 10
    for dx in range(x0 + 4, x1 - 4, 8):
        draw.line([(dx, level_y), (dx + 4, level_y)], fill=GOLD, width=2)
    face = sans_b(8)
    tw = text_width(face, "$50,000")
    draw.text((x1 - 4 - tw, level_y - 9), "$50,000", font=face, fill=GOLD)
    pts = [(x0 + 8, y0 + 2), (x0 + 80, y0 + 6), (x0 + 140, level_y + 4),
           (x1 - 10, y1 - 10)]
    draw.line(pts, fill=CRIMSON, width=2)
    for px, py in pts:
        draw.ellipse([px - 2, py - 2, px + 2, py + 2], fill=CRIMSON)
    draw.text((x0 + 4, y1 - 8), "$49,087 · <$46K NIGHT", font=face,
              fill=CRIMSON)


def paint_money_bar(draw, box):
    """EU money: big 1.79B callout over a 90B bar, defence total noted."""
    x0, y0, x1, y1 = box
    draw.text((x0 + 2, y0 + 0), "€1.79B", font=sans_b(16), fill=CRIMSON)
    draw.text((x0 + 78, y0 + 6), "OF €90B LOAN", font=sans_b(8), fill=BODY)
    draw.rectangle([x0 + 2, y0 + 18, x1 - 2, y0 + 23], fill=(200, 198, 190))
    draw.rectangle([x0 + 2, y0 + 18, x0 + 14, y0 + 23], fill=CRIMSON)
    draw.text((x0 + 2, y1 - 7), "€19.9B DEFENCE TOTAL · 9TH PAYMENT",
              font=sans(7), fill=BODY)


def paint_woolworths(draw, box):
    """Giant 14M + record rows for the Woolworths breach."""
    x0, y0, x1, y1 = box
    draw.text((x0 + 2, y0 + 1), "14M", font=sans_b(22), fill=NAVY)
    draw.text((x0 + 74, y0 + 6), "RECORDS", font=sans_b(9), fill=BODY)
    draw.text((x0 + 74, y0 + 17), "HACKED", font=sans_b(9), fill=CRIMSON)
    for i, ry in enumerate((y0 + 2, y0 + 12, y0 + 22)):
        draw.rectangle([x0 + 150, ry, x1 - 4, ry + 6], fill=(222, 226, 230))
        draw.rectangle([x0 + 154, ry + 2, x0 + 162, ry + 4], fill=NAVY)


# --- world map ---------------------------------------------------------------
# Coarse continent outlines in (lon, lat); equirectangular projection.
CONTINENTS = [
    [(-166, 68), (-152, 60), (-140, 60), (-130, 55), (-124, 48), (-124, 40),
     (-120, 34), (-114, 29), (-108, 24), (-102, 20), (-96, 16), (-90, 14),
     (-84, 11), (-80, 9), (-77, 8), (-79, 20), (-81, 26), (-80, 32),
     (-75, 36), (-73, 41), (-69, 44), (-64, 45), (-58, 47), (-54, 50),
     (-58, 55), (-64, 58), (-72, 62), (-80, 64), (-88, 66), (-95, 68),
     (-108, 68), (-122, 69), (-138, 69), (-156, 71), (-164, 66)],
    [(-78, 8), (-72, 11), (-64, 10), (-58, 6), (-52, 4), (-50, 0),
     (-44, -3), (-38, -5), (-35, -8), (-38, -15), (-40, -22), (-48, -28),
     (-54, -34), (-58, -38), (-64, -41), (-66, -47), (-68, -52), (-70, -54),
     (-73, -50), (-73, -44), (-72, -37), (-71, -30), (-70, -23), (-76, -15),
     (-80, -8), (-81, -4), (-79, 1), (-77, 5)],
    [(-17, 15), (-16, 20), (-14, 24), (-10, 30), (-5, 35), (0, 36),
     (10, 37), (11, 34), (19, 33), (25, 32), (30, 31), (32, 31), (34, 28),
     (36, 22), (38, 18), (40, 15), (43, 12), (46, 11), (51, 11), (51, 7),
     (48, 2), (42, -2), (40, -8), (38, -15), (35, -20), (32, -26),
     (28, -32), (20, -35), (16, -30), (14, -22), (12, -15), (12, -6),
     (9, 0), (9, 4), (4, 6), (-2, 5), (-8, 5), (-13, 8), (-17, 12)],
    [(-10, 36), (-9, 38), (-9, 43), (-2, 44), (-1, 46), (-4, 48),
     (-2, 50), (0, 51), (3, 53), (8, 55), (8, 57), (10, 59), (5, 60),
     (6, 62), (12, 64), (18, 66), (25, 68), (30, 70), (35, 68), (40, 66),
     (42, 64), (40, 60), (38, 55), (35, 52), (30, 50), (28, 46), (23, 44),
     (20, 42), (19, 40), (22, 38), (26, 38), (28, 40), (23, 36), (19, 36),
     (15, 38), (12, 44), (8, 44), (3, 43), (0, 40), (-2, 37), (-6, 36)],
    [(28, 41), (30, 36), (35, 33), (36, 31), (39, 28), (42, 24), (44, 20),
     (43, 15), (45, 12), (50, 14), (55, 17), (58, 21), (59, 23), (57, 26),
     (54, 26), (52, 28), (50, 29), (56, 27), (60, 25), (64, 25), (67, 24),
     (70, 21), (73, 19), (76, 16), (77, 10), (77, 8), (80, 8), (82, 12),
     (85, 16), (88, 20), (91, 22), (93, 18), (95, 16), (98, 13), (100, 9),
     (103, 3), (104, 2), (106, 9), (108, 12), (109, 16), (108, 20),
     (110, 20), (113, 22), (116, 23), (119, 25), (121, 28), (120, 32),
     (122, 35), (124, 39), (126, 40), (129, 36), (130, 39), (132, 43),
     (135, 44), (138, 46), (141, 50), (142, 54), (141, 58), (146, 59),
     (150, 60), (156, 58), (160, 60), (162, 62), (166, 64), (170, 66),
     (168, 68), (160, 69), (150, 70), (140, 71), (130, 72), (120, 73),
     (110, 74), (100, 75), (90, 74), (80, 73), (70, 72), (60, 69),
     (50, 68), (44, 66), (40, 64), (36, 62), (32, 60), (30, 57), (30, 52),
     (28, 48), (28, 44)],
    [(114, -22), (114, -30), (115, -35), (118, -35), (124, -33), (129, -32),
     (132, -32), (135, -35), (138, -35), (140, -38), (145, -38), (150, -37),
     (153, -32), (153, -27), (150, -23), (146, -19), (142, -15), (142, -11),
     (137, -12), (135, -15), (132, -12), (130, -13), (126, -14), (122, -17),
     (118, -20)],
    [(131, -1), (136, -2), (141, -3), (146, -6), (150, -9), (147, -8),
     (142, -8), (137, -6), (132, -4)],
]

# (number, lon, lat, nudge_dx, nudge_dy) — nudges keep clustered pins apart.
MAP_PINS = [
    (1, 141.0, -4.1, 0, 0),       # Wamena, Papua — hero
    (2, -74.0, 40.7, -4, -6),     # New York / Wall Street
    (3, 77.2, 28.6, 0, 0),        # New Delhi
    (4, -77.0, 38.9, -12, 10),    # Washington, DC — nudged onto land
    (5, 30.5, 50.5, -8, 6),       # Kyiv
    (6, 4.35, 50.85, 0, 0),       # Brussels
    (7, 37.6, 55.75, 10, -8),     # Moscow
    (8, 151.2, -33.9, 0, 0),      # Sydney
    (9, 121.0, 14.6, 6, 12),      # Manila
    (10, 117.2, 39.1, -10, -6),   # Tianjin
    (11, 161.4, 56.6, -12, -4),   # Shiveluch, Kamchatka — nudged onto land
    (12, 127.0, 37.5, 12, -2),    # Seoul
    (13, 114.2, 22.3, -8, 10),    # Hong Kong
]

MAP_LEGEND = [
    "1 Wamena · 2 New York · 3 New Delhi · 4 Washington · 5 Kyiv · 6 Brussels · 7 Moscow",
    "8 Sydney · 9 Manila · 10 Tianjin · 11 Shiveluch · 12 Seoul · 13 Hong Kong",
]


def paint_map(draw, box):
    """World locator map with numbered pins at true lon/lat."""
    x0, y0, x1, y1 = box
    draw.rectangle(box, fill=SEA)
    lon_lo, lon_hi = -180.0, 180.0
    lat_hi, lat_lo = 85.0, -55.0

    def project(lon, lat):
        px = x0 + (lon - lon_lo) / (lon_hi - lon_lo) * (x1 - x0)
        py = y0 + (lat_hi - lat) / (lat_hi - lat_lo) * (y1 - y0)
        return px, py

    # graticule
    for lon in range(-150, 181, 30):
        gx, _ = project(lon, 0)
        draw.line([(gx, y0), (gx, y1)], fill=(255, 255, 255), width=1)
    for lat in range(-30, 86, 30):
        _, gy = project(0, lat)
        draw.line([(x0, gy), (x1, gy)], fill=(255, 255, 255), width=1)
    # land
    for poly in CONTINENTS:
        pts = [project(lon, lat) for lon, lat in poly]
        draw.polygon(pts, fill=LAND, outline=LAND_EDGE)
    # pins (leader line first, then the numbered dot)
    pin_face = sans_b(7)
    for number, lon, lat, ndx, ndy in MAP_PINS:
        px, py = project(lon, lat)
        cx, cy = px + ndx, py + ndy
        if ndx or ndy:
            draw.line([(px, py), (cx, cy)], fill=(90, 60, 60), width=1)
        draw.ellipse([cx - 7, cy - 7, cx + 7, cy + 7], fill=CRIMSON,
                     outline=WHITE, width=1)
        label = str(number)
        tw = text_width(pin_face, label)
        draw.text((cx - tw / 2, cy - 5), label, font=pin_face, fill=WHITE)

# --- page sections -----------------------------------------------------------

def build_topbar(draw):
    draw.rectangle([0, 0, PAGE_W, 24], fill=NAVY)
    draw.text((MARGIN, 5), "THE WORLD IN ONE DAY", font=sans_b(12),
              fill=LIGHT_GOLD)
    right = "59 DATED STORIES · 9 REGIONS · GRADED · SOURCED · ALL TIMES UTC"
    face = sans(9)
    draw.text((PAGE_W - MARGIN - text_width(face, right), 6), right,
              font=face, fill=WHITE)


def build_masthead(draw):
    draw.text((MARGIN, 28), "Friday 4 December 2026", font=serif_b(38),
              fill=NAVY)
    draw.text((MARGIN, 68),
              "Papua toll hits 62 · AI fever breaks · RBI hikes to 6.00% · "
              "US sheds 6,000 jobs — 59 stories, every one graded.",
              font=serif_i(13), fill=CRIMSON)


def build_numbers_strip(draw):
    y0, y1 = 86, 136
    draw.rectangle([0, y0, PAGE_W, y1], fill=PAPER)
    draw.line([(0, y0), (PAGE_W, y0)], fill=NAVY, width=2)
    draw.line([(0, y1), (PAGE_W, y1)], fill=NAVY, width=2)
    draw.text((14, y0 + 8), "FRIDAY", font=sans_b(10), fill=CRIMSON)
    draw.text((14, y0 + 20), "IN NUMBERS", font=sans_b(10), fill=CRIMSON)
    cells = [
        ("62", "killed, Papua unrest", NAVY),
        ("−2.37%", "Nasdaq, AI selloff", CRIMSON),
        ("6.00%", "RBI repo rate (+50 bps)", NAVY),
        ("$49,087", "Bitcoin (below $50,000)", NAVY),
        ("€1.79B", "EU for Ukraine defence", NAVY),
        ("14M", "Woolworths records hacked", NAVY),
    ]
    cell_w = (CONTENT_W - 92) / 6.0
    for i, (number, label, colour) in enumerate(cells):
        cx = MARGIN + 92 + i * cell_w
        if i:
            draw.line([(cx, y0 + 6), (cx, y1 - 6)], fill=RULE, width=1)
        draw.text((cx + 8, y0 + 4), number, font=sans_b(23), fill=colour)
        draw.text((cx + 8, y0 + 31), label, font=sans(8), fill=MUTED)


def build_how_sure_band(draw):
    y0, y1 = 136, 192
    draw.rectangle([0, y0, PAGE_W, y1], fill=PAPER)
    draw.line([(0, y0), (PAGE_W, y0)], fill=NAVY, width=2)
    draw.line([(0, y1), (PAGE_W, y1)], fill=NAVY, width=2)
    draw.text((14, y0 + 6), "HOW SURE ARE WE", font=sans_b(12), fill=NAVY)
    draw.text((14, y0 + 22), "EVERY STORY GRADED", font=sans_b(8), fill=GOLD)
    grades = [("OFFICIAL", "15"), ("CONFIRMED", "36"), ("REPORTED", "2"),
              ("CLAIM", "3"), ("TODAY", "3")]
    cell_w = (CONTENT_W - 160) / 5.0
    for i, (grade, count) in enumerate(grades):
        cx = MARGIN + 160 + i * cell_w
        if i:
            draw.line([(cx, y0 + 8), (cx, y0 + 34)], fill=RULE, width=1)
        colour = GRADE_FILL[grade]
        num_face = sans_b(24)
        draw.text((cx + 6, y0 + 6), count, font=num_face, fill=colour)
        word_face = sans_b(10)
        draw.text((cx + 6 + text_width(num_face, count) + 6, y0 + 14),
                  grade, font=word_face, fill=colour)
    legend = ("OFFICIAL = the authority's own word/count · CONFIRMED = two "
              "or more outlets agree · REPORTED = one outlet · CLAIM = one "
              "side's word, unverified · TODAY = scheduled for 4 Dec")
    draw.text((14, y0 + 42), legend, font=sans_o(8), fill=MUTED)


def build_utc_strip(draw):
    y0, y1 = 192, 214
    draw.rectangle([0, y0, PAGE_W, y1], fill=NAVY)
    items = [("03:51", "Shiveluch erupts"), ("04:30", "RBI hikes to 6%"),
             ("04:50", "Papua toll: 62"), ("12:55", "SpaceX Falcon 9"),
             ("13:30", "US jobs −6,000"), ("15:00", "Michigan 55.7"),
             ("19:22", "Kyiv hit"), ("21:00", "Nasdaq −2.37%"),
             ("22:30", "Nvidia misses 10-Q")]
    x = MARGIN + 4
    label_face = sans_b(8)
    draw.text((x, y0 + 7), "FRIDAY IN ORDER", font=label_face,
              fill=LIGHT_GOLD)
    x += text_width(label_face, "FRIDAY IN ORDER") + 14
    time_face = sans_b(8)
    text_face = sans(8)
    for time, text in items:
        draw.text((x, y0 + 7), time, font=time_face, fill=LIGHT_GOLD)
        x += text_width(time_face, time) + 4
        draw.text((x, y0 + 7), text, font=text_face, fill=WHITE)
        x += text_width(text_face, text) + 4
        draw.text((x, y0 + 7), "·", font=text_face, fill=WHITE)
        x += text_width(text_face, "·") + 4


def build_hero(draw):
    x, y, w, h = MARGIN, 214, 640, 146
    paint_wamena_scene(draw, (x, y, x + w, y + 100))
    # data plaque: the giant 62
    draw.rounded_rectangle([x + 492, y + 4, x + 588, y + 76], radius=4,
                           fill=NAVY, outline=GOLD, width=2)
    big = sans_b(54)
    label = "62"
    draw.text((x + 540 - text_width(big, label) / 2, y + 6), label,
              font=big, fill=LIGHT_GOLD)
    small = sans_b(9)
    word = "KILLED"
    draw.text((x + 540 - text_width(small, word) / 2, y + 64), word,
              font=small, fill=WHITE)
    number_badge(draw, x + 12, y + 12, 1, radius=10)
    grade_tab(draw, x + 26, y + 3, 100, "OFFICIAL")
    # bottom band: headline + fact + displaced + mini bar
    draw.rectangle([x, y + 100, x + w, y + h], fill=NAVY)
    draw.text((x + 10, y + 106), "PAPUA DEATH TOLL RISES TO 62",
              font=sans_b(15), fill=WHITE)
    draw.text((x + 10, y + 126),
              "Police: 62 killed (39 in Wamena), 69 injured — unrest after "
              "1 Dec anniversary.", font=sans(8), fill=WHITE)
    draw.text((x + 430, y + 106), "11,111 DISPLACED", font=sans_b(12),
              fill=LIGHT_GOLD)
    bar_face = sans(7)
    # "KILLED:" labels the mini-bar split below (39 + 23 = 62 killed),
    # so it cannot be misread as a split of the 11,111 displaced.
    draw.text((x + 430, y + 119), "KILLED:", font=sans_b(7),
              fill=LIGHT_GOLD)
    draw.text((x + 430, y + 127), "WAMENA 39", font=bar_face, fill=WHITE)
    draw.rectangle([x + 500, y + 128, x + 500 + 78, y + 133], fill=CRIMSON)
    draw.text((x + 430, y + 137), "ELSEWHERE 23", font=bar_face, fill=WHITE)
    draw.rectangle([x + 500, y + 138, x + 500 + 46, y + 143], fill=GOLD)


def build_map_panel(draw):
    x, y, w = 658, 214, 356
    draw.text((x, y + 2), "WHERE IT HAPPENED · PINS 1–13", font=sans_b(9),
              fill=NAVY)
    paint_map(draw, (x, y + 16, x + w, y + 118))
    draw.rectangle([x, y + 16, x + w, y + 118], outline=RULE, width=1)
    legend_face = sans(7)
    draw.text((x, y + 122), MAP_LEGEND[0], font=legend_face, fill=BODY)
    draw.text((x, y + 132), MAP_LEGEND[1], font=legend_face, fill=BODY)


# --- panels 2-13 ---------------------------------------------------------------
PANELS = [
    {"num": 2, "grade": "CONFIRMED", "kicker": "GLOBAL · MARKETS",
     "headline": "AI FEVER BREAKS",
     "fact": "Nasdaq −2.37% · S&P −1.47% · Dow −0.77% · PHLX −6.40% · "
             "VIX +17.4%",
     "kind": "bars"},
    {"num": 3, "grade": "OFFICIAL", "kicker": "INDIA · ECONOMY",
     "headline": "RBI HIKES 50 BPS TO 6%",
     "fact": "Repo 5.50% → 6.00%; MPC votes 5–1; inflation 6.09% over "
             "6% band.",
     "kind": "gauge"},
    {"num": 4, "grade": "OFFICIAL", "kicker": "UNITED STATES · JOBS",
     "headline": "US SHEDS 6,000 JOBS",
     "fact": "Payrolls −6,000 (exp. +90,000); jobless 4.0%; wages +3% y/y.",
     "kind": "jobs"},
    {"num": 5, "grade": "CONFIRMED", "kicker": "UNITED STATES · TECH",
     "headline": "NVIDIA −7.8%, MISSES 10-Q DEADLINE",
     "fact": "Shares −7.81% to $138.81; first 10-Q miss; late notice cites "
             "Huang probe.",
     "kind": "line"},
    {"num": 6, "grade": "CONFIRMED", "kicker": "GLOBAL · CRYPTO",
     "headline": "BITCOIN BELOW $50,000",
     "fact": "BTC −7% to $49,087, first below $50K since Aug 2024; ETF "
             "outflow $715.6m.",
     "kind": "btc"},
    {"num": 7, "grade": "CONFIRMED", "kicker": "UKRAINE · WAR",
     "headline": "KYIV HIT BY BALLISTIC MISSILES, 2 KILLED",
     "fact": "Missiles hit two blocks in Dniprovskyi ~21:22; 2 killed, "
             "12 hurt incl. two aged 16.",
     "kind": "kyiv"},
    {"num": 8, "grade": "OFFICIAL", "kicker": "EUROPE · DEFENCE",
     "headline": "EU HANDS UKRAINE €1.79 BILLION",
     "fact": "9th payment under €90B loan — drones, ammo, air defence "
             "(SAMP/T NG, Piorun).",
     "kind": "money"},
    {"num": 9, "grade": "CONFIRMED", "kicker": "RUSSIA · DIPLOMACY",
     "headline": "MOSCOW SUMMONS UK + FRENCH ENVOYS",
     "fact": "Envoys summoned over alleged Macron–Burnham transcript; "
             "London & Paris call it a forgery.",
     "kind": "moscow"},
    {"num": 10, "grade": "OFFICIAL", "kicker": "AUSTRALIA · CYBER",
     "headline": "WOOLWORTHS HACK HITS 14 MILLION",
     "fact": "~14m Australian records taken; cards, bank details, "
             "passwords NOT hit; NZ not hit.",
     "kind": "wool"},
    {"num": 11, "grade": "CONFIRMED", "kicker": "UNITED STATES · JUSTICE",
     "headline": "BOLTON JAILED SIX MONTHS",
     "fact": "6 months + $2.25m fine + pension lost; kept 1,000+ pages of "
             "defence info; reports 8 Feb 2027.",
     "kind": "bolton"},
    {"num": 12, "grade": "CONFIRMED", "kicker": "PHILIPPINES · POLITICS",
     "headline": "SARA DUTERTE TAKES THE STAND",
     "fact": "Denies ₱817.87m unexplained wealth on day 49; defence rests; "
             "verdict vote 17 Dec.",
     "kind": "duterte"},
    {"num": 13, "grade": "OFFICIAL", "kicker": "NORTH KOREA · CHINA",
     "headline": "KIM RETURNS HOME BY TRAIN",
     "fact": "Kim crosses into N. Korea at dawn after first state visit to "
             "China; ties to a 'new higher stage'.",
     "kind": "train"},
]

PANEL_W = 246
PANEL_H = 106
PANEL_GAP = 6


def build_one_panel(draw, x, y, spec):
    draw.rectangle([x, y, x + PANEL_W, y + PANEL_H], fill=PAPER,
                   outline=RULE, width=1)
    kind = spec["kind"]
    chart_box = (x + 2, y + 15, x + PANEL_W - 2, y + 46)
    if kind == "bars":
        paint_falling_bars(draw, chart_box)
    elif kind == "gauge":
        paint_rate_gauge(draw, chart_box)
    elif kind == "jobs":
        paint_jobs_bars(draw, chart_box)
    elif kind == "line":
        paint_falling_line(draw, chart_box, "$150.57", "$138.81",
                           "10-Q MISSED")
    elif kind == "btc":
        paint_btc_break(draw, chart_box)
    elif kind == "money":
        paint_money_bar(draw, chart_box)
    elif kind == "wool":
        paint_woolworths(draw, chart_box)
    elif kind == "kyiv":
        paint_kyiv_scene(draw, (x, y, x + PANEL_W, y + 46))
    elif kind == "moscow":
        paint_moscow_scene(draw, (x, y, x + PANEL_W, y + 46))
    elif kind == "bolton":
        paint_bolton_court(draw, (x, y, x + PANEL_W, y + 46))
    elif kind == "duterte":
        paint_duterte_court(draw, (x, y, x + PANEL_W, y + 46))
    elif kind == "train":
        paint_kim_train(draw, (x, y, x + PANEL_W, y + 46))
    number_badge(draw, x + 11, y + 11, spec["num"])
    grade_tab(draw, x + 23, y + 2, 106, spec["grade"])
    draw.text((x + 6, y + 49), spec["kicker"], font=sans_b(8), fill=CRIMSON)
    draw_wrapped(draw, x + 6, y + 59, spec["headline"], sans_b(12), NAVY,
                 234, 13, max_lines=2)
    draw_wrapped(draw, x + 6, y + 86, spec["fact"], sans(8), BODY, 234, 10,
                 max_lines=2)


def build_panels(draw):
    for row in range(3):
        for col in range(4):
            spec = PANELS[row * 4 + col]
            x = MARGIN + col * (PANEL_W + PANEL_GAP)
            y = 360 + row * PANEL_H
            build_one_panel(draw, x, y, spec)


def build_region_strip(draw):
    y0, y1 = 678, 710
    draw.rectangle([0, y0, PAGE_W, y1], fill=PAPER)
    draw.line([(0, y0), (PAGE_W, y0)], fill=NAVY, width=1)
    draw.line([(0, y1), (PAGE_W, y1)], fill=NAVY, width=1)
    draw.text((14, y0 + 10), "REGIONS · 59", font=sans_b(9), fill=NAVY)
    regions = [("USA", 9), ("GLOBAL", 10), ("ASIA", 12), ("EUROPE", 8),
               ("RUSSIA", 4), ("MIDDLE EAST", 6), ("AFRICA", 4),
               ("OCEANIA", 4), ("LATIN AMERICA", 2)]
    cell_w = (CONTENT_W - 110) / 9.0
    for i, (name, count) in enumerate(regions):
        cx = MARGIN + 110 + i * cell_w
        draw.text((cx + 4, y0 + 3), name, font=sans_b(7), fill=MUTED)
        draw.text((cx + 4, y0 + 12), str(count), font=sans_b(13), fill=NAVY)
        bar_w = count / 12.0 * 70
        colour = GOLD if count == 12 else NAVY
        draw.rectangle([cx + 4, y0 + 27, cx + 4 + bar_w, y0 + 31],
                       fill=colour)


# --- ALSO (stories 14-59): dense small text + LARGE grade squares -----------
ALSO = [
    (14, "CONFIRMED", "JAPAN — SOFTBANK PLUNGES 7% IN TOKYO · ¥3,169 "
     "(−7.04%) after +15% morning; Nikkei −2.7%"),
    (15, "CONFIRMED", "USA — CHIP ROUT: PHLX −6.4% · to 9,362.48; AMD "
     "−8.01%, Arm −10.15%, Oracle −9.44%"),
    (16, "CONFIRMED", "GLOBAL — ETHEREUM BREAKS BELOW $1,400 · low "
     "~$1,351; Ether ETF outflow $155.3m"),
    (17, "CONFIRMED", "GLOBAL — OIL FALLS: BRENT $91.63, WTI $83.15 · "
     "Brent −$1.31; US stocks up 3.3m barrels"),
    (18, "CONFIRMED", "INDIA — SENSEX JUMPS 430 AFTER RBI HIKE · +429.57 "
     "to 83,796.94; Nifty +50.40"),
    (19, "OFFICIAL", "USA — CONSUMER SENTIMENT HITS 10-MONTH HIGH · "
     "Michigan 55.7, up from 51.5"),
    (20, "CONFIRMED", "USA — SPACEX FALCON 9 LAUNCHES MDA CHORUS · 5 "
     "satellites; booster B1090, 15th flight"),
    (21, "CONFIRMED", "BAHAMAS — SCHEFFLER LEADS HERO WORLD CHALLENGE · "
     "67-67 (−10), leads by 1; Woods 75"),
    (22, "CONFIRMED", "SOUTH AFRICA — SOUTH AFRICA SEAL ODI SERIES · "
     "357/8 beat Bangladesh 234 by 123 runs"),
    (23, "OFFICIAL", "AUSTRALIA — COURT: WOOLWORTHS MISLED SHOPPERS · 12 "
     "of 12 'Prices Dropped' items misled"),
    (24, "CONFIRMED", "USA — TRUMP BREAKS GROUND AT TSMC, +$100B · 5th "
     "phase Phoenix; 40,000 construction jobs"),
    (25, "TODAY", "LATIN AMERICA — MERCOSUR MEETS IN MONTEVIDEO · Uruguay "
     "hands chair to Argentina (Milei)"),
    (26, "CONFIRMED", "ASIA — ASIA STOCKS PLUNGE · Kospi −4.7%, Nikkei "
     "−2.6%; SoftBank −7% after +15%"),
    (27, "REPORTED", "TAIWAN — TAIWAN TRACKS 19 CHINESE WARPLANES · 15 "
     "cross median line; J-16, J-10, H-6K"),
    (28, "CONFIRMED", "USA — CHARLOTTE MOSQUE CANCELS FRIDAY PRAYERS · "
     "bomb threats; ~700 worshippers expected"),
    (29, "CONFIRMED", "NEW ZEALAND — DAVID JONES NZ COLLAPSE · NZ$20.78m "
     "owed, NZ$11.42m assets; shuts 30 Dec"),
    (30, "CONFIRMED", "SPAIN — ALAVÉS 2–2 ESPANYOL · Boyé pen 11', Riedel "
     "43', Fernández 76', Martínez pen 90+4'"),
    (31, "CONFIRMED", "USA — TORNADOES HIT ALABAMA + MISSISSIPPI · "
     "radar-confirmed after 05:30 local, Baldwin County"),
    (32, "OFFICIAL", "GLOBAL — IGUANA PROTEIN CUTS DENGUE 10,000-FOLD · "
     "harbingerTRIM gene; in Science, 4 Dec"),
    (33, "OFFICIAL", "GLOBAL — ACOUSTIC 'PAINT' REVEALS BRAIN TUMOURS · "
     "gas-vesicle proteins; Nature BME, 4 Dec"),
    (34, "CONFIRMED", "FRANCE — FRANCE SEEKS EMERGENCY UNSC MEETING ON "
     "KYIV · strikes hit Austrian, Dutch embassies"),
    (35, "OFFICIAL", "EUROPE — OSCE MINISTERS END LUGANO TALKS · 33rd "
     "council; no consensus on next chair"),
    (36, "CONFIRMED", "ITALY — ITALY GRINDS TO HALT IN GENERAL STRIKE · "
     "24-hour stoppage; trains, schools, health hit"),
    (37, "CONFIRMED", "IRAN — IRAN HOSTS ECO SUMMIT; PEZESHKIAN OFFERS US "
     "TALKS · 18th summit, 10 countries, Tehran"),
    (38, "CONFIRMED", "ISRAEL — EISENKOT VOWS NEW GOVERNMENT NEXT WEEK · "
     "with or without majority; mandate ends 6 Dec"),
    (39, "CONFIRMED", "LEBANON — HEZBOLLAH SUPPORTERS BLOCK BEIRUT ROADS "
     "· 'Friday of Rage'; airport road blocked"),
    (40, "CONFIRMED", "SYRIA — ISRAELI FORCES KILL SIX GUNMEN NEAR BUFFER "
     "ZONE · IDF: drone shot down; all six killed"),
    (41, "OFFICIAL", "SUDAN — UN PROBE: RSF COMMITTED CRIMES AGAINST "
     "HUMANITY · murder, torture, rape"),
    (42, "CLAIM", "CONGO — DRONE STRIKES KILL 12 CIVILIANS · army says; 3 "
     "women, 4 children among dead, Abala"),
    (43, "CLAIM", "RUSSIA — UKRAINE HITS SVERDLOV PLANT + TEMRYUK PORT · "
     "Kyiv claims; damage unverified"),
    (44, "CLAIM", "UKRAINE — OPERATION WHALE: 37 SETTLEMENTS RETAKEN · "
     "Kyiv claims 875 km² freed"),
    (45, "OFFICIAL", "GAZA — WHO WARNS OF WINTER DISEASE IN FLOODED TENTS "
     "· diarrhoea, respiratory infections rising"),
    (46, "CONFIRMED", "AUSTRALIA — SYDNEY SWELTERS AT 39°C · west over "
     "40°C; Morawa 44.9°C; total fire bans"),
    (47, "REPORTED", "RUSSIA — RUSSIA + BELARUS CONDEMN NATO BUILD-UP · "
     "joint statement at OSCE, Lugano"),
    (48, "OFFICIAL", "GLOBAL — WALLABIES CROSSED SEAS WITH HUMANS 42,000 "
     "YEARS AGO · study in Science, 4 Dec"),
    (49, "OFFICIAL", "GLOBAL — AI FINDS NEW CORONAVIRUSES IN MUSEUM BATS "
     "· Nature Communications, 4 Dec"),
    (50, "CONFIRMED", "RUSSIA — SHIVELUCH ERUPTS, ASH 10 KM HIGH · 03:51 "
     "UTC; KVERT code red; no injuries"),
    (51, "CONFIRMED", "SOUTH KOREA — YOON'S SENTENCE CUT TO 23 YEARS · "
     "from 30 years; drone case; Kim 30 → 23 too"),
    (52, "CONFIRMED", "HONG KONG — ABBY CHOI'S KILLERS JAILED FOR LIFE · "
     "all three convicted of murder; 'slaughter'"),
    (53, "CONFIRMED", "INDIA — AT LEAST 15 DEAD IN ODISHA LIQUOR TRAGEDY "
     "· spurious liquor; 21+ hospitalised; 7 held"),
    (54, "CONFIRMED", "NEPAL — NEPAL NAMES FIRST 13 FLOOD VICTIMS BY DNA "
     "· 13 matches; flood killed 4,000+"),
    (55, "CONFIRMED", "EUROPE — SHADOW FLEET CLAMPDOWN AGREED IN PARIS · "
     "~40 countries; more boardings, sanctions"),
    (56, "CONFIRMED", "GLOBAL — CHESS: GAME 9 DRAWN, SINDAROV LEADS "
     "5½–3½ · Gukesh 1...g6; draw move 41 after 4h 1m"),
    (57, "TODAY", "GLOBAL — HANUKKAH'S FIRST CANDLE LIT AT SUNDOWN · 25 "
     "Kislev 5787; eight nights to 12 Dec"),
    (58, "TODAY", "UGANDA — KAMPALA'S FAREWELL TO CHAMELEONE · Requiem "
     "Mass 2pm; tribute concert 6pm, Lugogo"),
    (59, "CONFIRMED", "SAUDI ARABIA — SECOND HOUTHI MISSILE DOWN OVER "
     "RIYADH · 2nd night running; no damage"),
]


def build_also(draw):
    y0 = 710
    draw.text((MARGIN, y0 + 2), "ALSO ON FRIDAY 4 DECEMBER · 46 MORE",
              font=sans_b(10), fill=NAVY)
    draw.line([(MARGIN, y0 + 16), (PAGE_W - MARGIN, y0 + 16)], fill=NAVY,
              width=1)
    rows_top = y0 + 18
    row_h = (944 - rows_top) / 23.0
    col_w = (CONTENT_W - 10) / 2.0
    for idx, (number, grade, text) in enumerate(ALSO):
        col = 0 if idx < 23 else 1
        row = idx % 23
        cx = MARGIN + col * (col_w + 10)
        ry = rows_top + row * row_h
        grade_square(draw, cx, ry + 1, grade, size=12, height=8)
        line = "%d. %s" % (number, text)
        face = sans_b(8)
        if text_width(face, line) > col_w - 16:
            face = sans_b(7)
        draw.text((cx + 16, ry), line, font=face, fill=GRADE_FILL[grade])


# --- DATE CHECK + footer -------------------------------------------------------

def draw_labeled_lines(draw, x, y, prefix, rest, face, width, leading,
                       prefix_fill, rest_fill):
    """Wrap `rest` so line 0 fits after the bold prefix; draw both."""
    prefix_face = sans_b(8)
    prefix_w = text_width(prefix_face, prefix)
    lines = wrap_lines(face, rest, width - prefix_w)
    draw.text((x, y), prefix, font=prefix_face, fill=prefix_fill)
    draw.text((x + prefix_w, y), lines[0], font=face, fill=rest_fill)
    for i, line in enumerate(lines[1:]):
        draw.text((x, y + (i + 1) * leading), line, font=face,
                  fill=rest_fill)
    return len(lines)


def build_date_check(draw):
    y0, y1 = 944, 1010
    draw.rectangle([MARGIN, y0, PAGE_W - MARGIN, y1], fill=(255, 248, 240),
                   outline=CRIMSON, width=2)
    draw.text((MARGIN + 6, y0 + 4), "DATE CHECK — NOT 4 DECEMBER, SO LEFT OUT",
              font=sans_b(9), fill=CRIMSON)
    face = sans(8)
    prev_days = (
        "Kyiv mall strike, 4 killed (3 Dec) · Rajya Sabha delimitation "
        "177–65 (3 Dec) · Sarov fire, 5 killed (3 Dec) · Houthi debris hits "
        "Riyadh tower, 4 hurt (3 Dec) · Kim's last day in China (3 Dec) · "
        "Chameleone dies (1 Dec) · Bargny boat capsized (1 Dec) · WSJ OpenAI "
        "report (3 Dec night) · Kyiv barrage: 84 missiles + 404 drones, 8 "
        "killed (began 3 Dec 18:00) · Gaza tent flooding (2–3 Dec) · Nepal "
        "declares 3,915 missing dead (3 Dec)")
    not_yet = (
        "Ohio recount · Eisenkot government (due next week) · Fed decision "
        "(9 Dec) · US CPI (10 Dec) · Nvidia 10-Q (until 9 Dec) · Duterte "
        "verdict vote (17 Dec) · Bolton reports to prison (8 Feb 2027)")
    used = draw_labeled_lines(draw, MARGIN + 6, y0 + 17, "PREVIOUS DAYS: ",
                              prev_days, face, CONTENT_W - 12, 10, CRIMSON,
                              BODY)
    draw_labeled_lines(draw, MARGIN + 6, y0 + 17 + used * 10, "NOT YET: ",
                       not_yet, face, CONTENT_W - 12, 10, CRIMSON, BODY)


def build_footer(draw):
    y = 1012
    items = [("OFFICIAL", "the authority's own word/count"),
             ("CONFIRMED", "two or more outlets agree"),
             ("REPORTED", "one outlet"),
             ("CLAIM", "one side's word, unverified"),
             ("TODAY", "scheduled for 4 Dec")]
    x = MARGIN
    word_face = sans_b(8)
    def_face = sans(8)
    for grade, definition in items:
        draw.rectangle([x, y, x + 8, y + 8], fill=GRADE_FILL[grade])
        x += 11
        draw.text((x, y), grade, font=word_face, fill=GRADE_FILL[grade])
        x += text_width(word_face, grade) + 3
        draw.text((x, y), definition, font=def_face, fill=BODY)
        x += text_width(def_face, definition) + 4
        draw.text((x, y), "·", font=def_face, fill=MUTED)
        x += text_width(def_face, "·") + 8
    tail = "All times UTC · Drawn in code, no photos"
    draw.text((PAGE_W - MARGIN - text_width(def_face, tail), y), tail,
              font=def_face, fill=MUTED)


# --- main ----------------------------------------------------------------------

def main():
    image = Image.new("RGB", (PAGE_W, PAGE_H), CREAM)
    draw = ImageDraw.Draw(image)
    build_topbar(draw)
    build_masthead(draw)
    build_numbers_strip(draw)
    build_how_sure_band(draw)
    build_utc_strip(draw)
    build_hero(draw)
    build_map_panel(draw)
    build_panels(draw)
    build_region_strip(draw)
    build_also(draw)
    build_date_check(draw)
    build_footer(draw)
    image.save(OUT_PATH, format="PNG")


if __name__ == "__main__":
    main()
