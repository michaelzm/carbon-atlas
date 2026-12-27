"""web-evidence 2: one call, and the sections of the web that answer a question come back. Local ranking, no account, nothing stored on disk.

POST /search {"query": search words, "question": what the person asked (stays on this machine), "budget": characters,
              "days": only the last n days, "voices": true = what people write in forums}
    1. asks all sources at once and ranks their excerpts                        (about 1-2 s, enough for most questions)
    2. evidence weak? reads the most promising pages itself, up to 14 at once   (1-2 s more)
    3. still weak? says so, so that the model searches again in other words instead of guessing
POST /read {"urls": [...], "question": ..., "full": false, "other": true = let Parallel read it}
    the pages as Markdown; of a long page only its outline and the sections that matter for the question"""
import concurrent.futures as cf, copy, ctypes, json, logging, os, re, sys, time, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import net, pages, rank, reddit, sources

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s"); log = logging.getLogger("web-evidence"); logging.getLogger("httpx").setLevel(logging.WARNING)
USE = [s for s in os.environ.get("SOURCES", "searxng,exa,parallel").split(",") if s in sources.ALL]
# Scores of the ranking model, measured: answer there 3.4 to 7.7 (everyday questions) and 6.2 to 10.5 (specific ones), invented things -3.4 to 3.4, sometimes 4 to 5
WEAK, SURE = float(os.environ.get("WEAK", "3.0")), float(os.environ.get("SURE", "4.5"))
pool, reader = cf.ThreadPoolExecutor(16), cf.ThreadPoolExecutor(32)
paused: dict[str, float] = {}; hits: dict[str, tuple[float, list]] = {}; cache: dict[str, tuple[float, dict]] = {}
libc = ctypes.CDLL("libc.so.6")                                          # glibc keeps freed memory: without malloc_trim 1.15 GB in use after a while, with it 0.4
BOARD = re.compile(r"(?i)(?:musst du? dich|du musst dich|bitte) (?:erst )?(?:registrieren|anmelden)|jetzt registrieren|(?:log|sign) ?in (?:or|to) |register (?:now|to reply)|reaktionen ?:? ?\d+ punkte|kategorien? .{0,40}themen .{0,40}beiträge")      # forum furniture
words = lambda s: set(re.findall(r"\w{3,}", s.lower()))


def ask(name: str, q: str, days: int = 0, voices: bool = False) -> list[dict]:
    if paused.get(name, 0) > time.time(): return []
    try: return sources.ALL[name](q, days, voices)
    except Exception as x:
        if "429" in str(x): paused[name] = time.time() + 90              # free of charge means: respect the limit
        log.info("source %s: %s", name, str(x)[:80]); return []


def gather(q: str, days: int = 0, voices: bool = False) -> list[dict]:
    """The same words within 10 minutes: no need to bother the sources again (the sections are still chosen anew for every question)."""
    k = f"{days} {voices} {q.strip().lower()}"; old = hits.get(k)
    if old and time.time() - old[0] < 600: return copy.deepcopy(old[1])
    C = collect(q, days, voices)
    if len(hits) > 100: hits.clear()
    if C: hits[k] = (time.time(), copy.deepcopy(C))
    return C


def collect(q: str, days: int = 0, voices: bool = False) -> list[dict]:
    """All sources at once. Whoever is missing after 1.6 s is left out, after 1.2 s if two have answered; with next to nothing it waits longer."""
    use = USE + ["hackernews"] * voices; late = 2.5 if voices or days else 0.0          # two searches in a row take longer
    t0 = time.time(); fs = {pool.submit(ask, n, q, days, voices): n for n in use}; got = {}
    while len(got) < len(fs):
        done, _ = cf.wait([f for f in fs if fs[f] not in got], timeout=0.1, return_when=cf.FIRST_COMPLETED)
        for f in done: got[fs[f]] = f.result()
        if time.time() - t0 > (6 if sum(map(len, got.values())) < 8 else late or (1.2 if sum(map(bool, got.values())) >= 2 else 1.6)): break
    C: dict[str, dict] = {}
    for i in range(20):                                                  # interleaved: the first hit of every source, then the second ...
        for n in use:
            if i < len(got.get(n, [])):
                h = got[n][i]; c = C.setdefault(sources.key(h["url"]), {"url": h["url"], "title": h["title"], "date": "", "ex": []})
                c["date"] = c["date"] or h["date"]; c["ex"].append((n, h["text"]))
    return list(C.values())


