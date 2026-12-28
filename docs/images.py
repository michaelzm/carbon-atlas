"""Draws the pictures of the README, light and dark, from docs/measured.json.

    python3 docs/images.py            no packages needed
"""
import json, sys
from math import cos, pi, sin
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from pen import W, draw, turns, width, wrap  # noqa: E402

M = json.loads((HERE / "measured.json").read_text())


def logo(p, x, y, k=1.0):
    """a folded map, and its blue copy"""
    fold = "M0 6l18 -6l18 6l18 -6v42l-18 6l-18 -6l-18 6z"
    p.add(f'<g transform="translate({x:g} {y:g}) scale({k:g})"><path d="{fold}M18 0v42M36 6v42" fill="none" stroke="{p.c["ink"]}" stroke-width="3" stroke-linejoin="round"/>')
    return p.add(f'<g transform="translate(20 15)"><path d="{fold}" fill="{p.c["blue"]}"/><path d="M18 0v42M36 6v42" stroke="#fff" stroke-width="2" opacity=".45"/>'
                 '<path d="M27 33c-7 -8 -9 -11 -9 -15a9 9 0 0 1 18 0c0 4 -2 7 -9 15z" fill="#fff"/></g></g>')


def island(x, y, rx, ry, seed):
    """an uneven round shape"""
    pts = []
    for i in range(12):
        a = i / 12 * 2 * pi; r = 1 + .09 * sin(2 * a + seed) + .07 * sin(3 * a + 2.3 * seed)
        pts.append((x + rx * r * cos(a), y + ry * r * sin(a)))
    d = f"M{(pts[-1][0] + pts[0][0]) / 2:.1f} {(pts[-1][1] + pts[0][1]) / 2:.1f}"
    for i, (px, py) in enumerate(pts): nx, ny = pts[(i + 1) % 12]; d += f"Q{px:.1f} {py:.1f} {(px + nx) / 2:.1f} {(py + ny) / 2:.1f}"
    return d + "z"


def land(p, x, y, rx, ry, seed, fill="card"):
    for k, (scale, o) in enumerate(((1, 1), (.74, .8), (.46, .6))): p.add(f'<path d="{island(x, y, rx * scale, ry * scale, seed)}" fill="{p.c[fill] if not k else "none"}" stroke="{p.c["line"]}" stroke-width="1.5" opacity="{o}"/>')


def pin(p, x, y, k=1.0, fill="mark"):
    return p.add(f'<g transform="translate({x:g} {y:g}) scale({k:g})"><path d="M0 0c-9 -11 -13 -16 -13 -22a13 13 0 0 1 26 0c0 6 -4 11 -13 22z" fill="{p.c[fill]}"/><circle cx="0" cy="-22" r="5" fill="#fff"/></g>')


def hero(p):
    each, scenes = 3.6, M["scenes"]; x, w = 424, 392
    logo(p, 40, 52, 1.3); p.text(38, 190, "Carbon Atlas", 50, weight=750); p.lines(40, 232, ["A field guide to your own", "local AI agent."], 24, "ink", 1.3)
    p.lines(40, 304, [f"{M['places']} places, each one tried and measured.", "Take one, or take the whole route."], 18, "soft", 1.5)
    spots = [(484, 178), (566, 92), (652, 186), (722, 84), (782, 170)]
    p.box(x, 26, w, 196, "page", 14, "line")
    p.add(f'<clipPath id="m"><rect x="{x + 1}" y="27" width="{w - 2}" height="194" rx="13"/></clipPath><g clip-path="url(#m)">')
    for i, (ax, ay, rx, ry) in enumerate(((500, 172, 78, 46), (572, 78, 70, 42), (668, 176, 72, 44), (738, 70, 84, 46), (806, 178, 60, 50))): land(p, ax, ay, rx, ry, i * 1.7 + .6)
    p.add("</g>")
    route = f"M{spots[0][0]} {spots[0][1]}" + "".join(f"C{(a + c) / 2:g} {b} {(a + c) / 2:g} {d} {c} {d}" for (a, b), (c, d) in zip(spots, spots[1:]))
    p.path(route, "faint", 3, more=' stroke-dasharray="1 8"')
    for sx, sy in spots: p.add(f'<circle cx="{sx}" cy="{sy}" r="6" fill="{p.c["page"]}" stroke="{p.c["soft"]}" stroke-width="3"/>')
    for i, ((_, name, value, label), (sx, sy)) in enumerate(zip(scenes, spots)):
        p.add(f'<g class="s" style="animation-delay:{i * each - .5:g}s"' + (' id="first"' if not i else "") + ">"); pin(p, sx, sy + 2, 1.35)
        p.box(x, 238, w, 116, "blue", 14).text(x + 22, 268, name, 17, "#ffffff", 600).text(x + 22, 307, value, 32, "#ffffff", 750).text(x + 22, 337, label, 18, "#ffffff").add("</g>")
    p.out.insert(0, f'<rect x=".5" y=".5" width="{W - 1}" height="379" rx="18" fill="{p.c["card"]}" stroke="{p.c["line"]}"/>')
    p.save("hero", 380, "Carbon Atlas: a field guide to your own local AI agent. A map with five places: " + ". ".join(f"{n}: {v} {t}" for _, n, v, t in scenes), turns(len(scenes), each))


