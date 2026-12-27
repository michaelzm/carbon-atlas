"""Where candidates come from. Every source is asked at the same time; one that fails or is slow is simply missing.

SearXNG (your own instance) gives links with a preview. Exa, Parallel and Keenable have free endpoints for agents (no key, limited rate)
that already return text excerpts, so a page counts even when the site itself refuses to be read. Only the search words are sent, never the question."""
import datetime as dt, html, json, os, re, time, urllib.parse, uuid
import httpx

SEARXNG = os.environ.get("SEARXNG_URL", "http://127.0.0.1:8888")
_c = httpx.Client(timeout=6, trust_env=False, headers={"User-Agent": "personal-assistant/1.0"})
_session = uuid.uuid4().hex                                               # random per start, Parallel uses it to count requests


MONTHS = {m: i % 12 + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec jan feb mär apr mai jun jul aug sep okt nov dez".split())}


def snippet_date(text: str, today: dt.date | None = None) -> str:
    """Search engines put the date in front of the preview: "10.12.2026 ...", "Oct 21, 2026 · ", "vor 3 Tagen", "5 days ago"."""
    s = text[:40].strip(); today = today or dt.date.today()
    try:
        if m := re.match(r"(\d{1,2})\.(\d{1,2})\.(20\d\d)\b", s): d = dt.date(int(m[3]), int(m[2]), int(m[1]))
        elif m := re.match(r"([A-Za-z]{3})[a-z]*\.? (\d{1,2}), (20\d\d)\b", s): d = dt.date(int(m[3]), MONTHS[m[1].lower()], int(m[2]))
        elif m := re.match(r"(\d{1,2})\.? ([A-Za-zä]{3})[a-zä]*\.? (20\d\d)\b", s): d = dt.date(int(m[3]), MONTHS[m[2].lower()], int(m[1]))
        elif m := re.match(r"(?:vor (?=\d{1,2} [mstw])|(?=\d{1,2} \w+ ago\b))(\d{1,2}) (minute|stunde|tag|woche|hour|min|day|week)", s, re.I): d = today - dt.timedelta(int(m[1]) * {"t": 1, "d": 1, "w": 7}.get(m[2][0].lower(), 0))
        else: return ""
        return d.isoformat() if d <= today + dt.timedelta(1) else ""
    except (ValueError, KeyError): return ""


def hit(url, title, text, date="", src="") -> dict:
    date = (date or "")[:10] or snippet_date(text or "")
    return {"url": url, "title": re.sub(r"\s+", " ", title or "").strip(), "text": (text or "").strip(), "date": (date or "")[:10], "src": src}


def _searx(q: str, days: int) -> list[dict]:
    span = {} if not days else {"time_range": "day" if days <= 1 else "week" if days <= 7 else "month" if days <= 31 else "year"} if days <= 366 else {}
    d = _c.get(f"{SEARXNG}/search", params={"q": q, "format": "json", **span}).json()
    return [hit(r["url"], r.get("title"), r.get("content"), r.get("publishedDate"), "searxng") for r in d.get("results", []) if r.get("url")]


def searxng(q: str, days: int = 0, voices: bool = False) -> list[dict]:
    if not voices: return _searx(q, days)
    a, b = _searx(f"{q} reddit", days), _searx(f"{q} Forum Erfahrungen" if GERMAN.search(q) else f"{q} forum", days)
    return [h for pair in zip(a + [None] * len(b), b + [None] * len(a)) for h in pair if h]


GERMAN = re.compile(r"(?i)[äöüß]|\b(?:der|die|das|und|für|mit|erfahrung\w*|speicher|kaufen|gut|besser|lohnt|haus\w*|\w+(?:ung|kraftwerk|gerät|maschine|heit|keit))\b")
since = lambda days: (dt.date.today() - dt.timedelta(days)).isoformat()


def _mcp(url: str, tool: str, args: dict, wait: float = 6.0) -> str:
    r = _c.post(url, timeout=wait, json={"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": tool, "arguments": args}}, headers={"Accept": "application/json, text/event-stream"})
    if r.status_code != 200: raise RuntimeError(f"HTTP {r.status_code}")
    body = r.content.decode("utf-8", "replace"); parts = [body] if body.lstrip().startswith("{") else [l[6:] for l in re.split(r"\r\n|\r|\n", body) if l.startswith("data: ")]
    for p in parts:
        d = json.loads(p); res = d.get("result") or {}; text = " ".join(c.get("text", "") for c in res.get("content") or [])
        if d.get("error") or res.get("isError"): raise RuntimeError(str(d.get("error") or text)[:200])
        if text: return text
    raise RuntimeError("empty answer")


