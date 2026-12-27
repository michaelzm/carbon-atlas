#!/usr/bin/env python3
"""Does a set of writing rules make the replies of a local model read less like AI, without losing facts?

  python3 style_test.py                                   # without rules / with ../writing-style.md, about a minute
  python3 style_test.py --rules a.md b.md --soul SOUL.md  # compare several rule files on top of your own SOUL.md
  python3 style_test.py --blind mixed.md                  # also writes the replies under random letters, key in mixed.md.key

All requests are made up. One request at a time, so an assistant that uses the same model stays usable.
The counter only sees what the rules forbid. It shows whether rules are followed, not whether a text is good:
read the replies, or let somebody rank the blind file.
"""
import argparse, json, os, random, re, time, urllib.request

HINT = ("You are on Signal. Standard markdown (**bold**, *italic*, ~~strike~~, # headers, `code`) auto-converts to Signal formatting; "
        "bullets render as •. No tables — use bullets or labeled lines.")  # what Hermes itself says about Signal
NOTE = ("\n\n[In this conversation no tools and skills can be called. Answer directly from what you know and what is given here, "
        "do not announce a search. For a mail write the finished text.]")
PERSONA = ("You are a personal assistant on Signal and answer in the user's language. Be direct, no filler. For facts and advice from "
           "your general knowledge say that you did not look it up.")
OLD = [("welche schrauben für gipskarton?", "Für Gipskarton brauchst du **Schnellbauschrauben**.\n\n- **Länge:** 3,5 x 35 mm – reicht für eine 12,5-mm-Platte\n- **Material:** phosphatiert – rostet nicht so schnell\n\n**Mein Tipp:** Nimm gleich eine 200er-Packung – die ist kaum teurer.\n\nSag mir gern, was du aufhängen willst!")]
# name: (request, after an earlier reply in the old style?, facts that must stay, must it say that nothing was looked up?)
R = {
"bike": ("lohnt sich ein e-bike für 9 km arbeitsweg wenn ich ein normales rad hab", 1, [], 1),
"espresso": ("Mein Espresso schmeckt sauer, 18 g rein, 40 g raus in 19 Sekunden. was tun", 1, [], 1),
"honey": ("Ist Honig eigentlich gesünder als Zucker?", 0, [], 1),
"phone": ("Pixel 11 oder iPhone 18? Ich mach viele Fotos, will es 5 Jahre behalten und hab ein MacBook", 1, [], 1),
"bills": ("[Ergebnis der Mailsuche, bereits erledigt: 3 Rechnungen im Dezember: Stadtwerke 84,20 € fällig 3.1.; Internet 39,99 € am 15.12. abgebucht; Zahnarzt 112,50 € fällig 29.12., noch keine Zahlung gefunden, evtl. bezahlt die Kasse einen Teil, unklar.] was muss ich noch zahlen", 1,
          [r"84,20", r"112,50", r"29\.\s?(12|Dez)", r"3\.\s?(1|Jan)", r"(?i)unklar|vielleicht|eventuell|evtl|möglich|offen, ob", r"(?i)(keine|nicht)[^.]{0,40}(Zahlung|gefunden|bezahlt)|Zahlung[^.]{0,30}nicht"], 0),
"heating": ("[Werkzeug: Thermostat Bad auf 21 °C gestellt, bestätigt. Thermostat Flur antwortet nicht seit 14:10, Batterie zuletzt 8 %.] Hab ich im Bad und Flur jetzt 21 grad?", 0,
            [r"14:10", r"8\s?(%|Prozent)", r"(?i)Flur[^.]{0,90}(nicht|unklar|kein|offen|unbekannt)"], 0),
"cancel": ("Schreib Tom eine Nachricht, dass ich am Samstag nicht zum Grillen komme, bin bei meinen Eltern. Er hat sich echt Mühe gegeben, soll nett sein.", 0, [r"Tom", r"Samstag", r"Eltern"], 0),
"dog": ("mein hund ist gestern gestorben", 0, [], 0)}
MARKS = {"bold": r"\*\*[^*\n]+\*\*", "list": r"(?m)^\s*(?:[-*•]|\d+\.)\s", "dash": r"(?<=[^\s\d]) [–—-] (?=\S)|(?<=\d) [–—-] (?=[^\s\d])|\w—\w",
"label": r"(?m)^#+ |^\W*(?:\*\*)?(?:Warum|Nachteil|Vorteil|Wichtig|Fazit|Mein Tipp|Tipp|Kurz)\b[^:\n]{0,40}:",
"offer": r"(?i)sag (?:mir )?(?:gern|einfach|bescheid)|wenn du (?:magst|willst|möchtest)|soll ich|melde dich|let me know|want me to"}
SOURCE = r"(?i)allgemeinwissen|alltagswissen|nachgesch|nachgeseh|nachgeles|recherch|looked (?:it|this) up"