def world(p):
    """the seven regions and their places, in the order of the route"""
    cells = [(212, 0), (632, 0), (212, 1), (632, 1), (212, 2), (632, 2), (212, 3)]; rows = [206, 206, 172, 172]; top = [0, 206, 412, 584]
    mids = [(x, top[r] + rows[r] / 2) for x, r in cells]
    route = f"M{mids[0][0]} {mids[0][1]}" + "".join(f"C{(a + c) / 2:g} {b:g} {(a + c) / 2:g} {d:g} {c} {d:g}" for (a, b), (c, d) in zip(mids, mids[1:]))
    p.path(route, "mark", 4, more=' stroke-dasharray="1 11"'); halo = f' stroke="{p.c["card"]}" stroke-width="7" stroke-linejoin="round" paint-order="stroke"'
    for i, ((name, places), (x, r)) in enumerate(zip(M["regions"], cells)):
        h, y = rows[r], top[r]; land(p, x, y + h / 2, 188, h / 2 - 12, i * 1.3 + .4)
        n = len(places); y0 = y + h / 2 - (n * 27 + 24) / 2 + 12
        p.add(f'<circle cx="{x - 96}" cy="{y0 - 1:g}" r="15" fill="{p.c["blue"]}"/>').text(x - 96, y0 + 5, str(i + 1), 17, "#ffffff", 700, "middle").text(x - 70, y0 + 6, name, 21, weight=750, more=halo)
        for k, (label, folder) in enumerate(places):
            yy = y0 + 32 + k * 27; p.add(f'<circle cx="{x - 60}" cy="{yy - 6:g}" r="5" fill="{p.c["mark"]}"/>').text(x - 44, yy, label, 18, more=halo)
    x, y = 470, top[3] + 34; logo(p, x, y, .9)
    p.lines(x + 92, y + 22, wrap(f"Start anywhere. {M['any']} places work with any agent, {M['connector']} are local services with a connector for Hermes, {M['hermes']} need Hermes.", 17, 250), 17, "soft", 1.35)
    p.save("map", top[3] + rows[3], "The map: seven regions with 23 places. " + ". ".join(f"{i + 1} {n}: {', '.join(l for l, _ in pl)}" for i, (n, pl) in enumerate(M["regions"])))


def changes(p):
    w, h, gap = (W - 24) / 2, 132, 24
    say = lambda c, k: c["labels"][k == "after"] if "labels" in c else ("–".join(f"{x:g}" for x in c[k]) + " " + c["unit"]).strip()
    for i, c in enumerate(M["changes"]):
        x, y = i % 2 * (w + gap), i // 2 * (h + 18); p.card(x, y, w, h).text(x + 20, y + 32, c["title"], 17, weight=650)
        room = w - 40 - max(width(say(c, k), 17, True) for k in ("before", "after")) - 14
        for k, (key, fill) in enumerate((("before", "faint"), ("after", "blue"))):
            v, yy = c[key], y + 50 + k * 36; a, b = v[0] / c["max"] * room, v[-1] / c["max"] * room
            if b > a: p.box(x + 20, yy, b, 24, fill, 4, more=' opacity=".45"')
            p.box(x + 20, yy, max(a, 3), 24, fill, 4).text(x + 20 + max(b, 3) + 10, yy + 18, say(c, key), 17, "soft" if k == 0 else "ink", 400 if k == 0 else 700)
    n = (len(M["changes"]) + 1) // 2; y = n * (h + 18) + 6
    p.box(2, y, 18, 18, "faint", 4).text(28, y + 15, "before", 16, "soft").box(102, y, 18, 18, "blue", 4).text(128, y + 15, "after", 16, "soft")
    p.save("changes", y + 24, "Before and after. " + ". ".join(f"{c['title']}: {say(c, 'before')}, then {say(c, 'after')}" for c in M["changes"]))


