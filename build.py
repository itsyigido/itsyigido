"""Builds the animated SVGs for the GitHub profile README.

    python3 -I build.py            # writes svg/*-dark.svg and svg/*-light.svg
    python3 -I build.py --avatar   # redraws photo.png from the site favicon first

Everything is plain SVG + CSS keyframes: GitHub shows README images through
<img>, which runs no JavaScript but does play CSS animations.
"""

import random
import sys
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).parent
OUT = ROOT / "svg"
PHOTO = ROOT / "photo.png"

THEMES = {
    "dark": {
        "empty": "#1f2329",
        "levels": ["#4b1d22", "#7d2229", "#b4252f", "#e8353f"],
        "text": "#e7e9ec",
        "muted": "#8d949e",
        "accent": "#ef4650",
        "border": "#30363d",
        "card": "#161a1f",
    },
    "light": {
        "empty": "#ebedf0",
        "levels": ["#f9c9cc", "#ef8c93", "#de3f49", "#b51d27"],
        "text": "#1f2328",
        "muted": "#59636e",
        "accent": "#c4222c",
        "border": "#d1d9e0",
        "card": "#f6f8fa",
    },
}

SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"

# 5x7 pixel font. Marks above the letter go in "top" (rows -3..-1),
# marks under the baseline in "bottom" (rows 7..8).
GLYPHS = {
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "B": ["####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."],
    "C": [".####", "#....", "#....", "#....", "#....", "#....", ".####"],
    "D": ["####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "G": [".####", "#....", "#....", "#.###", "#...#", "#...#", ".###."],
    "I": ["###", ".#.", ".#.", ".#.", ".#.", ".#.", "###"],
    "J": ["..###", "...#.", "...#.", "...#.", "#..#.", "#..#.", ".##.."],
    "K": ["#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"],
    "N": ["#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"],
    "O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "P": ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
    "R": ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
    "S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "U": ["#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "Y": ["#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."],
    " ": ["..", "..", "..", "..", "..", "..", ".."],
}
MARKS = {
    "İ": ("I", {"top": ["...", ".#.", "..."]}),
    "Ğ": ("G", {"top": ["#...#", ".###.", "....."]}),
    "Ş": ("S", {"bottom": ["..#..", ".##.."]}),
}


def glyph(ch):
    """Returns {(col, row): True} cells and width for one character."""
    base, marks = MARKS.get(ch, (ch, {}))
    rows = GLYPHS[base]
    cells = set()
    for r, line in enumerate(rows):
        cells |= {(c, r) for c, v in enumerate(line) if v == "#"}
    for r, line in enumerate(marks.get("top", [])):
        cells |= {(c, r - 3) for c, v in enumerate(line) if v == "#"}
    for r, line in enumerate(marks.get("bottom", [])):
        cells |= {(c, r + 7) for c, v in enumerate(line) if v == "#"}
    return cells, len(rows[0])


def text_cells(text, spacing=1):
    """Lays a word out in the pixel font: returns the lit cells and total width."""
    cells, x = set(), 0
    for i, ch in enumerate(text):
        g, w = glyph(ch)
        cells |= {(x + c, r) for c, r in g}
        x += w + (spacing if i < len(text) - 1 else 0)
    return cells, x


def style(theme, extra=""):
    """Shared CSS: cells pop from empty to their level; text rises in."""
    t = THEMES[theme]
    return f"""<style>
.c{{transform-box:fill-box;transform-origin:center;animation:pop .55s cubic-bezier(.3,1.6,.5,1) both}}
@keyframes pop{{0%{{fill:{t['empty']};transform:scale(1)}}35%{{transform:scale(.45)}}75%{{transform:scale(1.18)}}100%{{transform:scale(1)}}}}
.f{{animation:rise .7s ease-out both}}
@keyframes rise{{from{{opacity:0;transform:translateY(8px)}}to{{opacity:1;transform:none}}}}
{extra}
@media (prefers-reduced-motion:reduce){{.c,.f,.k{{animation:none!important}}}}
</style>"""


def svg(width, height, theme, body, extra_css="", label=""):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{escape(label)}">'
        f"{style(theme, extra_css)}{body}</svg>\n"
    )


def rect(x, y, size, fill, delay=None, rx=2):
    """An empty cell, or a lit one (class c) that animates in after `delay` seconds."""
    if delay is None:
        return f'<rect x="{x:.1f}" y="{y:.1f}" width="{size}" height="{size}" rx="{rx}" fill="{fill}"/>'
    return (
        f'<rect class="c" style="animation-delay:{delay:.2f}s" x="{x:.1f}" y="{y:.1f}" '
        f'width="{size}" height="{size}" rx="{rx}" fill="{fill}"/>'
    )


