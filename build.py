"""Builds the animated SVGs for the GitHub profile README.

    python3 -I build.py            # writes svg/*-dark.svg and svg/*-light.svg

Everything is plain SVG with CSS keyframes: GitHub shows README images through
<img>, which runs no JavaScript but does play CSS animation.
"""

import json
import random
import re
from pathlib import Path
from xml.sax.saxutils import escape


ROOT = Path(__file__).parent
OUT = ROOT / "svg"
LOGO = ROOT / "logo.svg"  # yigityasar.net favicon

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


def staircase(name, lags, x, y, w, pitch, start, step, color="#fff"):
    """A mask shape that opens a grid area one column per `step` seconds, row r trailing by lags[r] columns.

    It is one polygon with a staircase edge that slides right in whole cells, so the
    browser moves a single element however many cells it uncovers.
    """
    steps = w // pitch + max(lags) + 1
    left = -(steps * pitch + w)
    pts = [(left, 0)]
    for r, lag in enumerate(lags):
        pts += [((1 - lag) * pitch, r * pitch), ((1 - lag) * pitch, (r + 1) * pitch)]
    pts.append((left, len(lags) * pitch))
    poly = " ".join(f"{px},{py}" for px, py in pts)
    # CSS steps(), not SMIL: Safari redraws the whole image on every SMIL step. The resting
    # transform is the end state, so with reduced motion the area is simply open.
    end = f"translateX({steps * pitch}px)"
    return (
        f"<style>.{name}{{transform:{end};animation:{name} {steps * step:.2f}s steps({steps}) {start}s both}}"
        f"@keyframes {name}{{from{{transform:none}}to{{transform:{end}}}}}"
        f"@media (prefers-reduced-motion:reduce){{.{name}{{animation:none!important}}}}</style>"
        f'<g transform="translate({x - pitch} {y})"><polygon class="{name}" points="{poly}" fill="{color}"/></g>'
    )


def mask(mask_id, x, y, w, h, *shapes):
    return f'<mask id="{mask_id}" maskUnits="userSpaceOnUse" x="{x}" y="{y}" width="{w}" height="{h}">{"".join(shapes)}</mask>'


def cells(by_color, size, rx=2):
    """Many same-sized rounded cells as one path per colour: the browser redraws a
    handful of elements per animation step instead of hundreds."""
    side = size - 2 * rx
    arc = f"a{rx},{rx} 0 0 1"
    return "".join(
        f'<path fill="{color}" d="'
        + "".join(f"M{x + rx},{y}h{side}{arc} {rx},{rx}v{side}{arc} -{rx},{rx}h-{side}{arc} -{rx},-{rx}v-{side}{arc} {rx},-{rx}z" for x, y in spots)
        + '"/>'
        for color, spots in by_color.items()
    )


def empty_grid(pattern_id, x, y, w, h, pitch, cell, color):
    """A whole grid of empty cells drawn as one pattern-filled rect."""
    return (
        f'<pattern id="{pattern_id}" width="{pitch}" height="{pitch}" patternUnits="userSpaceOnUse" x="{x}" y="{y}">'
        f'<rect width="{cell}" height="{cell}" rx="2" fill="{color}"/></pattern>'
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="url(#{pattern_id})"/>'
    )


def header(theme, text="ITSYIGIDO"):
    """The name drawn into a contribution graph.

    First every day of the graph fills in week by week with a random level, like
    a real year of commits; then a sweep passes left to right, dimming the days
    that are not part of a letter and lighting the ones that are.
    """
    t = THEMES[theme]
    rng = random.Random(7)
    word, width = text_cells(text, spacing=2)
    pad, cell, pitch = 3, 11, 14
    lo, hi = min(r for _, r in word), max(r for _, r in word)
    cols, top, rows = width + pad * 2, pad - lo, hi - lo + 1 + pad * 2
    w, h = cols * pitch, rows * pitch + 28
    shades = [t["empty"], *t["levels"]]  # 0 = no contributions, 4 = most
    table, name = {}, {}
    for row in range(rows):
        for col in range(cols):
            x, y = col * pitch, row * pitch
            c, r = col - pad, row - top
            near = any((c + dc, r + dr) in word for dc in (-1, 0, 1) for dr in (-1, 0, 1))
            if (c, r) in word:
                final = 4
            elif not near and rng.random() < 0.08:
                final = 1  # faint days left around the name, never touching a letter
            else:
                final = 0
            start = rng.choices(range(5), weights=[3, 3, 3, 2, 2])[0]
            if start:
                table.setdefault(shades[start], []).append((x, y))
            if final:
                name.setdefault(shades[final], []).append((x, y))
    gw, gh = cols * pitch, rows * pitch
    parts = [
        empty_grid(f"empty-{theme}", 0, 0, gw, gh, pitch, cell, t["empty"]),
        # The year fills in week by week: each column top to bottom, lower rows a little later.
        # Then a sweep passes left to right, wiping the year (black copy) and drawing the name.
        mask(f"fill-{theme}", 0, 0, gw, gh,
             staircase("fill", [round(r * 0.6) for r in range(rows)], 0, 0, gw, pitch, 0.1, 0.024),
             staircase("wipe", [0] * rows, 0, 0, gw, pitch, 2.1, 0.028, color="#000")),
        f'<g mask="url(#fill-{theme})">{cells(table, cell)}</g>',
        mask(f"sweep-{theme}", 0, 0, gw, gh, staircase("sweep", [0] * rows, 0, 0, gw, pitch, 2.1, 0.028)),
        f'<g mask="url(#sweep-{theme})">{cells(name, cell)}</g>',
    ]
    # The "Less ▢▢▢▢ More" legend from GitHub's own graph.
    ly = rows * pitch + 10
    lx = w - 5 * pitch - 80
    parts.append(f'<text x="{lx - 8}" y="{ly + 10}" text-anchor="end" font-family="{SANS}" font-size="12" fill="{t["muted"]}">Less</text>')
    for i, color in enumerate([t["empty"], *t["levels"]]):
        parts.append(rect(lx + i * pitch, ly, cell, color))
    parts.append(f'<text x="{lx + 5 * pitch + 4}" y="{ly + 10}" font-family="{SANS}" font-size="12" fill="{t["muted"]}">More</text>')
    return svg(w, h, theme, "".join(parts), label=text)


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
NOW = "$ now building: skills, agents & tools that make Claude smarter and better"