def paragraph(p):
    """what the model gets to read: links, or the paragraph"""
    w, h = 366, 262
    p.card(0, 0, w, h).text(22, 36, "Usual: ten links", 19, weight=700); p.card(W - w, 0, w, h).text(W - w + 22, 36, "Better: the paragraph", 19, weight=700)
    for i in range(5): p.box(22, 60 + i * 33, 120 + (i * 53) % 90, 9, "faint", 4).box(22, 74 + i * 33, 290 - (i * 37) % 80, 7, "plain", 3)
    x = W - w + 22; y = 58
    for i, n in enumerate((3, 2)):
        for k in range(n):
            hit = not i and k == 1; p.box(x, y, (300, 316, 210)[k], 16 if hit else 8, "blue" if hit else "plain", 4)
            if hit: p.text(x + 10, y + 12.5, "the sentence with the answer", 13, "#ffffff", 600)
            y += 26 if hit else 18
        p.text(x, y + 10, "source, date", 14, "soft"); y += 36
    p.text(22, h - 16, "29 of 49 questions right", 17, "soft", 600).text(x, h - 16, "45 of 49, same model", 17, "ink", 700)
    p.arrow(w + 24, h / 2, W - w - 24, h / 2)
    p.save("paragraph", h, "Usual web search gives the model ten links with short previews: 29 of 49 questions right. Better: the paragraphs that answer the question, with source and date: 45 of 49 right with the same model.")


def approval(p):
    """the agent asks, a service outside decides"""
    h = 236; p.card(0, 0, 250, h).text(22, 36, "The agent", 19, weight=700); p.lines(22, 64, wrap("has tools, tokens and a terminal. Whatever is checked in here, it can talk itself around.", 17, 206), 17, "soft")
    p.card(302, 0, 250, h).text(324, 36, "A small service", 19, weight=700); p.lines(324, 64, wrap("outside, with the only key to send. It reads your answer straight from the messenger.", 17, 206), 17, "soft")
    p.card(604, 0, 236, h).text(626, 36, "You", 19, weight=700); y = p.bubble(626, 54, "Send this mail to the garage?", 192, 17, "plain")
    p.add(f'<rect x="752" y="{y + 10:g}" width="66" height="42" rx="16" fill="none" stroke="{p.c["faint"]}"/>').text(785, y + 39, "👍", 22, anchor="middle")
    for a, b in ((22, "may only ask"), (324, "asks you, then acts")): p.text(a, h - 20, b, 17, "ink", 700)
    p.text(626, h - 20, "decide", 17, "ink", 700)
    p.arrow(260, h / 2, 292, h / 2); p.arrow(562, h / 2 - 12, 594, h / 2 - 12); p.arrow(594, h / 2 + 14, 562, h / 2 + 14)
    p.save("approval", h, "The agent may only ask. A small service outside the agent holds the only key, asks you on your phone and acts after your thumbs up.")


def social(p):
    """1280 x 640 for GitHub's social preview; photographed as a PNG"""
    inner = (HERE / "images" / f"hero-{p.theme}.svg").read_text(); inner = inner[inner.index(">") + 1:inner.rindex("</svg>")]
    p.box(0, 0, 1280, 640, "page", 0).add(f'<g transform="translate(40 48) scale(1.4286)">{inner}</g>').save("social", 640, "Carbon Atlas: a field guide to your own local AI agent.", w=1280)


if __name__ == "__main__":
    draw(hero, world, changes, paragraph, approval)
    if "social" in sys.argv: draw(social)
    print("written:", ", ".join(sorted(f.name for f in (HERE / "images").glob("*.svg"))))