def page(u: str, wait: float = 5.0, links: bool = False) -> dict:
    """Kept for 30 minutes: a search is often followed by reading the same page."""
    k = f"{links} {u}"; hit = cache.get(k)
    if hit and time.time() - hit[0] < 1800: return hit[1]
    if reddit.is_thread(u):                                              # takes 5-20 s: only when somebody wants to read it, not during a search
        out = reddit.read(u, 42) if wait >= 10 else {"error": "Reddit threads are read one at a time"}
        if out.get("comments"): cache[k] = (time.time(), out)
        return out
    try: ct, b, _ = net.fetch(u, wait); out = pages.read(ct, b, u, links, bool(sources.COMMUNITY.search(u)))
    except Exception as x: return {"error": str(x)[:160] or type(x).__name__}
    if len(cache) > 150:
        for old in sorted(cache, key=lambda c: cache[c][0])[:50]: cache.pop(old, None)
    cache[k] = (time.time(), out); return out


def readable(C: list[dict], order: list[int], wait: float, n: int = 14, enough: int = 9) -> int:
    """Loads up to n pages at once (at most 3 per site) and hangs their text on the candidates."""
    t0 = time.time(); per: dict[str, int] = {}; todo = {}
    for i in order:
        h = urllib.parse.urlsplit(C[i]["url"]).hostname or ""
        if per.get(h, 0) < 3 and len(todo) < n: per[h] = per.get(h, 0) + 1; todo[reader.submit(page, C[i]["url"], wait)] = i
    ok = 0
    while todo and time.time() - t0 < wait:
        done, _ = cf.wait(todo, timeout=0.1, return_when=cf.FIRST_COMPLETED)
        for f in done: i = todo.pop(f); C[i]["page"] = f.result(); ok += "text" in C[i]["page"]
        if time.time() - t0 > 1.2 and ok >= enough: break
    return ok


def split(C: list[dict]) -> list[dict]:
    P, seen = [], set()
    for i, c in enumerate(C):
        g = c.get("page") or {}
        if "text" in g: c["date"] = c["date"] or g.get("date", ""); c["title"] = c["title"] or g.get("title", "")
        parts = [("facts", "", f) for f in g.get("facts", [])] + [(n, h, s) for n, t in c["ex"] for h, s in ([("", t)] if n == "searxng" and t else pages.excerpts(t))] + [("page", h, s) for h, s in pages.sections(g.get("text", ""))[:200]]
        for src, h, s in parts:
            if BOARD.search(s) and len(s) < 700: continue
            k = re.sub(r"\W+", "", s.lower())[:300]
            if k not in seen: seen.add(k); P.append({"c": i, "src": src, "h": h, "t": s, "n": len(P)})
    return P


def score(P: list[dict], C: list[dict], q: str, question: str, known: dict, most: int) -> list[float]:
    """Word matching picks the sections worth a look, the model reads those. Sets p["m"] (model score)."""
    doc = lambda p: C[p["c"]]["title"][:150] + (f' > {p["h"][:100]}' if p["h"] and p["h"][:40] not in C[p["c"]]["title"] else "") + "\n" + p["t"]
    D = [doc(p) for p in P]; ask_ = question or q; b = rank.bm25(f"{ask_} {q}", D); look = sorted(range(len(P)), key=lambda i: -b[i])[:most]
    new = [i for i in look if D[i] not in known]
    if new: known.update(zip([D[i] for i in new], rank.model(ask_, [D[i] for i in new])))
    for i, p in enumerate(P): p["m"] = known.get(D[i], -99.0)
    f = rank.fuse([p["m"] for p in P], b); return [x if p["m"] > -90 else -1.0 for x, p in zip(f, P)]


def select(P: list[dict], s: list[float], budget: int, show: int = 6, per: int = 3) -> list[int]:
    best, n, used = [], {}, 0
    for k in sorted(range(len(P)), key=lambda k: -s[k]):
        if s[k] < 0: break
        w = words(P[k]["t"]); c = P[k]["c"]
        if n.get(c, 0) >= per or (c not in n and len(n) >= show) or any(len(w & words(P[b]["t"])) > 0.8 * len(w) for b in best): continue
        if used + len(P[k]["t"]) > budget:
            if used > 0.7 * budget: break
            continue
        best.append(k); n[c] = n.get(c, 0) + 1; used += len(P[k]["t"])
    return best


