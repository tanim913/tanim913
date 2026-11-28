#!/usr/bin/env python3
"""Build the profile banner (assets/label.svg, assets/label-dark.svg).

Visual world: a 6x4 direct-thermal shipping label. One carbon-black ink on thermal paper, heavy zone
rules, condensed caps, one inverse block and a real Code 128 barcode (it scans to github.com/tanim913).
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
W, H = 1200, 780

THEMES = {
    "light": dict(paper="#FFFFFF", ink="#111111", edge="#D0D7DE", shadow=0.14),
    "dark": dict(paper="#E9E6DE", ink="#121212", edge="#E9E6DE", shadow=0.55),
}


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
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">',
           '<defs><filter id="lift" x="-5%" y="-5%" width="110%" height="115%">'
           f'<feDropShadow dx="0" dy="6" stdDeviation="9" flood-color="#000" flood-opacity="{t["shadow"]}"/>'
           '</filter></defs>',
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

    out.append("</svg>")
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
