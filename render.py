#!/usr/bin/env python3
"""Draw the Saturday 28 November 2026 front page (1024x1024, PIL).

One dense newspaper page, drawn entirely in code: a giant serif
masthead, a region bar that adds up to the story count, a UTC timeline,
a numbers strip, three illustrated heroes, ten illustrated panels,
25 more dated briefs, a pinned world map, and an honest date-check box.
Every text block is measured before it is placed; any block that would
not fit raises instead of overflowing. Deterministic: same data, same
bytes. No network, no third-party code beyond Pillow at build time.
"""

import os
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "entry.png")

W, H = 1024, 1024
MX = 24
CW = W - 2 * MX

PAPER = (250, 244, 230)
PAPER2 = (244, 236, 218)
INK = (18, 18, 18)
RED = (178, 34, 34)
DARKRED = (139, 30, 30)
NAVY = (24, 48, 88)
TEAL = (0, 96, 100)
GREEN = (31, 92, 46)
GOLD = (176, 132, 30)
GREY = (92, 88, 80)
RULE = (120, 110, 95)
SEA = (206, 224, 231)
LAND = (216, 200, 163)
LANDEDGE = (170, 152, 115)
SCENE_BG = (232, 222, 196)

FONT_DIR = "/usr/share/fonts/truetype/dejavu"


def font(name, size):
    try:
        return ImageFont.truetype(os.path.join(FONT_DIR, name), size)
    except OSError:
        return ImageFont.load_default()


def serif_b(s):
    return font("DejaVuSerif-Bold.ttf", s)


def serif(s):
    return font("DejaVuSerif.ttf", s)


def serif_i(s):
    return font("DejaVuSerif-Italic.ttf", s)


def sans(s):
    return font("DejaVuSans.ttf", s)


def sans_b(s):
    return font("DejaVuSans-Bold.ttf", s)


def tw(d, text, f):
    return d.textlength(text, font=f)


def wrap(d, text, f, max_w, max_lines):
    words = text.split()
    lines, cur = [], ""
    for word in words:
        trial = word if not cur else cur + " " + word
        if tw(d, trial, f) <= max_w:
            cur = trial
        else:
            if not cur:
                raise ValueError("word too wide: %r" % word)
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        raise ValueError("needs %d lines, max %d: %r"
                         % (len(lines), max_lines, text))
    return lines


def block(d, x, y, lines, f, fill=INK, leading=None):
    if leading is None:
        leading = f.size + 3
    for line in lines:
        d.text((x, y), line, font=f, fill=fill)
        y += leading
    return y


def hline(d, x0, x1, y, fill=RULE, width=1):
    d.line([(x0, y), (x1, y)], fill=fill, width=width)


def badge(d, x, y, text, fill):
    f = sans_b(9)
    w = int(tw(d, text, f)) + 10
    d.rounded_rectangle([x, y, x + w, y + 15], radius=3, fill=fill)
    d.text((x + 5, y + 2), text, font=f, fill=(255, 255, 255))
    return w


# ---------------------------------------------------------------- scenes
# Each scene draws a small flat vector illustration inside (x, y, w, h).