def exa(q: str, days: int = 0, voices: bool = False) -> list[dict]:
    out, args = [], {"query": f"forum thread or reddit discussion where users share their own experience with {q}" if voices else q, "numResults": 10}
    goal = ("First-hand posts and comments by users, no shops and no advertising. " if voices else "") + (f"Only pages published after {since(days)}." if days else "")
    if goal: args["objective"] = goal
    for block in _mcp("https://mcp.exa.ai/mcp", "web_search_exa", args).split("\n---\n"):
        f = {k: (m.group(1).strip() if (m := re.search(rf"(?m)^{k}:[ \t]*(.*)$", block)) else "") for k in ("Title", "URL", "Published")}
        text = block.split("Highlights:", 1)[1] if "Highlights:" in block else ""
        if f["URL"]: out.append(hit(f["URL"], f["Title"], text, f["Published"] if re.match(r"\d{4}-", f["Published"]) else "", "exa"))
    return out


def parallel(q: str, days: int = 0, voices: bool = False) -> list[dict]:
    goal = (f"First-hand opinions and experiences of users about: {q}. Prefer forum threads and Reddit over shops and articles." if voices else q) + (f" Only pages published after {since(days)}." if days else "")
    d = json.loads(_mcp("https://search.parallel.ai/mcp", "web_search", {"objective": goal, "search_queries": [f"{q} site:reddit.com", f"{q} forum"] if voices else [q], "session_id": _session}))
    return [hit(r.get("url"), r.get("title"), "\n...\n".join(r.get("excerpts") or []), r.get("publish_date"), "parallel") for r in d.get("results") or [] if r.get("url")]


def parallel_read(url: str, goal: str, wait: float = 25.0) -> str:
    """A page as Parallel reads it (Markdown); for pages that our own reader cannot open."""
    d = json.loads(_mcp("https://search.parallel.ai/mcp", "web_fetch", {"urls": [url], "objective": goal, "full_content": True, "session_id": uuid.uuid4().hex}, wait))
    x = (d.get("results") or [{}])[0]; return x.get("full_content") or "\n\n".join(x.get("excerpts") or [])


def keenable(q: str, days: int = 0, voices: bool = False) -> list[dict]:
    r = _c.post("https://api.keenable.ai/v1/search/public", json={"query": q, "max_results": 10}, headers={"X-Keenable-Title": "personal-assistant"})
    if r.status_code != 200: raise RuntimeError(f"HTTP {r.status_code}")
    return [hit(x.get("url"), x.get("title"), x.get("snippet") or x.get("description"), x.get("published_date") or x.get("published_at"), "keenable") for x in r.json().get("results") or [] if x.get("url")]


def hackernews(q: str, days: int = 0, voices: bool = False) -> list[dict]:
    """Comments on Hacker News, through its open interface; dated, only useful for technical topics."""
    if not voices: return []
    d = _c.get("https://hn.algolia.com/api/v1/search", params={"query": q, "tags": "comment", "hitsPerPage": 10, "numericFilters": f"created_at_i>{int(time.time()) - (days or 730) * 86400}"}).json()
    clean = lambda s: html.unescape(re.sub(r"<[^>]+>", " ", s or ""))
    return [hit(f'https://news.ycombinator.com/item?id={h["objectID"]}', f'Hacker News: {h.get("story_title") or ""}', clean(h.get("comment_text"))[:1500], h.get("created_at"), "hackernews") for h in d.get("hits", [])]


COMMUNITY = re.compile(r"(?i)//(?:[\w-]+\.)*(?:reddit\.com/r/|news\.ycombinator\.com|stackexchange\.com|stackoverflow\.com|gutefrage\.net|quora\.com|trustpilot\.\w+/review|lemmy\.|[\w-]*(?:forum|community|board)[\w-]*\.)|/(?:forums?|threads?|community|discussions?|topic|viewtopic|showthread|board|t)[/.?-]")
ALL = {"searxng": searxng, "exa": exa, "parallel": parallel, "keenable": keenable, "hackernews": hackernews}


def key(url: str) -> str:
    """The same page under slightly different addresses."""
    u = re.sub(r"^https?://(www\.|m\.|amp\.)?", "", url.split("#")[0]); u = re.sub(r"[?&](utm_[^&]*|gclid|fbclid|srsltid|ref|wt_mc)=?[^&]*", "", u); return u.rstrip("/?&").lower()
