"""The drawing helper of the Carbon projects: light and dark SVG for a README, plain Python, no packages."""
import re
from html import escape
from pathlib import Path

W = 840
THEMES = {"light": {"page": "#ffffff", "card": "#f6f8fa", "line": "#d5dce3", "ink": "#191919", "soft": "#5f6670", "plain": "#e2e7ec", "blue": "#1f6fcb", "mark": "#1f6fcb", "faint": "#b9c2cb"},
          "dark": {"page": "#0d1117", "card": "#161b22", "line": "#30363d", "ink": "#efefef", "soft": "#9da5ae", "plain": "#2d333b", "blue": "#1f6feb", "mark": "#338ced", "faint": "#565e68"}}
FONT = "system-ui, -apple-system, 'Segoe UI', Roboto, 'Noto Sans', Helvetica, Arial, sans-serif"
WIDE = dict(zip(" !\"#$%&'()*+,-./0123456789:;?ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz¿¡°·", (
    278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278, *[556] * 10, 278, 278, 556, 667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778, 667, 778, 722,
    667, 611, 722, 667, 944, 667, 667, 611, 556, 556, 500, 556, 556, 278, 556, 556, 222, 222, 500, 222, 833, 556, 556, 556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500, 611, 333, 400, 278)))


def width(s, size, bold=False): return sum(WIDE.get(c, 1300 if ord(c) > 0x2500 else 556) for c in s) / 1000 * size * (1.18 if bold else 1.12)      # with room to spare: every device has its own font


def wrap(s, size, most, bold=False):
    out = []
    for part in filter(None, re.sub(r"\*\*|`", "", s).split("\n")):
        line = ""
        for w in part.split(" "):
            if line and width(f"{line} {w}", size, bold) > most: out.append(line); line = w
            else: line = f"{line} {w}".strip()
        out.append(line)
    return out


class Pen:
    """collects shapes for one picture in one theme"""

    def __init__(self, theme): self.theme, self.c, self.out = theme, THEMES[theme], []
    def add(self, s): self.out.append(s); return self
    def text(self, x, y, s, size=18, fill="ink", weight=400, anchor="start", more=""):
        return self.add(f'<text x="{x:g}" y="{y:g}" font-size="{size}" fill="{self.c.get(fill, fill)}"' + (f' font-weight="{weight}"' if weight != 400 else "") + (f' text-anchor="{anchor}"' if anchor != "start" else "") + f"{more}>{escape(s, False)}</text>")

    def lines(self, x, y, rows, size=18, fill="ink", step=1.36, **more):
        for i, r in enumerate(rows): self.text(x, y + i * size * step, r, size, fill, **more)
        return y + len(rows) * size * step

    def box(self, x, y, w, h, fill="card", r=16, line=None, more=""):
        return self.add(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{r}" fill="{self.c.get(fill, fill)}"' + (f' stroke="{self.c[line]}"' if line else "") + f"{more}/>")

    def card(self, x, y, w, h): return self.box(x + .5, y + .5, w - 1, h - 1, "card", 18, "line")
    def path(self, d, stroke="mark", wide=3, fill="none", more=""):
        return self.add(f'<path d="{d}" fill="{self.c.get(fill, fill)}" stroke="{self.c.get(stroke, stroke)}" stroke-width="{wide:g}" stroke-linecap="round" stroke-linejoin="round"{more}/>')

    def bubble(self, x, y, s, most, size=18, kind="blue", right=False):
        """a speech bubble around the text; x is its left edge (or the right one) -> lower edge"""
        rows = wrap(s, size, most - 32); w, h = min(most, max(width(r, size) for r in rows) + 32), len(rows) * size * 1.36 + 21
        x0, a, b = (x - w, 16, 5) if right else (x, 5, 16)
        line = f' stroke="{self.c["faint"]}"' if kind == "empty" else ""
        self.add(f'<path d="M{x0 + 16:g} {y:g}h{w - 32:g}a16 16 0 0 1 16 16v{h - 16 - b:g}a{b} {b} 0 0 1 -{b} {b}h-{w - a - b:g}a{a} {a} 0 0 1 -{a} -{a}v-{h - 16 - a:g}a16 16 0 0 1 16 -16z" fill="{"none" if kind == "empty" else self.c[kind]}"{line}/>')
        self.lines(x0 + 16, y + 10 + size * .98, rows, size, "#ffffff" if kind == "blue" else "ink")
        return y + h

    def chips(self, x, y, items, most, size=15, line="faint"):
        """small labels in rows -> lower edge"""
        at = x
        for s in items:
            w = width(s, size) + 20
            if at > x and at + w > x + most: at, y = x, y + size + 19
            self.box(at, y, w, size + 13, "none", 14, line).text(at + w / 2, y + size + 4, s, size, "ink", anchor="middle"); at += w + 7
        return y + size + 13

    def arrow(self, x1, y1, x2, y2):
        dx, dy = (x2 > x1) - (x2 < x1), (y2 > y1) - (y2 < y1)
        return self.path(f"M{x1:g} {y1:g}L{x2:g} {y2:g}").path(f"M{x2 + 7 * dy - 9 * dx:g} {y2 + 7 * dx - 9 * dy:g}L{x2:g} {y2:g}L{x2 - 7 * dy - 9 * dx:g} {y2 - 7 * dx - 9 * dy:g}")

    def save(self, name, h, title, style="", w=W, folder=Path(__file__).resolve().parent / "images"):
        folder.mkdir(exist_ok=True)
        (folder / f"{name}-{self.theme}.svg").write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h:g}" width="{w}" height="{h:g}" font-family="{FONT}" role="img" aria-label="{escape(title)}">'
                                                         + (f"<style>{style}</style>" if style else "") + "\n" + "\n".join(self.out) + "\n</svg>\n", encoding="utf-8")


def turns(n, each):
    """CSS for n scenes of `each` seconds that take turns; class "s", the first one is shown where nothing moves"""
    on = 100 / n
    return (f"@keyframes s{{0%{{opacity:0;transform:translateY(8px)}}2.5%{{opacity:1;transform:none}}{on - 1.5:g}%{{opacity:1}}{on:g}%{{opacity:0}}100%{{opacity:0}}}}.s{{opacity:0;animation:s {n * each:g}s infinite}}#first{{opacity:1}}"
            "@media (prefers-reduced-motion:reduce){.s{animation:none}}")


def draw(*pictures):
    for theme in THEMES:
        for picture in pictures: picture(Pen(theme))