def older(old: list[dict], n: int) -> list[dict]:
    return [{"url": c["url"], "title": c["title"], "date": c["date"], "older": True, "preview": next((t for _, t in c["ex"] if t), "")[:160]} for c in sorted(old, key=lambda c: c["date"], reverse=True)[:n]]


def search(q: str, question: str = "", budget: int = 3000, limit: int = 10, days: int = 0, voices: bool = False) -> dict:
    """days: only what is dated within the last days (undated pages are marked as such). voices: what people write in forums, not articles."""
    t0 = time.time(); aw, qw = words(question), words(q); cut = sources.since(days) if days else ""; show = 8 if voices else 6
    if voices: question = f"{question} ({q}: experiences, opinions, problems, praise of users)"[:600]
    elif question and qw and len(qw & aw) < 0.2 * len(qw): question = f"{question[:400]} ({q})"     # the search is about a side question: rank for both
    C = gather(q, days, voices); t1 = time.time(); known: dict = {}; steps = 1; read = 0; old: list[dict] = []
    def fresh():                                                         # dates can turn up with the page itself
        nonlocal C
        if days: old.extend(c for c in C if c["date"] and c["date"] < cut); C = [c for c in C if not (c["date"] and c["date"] < cut)]
    def choose(most: int):
        P = split(C); s = score(P, C, q, question, known, most)
        if days: s = [x * (1 if C[p["c"]]["date"] else .7) for x, p in zip(s, P)]
        if voices:                                                       # forums first; articles only fill up when there are hardly any
            com = [bool(sources.COMMUNITY.search(C[p["c"]]["url"])) for p in P]; many = len({p["c"] for p, k, x in zip(P, com, s) if k and p["m"] >= 0}) >= 3
            s = [x if k else (-1.0 if many else .5 * x) for x, k in zip(s, com)]
        best = select(P, s, budget, show, 2 if voices else 3)
        if best and (voices or days): floor = max(P[k]["m"] for k in best) - 4.5; best = [k for k in best if P[k]["m"] >= floor]     # few good ones beat many
        return P, s, best
    fresh()
    if not C: return {"results": [], "more": older(old, limit), "evidence": "none", "stats": {"s": round(t1 - t0, 2), "too_old": len(old)}}
    P, s, best = choose(60); top = sorted((P[k]["m"] for k in best), reverse=True); good = len({P[k]["c"] for k in best if P[k]["m"] >= WEAK})
    if good < 2 or top[0] < SURE or (days and sum(bool(C[c]["date"]) for c in {P[k]["c"] for k in best}) < 3):      # one good page can be wrong, two rarely
        steps = 2; lead = {}
        for p in P: lead[p["c"]] = max(lead.get(p["c"], -99.0), p["m"])
        order = sorted(range(len(C)), key=lambda i: -lead.get(i, -99.0))
        if voices: order.sort(key=lambda i: not sources.COMMUNITY.search(C[i]["url"]))
        read = readable(C, order, 2.5)
        for c in C: c["date"] = c["date"] or (c.get("page") or {}).get("date", "")
        fresh(); P, s, best = choose(110); top = sorted((P[k]["m"] for k in best), reverse=True)
    out = []
    for c in sorted({P[k]["c"] for k in best}, key=lambda c: -max(s[k] for k in best if P[k]["c"] == c)):
        ks = sorted((k for k in best if P[k]["c"] == c), key=lambda k: P[k]["n"])
        out.append({"url": C[c]["url"], "title": C[c]["title"], "date": C[c]["date"], "community": bool(sources.COMMUNITY.search(C[c]["url"])), "score": round(max(P[k]["m"] for k in ks), 1), "passages": [(f'{P[k]["h"]}: ' if P[k]["h"] and P[k]["h"][:40] not in C[c]["title"] else "") + P[k]["t"] for k in ks]})
    shown = {o["url"] for o in out}; more = [{"url": c["url"], "title": c["title"], "date": c["date"], "preview": next((t for _, t in c["ex"] if t), "")[:160]} for c in C if c["url"] not in shown][:max(0, limit - len(out))] + (older(old, 3) if len(out) < 3 else [])
    ev = "none" if not top else "weak" if top[0] < WEAK else "ok"
    st = {"step": steps, "candidates": len(C), "too_old": len(old), "pages_read": read, "sections": len(P), "top": round(top[0], 1) if top else None, "sources_s": round(t1 - t0, 2), "s": round(time.time() - t0, 2)}
    return {"results": out, "more": more, "evidence": ev, "stats": st}