def logo(x, y, size, theme, start=0.2, step=0.04, pitch=14):
    """The site logo, revealed cell by cell in a diagonal wave from the top-left corner.

    One staircase-shaped mask slides right a cell at a time, so a whole diagonal of
    cells opens per step while the browser animates a single element.
    """
    inner = re.sub(r"^.*?<svg[^>]*>|</svg>\s*$", "", LOGO.read_text(), flags=re.S)
    view = re.search(r'viewBox="([^"]+)"', LOGO.read_text()).group(1)
    n = size // pitch
    return (
        mask(f"wave-{theme}", x, y, size, size, staircase("wave", list(range(n)), x, y, size, pitch, start, step))
        + f'<g mask="url(#wave-{theme})"><svg x="{x}" y="{y}" width="{size}" height="{size}" viewBox="{view}">{inner}</svg></g>'
    )


def intro(theme):
    """The site logo on the left, text that builds itself on the right."""
    t = THEMES[theme]
    n, pitch = 22, 14
    w, h = 960, n * pitch + 4
    parts = [logo(0, 2, n * pitch, theme)]

    tx = n * pitch + 44
    parts.append(f'<text class="f" style="animation-delay:.5s" x="{tx}" y="58" font-family="{SANS}" font-size="34" font-weight="700" fill="{t["text"]}">Hi, I\'m Yiğit</text>')
    parts.append(f'<text class="f" style="animation-delay:.8s" x="{tx}" y="92" font-family="{SANS}" font-size="18" font-weight="600" fill="{t["accent"]}">Coding experiences, not dreams.</text>')
    for i, line in enumerate(wrap(INTRO, 66)):
        parts.append(
            f'<text class="f" style="animation-delay:{1.1 + i * 0.18:.2f}s" x="{tx}" y="{134 + i * 24}" '
            f'font-family="{SANS}" font-size="15.5" fill="{t["muted"]}">{escape(line)}</text>'
        )

    # Typed terminal line: a card-coloured cover shrinks toward the right one character
    # at a time, and the cursor steps along with it. CSS steps(), not SMIL: Safari
    # redraws the whole image on every SMIL step but not on a CSS transform step.
    # The resting transforms are the end state, so with reduced motion the line is simply there.
    ty, mono_size = h - 34, 13
    char_w = mono_size * 0.603  # monospace advance width
    start = 2.2
    steps = len(NOW)
    dur = steps * 0.045
    span = steps * char_w
    parts.append(f'<rect x="{tx - 14}" y="{ty - 24}" width="{w - tx + 14}" height="38" rx="8" fill="{t["card"]}" stroke="{t["border"]}"/>')
    parts.append(
        f'<g font-family="{MONO}" font-size="{mono_size}">'
        f'<text x="{tx}" y="{ty}" fill="{t["accent"]}">$</text>'
        # textLength pins the width to what the typing steps assume, whatever monospace font the viewer
        # has. Safari ignores it on text with a <tspan>, hence the "$" as its own element.
        f'<text x="{tx + 2 * char_w:.1f}" y="{ty}" textLength="{(steps - 2) * char_w:.1f}" lengthAdjust="spacingAndGlyphs" '
        f'fill="{t["text"]}">{escape(NOW[2:])}</text></g>'
    )
    parts.append(f'<rect class="tc" x="{tx}" y="{ty - 20}" width="{span:.1f}" height="30" fill="{t["card"]}"/>')
    # Blinking block cursor that waits at the start, then follows the text.
    parts.append(f'<g class="tm"><rect class="k" x="{tx}" y="{ty - 14}" width="8" height="17" fill="{t["accent"]}"/></g>')
    css = (
        ".k{animation:blink 1s steps(1) infinite}@keyframes blink{50%{opacity:0}}"
        f".tc{{transform-box:fill-box;transform-origin:right;transform:scaleX(0);animation:cover {dur:.2f}s steps({steps}) {start}s both}}"
        "@keyframes cover{from{transform:scaleX(1)}to{transform:scaleX(0)}}"
        f".tm{{transform:translateX({span:.1f}px);animation:caret {dur:.2f}s steps({steps}) {start}s both}}"
        f"@keyframes caret{{from{{transform:none}}to{{transform:translateX({span:.1f}px)}}}}"
        "@media (prefers-reduced-motion:reduce){.tc,.tm{animation:none!important}}"
    )
    return svg(w, h, theme, "".join(parts), css, label="Hi, I'm Yiğit. " + INTRO)