def header(theme, text="ITSYIGIDO"):
    """The name drawn into a contribution graph, lighting up left to right."""
    t = THEMES[theme]
    rng = random.Random(7)
    word, width = text_cells(text, spacing=2)
    pad, cell, pitch = 3, 11, 14
    lo, hi = min(r for _, r in word), max(r for _, r in word)
    cols, top, rows = width + pad * 2, pad - lo, hi - lo + 1 + pad * 2
    w, h = cols * pitch, rows * pitch + 28
    parts = []
    for row in range(rows):
        for col in range(cols):
            x, y = col * pitch, row * pitch
            c, r = col - pad, row - top
            near = any((c + dc, r + dr) in word for dc in (-1, 0, 1) for dr in (-1, 0, 1))
            if (c, r) in word:
                level = 3
            elif not near and rng.random() < 0.08:
                # Faint "contributions" around the name, never touching a letter.
                level = 0
            else:
                parts.append(rect(x, y, cell, t["empty"]))
                continue
            delay = 0.25 + col * 0.045 + rng.random() * 0.18
            parts.append(rect(x, y, cell, t["levels"][level], delay))
    # The "Less ▢▢▢▢ More" legend from GitHub's own graph.
    ly = rows * pitch + 10
    lx = w - 5 * pitch - 80
    parts.append(f'<text x="{lx - 8}" y="{ly + 10}" text-anchor="end" font-family="{SANS}" font-size="12" fill="{t["muted"]}">Less</text>')
    for i, color in enumerate([t["empty"], *t["levels"]]):
        parts.append(rect(lx + i * pitch, ly, cell, color))
    parts.append(f'<text x="{lx + 5 * pitch + 4}" y="{ly + 10}" font-family="{SANS}" font-size="12" fill="{t["muted"]}">More</text>')
    return svg(w, h, theme, "".join(parts), label=text)


def portrait_cells(n):
    """Downsamples photo.png to an n x n grid of colors (None where transparent)."""
    img = Image.open(PHOTO).convert("RGBA").resize((n, n), Image.Resampling.BOX)
    grid = []
    for y in range(n):
        row = []
        for x in range(n):
            r, g, b, a = img.getpixel((x, y))
            if a < 128:
                row.append(None)
            elif min(r, g, b) > 200:
                row.append("#ffffff")  # keep light strokes crisp after downsampling
            else:
                row.append(f"#{r:02x}{g:02x}{b:02x}")
        grid.append(row)
    return grid


def wrap(text, limit):
    lines, line = [], ""
    for word in text.split():
        if line and len(line) + 1 + len(word) > limit:
            lines.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    return lines + [line]


INTRO = (
    "I build projects that solve a real problem, from Garry's Mod server systems "
    "to AI apps that run entirely on your own computer. Turning an idea into a "
    "product people actually use is what excites me most."
)
NOW = "$ now building: Unidio, local AI lecture notes for macOS"


