"""Reddit threads with their comments, without a visit to reddit.com: the site shows automated readers a check ("Prove your humanity"), and its feeds
ended in November 2026. Parallel (free, no key) reads the page for us; with Reddit's own short address it nearly always brings the comments, with the long one
mostly only the post. What comes back is the whole page with menus and advertising, so it is cut down to post and comments."""
import re, time, urllib.parse, uuid
import sources

ID = re.compile(r"^https?://(?:[\w-]+\.)?(?:reddit\.com/(?:r/[\w-]+/|u(?:ser)?/[\w-]+/)?comments/|redd\.it/)([a-z0-9]{4,10})(?=[/?#]|$)", re.I)
SHARE = re.compile(r"^https?://(?:[\w-]+\.)?reddit\.com/r/[\w-]+/s/\w+", re.I)
HEAD = re.compile(r"(?m)^(?:.*?\s)?\[([\w-]{2,25}|\[deleted\])\]\(https?://(?:www\.)?reddit\.com/user/[\w-]+/?\)(?P<op>\s*OP)?[^\n]{0,40}?•\s*(?:\[(?P<age>[^\]]{2,20})\]\(https?://[^)\s]*/comment/\w+/?\)|(?P<ad>\[(?:Ad|Promoted)\]))")
END = re.compile(r"(?m)^#+ (?:People also ask|More posts you may like|Community Info|Related Answers|Top Posts|View Post in)|^New to Reddit\?")
JUNK = re.compile(r"(?i)^(?:\d+ more repl(?:y|ies)|more replies|share|reply|public|join|read more.*|learn more|collapse video player|comment image|play now|open comment sort options|sort by.*|\d+:\d+ .*|search comments.*|skip to .*|go to .*|profile badge.*|upvote .*|r/\w+ - .*|[-*]?\s*(?:best|top|new|controversial|old|q&a)|\* \* \*|[-*•])$")
VOTES = re.compile(r"(?i)\bupvote\s+(-?[\d.,]+K?)\s+downvote")


def is_thread(url: str) -> bool: return bool(ID.match(url) or SHARE.match(url))


def _lines(s: str) -> str:
    s = re.sub(r"!?\[(?:[^\[\]]|\[[^\[\]]*\])*? avatar\]\([^)]*\)|\[\]\([^)]*\)", " ", s)                            # avatars, empty links
    s = re.sub(r"\[(?:More replies|\d+ more repl(?:y|ies)|Comment Image|Learn More)\]\([^)]*\)", "\n", s)
    s = re.sub(r"\[([^\[\]]+)\]\((https?://[^)\s]+)\)", lambda m: m[1] if "reddit.com" in m[2] or m[1].startswith(("r/", "u/")) else f"{m[1]} ({m[2]})" if len(m[2]) < 90 else m[1], s)
    out = []
    for l in (re.sub(r"[ \t]+", " ", x).strip() for x in s.split("\n")):
        l = re.sub(r"^Profile Badge for the Achievement .*?Commenter(?: Top \d+% Commenter)?\s*", "", l)
        if l and not JUNK.match(l) and (not out or out[-1] != l): out.append(l)
    return "\n".join(out)


def clean(raw: str) -> dict:
    """{"title", "text" (Markdown: post, then one paragraph a comment), "comments"} or {"error"}."""
    e = END.search(raw, raw.find("Comments Section") if "Comments Section" in raw else 0); body = raw[:e.start()] if e else raw
    t = re.search(r"(?m)^# (?!Comments Section|Community|People also|More posts)(.+)$", body); title = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", t[1]).strip() if t else ""
    cut = body.find("# Comments Section"); H = [h for h in HEAD.finditer(body) if h["ad"] or cut < 0 or h.start() > cut]
    first = min([x for x in (cut, H[0].start() if H else -1) if x > 0] or [len(body)]); post = _lines(body[t.end() if t else 0:first])
    post = re.split(r"(?m)^[^\n]*• (?:Ad|Promoted)\b", post)[0]; up = VOTES.search(body[t.end() if t else 0:first]); post = re.sub(r"(?i)\s*\bupvote\s+-?[\d.,]+K? downvote.*$", "", post, flags=re.S); post = re.sub(r"(?i)\s*\bshare\s*$", "", post).strip()
    m = re.search(r"\[(r/[\w-]+)\]\([^)]*\) • ([^\n]{2,16})", body[:4000]); by = re.search(r"\[u/([\w-]+)\]", body[:t.start()] if t else ""); C = []
    for i, h in enumerate(H):
        x = body[h.end():H[i + 1].start() if i + 1 < len(H) else len(body)]; v = VOTES.search(x); s = _lines(x[:v.start()] if v else x)
        if h["ad"] or h[1] == "AutoModerator" or not s or s in ("[deleted]", "[removed]"): continue
        C.append(f"**{h[1]}**{' (author of the post)' if h['op'] else ''}, {h['age']}{f', {v[1]} votes' if v else ''}: " + s.replace("\n", " / "))
    if not title and not C: return {"error": "the thread came back empty"}
    C = list(dict.fromkeys(C)); where = ", ".join(x for x in (m[1] if m else "", f"u/{by[1]}" if by else "", m[2].strip() if m else "", f"{up[1]} votes" if up else "") if x)
    return {"title": f"{title}{f' ({m[1]})' if m else ''}", "date": "", "facts": [], "comments": len(C),
            "text": f"# {title}\n{where}\n\n{post}\n\n## Comments ({len(C)} read, the thread can have more)\n\n" + ("\n\n".join(C) or "None could be read. Do not guess what they say.")}


def read(url: str, wait: float = 40.0) -> dict:
    end = time.time() + wait; m = ID.match(url); best: dict = {"error": "Reddit thread not readable at the moment"}; clean_url = url.split("?")[0].split("#")[0]
    for u in ([f"https://redd.it/{m[1]}", f"https://www.reddit.com/comments/{m[1]}/", f"https://redd.it/{m[1]}"] if m else [clean_url, clean_url]):
        if end - time.time() < 6: break
        try:
            d = sources.parallel_read(u, "The post and all comments with author, age and votes", min(25.0, end - time.time())); g = clean(d) if d else {"error": "empty"}
        except Exception as x: g = {"error": str(x)[:120]}
        if "text" in g and ("text" not in best or g["comments"] > best["comments"]): best = g
        if best.get("comments", 0) >= 3: break
        time.sleep(0.5)
    return best
