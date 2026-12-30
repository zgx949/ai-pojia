"""Scalable, local artwork shared by the launcher and desktop window."""

from functools import lru_cache

from PIL import Image, ImageDraw

WIDTH, HEIGHT = 560, 514
BG = "#f4f7fa"
INK = "#102d44"
MUTED = "#516b7e"
TEAL = "#007e76"


@lru_cache(maxsize=5)
def app_icon(size: int) -> Image.Image:
    """Draw the terminal shield at icon resolution without any font dependency."""
    img = Image.new("RGBA", (1024, 1024))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((30, 30, 994, 994), radius=224, fill="#0f2e47")
    for offset, fill in ((102, "#168c92"), (53, "#42dec4"), (0, "#17445e")):
        outline = [(512, 130), (860, 250)]
        for i in range(33):
            t = i / 32
            x = round(860 - 348 * t ** 2)
            y = round(395 + 270 * t + 115 * t ** 2)
            outline.append((x, y))
        outline += [(1024 - x, y) for x, y in reversed(outline[1:-1])]
        outline = [(x, y + offset) for x, y in outline]
        d.polygon(outline, fill)
        if not offset:
            d.line(outline + [outline[0]], fill="#72ecda", width=12, joint="curve")
    for points, color in [([(350, 318), (480, 448), (350, 578)], "#f5ffff"),
                          ([(523, 571), (682, 571)], "#69f2d4")]:
        d.line(points, fill=color, width=67, joint="curve")
        for x, y in points:
            d.ellipse((x-33, y-33, x+33, y+33), fill=color)
    return img.resize((size, size), Image.Resampling.LANCZOS)


def panel(scale: float, state: str, marks: tuple, busy: bool) -> Image.Image:
    """Render shapes at high resolution. Tk draws all text using the OS fonts."""
    n = 3
    img = Image.new("RGB", (WIDTH * n, HEIGHT * n), BG)
    d = ImageDraw.Draw(img)

    def box(rect, radius, fill, stroke=None):
        d.rounded_rectangle(tuple(round(v*n) for v in rect), radius*n, fill, stroke, n)

    def line(points, color=MUTED, width=1.7):
        coords = [(round(x*n), round(y*n)) for x, y in points]
        d.line(coords, color, round(width*n), joint="curve")

    logo = app_icon(44*n)
    img.paste(logo, (24*n, 19*n), logo)
    line([(442, 33), (442, 49)], "#cedbe3", 1)
    # Refresh arrow
    d.arc((462*n, 33*n, 478*n, 49*n), 12, 315, MUTED, 2*n)
    line([(477, 32), (477, 36), (472, 36)], MUTED, 2)

    # Header and switch
    box((24, 82, 536, 248), 20, "#102e47")
    for x in range(344, 523, 14):
        for y in range(96, 239, 14):
            color = "#20445a" if x < 395 else "#295169"
            d.ellipse(((x-1)*n, (y-1)*n, (x+1)*n, (y+1)*n), color)
    on = state == "on"
    accent = "#59ebcf" if on else "#abc4d6" if state == "off" else "#ffcd85"
    if busy:
        accent = "#abc4d6"
    box((49, 111, 57, 119), 4, accent)
    box((400, 135, 505, 193), 29, "#42dfbf" if on else "#48637a")
    x = 476 if on else 429
    box((x-23, 141, x+23, 187), 23, "#ffffff")
    if state in ("conflict", "partial", "attention"):
        line([(x, 155), (x, 166)], "#925711", 3)
        box((x-2, 170, x+2, 174), 2, "#925711")
    elif on:
        line([(x-10, 164), (x-3, 171), (x+10, 157)], TEAL, 3)
    else:
        line([(x-9, 164), (x+9, 164)], MUTED, 3)

    # Instruction picker and component rows
    box((24, 265, 536, 444), 17, "#ffffff", "#dee6ec")
    line([(45, 328), (514, 328)], "#e5edf2", 1)
    line([(491, 294), (497, 300), (503, 294)])
    line([(47, 294), (57, 289), (67, 294), (57, 299), (47, 294)], TEAL)
    line([(47, 299), (57, 304), (67, 299)], TEAL)
    box((48, 350, 66, 365), 3, None, MUTED)
    line([(52, 354), (55, 357), (52, 360)])
    line([(58, 360), (62, 360)])
    line([(48, 407), (57, 402), (66, 407), (66, 417), (57, 422), (48, 417), (48, 407)])
    line([(48, 407), (57, 412), (66, 407)])
    line([(57, 412), (57, 422)])
    for y, mark in zip((357, 412), marks):
        color = {"ready": "#e0f7f2", "missing": "#eef3f6"}.get(mark, "#fff1d9")
        box((409, y-14, 512, y+14), 14, color)
    # Location settings
    line([(28, 486), (28, 472), (35, 472), (38, 475), (47, 475), (47, 486), (28, 486)])
    return img.resize((round(WIDTH*scale), round(HEIGHT*scale)), Image.Resampling.LANCZOS)