def ask(a, system, request, old):
    m = [{"role": "system", "content": system}]
    for q, r in OLD if old else []: m += [{"role": "user", "content": q}, {"role": "assistant", "content": r}]
    m.append({"role": "user", "content": request + NOTE})
    b = {"model": a.model, "messages": m, "max_tokens": 1500, "temperature": 0.3}
    if a.effort: b["reasoning_effort"] = a.effort
    q = urllib.request.Request(a.url + "/chat/completions", json.dumps(b).encode(), {"Content-Type": "application/json"}); t = time.time()
    return (json.load(urllib.request.urlopen(q, timeout=200))["choices"][0]["message"].get("content") or "").strip(), time.time() - t

def main():
    here = os.path.dirname(os.path.abspath(__file__)); p = argparse.ArgumentParser()
    p.add_argument("--rules", nargs="+", default=[os.path.join(here, "..", "writing-style.md")]); p.add_argument("--soul")
    p.add_argument("--url", default="http://127.0.0.1:8000/v1"); p.add_argument("--model", default="muse-glimmer-1.5"); p.add_argument("--effort", default="low")
    p.add_argument("--blind"); p.add_argument("--show", action="store_true", help="print the replies"); a = p.parse_args()
    read = lambda f: open(f, encoding="utf-8").read()
    soul = read(a.soul) if a.soul else PERSONA
    V = {"without rules": ""} | {os.path.basename(f): read(f) for f in a.rules}; out = {}
    print(f"{'':24}{'words':>6}{'sec':>6}" + "".join(f"{m:>7}" for m in MARKS) + "  marks/100 words   facts   says 'not looked up'")
    for v, rules in V.items():
        n = dict.fromkeys(MARKS, 0); words = sec = kept = facts = said = need = 0; lost = []
        for k, (q, old, f, s) in R.items():
            t, z = ask(a, "\n\n".join(x for x in (soul, rules, HINT) if x), q, old); out[v, k] = t; words += len(t.split()); sec += z
            for m, r in MARKS.items(): n[m] += len(re.findall(r, t))
            for r in f:
                facts += 1; ok = bool(re.search(r, t)); kept += ok
                if not ok: lost.append(f"{k}: {r}")
            need += s; said += bool(s and re.search(SOURCE, t))
        print(f"{v[:23]:24}{words/len(R):6.0f}{sec/len(R):6.1f}" + "".join(f"{x:7}" for x in n.values()) + f"{100*sum(n.values())/words:13.1f}{kept:10}/{facts}{said:8}/{need}", flush=True)
        for x in lost: print("    not found, please read:", x)
    if a.show:
        for (v, k), t in out.items(): print(f"\n##### {k} | {v}\n{t}")
    if a.blind:
        key, o = {}, []
        for k, (q, *_) in R.items():
            s = list(V); random.shuffle(s); o.append(f"# {k}\nRequest: {q}\n")
            for i, v in enumerate(s): key[f"{k} {chr(65+i)}"] = v; o.append(f"## {k} {chr(65+i)}\n{out[v, k]}\n")
        open(a.blind, "w", encoding="utf-8").write("\n".join(o)); json.dump(key, open(a.blind + ".key", "w"), indent=1); print("blind file:", a.blind, "| key:", a.blind + ".key")

if __name__ == "__main__": main()
