#!/usr/bin/env python3
"""python3 chart.py data.json  (or JSON on stdin): draws a finished chart as <svg> for a page and calculates the key figures.

{"type": "bars",     "unit": "h", "data": [["Pixel", 14.2], ["iPhone", 15.1]], "sort": true}            ranking / comparison
{"type": "columns",  "unit": "€", "data": [["Jan", 92], ["Feb", 88]], "ref": ["Budget", 75]}           months, few steps in time
{"type": "line",     "unit": "°C", "labels": ["Mon", "Tue"], "series": {"Bathroom": [20, 21], "Hall": [18, 18.5]}}  course over time, up to 4 lines
Optional: "highlight": ["Dec"] (these in the strong colour, the rest quiet), "lang": "de" (decimal comma), "title": "what a screen reader says", "from": 15 (line only: axis starts here)
The colours come from CSS variables (--c1 ... --c4, --ink, --muted, --grid, --surface); without them the built-in ones apply, for light and dark."""
import json, math, sys
from html import escape as e
W, C, D = 358, ("#257de0", "#f47230", "#00b894", "#f2a600"), ("#338ced", "#e76624", "#00a888", "#d28e05")

def main():
    raw = open(sys.argv[1], encoding="utf-8").read() if len(sys.argv) > 1 and sys.argv[1] not in ("-", "--help", "-h") else (None if len(sys.argv) > 1 and sys.argv[1] != "-" else sys.stdin.read())
    if not raw: return print(__doc__)
    j = json.loads(raw); kind, unit, de = j.get("type", "bars"), str(j.get("unit") or "").strip(), j.get("lang", "en") == "de"
    def num(v, dec=None, u=True):
        dec = DEC if dec is None else dec; s = f"{v:,.{dec}f}"
        if de: s = s.replace(",", "\0").replace(".", ",").replace("\0", ".")
        return s.replace("-", "−") + (("\u00a0" if unit != "°" else "") + unit if u and unit else "")
    def places(vals): d = max((len(repr(round(float(v), 2)).split(".")[1].rstrip("0")) for v in vals), default=0); return 2 if d == 1 and unit in ("€", "$", "£", "CHF", "EUR") else d
    def wide(t, px=12): return sum(0.33 if c in "il.,:;|!'()jtfI1 " else 0.9 if c in "mwMW%" else 0.68 if c.isupper() else 0.57 for c in str(t)) * px
    def steps(lo, hi, n=4):
        raw_ = (hi - lo) / n or 1; m = 10 ** math.floor(math.log10(raw_)); s = next(k * m for k in (1, 2, 2.5, 5, 10) if k * m >= raw_ - 1e-9)
        a, b = math.floor(lo / s + 1e-9) * s, math.ceil(hi / s - 1e-9) * s; return [a + i * s for i in range(round((b - a) / s) + 1)]
    def text(x, y, t, cls="", a="start"): return f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{a}"{f" class={chr(34)}{cls}{chr(34)}" if cls else ""}>{e(str(t))}</text>'
    out, facts, hi = [], [], set(j.get("highlight") or [])
    if kind in ("bars", "columns"):
        data = [(str(a), float(b)) for a, b in j["data"]]; vals = [v for _, v in data]; DEC = places(vals + ([j["ref"][1]] if j.get("ref") else [])); ref = j.get("ref")
        if min(vals) < 0: sys.exit("negative values: use type line, or show a table")
        if j.get("sort"): data.sort(key=lambda d: -d[1])
        total = sum(vals); mean = total / len(vals); top, low = max(data, key=lambda d: d[1]), min(data, key=lambda d: d[1])
        facts += [f"sum {num(total)}", f"average {num(mean, max(DEC, 1))}", f"highest {top[0]} {num(top[1])}", f"lowest {low[0]} {num(low[1])}", f"highest minus lowest {num(top[1] - low[1])}"]
        if ref: facts += [f"{ref[0]} x {len(vals)} = {num(ref[1] * len(vals))}", f"sum minus {ref[0]}s {num(total - ref[1] * len(vals))}", f"above {ref[0]}: {', '.join(n for n, v in data if v > ref[1]) or 'none'}"]
    if kind == "bars":
        mx, H = max(vals + ([ref[1]] if ref else [])) or 1, 0
        for n, v in data:
            y = H; w = max(5, v / mx * W); out += [text(0, y + 13, n, "n"), text(W, y + 13, num(v), "v", "end"), f'<rect x="0" y="{y + 21}" width="{W}" height="10" rx="4" class="t"/>', f'<path d="M0 {y + 21}h{w - 4:.1f}a4 4 0 0 1 4 4v2a4 4 0 0 1 -4 4h-{w - 4:.1f}z" class="{"q" if hi and n not in hi else "c1"}"/>' if v else ""]; H += 46
        if ref: x = ref[1] / mx * W; out += [f'<path d="M{x:.1f} 17V{H - 12}" class="r"/>', text(min(max(x, wide(ref[0]) / 2 + 24), W - wide(ref[0]) / 2 - 24), H + 4, f"{ref[0]} {num(ref[1])}", "m", "middle")]; H += 12
        H -= 8 if not ref else 0
    elif kind == "columns":
        T = steps(0, max(vals + ([ref[1]] if ref else []))); L = max(wide(num(t, places(T), False)) for t in T) + 13; P0, P1 = (30 if ref else 18), 190; Y = lambda v: P1 - v / T[-1] * (P1 - P0); slot = (W - L) / len(data); bw = min(24, slot * 0.68); H = P1 + 22
        for t in T: out += [f'<path d="M{L:.1f} {Y(t):.1f}H{W}" class="g"/>', text(L - 8, Y(t) + 4, num(t, places(T), False), "m", "end")]
        every = math.ceil(max(wide(n) + 5 for n, _ in data) / slot); show = {top[0], low[0]} | hi if slot < wide(num(max(vals), None, False)) + 4 or len(data) > 7 else {n for n, _ in data}
        for i, (n, v) in enumerate(data):
            x, y = L + slot * i + (slot - bw) / 2, Y(v); r = min(4, (P1 - y)); out.append(f'<path d="M{x:.1f} {P1}V{y + r:.1f}a{r:.1f} {r:.1f} 0 0 1 {r:.1f} -{r:.1f}h{bw - 2 * r:.1f}a{r:.1f} {r:.1f} 0 0 1 {r:.1f} {r:.1f}V{P1}z" class="{"q" if (hi and n not in hi) or (ref and not hi and v <= ref[1]) else "c1"}"/>')
            if i % every == 0: out.append(text(x + bw / 2, P1 + 17, n, "m", "middle"))
        if ref: out += [f'<path d="M{L:.1f} {Y(ref[1]):.1f}H{W}" class="r"/>', text(W, 11, f"{ref[0]} {num(ref[1])}", "m", "end"), f'<path d="M{W - wide(ref[0] + num(ref[1])) - 27:.1f} 7h20" class="r"/>']
        for i, (n, v) in enumerate(data):
            if n in show: x = L + slot * i + slot / 2; out.append(text(min(x, W - wide(num(v, None, False)) / 2), Y(v) - 5, num(v, None, False), "v h", "middle"))
    elif kind == "line":
        S, X = {str(k): [None if v is None else float(v) for v in q] for k, q in j["series"].items()}, [str(x) for x in j["labels"]]
        if len(S) > 4: sys.exit("more than 4 lines: show the most important ones, or use several charts")
        if any(len(q) != len(X) for q in S.values()): sys.exit("every line needs as many values as there are labels (null for a gap)")
        vals = [v for q in S.values() for v in q if v is not None]; DEC = places(vals); lo = j.get("from", min(0, min(vals)) if min(vals) < 0 or min(vals) < max(vals) * 0.6 else min(vals)); T = steps(lo, max(vals)); L = max(wide(num(t, places(T), False)) for t in T) + 8
        top = 26 if len(S) > 1 else 14; R = max(wide(num(q[-1])) for q in S.values() if q[-1] is not None) + 8 if any(q[-1] is not None for q in S.values()) else 6; P1 = top + 170; H = P1 + 22; Y = lambda v: P1 - (v - T[0]) / ((T[-1] - T[0]) or 1) * (P1 - top); x_ = lambda i: L + 4 + (W - L - R - 8) * (i / max(1, len(X) - 1))
        for t in T: out += [f'<path d="M{L:.1f} {Y(t):.1f}H{W - R:.1f}" class="g"/>', text(L - 8, Y(t) + 4, num(t, places(T), False), "m", "end")]
        every = max(1, math.ceil((max(map(wide, X)) + 10) / ((W - L - R) / max(1, len(X) - 1)))); out += [text(min(max(x_(i), L + wide(n) / 2 - 4), W - wide(n) / 2), P1 + 17, n, "m", "middle") for i, n in enumerate(X) if i % every == 0]
        ends, kx = [], L
        for k, (n, q) in enumerate(S.items(), 1):
            d, pen = "", "M"
            for i, v in enumerate(q):
                if v is None: pen = "M"; continue
                d += f"{pen}{x_(i):.1f} {Y(v):.1f}"; pen = "L"
            out.append(f'<path d="{d}" class="l l{k}"/>')
            if len(S) > 1: out += [f'<rect x="{kx:.1f}" y="3" width="12" height="4" rx="2" class="c{k}"/>', text(kx + 17, 10, n, "m")]; kx += wide(n) + 34
            if q[-1] is not None: out.append(f'<circle cx="{x_(len(q) - 1):.1f}" cy="{Y(q[-1]):.1f}" r="4.5" class="c{k} o"/>'); ends.append([Y(q[-1]), num(q[-1])])
            ok = [(v, X[i]) for i, v in enumerate(q) if v is not None]; facts.append(f"{n}: lowest {num(min(ok)[0])} ({min(ok)[1]}), highest {num(max(ok)[0])} ({max(ok)[1]}), average {num(sum(v for v, _ in ok) / len(ok), max(DEC, 1))}, last {num(ok[-1][0])}")
        ends.sort(); 
        for i in range(1, len(ends)): ends[i][0] = max(ends[i][0], ends[i - 1][0] + 14)
        out += [text(x_(len(X) - 1) + 9, y + 4, t, "v h") for y, t in ends]
        if kx > W + 20: facts.append("NOTE: the names of the lines are too long for one row, shorten them")
    else: sys.exit("type must be bars, columns or line")
    v = "".join(f".dg .c{i}{{fill:var(--c{i},{c})}}.dg .l{i}{{stroke:var(--c{i},{c})}}" for i, c in enumerate(C, 1)); dv = "".join(f".dg .c{i}{{fill:var(--c{i},{c})}}.dg .l{i}{{stroke:var(--c{i},{c})}}" for i, c in enumerate(D, 1))
    css = f".dg{{display:block;width:100%;height:auto;overflow:visible;font:12px -apple-system,system-ui,sans-serif;font-variant-numeric:tabular-nums}}.dg text{{fill:var(--ink,#191919)}}.dg .m{{fill:var(--muted,#666)}}.dg .n{{font-size:14px}}.dg .v{{font-size:14px;font-weight:600}}.dg .h{{font-size:12px;paint-order:stroke;stroke:var(--surface,#fff);stroke-width:3px}}.dg .g{{stroke:var(--grid,#e6e6e6);fill:none}}.dg .t{{fill:var(--grid,#ececec)}}.dg .r{{stroke:var(--muted,#666);stroke-width:1.5;stroke-dasharray:6 4;fill:none}}.dg .l{{fill:none;stroke-width:2;stroke-linejoin:round;stroke-linecap:round}}.dg .o{{stroke:var(--surface,#fff);stroke-width:2}}{v}.dg .q{{fill:color-mix(in srgb,var(--c1,{C[0]}) 42%,var(--surface,#fff))}}@media(prefers-color-scheme:dark){{.dg text{{fill:var(--ink,#efefef)}}.dg .m{{fill:var(--muted,#9c9c9c)}}.dg .g{{stroke:var(--grid,#333)}}.dg .t{{fill:var(--grid,#2c2c2c)}}.dg .r{{stroke:var(--muted,#9c9c9c)}}.dg .h,.dg .o{{stroke:var(--surface,#191919)}}{dv}.dg .q{{fill:color-mix(in srgb,var(--c1,{D[0]}) 45%,var(--surface,#191919))}}}}"
    print("KEY FIGURES (calculated, use exactly these): " + "; ".join(facts)); print("SVG (paste unchanged; the <style> only once per page):"); print(f"<style>{css}</style>"); print(f'<svg class="dg" viewBox="0 0 {W} {H:.0f}" role="img" aria-label="{e(j.get("title") or "; ".join(facts))}">{"".join(out)}</svg>')

main()
