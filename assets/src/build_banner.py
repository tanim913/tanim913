#!/usr/bin/env python3
"""Build the profile banner (assets/label.svg, assets/label-dark.svg).

Visual world: a 6x4 direct-thermal shipping label. One carbon-black ink on thermal paper, heavy zone
rules, condensed caps, one inverse block and a real Code 128 barcode (it scans to github.com/tanim913).
The label floats on a star map, the same astro-techno world as the portfolio (azizullah-tanim.vercel.app):
deep space with a hairline grid and seeded stars, dashed orbits with one red satellite, targeting
brackets and instrument readouts. The light theme prints that map on blue-silver plate in navy ink.
Text is outlined to paths, because GitHub serves SVG as <img> and web fonts never load there.

Fonts (SIL Open Font License, not redistributed here):
  League Gothic      https://github.com/google/fonts/tree/main/ofl/leaguegothic
  Barlow Condensed   https://github.com/google/fonts/tree/main/ofl/barlowcondensed
Put LeagueGothic-wdth.ttf and BarlowCondensed-{Medium,SemiBold}.ttf in a folder and run:
  python3 assets/src/build_banner.py --fonts <folder>        # needs: pip install fonttools
"""
import argparse
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[2]
W, H = 1280, 900
OX, OY = 40, 64                            # where the 1200x780 label sits on the star map
SIGNAL = "#FF4B2B"

THEMES = {
    "light": dict(paper="#FFFFFF", ink="#111111", edge="#C6CFDC", shadow=0.18,
                  space="#E3E8EF", star="#15264A", hair="#1C2C48", signal="#E2391B"),
    "dark": dict(paper="#E9E6DE", ink="#121212", edge="#E9E6DE", shadow=0.55,
                 space="#05070B", star="#DCE4F0", hair="#DCE4F0", signal=SIGNAL),
}


def rand(seed):
    """Park-Miller, so the starfield is the same on every build."""
    state = [seed]

    def r():
        state[0] = state[0] * 16807 % 2147483647
        return state[0] / 2147483647
    return r


def star_map(t, cap):
    """The backdrop: space, grid, stars, orbits, brackets and readouts (everything outside the label)."""
    hair, star = t["hair"], t["star"]
    o = [f'<rect width="{W}" height="{H}" rx="18" fill="{t["space"]}"/>']
    grid = "".join(f"M{x} 0V{H}" for x in range(80, W, 80)) + "".join(f"M0 {y}H{W}" for y in range(80, H, 80))
    o.append(f'<path d="{grid}" stroke="{hair}" stroke-opacity="0.06" stroke-width="1"/>')
    r = rand(913)
    dots = []
    for _ in range(170):
        x, y, a = r() * W, r() * H, 0.25 + r() ** 2 * 0.75
        rad = 0.6 + r() ** 3 * 1.6
        dots.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{rad:.2f}" fill="{star}" fill-opacity="{a:.2f}"/>')
    o.append("".join(dots))
    for x, y in ((1226, 120), (92, 834), (1150, 846)):   # a few bright stars with glints
        o.append(f'<path d="M{x - 9} {y}H{x + 9}M{x} {y - 9}V{y + 9}" stroke="{star}" stroke-opacity="0.7" '
                 f'stroke-width="1"/><circle cx="{x}" cy="{y}" r="2" fill="{star}"/>')
    # two dashed orbits sweeping behind the label, one red satellite where it shows above the label
    o.append(f'<g fill="none" stroke="{hair}" stroke-opacity="0.42" stroke-width="1.2">'
             f'<ellipse cx="640" cy="450" rx="660" ry="410" stroke-dasharray="2 7" transform="rotate(-9 640 450)"/>'
             f'<ellipse cx="640" cy="450" rx="610" ry="360" stroke-dasharray="14 6 2 6" transform="rotate(7 640 450)"/>'
             '</g>')
    o.append(f'<circle cx="235" cy="66" r="5" fill="{t["signal"]}"/>'
             f'<circle cx="235" cy="66" r="10" fill="none" stroke="{t["signal"]}" stroke-opacity="0.45"/>')
    # targeting brackets in the corners
    k, m = 26, 16
    for x, y, dx, dy in ((m, m, 1, 1), (W - m, m, -1, 1), (m, H - m, 1, -1), (W - m, H - m, -1, -1)):
        o.append(f'<path d="M{x} {y + dy * k}V{y}H{x + dx * k}" fill="none" stroke="{hair}" stroke-opacity="0.6" '
                 'stroke-width="1.5"/>')
    # instrument readouts
    o.append(f'<circle cx="58" cy="36" r="4" fill="{t["signal"]}"/>')
    o.append(cap("TARGET 001 · TANIM913", 72, 42, star, 15))
    o.append(cap("23.81° N  90.41° E", W - 52, 42, star, 15, "end"))
    o.append(cap("DHAKA · UTC+6", 52, H - 20, star, 15))
    o.append(cap("PORTFOLIO · AZIZULLAH-TANIM.VERCEL.APP", W - 52, H - 20, star, 15, "end"))
    return "".join(o)