WHOLE = re.compile(r"(?i)zusammenfass|fass\w*\b.{0,60}\bzusammen|\b(?:summar|überblick|worum geht|übersetz|translat|tl;?dr|komplett|vollständig|ganze[ns]?\b|entire|whole)")


def other_way(u: str) -> dict:
    """A page our own reader cannot open, as Parallel reads it."""
    try: s = sources.parallel_read(u, "The complete text of the page", 25)
    except Exception as x: return {"error": str(x)[:120]}
    return {"title": "", "date": "", "facts": [], "text": s} if len(s) >= 200 else {"error": "not readable"}


def read(u: str, question: str, full: bool, budget: int = 5000, other: bool = False) -> dict:
    g = other_way(u) if other and not reddit.is_thread(u) else page(u, 12, True)
    if "text" not in g or full or not question or WHOLE.search(question) or len(g["text"]) <= budget * 1.6: return {"url": u, **g}
    secs = pages.sections(g["text"]); D = [f'{g["title"]} > {h}\n{s}' for h, s in secs]; b = rank.bm25(question, D); look = sorted(range(len(D)), key=lambda i: -b[i])[:80]; m = dict(zip(look, rank.model(question, [D[i] for i in look])))
    top = max(m.values())                                                # measured: real questions 0.6 to 6.3, "read this for me" -4.6 to -7.8
    if top < -2: return {"url": u, **g}
    if top < 4: budget = int(budget * 1.8)                               # not sure where the answer is: show more
    s = rank.fuse([m.get(i, -99.0) for i in range(len(D))], b); take, used = set(), 0
    for i in sorted(range(len(D)), key=lambda i: -s[i]):
        if used + len(secs[i][1]) > budget: break
        take.add(i); used += len(secs[i][1])
    heads = list(dict.fromkeys(h for h, _ in secs if h)); lines, last = [], None
    for i in sorted(take):
        if last is not None and i != last + 1: lines.append("[...]")
        if secs[i][0] and (last is None or secs[last][0] != secs[i][0]): lines.append(f"## {secs[i][0]}")
        lines.append(secs[i][1]); last = i
    return {"url": u, **g, "text": "\n\n".join(g["facts"] + lines), "whole": len(g["text"]), "outline": heads[:40]}


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"; timeout = 60
    def log_message(self, *a): pass
    def send(self, c, o):
        b = json.dumps(o, ensure_ascii=False).encode(); self.send_response(c); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self): self.send(200, {"status": "ok", "sources": USE})
    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        if not 0 < n <= 2_000_000: self.close_connection = True; return self.send(413, {"error": "size"})
        try:
            r = json.loads(self.rfile.read(n)); t = time.time()
            if self.path == "/search":
                o = search(str(r["query"])[:300], str(r.get("question") or "")[:700], min(int(r.get("budget", 3000)), 12000), min(int(r.get("limit", 10)), 20), max(0, min(int(r.get("days") or 0), 3650)), bool(r.get("voices"))); log.info("search %s %s", o["evidence"], o["stats"])      # never the words themselves
            elif self.path == "/read":
                us = [str(u) for u in r["urls"][:10]]; o = {"results": list(pool.map(lambda u: read(u, str(r.get("question") or "")[:700], bool(r.get("full")), other=bool(r.get("other"))), us))}
                log.info("read %d of %d pages in %.1f s, %d of %d characters", sum("text" in x for x in o["results"]), len(us), time.time() - t, sum(len(x.get("text", "")) for x in o["results"]), sum(x.get("whole") or len(x.get("text", "")) for x in o["results"]))
            else: return self.send(404, {"error": "unknown"})
            self.send(200, o)
        except Exception as x: log.exception("failed"); self.send(400, {"error": str(x)[:200]})
        finally: libc.malloc_trim(0)


if __name__ == "__main__":
    rank.model("warm", ["up"]); libc.malloc_trim(0); log.info("ready, sources %s", USE); ThreadingHTTPServer(("0.0.0.0", 8102), H).serve_forever()