def scene_blast(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=(62, 52, 44))
    cx, cy = x + w // 2, y + h // 2 - 6
    for r, col in ((46, (255, 176, 32)), (34, (255, 120, 20)),
                   (22, (255, 220, 120))):
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col)
    d.rectangle([x + w // 2 - 26, y + h - 26, x + w // 2 + 26, y + h - 8],
                fill=(120, 96, 70))
    d.rectangle([x + w // 2 - 18, y + h - 40, x + w // 2 + 18, y + h - 26],
                fill=(150, 122, 88))
    for dx in (-38, -14, 12, 34):
        d.line([(x + w // 2 + dx, y + h - 8), (x + w // 2 + dx, y + h - 2)],
               fill=(255, 200, 90), width=2)


def scene_vote(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=(36, 68, 120))
    # a ballot paper sliding into the box slot
    d.rectangle([x + w // 2 - 14, y + 8, x + w // 2 + 14, y + 34],
                fill=(255, 255, 255))
    d.line([(x + w // 2 - 8, y + 20), (x + w // 2 - 2, y + 27),
            (x + w // 2 + 9, y + 13)], fill=(31, 92, 46), width=3)
    d.rectangle([x + w // 2 - 34, y + h - 52, x + w // 2 + 34, y + h - 12],
                fill=(250, 244, 230))
    d.rectangle([x + w // 2 - 40, y + h - 60, x + w // 2 + 40, y + h - 52],
                fill=(178, 34, 34))
    d.rectangle([x + w // 2 - 8, y + h - 58, x + w // 2 + 8, y + h - 52],
                fill=(18, 18, 18))
    d.ellipse([x + w - 52, y + 14, x + w - 18, y + 48], fill=(255, 176, 32))


def scene_parliament(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=(24, 80, 70))
    roof = y + max(6, h // 4)
    d.polygon([(x + w // 2, y + 4), (x + w // 2 - 44, roof),
               (x + w // 2 + 44, roof)], fill=(250, 244, 230))
    d.rectangle([x + w // 2 - 40, roof, x + w // 2 + 40, y + h - 8],
                fill=(244, 236, 218))
    for i in range(4):
        cx = x + w // 2 - 30 + i * 20
        d.rectangle([cx, roof + 8, cx + 8, y + h - 14], fill=(24, 80, 70))
    d.rectangle([x + 10, y + h - 8, x + w - 10, y + h - 4],
                fill=(178, 34, 34))


def scene_shop(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=(139, 30, 30))
    top = y + max(6, h - 62)
    d.rectangle([x + w // 2 - 30, top, x + w // 2 + 30, y + h - 6],
                fill=(250, 244, 230))
    d.arc([x + w // 2 - 16, top - 14, x + w // 2 + 16, top + 12],
          180, 360, fill=(250, 244, 230), width=5)
    d.text((x + w // 2 - 22, top + 16), "$13.1bn", font=sans_b(13),
           fill=(139, 30, 30))
    d.text((x + w // 2 - 18, top + 34), "ONLINE", font=sans_b(10),
           fill=(18, 18, 18))


def scene_balloon(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=(140, 190, 220))
    d.ellipse([x + w // 2 - 26, y + 4, x + w // 2 + 26, y + h - 14],
              fill=(255, 120, 140))
    d.polygon([(x + w // 2 - 26, y + h // 2), (x + w // 2 - 40, y + h // 2 + 8),
               (x + w // 2 - 26, y + h // 2 + 8)], fill=(255, 120, 140))
    d.polygon([(x + w // 2 + 26, y + h // 2), (x + w // 2 + 40, y + h // 2 + 8),
               (x + w // 2 + 26, y + h // 2 + 8)], fill=(255, 120, 140))
    d.line([(x + w // 2, y + h - 14), (x + w // 2, y + h - 6)],
           fill=(90, 90, 90), width=2)
    d.rectangle([x + 8, y + h - 10, x + w - 8, y + h - 4], fill=(90, 90, 90))


def scene_scales(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=(24, 48, 88))
    d.line([(x + w // 2, y + 10), (x + w // 2, y + h - 16)],
           fill=(250, 244, 230), width=4)
    d.line([(x + 14, y + 18), (x + w - 14, y + 18)], fill=(250, 244, 230),
           width=4)
    for sx in (14, w - 14):
        d.line([(x + sx, y + 18), (x + sx, y + 44)], fill=(250, 244, 230),
               width=2)
        d.polygon([(x + sx - 14, y + 44), (x + sx + 14, y + 44),
                   (x + sx, y + 58)], fill=(255, 176, 32))
    d.rectangle([x + w // 2 - 22, y + h - 16, x + w // 2 + 22, y + h - 10],
                fill=(250, 244, 230))


def scene_drone(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=(40, 44, 60))
    d.ellipse([x + w // 2 - 14, y + h // 2 - 10, x + w // 2 + 14,
               y + h // 2 + 10], fill=(200, 200, 200))
    for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        px = x + w // 2 + sx * 26
        py = y + h // 2 + sy * 16
        d.line([(x + w // 2, y + h // 2), (px, py)], fill=(200, 200, 200),
               width=2)
        d.ellipse([px - 9, py - 3, px + 9, py + 3], fill=(255, 176, 32))
    for i in range(5):
        d.text((x + 8 + i * 12, y + h - 16), "*", font=sans_b(12),
               fill=(255, 220, 120))


def scene_shield(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=(120, 40, 30))
    d.polygon([(x + w // 2, y + 8), (x + w // 2 + 26, y + 18),
               (x + w // 2 + 26, y + 44), (x + w // 2, y + h - 10),
               (x + w // 2 - 26, y + 44), (x + w // 2 - 26, y + 18)],
              fill=(250, 244, 230))
    d.line([(x + w // 2 - 34, y + 22), (x + w // 2 + 34, y + 34)],
           fill=(178, 34, 34), width=4)
    d.line([(x + w // 2 - 30, y + 40), (x + w // 2 - 12, y + 52)],
           fill=(178, 34, 34), width=4)


def scene_clinic(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=(250, 244, 230))
    d.rectangle([x + 10, y + 26, x + w - 10, y + h - 10], fill=(255, 255, 255),
                outline=(24, 48, 88), width=2)
    d.rectangle([x + w // 2 - 5, y + 32, x + w // 2 + 5, y + 56],
                fill=(178, 34, 34))
    d.rectangle([x + w // 2 - 14, y + 41, x + w // 2 + 14, y + 51],
                fill=(178, 34, 34))
    d.rectangle([x + 10, y + 12, x + w - 10, y + 24], fill=(24, 48, 88))


def scene_chess(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=(232, 222, 196))
    s = (h - 16) // 4
    ox, oy = x + (w - 4 * s) // 2, y + 8
    for r in range(4):
        for c in range(4):
            if (r + c) % 2 == 0:
                d.rectangle([ox + c * s, oy + r * s, ox + (c + 1) * s,
                             oy + (r + 1) * s], fill=(18, 18, 18))
    d.ellipse([ox + 1 * s + 3, oy + 0 * s + 3, ox + 2 * s - 3, oy + 1 * s - 3],
              fill=(255, 255, 255), outline=(18, 18, 18))
    d.ellipse([ox + 2 * s + 3, oy + 3 * s + 3, ox + 3 * s - 3, oy + 4 * s - 3],
              fill=(18, 18, 18), outline=(255, 255, 255))


def scene_crowd(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=(176, 132, 30))
    for i in range(6):
        cx = x + 12 + i * 14
        d.ellipse([cx - 6, y + 14, cx + 6, y + 26], fill=(250, 244, 230))
        d.polygon([(cx - 9, y + h - 8), (cx - 9, y + 30), (cx + 9, y + 30),
                   (cx + 9, y + h - 8)], fill=(24, 48, 88))
    d.rectangle([x + w - 34, y + 8, x + w - 8, y + 30], fill=(178, 34, 34))
    d.text((x + w - 30, y + 12), "!", font=sans_b(14), fill=(255, 255, 255))


def scene_school(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=(31, 92, 46))
    mid = y + h // 2
    d.polygon([(x + 12, mid), (x + w // 2, y + 4), (x + w - 12, mid)],
              fill=(139, 30, 30))
    d.rectangle([x + 16, mid, x + w - 16, y + h - 6], fill=(250, 244, 230))
    d.rectangle([x + w // 2 - 7, mid + 8, x + w // 2 + 7, y + h - 6],
                fill=(24, 48, 88))
    d.rectangle([x + 24, mid + 4, x + 34, mid + 12], fill=(140, 190, 220))
    d.rectangle([x + w - 34, mid + 4, x + w - 24, mid + 12],
                fill=(140, 190, 220))


def scene_trophy(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=(0, 96, 100))
    mid = y + h // 2
    d.ellipse([x + w // 2 - 16, y + 4, x + w // 2 + 16, mid + 6],
              fill=(255, 200, 60))
    d.rectangle([x + w // 2 - 5, mid + 4, x + w // 2 + 5, mid + 12],
                fill=(255, 200, 60))
    d.rectangle([x + w // 2 - 15, mid + 12, x + w // 2 + 15, y + h - 4],
                fill=(255, 200, 60))
    d.arc([x + w // 2 - 28, y + 6, x + w // 2 - 8, y + 26], 90, 270,
          fill=(255, 200, 60), width=4)
    d.arc([x + w // 2 + 8, y + 6, x + w // 2 + 28, y + 26], 270, 90,
          fill=(255, 200, 60), width=4)


SCENES = [scene_blast, scene_vote, scene_parliament, scene_shop,
          scene_balloon, scene_scales, scene_drone, scene_shield,
          scene_clinic, scene_chess, scene_crowd, scene_school,
          scene_trophy]

# ---------------------------------------------------------------- data

HEROES = [
    ("BLAST BESIDE A SCHOOL KILLS 10 IN KUNAR",
     "Explosives depot beside a middle school in Asadabad blows up on "
     "Saturday morning; about 110 hurt, most of them pupils.",
     "AP / AL JAZEERA", "CONFIRMED", GREEN),
    ("TAIWAN VOTES: KMT 11, DPP 10",
     "Ruling DPP gains six places, taking Taichung, but the KMT holds "
     "Taipei; voters also back scrapping the nuclear-free policy.",
     "REUTERS / CEC", "OFFICIAL", NAVY),
    ("VICTORIA SWEEPS LABOR OUT",
     "Coalition landslide ends 12 years of Labor; Jess Wilson, 36, to be "
     "the first woman elected premier. Carroll loses his own seat.",
     "ABC / REUTERS", "OFFICIAL", DARKRED),
]

PANELS = [
    ("Black Friday: $13.1bn online, a record", "ADOBE / REUTERS", "OFFICIAL", GREEN),
    ("Macy's 100th parade marches \u2014 a day late", "AP", "CONFIRMED", NAVY),
    ("Court: Argentina can't halt Falklands oil", "REUTERS", "OFFICIAL", NAVY),
    ("Russia claims 1,246 drones downed", "REUTERS", "CLAIM", GOLD),
    ("Houthi missile aimed at Riyadh shot down", "SPA / AFP", "CONFIRMED", GREEN),
    ("Strike kills two MSF staff in Gaza City", "REUTERS / BBC", "REPORTED", TEAL),
    ("Chess: Gukesh\u2013Sindarov draw again, 2\u20132", "FIDE", "OFFICIAL", NAVY),
    ("Tirana clashes on Independence Day", "EURONEWS", "CONFIRMED", GREEN),
    ("Myanmar school strike kills 30 \u2014 reported", "REUTERS", "REPORTED", TEAL),
    ("Senegal reclaims AFCON title in court", "CAS", "OFFICIAL", NAVY),
]

ALSO = [
    ("Spain votes Sun; PP leads, Vox may be kingmaker", "Reuters"),
    ("US trade gap $149.5bn; imports hit record", "Census"),
    ("Steelers beat Broncos 27\u20135 on Black Friday", "NFL"),
    ("Brentford 4\u20130 Man Utd; Leeds 3\u20130 Coventry", "PL"),
    ("Colorado certifies vote; Boebert loses seat", "Co. SoS"),
    ("myColorado breach hits ~100,000 users", "Denver7"),
    ("Iowa blast tests: no lead rise in water", "EPA"),
    ("China flies 33 jets, 8 ships near Taiwan", "AP"),
    ("India police water-cannon Meta protest", "Reuters"),
    ("Bisleri sample fails; water crackdown widens", "Reuters"),
    ("Fashion orders shift Bangladesh to India", "Reuters"),
    ("Thailand to ban Myanmar mining chemicals", "Reuters"),
    ("Binance wins Bhutan hub approval", "Reuters"),
    ("Musk: Google eyes SpaceX computing power", "Reuters"),
    ("Mexico wage rise splits Sheinbaum, business", "Reuters"),
    ("Lula to name Alckmin security minister", "Reuters"),
    ("Sweden: Centre Party may unlock government", "Reuters"),
    ("Bukele's Haiti mission: fans, few results", "Reuters"),
    ("Glass Lewis backs Vail board vs Oasis", "Reuters"),
    ("Spurs edge Lakers into NBA Cup knockouts", "Reuters"),
    ("Egypt tanker-fire toll rises to 32", "Egypt Ind."),
    ("Nigeria boat capsizes; 24 dead in Bayelsa", "NEMA"),
    ("S&P lifts South Africa rating to BB+", "S&P"),
    ("State funeral for Mlambo-Ngcuka, 71", "S. Africa"),
    ("UN rights chief Turk seeks US visit", "Reuters"),
]

REGIONS = [("N AMERICA", 12, NAVY), ("S AMERICA", 2, TEAL),
           ("EUROPE", 6, (90, 60, 120)), ("AFRICA", 5, GOLD),
           ("MID EAST", 2, DARKRED), ("S ASIA", 5, GREEN),
           ("E ASIA", 2, (200, 80, 40)), ("SE ASIA", 2, (0, 130, 130)),
           ("OCEANIA", 1, (120, 90, 160)), ("GLOBAL", 1, GREY)]

NUMBERS = [("10", "students killed in the Kunar blast"),
           ("$13.1bn", "record Black Friday online sales"),
           ("1,246", "drones Russia claims it downed"),
           ("18\u20133", "ITLOS votes vs Argentina's bid"),
           ("11\u201310", "KMT\u2013DPP split in Taiwan's vote"),
           ("12 yrs", "of Labor rule ended in Victoria")]

TIMELINE = [("02:00", "Kunar blast reported"),
            ("07:00", "Victoria polls close"),
            ("08:00", "Taiwan polls close"),
            ("13:30", "Macy's parade steps off"),
            ("14:00", "Chess Game 4 begins"),
            ("15:48", "Black Friday $13.1bn confirmed")]

CONTINENTS = [
    [(-168, 66), (-140, 70), (-125, 72), (-110, 73), (-95, 80), (-85, 80),
     (-75, 72), (-65, 60), (-55, 47), (-60, 45), (-70, 42), (-75, 35),
     (-80, 26), (-85, 20), (-90, 15), (-95, 16), (-105, 20), (-115, 28),
     (-125, 40), (-125, 48), (-140, 60), (-155, 58), (-165, 60)],
    [(-80, 10), (-75, 5), (-80, -5), (-80, -15), (-70, -20), (-70, -30),
     (-65, -40), (-65, -52), (-68, -55), (-60, -45), (-50, -35), (-40, -25),
     (-35, -10), (-40, -5), (-50, 0), (-55, 5), (-60, 8), (-70, 10)],
    [(-17, 15), (-10, 30), (0, 36), (10, 37), (20, 32), (30, 31), (35, 28),
     (40, 15), (48, 11), (51, 10), (45, 0), (40, -10), (35, -20), (30, -30),
     (20, -35), (15, -30), (12, -18), (8, -5), (8, 4), (-8, 5), (-15, 10)],
    [(-10, 36), (-9, 43), (-2, 48), (-5, 50), (0, 51), (5, 53), (8, 57),
     (10, 59), (18, 56), (21, 55), (24, 60), (30, 70), (40, 68), (45, 60),
     (40, 55), (35, 50), (30, 46), (28, 41), (23, 36), (19, 40), (15, 44),
     (12, 44), (8, 44), (3, 42), (0, 40), (-2, 37)],
    [(30, 70), (45, 68), (60, 70), (75, 73), (90, 75), (110, 76), (130, 72),
     (150, 70), (170, 66), (178, 65), (170, 60), (160, 55), (150, 45),
     (140, 40), (130, 35), (127, 33), (122, 30), (120, 25), (110, 20),
     (105, 10), (100, 8), (95, 15), (90, 22), (85, 20), (80, 10), (77, 8),
     (72, 20), (65, 25), (60, 25), (55, 26), (50, 30), (45, 30), (40, 36),
     (35, 42), (30, 46)],
    [(113, -22), (114, -30), (115, -35), (120, -34), (125, -32), (130, -32),
     (135, -35), (140, -38), (145, -38), (150, -37), (153, -32), (153, -27),
     (150, -22), (146, -19), (142, -15), (142, -11), (137, -12), (135, -15),
     (132, -12), (130, -13), (126, -14), (122, -17), (118, -20)],
]

PINS = [(71, 35), (121, 25), (145, -38), (-74, 41), (-71, 42), (-59, -52),
        (30, 50), (47, 25), (34, 31), (6, 46), (20, 41), (95, 20),
        (-17, 15)]

DATE_CHECK = (
    "DATE CHECK \u2014 Every story above happened or was first reported on "
    "Saturday 28 November 2026 (any time zone). Two were reported today but "
    "happened earlier: the Myanmar school strike (Thu 26 Nov) and the Gaza "
    "MSF deaths (late Fri 27 Nov). LEFT OUT ON PURPOSE \u2014 first reported "
    "Fri 27 Nov: UN hunger-hotspots warning; Kenya cult leader's 123-death "
    "verdict; OpenAI countersues Apple; Air Force Cloud One breach; US ship "
    "disabled off Iran. Compiled 29 Nov 2026, about 06:40 WIB "
    "(23:40 UTC 28 Nov).")

FOOTER = ("Sources: AP \u00b7 Reuters \u00b7 BBC \u00b7 AFP \u00b7 ABC \u00b7 FIDE \u00b7 "
          "CEC \u00b7 Census \u00b7 Adobe \u00b7 NEMA \u00b7 S&P \u00b7 SPA \u00b7 "
          "Euronews \u00b7 CAS \u2014 drawn in code for make.fun "
          "news-image-20261128.")


def draw_map(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=SEA)
    d.rectangle([x, y, x + w, y + h], outline=RULE, width=1)

    def proj(lon, lat):
        px = x + (lon + 180.0) / 360.0 * w
        py = y + (90.0 - lat) / 180.0 * h
        return (px, py)

    for poly in CONTINENTS:
        d.polygon([proj(lon, lat) for lon, lat in poly], fill=LAND,
                  outline=LANDEDGE)
    for i, (lon, lat) in enumerate(PINS, start=1):
        px, py = proj(lon, lat)
        d.ellipse([px - 8, py - 8, px + 8, py + 8], fill=RED,
                  outline=(255, 255, 255), width=1)
        num = str(i)
        f = sans_b(8)
        d.text((px - tw(d, num, f) / 2, py - 5), num, font=f,
               fill=(255, 255, 255))


def render():
    img = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(img)

    # ---- masthead
    y = 10
    d.text((MX, y), "MAKE.FUN  \u00b7  THE DAY IN ONE PICTURE",
           font=sans_b(11), fill=RED)
    d.text((W - MX - tw(d, "SATURDAY EDITION", sans_b(11)), y),
           "SATURDAY EDITION", font=sans_b(11), fill=GREY)
    y = 24
    title = "THE WORLD IN ONE PAGE"
    tf = serif_b(54)
    if tw(d, title, tf) > CW:
        raise ValueError("masthead too wide")
    d.text((MX, y), title, font=tf, fill=INK)
    y = 84
    d.text((MX, y), "SATURDAY 28 NOVEMBER 2026", font=serif_b(24),
           fill=DARKRED)
    right = "38 STORIES FROM 10 REGIONS"
    d.text((W - MX - tw(d, right, sans_b(12)), y + 6), right,
           font=sans_b(12), fill=INK)
    hline(d, MX, W - MX, 110, fill=INK, width=2)
    hline(d, MX, W - MX, 114, fill=RED, width=3)

    # ---- strip
    y = 120
    strip = ("38 STORIES  \u2022  10 REGIONS  \u2022  12 FIELDS  \u2022  "
             "EVERY ONE DATED 28 NOVEMBER 2026")
    sf = sans_b(13)
    if tw(d, strip, sf) > CW:
        raise ValueError("strip too wide")
    d.text((MX + (CW - tw(d, strip, sf)) / 2, y), strip, font=sf, fill=INK)
    hline(d, MX, W - MX, 142, fill=RULE, width=1)

    # ---- region bar (must reconcile: sums to 38)
    total = sum(n for _, n, _ in REGIONS)
    if total != 38:
        raise ValueError("region bar sums to %d, not 38" % total)
    y = 148
    bx, bw = MX, CW
    for name, n, col in REGIONS:
        seg = bw * n / 38.0
        d.rectangle([bx, y, bx + seg, y + 20], fill=col)
        label = "%s %d" % (name.split()[0][:2], n)
        lf = sans_b(9)
        if tw(d, label, lf) <= seg - 4:
            d.text((bx + (seg - tw(d, label, lf)) / 2, y + 5), label,
                   font=lf, fill=(255, 255, 255))
        bx += seg
    d.text((MX, y + 24), "SHARE OF THE DAY, BY REGION \u2014 COUNTS ADD TO 38",
           font=sans_b(9), fill=GREY)

    # ---- UTC timeline (one compact line per point)
    y = 186
    d.text((MX, y), "THE DAY IN UTC", font=sans_b(10), fill=RED)
    hline(d, MX, W - MX, y + 16, fill=RULE, width=1)
    cell = CW / 6.0
    for i, (t, ev) in enumerate(TIMELINE):
        cx = MX + cell * i
        d.ellipse([cx + 6, y + 11, cx + 16, y + 21], fill=RED)
        lines = wrap(d, "%s  %s" % (t, ev), sans(9), cell - 8, 2)
        block(d, cx + 2, y + 24, lines, sans(9), fill=INK, leading=11)

    # ---- numbers strip
    y = 232
    d.rectangle([MX, y, W - MX, y + 52], fill=NAVY)
    cell = CW / 6.0
    for i, (num, lab) in enumerate(NUMBERS):
        cx = MX + cell * i
        if i:
            d.line([(cx, y + 8), (cx, y + 44)], fill=(255, 255, 255),
                   width=1)
        nf = serif_b(24)
        d.text((cx + (cell - tw(d, num, nf)) / 2, y + 4), num, font=nf,
               fill=(255, 220, 120))
        lines = wrap(d, lab, sans(8), cell - 12, 2)
        block(d, cx + 6, y + 32, lines, sans(8), fill=(255, 255, 255),
              leading=10)

    # ---- heroes
    y = 290
    d.text((MX, y), "TOP STORIES", font=sans_b(11), fill=RED)
    hy = y + 16
    hw = (CW - 2 * 12) / 3.0
    hh = 210
    for i, (head, dek, src, status, col) in enumerate(HEROES):
        hx = MX + i * (hw + 12)
        d.rectangle([hx, hy, hx + hw, hy + hh], fill=PAPER2,
                    outline=RULE, width=1)
        SCENES[i](d, hx + 1, hy + 1, hw - 2, 100)
        ty = hy + 106
        d.text((hx + 8, ty), "%d" % (i + 1), font=serif_b(26), fill=RED)
        lines = wrap(d, head, serif_b(17), hw - 46, 2)
        block(d, hx + 38, ty + 2, lines, serif_b(17), leading=19)
        ty += 42
        lines = wrap(d, dek, sans(11), hw - 16, 3)
        ty = block(d, hx + 8, ty, lines, sans(11), fill=(40, 40, 40),
                   leading=12)
        d.text((hx + 8, hy + hh - 20), src, font=sans_b(9), fill=GREY)
        badge(d, hx + hw - 8 - (int(tw(d, status, sans_b(9))) + 10),
              hy + hh - 21, status, col)

    # ---- panels (10, two rows of five)
    y = hy + hh + 14
    d.text((MX, y), "ALSO LEADING", font=sans_b(11), fill=RED)
    py = y + 16
    pw = (CW - 4 * 10) / 5.0
    ph = 112
    for row in range(2):
        for col_i in range(5):
            idx = row * 5 + col_i
            head, src, status, col = PANELS[idx]
            px = MX + col_i * (pw + 10)
            pyy = py + row * (ph + 6)
            d.rectangle([px, pyy, px + pw, pyy + ph], fill=PAPER2,
                        outline=RULE, width=1)
            SCENES[3 + idx](d, px + 1, pyy + 1, pw - 2, 50)
            ty = pyy + 54
            lines = wrap(d, head, serif_b(12), pw - 12, 3)
            ty = block(d, px + 6, ty, lines, serif_b(12), leading=13)
            d.text((px + 6, pyy + ph - 16), src, font=sans_b(8), fill=GREY)
            badge(d, px + pw - 8 - (int(tw(d, status, sans_b(9))) + 10),
                  pyy + ph - 17, status, col)

    # ---- ALSO list + map
    y = py + 2 * ph + 8 + 14
    d.text((MX, y), "ALSO ON SATURDAY 28 NOVEMBER", font=sans_b(11),
           fill=RED)
    d.text((MX + 660, y), "WHERE IT HAPPENED", font=sans_b(11), fill=RED)
    ay = y + 16
    col_w = 318
    for i, (text, src) in enumerate(ALSO):
        col_i = i // 13
        row = i % 13
        ax = MX + col_i * (col_w + 10)
        ayy = ay + row * 10
        num = "%d." % (14 + i)
        d.text((ax, ayy), num, font=sans_b(9), fill=RED)
        line = "%s \u2014 %s" % (text, src)
        if tw(d, line, sans(9)) > col_w - 22:
            raise ValueError("ALSO line too wide: %r" % line)
        d.text((ax + 20, ayy), line, font=sans(9), fill=INK)
    draw_map(d, MX + 660, ay, CW - 660, 13 * 10 - 2)

    # ---- date check
    y = ay + 13 * 10 + 8
    d.rectangle([MX, y, W - MX, y + 56], fill=(255, 250, 235),
                outline=DARKRED, width=1)
    lines = wrap(d, DATE_CHECK, sans(10), CW - 20, 4)
    block(d, MX + 10, y + 5, lines, sans(10), fill=INK, leading=12)

    # ---- footer (one line)
    y = y + 56 + 7
    if y + 12 > H:
        raise ValueError("footer overflows: y=%d" % y)
    if tw(d, FOOTER, sans(8)) > CW:
        raise ValueError("footer too wide")
    d.text((MX, y), FOOTER, font=sans(8), fill=GREY)

    img.save(OUT, format="PNG", optimize=True)
    print("wrote %s %dx%d" % (OUT, W, H))


if __name__ == "__main__":
    try:
        render()
    except ValueError as exc:
        sys.stderr.write("render.py: %s\n" % exc)
        sys.exit(1)