def heading(theme, word, command):
    """A section title like a terminal prompt: red block, the word, then a muted command."""
    t = THEMES[theme]
    w, h = 960, 36
    cmd_x = 26 + len(word) * 12.5 + 12
    body = (
        f"{rect(0, 11, 14, t['levels'][3], 0.1)}"
        f'<text class="f" style="animation-delay:.2s" x="26" y="26" font-family="{SANS}" font-size="22" font-weight="700" fill="{t["text"]}">{escape(word)}</text>'
        f'<text class="f" style="animation-delay:.45s" x="{cmd_x:.1f}" y="25" font-family="{MONO}" font-size="15" fill="{t["muted"]}">{escape(command)}</text>'
    )
    return svg(w, h, theme, body, label=word)


ICONS = json.loads((ROOT / "icons.json").read_text())

# Brand colors, with a per-theme override where the brand color vanishes on that background.
STACK = {
    "Lua": ("#2c2d72", {"dark": "#8f91ee"}),
    "JavaScript": ("#f7df1e", {"light": "#d4b106"}),
    "TypeScript": ("#3178c6", {}),
    "Python": ("#3776ab", {"dark": "#5b9bd5"}),
    "Java": ("#ed8b00", {}),
    "C#": ("#9b4f96", {"dark": "#c27bbd"}),
    "HTML": ("#e34f26", {}),
    "CSS": ("#1572b6", {"dark": "#3d9be0"}),
    "React": ("#61dafb", {"light": "#087ea4"}),
    "Node.js": ("#5fa04e", {}),
    "Electron": ("#47848f", {"dark": "#7fb9c4"}),
}


def icon(name, x, y, size, color):
    """One logo from icons.json as a nested <svg>, filled (or stroked) in `color`."""
    ic = ICONS[name]
    paint = (
        f'fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"'
        if ic["stroke"]
        else f'fill="{color}"'
    )
    paths = "".join(f'<path d="{d}"/>' for d in ic["paths"])
    return f'<svg x="{x}" y="{y}" width="{size}" height="{size}" viewBox="{ic["viewBox"]}" {paint}>{paths}</svg>'


def stack(theme):
    """Tech chips with their logos, popping in one after another and wrapping to the width."""
    t = THEMES[theme]
    w, gap, chip_h, logo = 960, 12, 40, 20
    x = y = 0
    parts = []
    for i, (name, (color, override)) in enumerate(STACK.items()):
        cw = 56 + len(name) * 8.6
        if x + cw > w:
            x, y = 0, y + chip_h + gap
        d = 0.2 + i * 0.09
        parts.append(
            f'<g class="f" style="animation-delay:{d:.2f}s">'
            f'<rect x="{x + .5}" y="{y + .5}" width="{cw:.1f}" height="{chip_h - 1}" rx="8" fill="{t["card"]}" stroke="{t["border"]}"/>'
            f'<g class="c" style="animation-delay:{d + 0.15:.2f}s">{icon(name, x + 13, y + (chip_h - logo) / 2, logo, override.get(theme, color))}</g>'
            f'<text x="{x + 40}" y="{y + 25}" font-family="{SANS}" font-size="14.5" font-weight="600" fill="{t["text"]}">{escape(name)}</text></g>'
        )
        x += cw + gap
    return svg(w, y + chip_h + 1, theme, "".join(parts), label="Tech stack: " + ", ".join(STACK))


def main():
    OUT.mkdir(exist_ok=True)
    for theme in THEMES:
        files = {
            "header": header(theme),
            "intro": intro(theme),
            "stack": stack(theme),
            "h-stack": heading(theme, "stack", "ls ~/stack"),
        }
        for name, content in files.items():
            (OUT / f"{name}-{theme}.svg").write_text(content, encoding="utf-8")
    print(f"wrote {len(list(OUT.glob('*.svg')))} files to {OUT}")


if __name__ == "__main__":
    main()