def intro(theme):
    """Pixel portrait on the left, text that builds itself on the right."""
    t = THEMES[theme]
    rng = random.Random(11)
    n, cell, pitch = 22, 11, 14
    w, h = 960, n * pitch + 4
    parts = []
    for y, row in enumerate(portrait_cells(n)):
        for x, color in enumerate(row):
            px, py = x * pitch, y * pitch + 2
            if color is None:
                parts.append(rect(px, py, cell, t["empty"]))
            else:
                # Diagonal wave from the top-left corner.
                parts.append(rect(px, py, cell, color, 0.2 + (x + y) * 0.04 + rng.random() * 0.12))

    tx = n * pitch + 44
    parts.append(f'<text class="f" style="animation-delay:.5s" x="{tx}" y="58" font-family="{SANS}" font-size="34" font-weight="700" fill="{t["text"]}">Hi, I\'m Yiğit Yaşar</text>')
    parts.append(f'<text class="f" style="animation-delay:.8s" x="{tx}" y="92" font-family="{SANS}" font-size="18" font-weight="600" fill="{t["accent"]}">Coding experiences, not dreams.</text>')
    for i, line in enumerate(wrap(INTRO, 66)):
        parts.append(
            f'<text class="f" style="animation-delay:{1.1 + i * 0.18:.2f}s" x="{tx}" y="{134 + i * 24}" '
            f'font-family="{SANS}" font-size="15.5" fill="{t["muted"]}">{escape(line)}</text>'
        )

    # Typed terminal line: a clip rect grows one character at a time.
    ty, char_w = h - 34, 9.05
    start = 2.2
    steps = len(NOW)
    widths = ";".join(f"{i * char_w:.1f}" for i in range(steps + 1))
    dur = steps * 0.045
    parts.append(
        f'<clipPath id="type-{theme}"><rect x="{tx}" y="{ty - 20}" height="30" width="0">'
        f'<animate attributeName="width" values="{widths}" calcMode="discrete" begin="{start}s" dur="{dur:.2f}s" fill="freeze"/>'
        f"</rect></clipPath>"
    )
    parts.append(f'<rect x="{tx - 14}" y="{ty - 24}" width="{w - tx + 14}" height="38" rx="8" fill="{t["card"]}" stroke="{t["border"]}"/>')
    parts.append(
        f'<text clip-path="url(#type-{theme})" x="{tx}" y="{ty}" font-family="{MONO}" font-size="15" fill="{t["text"]}">'
        f'<tspan fill="{t["accent"]}">$</tspan>{escape(NOW[1:])}</text>'
    )
    # Blinking block cursor that waits at the start, then follows the text.
    parts.append(
        f'<rect class="k" x="{tx}" y="{ty - 14}" width="8" height="17" fill="{t["accent"]}">'
        f'<animate attributeName="x" values="{";".join(f"{tx + i * char_w:.1f}" for i in range(steps + 1))}" '
        f'calcMode="discrete" begin="{start}s" dur="{dur:.2f}s" fill="freeze"/></rect>'
    )
    blink = ".k{animation:blink 1s steps(1) infinite}@keyframes blink{50%{opacity:0}}"
    return svg(w, h, theme, "".join(parts), blink, label="Hi, I'm Yiğit Yaşar. " + INTRO)


def heading(theme, word):
    """A section title in the pixel font, followed by a row of cells to the edge."""
    t = THEMES[theme]
    rng = random.Random(word)
    cells, width = text_cells(word)
    cell, pitch = 6, 8
    w, h = 960, 7 * pitch
    parts = []
    for c, r in sorted(cells):
        parts.append(rect(c * pitch, r * pitch, cell, t["levels"][3], 0.1 + c * 0.03 + rng.random() * 0.08, rx=1))
    col = width + 3
    while col * pitch + cell <= w:
        level = rng.choice([0, 0, 1, 1, 2])
        delay = 0.1 + col * 0.012
        parts.append(rect(col * pitch, 3 * pitch, cell, t["levels"][level], delay, rx=1))
        col += 1
    return svg(w, h, theme, "".join(parts), label=word.title())


STACK = ["Lua", "JavaScript", "TypeScript", "Python", "Java", "C#", "HTML & CSS", "React", "Node.js", "Electron"]


def stack(theme):
    """Tech chips that pop in one after another, wrapping to the width."""
    t = THEMES[theme]
    w, gap, chip_h = 960, 12, 38
    x = y = 0
    parts = []
    for i, name in enumerate(STACK):
        cw = 46 + len(name) * 8.6
        if x + cw > w:
            x, y = 0, y + chip_h + gap
        d = 0.2 + i * 0.09
        parts.append(
            f'<g class="f" style="animation-delay:{d:.2f}s">'
            f'<rect x="{x + .5}" y="{y + .5}" width="{cw:.1f}" height="{chip_h - 1}" rx="8" fill="{t["card"]}" stroke="{t["border"]}"/>'
            f"{rect(x + 14, y + 14, 10, t['levels'][3 - i % 3], d + 0.15)}"
            f'<text x="{x + 32}" y="{y + 24}" font-family="{SANS}" font-size="14.5" font-weight="600" fill="{t["text"]}">{escape(name)}</text></g>'
        )
        x += cw + gap
    return svg(w, y + chip_h + 1, theme, "".join(parts), label="Tech stack: " + ", ".join(STACK))