class Face:
    def __init__(self, path):
        self.font = TTFont(path)
        self.gs = self.font.getGlyphSet()
        self.cmap = self.font.getBestCmap()
        self.upm = self.font["head"].unitsPerEm
        self.hmtx = self.font["hmtx"]

    def width(self, text, size, track=0.0):
        s = size / self.upm
        w = sum(self.hmtx[self.cmap.get(ord(c), self.cmap.get(32))][0] for c in text) * s
        return w + track * size * max(len(text) - 1, 0)

    def fit(self, text, size, maxw, track=0.0):
        while self.width(text, size, track) > maxw and size > 8:
            size -= 1
        return size

    def path(self, text, size, x, y, fill, anchor="start", track=0.0):
        """y is the baseline. Returns one <path> for the whole string."""
        s = size / self.upm
        w = self.width(text, size, track)
        x0 = {"start": x, "middle": x - w / 2, "end": x - w}[anchor]
        pen = SVGPathPen(self.gs, ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
        cx = 0.0
        for ch in text:
            g = self.cmap.get(ord(ch), self.cmap.get(32))
            self.gs[g].draw(TransformPen(pen, (s, 0, 0, -s, x0 + cx, y)))
            cx += self.hmtx[g][0] * s + track * size
        d = pen.getCommands()
        return f'<path d="{d}" fill="{fill}"/>' if d else ""


# Code 128: bar/space widths for values 0..106 (106 = stop). Each symbol is 11 modules, stop is 13.
C128 = ("212222 222122 222221 121223 121322 131222 122213 122312 132212 221213 221312 231212 112232 "
        "122132 122231 113222 123122 123221 223211 221132 221231 213212 223112 312131 311222 321122 "
        "321221 312212 322112 322211 212123 212321 232121 111323 131123 131321 112313 132113 132311 "
        "211313 231113 231311 112133 112331 132131 113123 113321 133121 313121 211331 231131 213113 "
        "213311 213131 311123 311321 331121 312113 312311 332111 314111 221411 431111 111224 111422 "
        "121124 121421 141122 141221 112214 112412 122114 122411 142112 142211 241211 221114 413111 "
        "241112 134111 111242 121142 121241 114212 124112 124211 411212 421112 421211 212141 214121 "
        "412121 111143 111341 131141 114113 114311 411113 411311 113141 114131 311141 411131 211412 "
        "211214 211232 2331112").split()
START_B, STOP = 104, 106


def code128b(text):
    """Values for start B + data + checksum + stop."""
    vals = [ord(c) - 32 for c in text]
    assert all(0 <= v < 95 for v in vals), "Code 128 B covers ASCII 32..126 only"
    check = (START_B + sum(i * v for i, v in enumerate(vals, 1))) % 103
    return [START_B] + vals + [check, STOP]


def decode128b(widths):
    """Independent read-back of a module-width sequence (bar, space, bar, ...) to text."""
    table = {p: i for i, p in enumerate(C128)}
    syms, i = [], 0
    while i < len(widths):
        n = 7 if len(widths) - i == 7 else 6
        syms.append(table["".join(map(str, widths[i:i + n]))])
        i += n
    assert syms[0] == START_B and syms[-1] == STOP
    data, check = syms[1:-2], syms[-2]
    assert check == (START_B + sum(i * v for i, v in enumerate(data, 1))) % 103, "bad checksum"
    return "".join(chr(v + 32) for v in data)


def barcode(text, x, y, module, height, ink):
    widths = [int(w) for v in code128b(text) for w in C128[v]]
    assert decode128b(widths) == text
    rects, cx = [], x
    for i, w in enumerate(widths):
        if i % 2 == 0:  # even positions are bars
            rects.append(f'<rect x="{cx:.1f}" y="{y}" width="{w * module:.1f}" height="{height}" fill="{ink}"/>')
        cx += w * module
    return "".join(rects), cx - x


def arrow(x, y, w, h, fill):
    """A right arrow drawn as a path (no glyph): shaft plus head, baseline-aligned box x,y (top-left)."""
    sh = h * 0.22
    hy = y + h / 2
    head = w * 0.42
    pts = [(x, hy - sh / 2), (x + w - head, hy - sh / 2), (x + w - head, y), (x + w, hy),
           (x + w - head, y + h), (x + w - head, hy + sh / 2), (x, hy + sh / 2)]
    return '<polygon points="' + " ".join(f"{a:.1f},{b:.1f}" for a, b in pts) + f'" fill="{fill}"/>'


def build(theme, gothic, barlow, barlow_semi):
    t = THEMES[theme]
    ink, paper = t["ink"], t["paper"]
    def readout(text, x, y, fill, size, anchor="start"):
        return barlow_semi.path(text, size, x, y, fill, anchor=anchor, track=0.16)

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">',
           '<defs><filter id="lift" x="-5%" y="-5%" width="110%" height="115%">'
           f'<feDropShadow dx="0" dy="6" stdDeviation="9" flood-color="#000" flood-opacity="{t["shadow"]}"/>'
           '</filter></defs>',
           star_map(t, readout),
           f'<g transform="translate({OX} {OY})">',
           # the die-cut label
           f'<rect x="24" y="18" width="1152" height="736" rx="20" fill="{paper}" stroke="{t["edge"]}" '
           'stroke-width="1.5" filter="url(#lift)"/>']

    L, R, T, B = 46, 1154, 40, 732          # printed frame
    rule = 5
    yA, yB, yC = 188, 440, 574             # band boundaries

    def hline(y, x1=L, x2=R):
        out.append(f'<rect x="{x1}" y="{y - rule / 2}" width="{x2 - x1}" height="{rule}" fill="{ink}"/>')

    def vline(x, y1, y2):
        out.append(f'<rect x="{x - rule / 2}" y="{y1}" width="{rule}" height="{y2 - y1}" fill="{ink}"/>')

    def cap(text, x, y, fill=ink):
        out.append(barlow_semi.path(text, 17, x, y, fill, track=0.09))

    out.append(f'<rect x="{L}" y="{T}" width="{R - L}" height="{B - T}" fill="none" stroke="{ink}" '
               f'stroke-width="{rule}"/>')
    for y in (yA, yB, yC):
        hline(y)

    # Band A: ship from | ship to | in service since
    vline(520, T, yA)
    vline(906, T, yA)
    cap("SHIP FROM", 64, 70)
    out.append(gothic.path("K. M. AZIZULLAH TANIM", gothic.fit("K. M. AZIZULLAH TANIM", 50, 438), 64, 130, ink))
    out.append(barlow.path("DHAKA, BANGLADESH", 24, 64, 166, ink, track=0.03))
    cap("SHIP TO", 538, 70)
    out.append(gothic.path("WHOEVER READS THIS", gothic.fit("WHOEVER READS THIS", 50, 350), 538, 130, ink))
    out.append(barlow.path("CONTENTS LISTED BELOW", 24, 538, 166, ink, track=0.03))
    cap("IN SERVICE SINCE", 924, 70)
    out.append(gothic.path("AUG 2022", 62, 924, 140, ink))

    # Band B: service line | inverse versions block
    xv = 812
    out.append(f'<rect x="{xv}" y="{yA}" width="{R - xv}" height="{yB - yA}" fill="{ink}"/>')
    cap("SERVICE", 64, 222)
    title = "FULL-STACK DEVELOPER"
    out.append(gothic.path(title, gothic.fit(title, 104, xv - 64 - 24), 60, 328, ink))
    out.append(barlow.path("SOFTWARE DEVELOPER AT BISTA SOLUTIONS", 28, 64, 376, ink, track=0.02))
    out.append(barlow.path("ALSO SHIPS WEB, MOBILE, DESKTOP AND AI APPS", 28, 64, 414, ink, track=0.02))
    cap("ODOO VERSIONS", xv + 22, 222, paper)
    size = 132
    w15, w20, wa = gothic.width("15", size), gothic.width("20", size), 64
    gap = 14
    total = w15 + gap + wa + gap + w20
    x0 = xv + (R - xv - total) / 2
    base = 372
    capH = size * 0.74
    out.append(gothic.path("15", size, x0, base, paper))
    out.append(arrow(x0 + w15 + gap, base - capH * 0.72, wa, capH * 0.44, paper))
    out.append(gothic.path("20", size, x0 + w15 + gap + wa + gap, base, paper))
    out.append(barlow_semi.path("CLIENT WORK ON EVERY ONE", 19, (xv + R) / 2, 414, paper, anchor="middle",
                                track=0.08))

    # Band C: five field cells
    fields = [("WORK COMMITS", "1,638"), ("WORK REPOS", "24"), ("LIVE APPS", "8"),
              ("TEACHING", "ODOO 19"), ("RESEARCH · 2023", "SPRINGER")]
    cw = (R - L) / len(fields)
    for i, (k, v) in enumerate(fields):
        cx = L + i * cw
        if i:
            vline(cx, yB, yC)
        cap(k, cx + 18, yB + 32)
        out.append(gothic.path(v, gothic.fit(v, 64, cw - 36), cx + 18, yC - 26, ink))

    # Band D: tracking barcode | origin
    xo = 900
    vline(xo, yC, B)
    cap("TRACKING", 64, yC + 30)
    bars, bw = barcode("github.com/tanim913", 64 + 30, yC + 44, 2.85, 74, ink)
    out.append(bars)
    out.append(barlow_semi.path("GITHUB.COM/TANIM913", 22, 64 + 30 + bw / 2, B - 18, ink, anchor="middle",
                                track=0.18))
    cap("ORIGIN", xo + 18, yC + 30)
    out.append(gothic.path("BD", 112, xo + 18, B - 20, ink))
    out.append(barlow.path("UTC+6", 22, R - 20, B - 22, ink, anchor="end", track=0.06))

    out.append("</g></svg>")
    return "".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fonts", default=str(ROOT / "assets/src/fonts"))
    a = ap.parse_args()
    f = Path(a.fonts)
    gothic = Face(f / "LeagueGothic-wdth.ttf")
    barlow = Face(f / "BarlowCondensed-Medium.ttf")
    barlow_semi = Face(f / "BarlowCondensed-SemiBold.ttf")
    for theme, name in (("light", "label.svg"), ("dark", "label-dark.svg")):
        (ROOT / "assets" / name).write_text(build(theme, gothic, barlow, barlow_semi))
        print("wrote", name)


# Self-check of the barcode table: 107 unique patterns, 11 modules each (stop 13).
assert len(C128) == 107 and len(set(C128)) == 107
assert all(sum(map(int, p)) == (13 if i == STOP else 11) for i, p in enumerate(C128))

if __name__ == "__main__":
    main()