PROJECTS = [
    {
        "slug": "unidio",
        "title": "Unidio",
        "status": "solo project",
        "text": "A macOS app that records lectures, transcribes them live and turns them into notes, quizzes and exam guides with a local AI. No account, no cloud.",
        "tags": "Python · Whisper · local LLM · macOS",
    },
    {
        "slug": "gmodtr-website",
        "title": "GmodTR Website",
        "status": "live",
        "text": "The Turkish Garry's Mod server list with live player counts and voting. Team project: I worked on the UI and backend fixes.",
        "tags": "UI · Backend",
    },
    {
        "slug": "gmodtr-launcher",
        "title": "GmodTR Launcher",
        "status": "live",
        "text": "Desktop launcher for browsing Turkish Garry's Mod servers and joining with one click. Team project: UI and backend fixes.",
        "tags": "Desktop · UI · Backend",
    },
    {
        "slug": "gmtr-votereward",
        "title": "gmtr_votereward",
        "status": "open source",
        "text": "Automates gmod.tr server votes and hands out in-game rewards instantly, light enough to cause no server lag.",
        "tags": "Lua · Garry's Mod",
    },
]


def card(theme, p, index):
    """One project card: a strip of cells sweeps across the top, then the text."""
    t = THEMES[theme]
    rng = random.Random(p["slug"])
    w, h = 470, 178
    base = 0.2 + index * 0.15
    parts = [f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="12" fill="{t["card"]}" stroke="{t["border"]}"/>']
    cell, pitch = 8, 11
    for i in range((w - 40) // pitch + 1):
        level = rng.choice([0, 1, 1, 2, 3])
        parts.append(rect(20 + i * pitch, 20, cell, t["levels"][level], base + i * 0.018, rx=1.5))
    parts.append(f'<text class="f" style="animation-delay:{base + .3:.2f}s" x="20" y="64" font-family="{SANS}" font-size="20" font-weight="700" fill="{t["text"]}">{escape(p["title"])}</text>')
    pill_w = 16 + len(p["status"]) * 7.2
    parts.append(
        f'<g class="f" style="animation-delay:{base + .4:.2f}s">'
        f'<rect x="{w - 20 - pill_w:.1f}" y="47" width="{pill_w:.1f}" height="22" rx="11" fill="none" stroke="{t["accent"]}"/>'
        f'<text x="{w - 20 - pill_w / 2:.1f}" y="62" text-anchor="middle" font-family="{SANS}" font-size="12" font-weight="600" fill="{t["accent"]}">{escape(p["status"])}</text></g>'
    )
    for i, line in enumerate(wrap(p["text"], 60)[:3]):
        parts.append(f'<text class="f" style="animation-delay:{base + .5 + i * .1:.2f}s" x="20" y="{94 + i * 20}" font-family="{SANS}" font-size="13.5" fill="{t["muted"]}">{escape(line)}</text>')
    parts.append(f'<text class="f" style="animation-delay:{base + .9:.2f}s" x="20" y="{h - 18}" font-family="{MONO}" font-size="12" fill="{t["accent"]}">{escape(p["tags"])}</text>')
    return svg(w, h, theme, "".join(parts), label=f'{p["title"]}: {p["text"]}')


def draw_avatar():
    """Rasterises yigityasar.net's favicon (gradient circle with a Y) to photo.png."""
    size = 440
    grad = Image.new("RGBA", (size, size))
    top, bottom = (0xFF, 0x2D, 0x7A), (0x7C, 0x3A, 0xED)
    for y in range(size):
        for x in range(size):
            k = (x + y) / (2 * (size - 1))
            grad.putpixel((x, y), tuple(round(a + (b - a) * k) for a, b in zip(top, bottom)) + (255,))
    mask = Image.new("L", (size, size), 0)
    s = size / 100
    ImageDraw.Draw(mask).ellipse([2 * s, 2 * s, 98 * s, 98 * s], fill=255)
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    img.paste(grad, mask=mask)
    font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Bold.ttf", round(50 * s))
    ImageDraw.Draw(img).text((50 * s, 65 * s), "Y", font=font, fill="white", anchor="ms")
    img.save(PHOTO)


def main():
    if "--avatar" in sys.argv:
        draw_avatar()
    OUT.mkdir(exist_ok=True)
    for theme in THEMES:
        files = {
            "header": header(theme),
            "intro": intro(theme),
            "stack": stack(theme),
            "h-stack": heading(theme, "STACK"),
            "h-projects": heading(theme, "PROJECTS"),
            "h-contact": heading(theme, "CONTACT"),
        }
        for i, p in enumerate(PROJECTS):
            files[f"card-{p['slug']}"] = card(theme, p, i)
        for name, content in files.items():
            (OUT / f"{name}-{theme}.svg").write_text(content, encoding="utf-8")
    print(f"wrote {len(list(OUT.glob('*.svg')))} files to {OUT}")


if __name__ == "__main__":
    main()
