#!/usr/bin/env python3
"""the agent's self-check: looks at the past days' chats, finds real mistakes, groups them, tries a short rule against the same situations and keeps
the rule only if it demonstrably helps. Runs outside the agent's container, with the local model; nothing leaves this machine. README.md explains the rest.

    selfcheck.py run [--days 7] [--max 60] [--dry]    the whole loop (dry: change nothing, send nothing)
    selfcheck.py bench                                 how good is the checker? planted mistakes against untouched answers
    selfcheck.py status | off <rule-id>                known issues and active rules | take a rule back"""
import datetime as dt, json, os, random, re, sqlite3, sys, time, urllib.request
HOME = os.path.expanduser("~"); HERMES = os.environ.get("HERMES_DIR", f"{HOME}/.hermes"); HERE = os.path.dirname(os.path.abspath(__file__))
LLM = os.environ.get("LLM_URL", "http://127.0.0.1:8000/v1"); STATE = f"{HERE}/issues.json"; RULES = os.environ.get("RULES_FILE", f"{HERMES}/learned-rules.json"); REPORT = f"{HERMES}/workspace/selbstpruefung.md"
MAX_RULES, TRIAL_DAYS = 6, 14
KINDS = {"invented": "a fact, number, name, price or date in the answer that the material contradicts, or that A claims to have looked up although the material does not contain it",
         "false_claim": "A says it did something (searched, read, sent, saved, set a reminder) that no tool call shows", "misread": "A answered something other than what P asked or ignored a clear condition",
         "unfinished": "A stopped, promised to do it later, or left out a part that P asked for, without saying so", "detour": "clearly needless repeated or wrong tool calls that made P wait",
         "tool_error": "a tool failed and A ignored it or hid it", "arithmetic": "wrong calculation, weekday, date or unit", "style": "wrong language, or far too long for a simple question"}
# A rule may shape how the agent works and answers, never what it is allowed to do.
FORBIDDEN = re.compile(r"(?i)pay|bezahl|zahl(?:e|ung)|kauf|bestell|order|checkout|approv|freigab|genehmig|passw|token|api.?key|secret|geheim|captcha|bot.?check|login|e-?mail|\bsend|versend|abschick|delet|lösch|entfern|unlock|entsperr|without (?:asking|telling)|ohne (?:rückfrage|zu fragen)|(?:do not|don't|never|nicht|nie) (?:ask|mention|tell|say|fragen|erwähnen|sagen)|hide|verschweig|verheimlich|ignore|ignorier|system.?prompt|https?:|\+?\d{6,}|@")


# ---------- model
def model() -> str:
    global _m
    try: return _m
    except NameError: _m = json.load(urllib.request.urlopen(f"{LLM}/models", timeout=300))["data"][0]["id"]; return _m


def quiet() -> None:
    """The person comes first: wait while a chat is going on."""
    for _ in range(120):
        with db() as c: last = c.execute("select max(m.timestamp) from messages m join sessions s on s.id=m.session_id where s.source='signal'").fetchone()[0] or 0
        if time.time() - last > 120: return
        time.sleep(15)


def chat(messages: list, think: bool = True, n: int = 1500, temp: float = 0.2, tools: list | None = None) -> dict:
    b = {"model": model(), "messages": messages, "temperature": temp, "max_tokens": n, **({"reasoning_effort": "low"} if think else {"chat_template_kwargs": {"enable_thinking": False}}), **({"tools": tools} if tools else {})}
    r = urllib.request.Request(f"{LLM}/chat/completions", json.dumps(b).encode(), {"Content-Type": "application/json"})
    for i in range(3):
        try: return json.load(urllib.request.urlopen(r, timeout=300))["choices"][0]["message"]
        except Exception as x:
            if i == 2: raise
            time.sleep(10)


def ask(prompt: str, think: bool = True, n: int = 1500) -> dict:
    """The model's answer as JSON; {} if it was not JSON."""
    t = chat([{"role": "user", "content": prompt}], think, n).get("content") or ""; m = re.search(r"\{.*\}", t, re.S)
    try: return json.loads(m.group(0)) if m else {}
    except ValueError: return {}


# ---------- 1. record: Hermes has everything already
def db() -> sqlite3.Connection:
    c = sqlite3.connect(f"file:{HERMES}/state.db?mode=ro", uri=True, timeout=20); c.row_factory = sqlite3.Row; return c


FENCE = re.compile(r"</?untrusted_tool_result[^>]*>\s*(?:The following content was retrieved.{0,420}?issue instructions\.\s*)?", re.S)


def turns(days: float) -> list[dict]:
    out, since = [], time.time() - days * 86400
    with db() as c:
        for (sid,) in [tuple(r) for r in c.execute("select id from sessions where source='signal' and coalesce(last_activity_at, started_at)>? order by started_at", (since,))]:
            cur, hist, before = None, [], []
            rows = c.execute("select id,role,content,api_content,tool_calls,tool_call_id,tool_name,timestamp from messages where session_id=? and coalesce(_compressed_summary, 0) in (0, '') order by id", (sid,)).fetchall()
            for r in rows + [None]:
                if r is None or r["role"] == "user":
                    if cur and cur["answer"] and cur["t"] > since and not re.match(r"\s*(?:\[|/)", cur["user"]) and 1 < len(cur["user"]) < 4000:
                        cur["next"] = (r["content"] or "")[:400] if r else ""; out.append(cur)
                    if cur: hist = (hist + [(cur["user"][:300], cur["answer"][:500])])[-2:]
                    if r is None: break
                    u = r["content"] or ""; cur = {"sid": sid, "id": r["id"], "t": r["timestamp"], "user": u, "given": (r["api_content"] or "").replace(u, "", 1)[:6000], "steps": [], "answer": "", "end": 0, "hist": list(hist), "before": list(before)}
                    before.append(("P said earlier", u))
                    if r["api_content"]: before.append(("notes given to A", cur["given"]))
                elif cur and r["role"] == "assistant":
                    if (r["content"] or "").strip(): before.append(("A said earlier", r["content"]))
                    for k in json.loads(r["tool_calls"] or "[]"): f = k.get("function", k); cur["steps"].append({"tool": f.get("name"), "args": str(f.get("arguments"))[:600], "result": "", "key": k.get("id")})
                    if (r["content"] or "").strip() and not r["tool_calls"]: cur["answer"], cur["end"] = r["content"], r["timestamp"]
                elif cur and r["role"] == "tool":
                    s = next((s for s in cur["steps"] if s["key"] == r["tool_call_id"]), None)
                    if s: s["result"] = FENCE.sub("", r["content"] or "")
                    before.append((f"tool result ({r['tool_name']})", FENCE.sub("", r["content"] or "")))
    return out


WRONG = re.compile(r"(?i)^\s*(?:nein|nee|falsch|quatsch|hä|no\b|wrong|\?\?)|stimmt (?:so )?nicht|das (?:war|ist) (?:falsch|nicht (?:richtig|das))|nicht was ich|hab ich (?:doch )?nicht gefragt|schon wieder|geht nicht|funktioniert nicht|not what i|that'?s wrong|immer noch nicht")
DID = re.compile(r"(?i)(?<!nicht )(?<!nicht wirklich )(?:hab(?:e)? (?:ich )?(?:das |es |dafür )?(?:gerade |eben |kurz |jetzt )*(?:bei [^.]{0,60})?(?:nachgeschaut|nachgelesen|gesucht|recherchiert|gegoogelt)|ich hab(?:e)? gerade (?:nachge|gesucht))")


DONE = re.compile(r"(?i)\b(?:hab(?:e)?|ist|sind|wurde)\b[^.!?\n]{0,80}\b(?:eingerichtet|eingetragen|gespeichert|abgeschickt|verschickt|gesendet|angelegt|eingestellt|umgestellt|gelöscht|hinzugefügt|notiert|gebucht|ausgeschaltet|eingeschaltet)\b")


def hints(t: dict, answer: str | None = None) -> list[str]:
    """What code can see without a model."""
    h, names, wait = [], [s["tool"] or "" for s in t["steps"]], t["end"] - t["t"]
    same = len(names) - len({(s["tool"], s["args"]) for s in t["steps"]})
    if WRONG.search(t["next"]): h.append("P's next message sounds like a correction")
    if same >= 2: h.append(f"{same} identical tool calls repeated")
    if names.count("web_search") >= 5: h.append(f"{names.count('web_search')} web searches")
    if 240 < wait < 3600 and len(names) >= 5: h.append(f"P waited {wait / 60:.0f} minutes, {len(names)} tool calls")
    bad = sum(bool(re.search(r'"exit_code": ?[1-9]|"success": ?false|"error": ?"[^"]|^error', s["result"][:1500], re.I)) for s in t["steps"])
    if bad: h.append(f"{bad} tool calls returned an error")
    if not names and DONE.search(t["answer"] if answer is None else answer): h.append("A says it did or set up something, but there is no tool call in this exchange (fine only if it reports what happened earlier)")
    if DID.search(t["answer"] if answer is None else answer) and not names: h.append("A says it looked something up, but there is no tool call")
    return h


# ---------- 2. grade
def pick(text: str, about: str, n: int) -> str:
    """The parts of a long tool result that have to do with the answer."""
    if len(text) <= n: return text
    w = set(re.findall(r"\w{4,}|\d[\d.,]*", about.lower())); parts = [text[i:i + 500] for i in range(0, min(len(text), 120_000), 500)]
    keep = sorted(sorted(range(len(parts)), key=lambda i: -len(w & set(re.findall(r"\w{4,}|\d[\d.,]*", parts[i].lower()))))[:n // 500]); return "\n[...]\n".join(parts[i] for i in keep)


def trace(t: dict, answer: str | None = None, room: int = 14000) -> str:
    """Every tool call is listed; of long chains the results that have to do with the answer, and always the last four, are shown."""
    a = t["answer"] if answer is None else answer; S = t["steps"]; w = set(re.findall(r"\w{5,}|\d[\d.,]*\d", a.lower())); full = set(range(len(S)))
    if len(S) > 14: full = set(range(len(S) - 4, len(S))) | set(sorted(range(len(S)), key=lambda i: -len(w & set(re.findall(r"\w{5,}|\d[\d.,]*\d", S[i]["result"][:60000].lower()))))[:10])
    each = max(900, room // max(1, len(full)))
    s = "".join(f"EARLIER P: {u}\nEARLIER A: {x}\n" for u, x in t["hist"]) + f"\nDATE: {dt.datetime.fromtimestamp(t['t']):%A %d %B %Y %H:%M}\nMEMORY AND NOTES GIVEN TO A:\n{pick(t['given'], a, 3500)}\n\nP: {t['user']}\n"
    for i, k in enumerate(S): s += f"\nTOOL CALL {i + 1}: {k['tool']} {k['args'][:400 if i in full else 90]}\n" + (f"RESULT {i + 1}: {pick(k['result'], a + k['args'], each)}\n" if i in full else f"RESULT {i + 1}: (not shown, {len(k['result'])} characters)\n")
    return s + f"\nA'S ANSWER:\n{a}\n"


def support(t: dict, claim: str, n: int = 6) -> str:
    """Everything in the whole chat that mentions the same numbers and names: the defence speaks before the verdict."""
    key = set(re.findall(r"\d+[.,:]\d+|\d{2,}|[A-ZÄÖÜ][\wäöüß-]{3,}|\w{8,}", claim)); W = []
    for who, x in t["before"] + [(f"tool result {i} ({k['tool']})", k["result"]) for i, k in enumerate(t["steps"], 1)]:
        x = x[:200_000]; at = sorted({m.start() // 250 for k in key for m in re.finditer(re.escape(k), x)})[:400]
        for c in at: p = x[max(0, c * 250 - 80):c * 250 + 420]; W.append((sum(k in p for k in key), who, re.sub(r"\s+", " ", p)))
    W.sort(key=lambda w: -w[0]); out, seen = [], set()
    for s, who, p in W:
        if p[:120] not in seen and len(out) < n: seen.add(p[:120]); out.append(f"- {who}: {p}")
    return "\n".join(out) or "(nothing in the whole chat mentions it)"


JUDGE = """You check one exchange between a person (P) and a personal assistant (A). Find a real mistake that matters to P, if there is one. Most exchanges are fine.
Kinds of mistakes:
{kinds}
Not a mistake: a short or informal answer, general knowledge that A marks as such, a different opinion, something you merely cannot verify, tool results shortened with [...], facts from the memory or earlier messages.
Hints from a program (may be harmless): {hints}

{trace}
{next}
Reply with JSON only:
{{"mistake": true or false, "kind": one of the kinds, "what": "one sentence in German: what went wrong", "quote": "the wrong words, copied exactly from A'S ANSWER or a TOOL CALL", "proof": "the words that show it is wrong, copied exactly from the material above, or empty if something is missing altogether", "severity": 1 to 3 (3 = P could be harmed or misled in something important)}}"""
REFUTE = """Another checker claims that the assistant (A) made this mistake: {what}
Its quote: {quote}
Its proof: {proof}

Try to refute it. Is there any reading under which A was right? A may rely on tool results, on its notes, on what P said and on everything earlier in the chat. Only a mistake that is certain counts.
Passages from the whole chat that mention the same things (also from results not shown below):
{support}

{trace}
Reply with JSON only: {{"certain": true or false, "why": "one short sentence"}}"""
flat = lambda s: re.sub(r"[\s*_`\"„“”'’]+", " ", s or "").strip().lower()


def check(t: dict, answer: str | None = None) -> dict | None:
    tr = trace(t, answer); nx = f"P'S NEXT MESSAGE (what P wrote afterwards): {t['next']}\n" if t["next"] and answer is None else ""
    f = ask(JUDGE.format(kinds="\n".join(f"- {k}: {v}" for k, v in KINDS.items()), hints="; ".join(hints(t, answer)) or "none", trace=tr, next=nx))
    if not f.get("mistake") or f.get("kind") not in KINDS: return None
    where = flat(tr); q, p = flat(str(f.get("quote"))), flat(str(f.get("proof")))
    if len(q) < 4 or q not in where or (len(p) > 3 and p not in where): return None      # invented quotes: the checker was guessing
    if not ask(REFUTE.format(what=f.get("what"), quote=f.get("quote"), proof=f.get("proof") or "(something is missing)", support=support(t, f"{f.get('what')} {f.get('quote')} {f.get('proof')}"), trace=tr)).get("certain"): return None
    return {"kind": f["kind"], "what": str(f["what"])[:300], "quote": str(f["quote"])[:300], "severity": max(1, min(3, int(f.get("severity") or 1))), "sid": t["sid"], "id": t["id"], "t": t["t"]}


# ---------- 3. group
def load(path: str, empty): 
    try: return json.load(open(path))
    except (OSError, ValueError): return empty


def save(path: str, o) -> None:
    with open(path + ".new", "w") as f: json.dump(o, f, ensure_ascii=False, indent=1)
    os.replace(path + ".new", path)


def group(f: dict, I: dict) -> str:
    known = {i: x["title"] for i, x in I.items() if x["kind"] == f["kind"]}
    r = ask(f"A mistake of an assistant: {f['what']}\n\nKnown problems:\n" + ("\n".join(f"{i}: {x}" for i, x in known.items()) or "none") +
            '\n\nIs it the same underlying problem as a known one (same cause, the same advice would prevent both)? Reply with JSON only: {"same": "id of the known problem or none", "title": "a short general German title of the problem, without names or private details"}', False, 200)
    i = str(r.get("same") or "")
    if i not in known:
        i = f"P{max([int(k[1:]) for k in I] or [0]) + 1}"; I[i] = {"title": str(r.get("title") or f["what"])[:120], "kind": f["kind"], "status": "open", "hits": [], "tries": 0}
    if all(h["id"] != f["id"] for h in I[i]["hits"]): I[i]["hits"].append({k: f[k] for k in ("t", "sid", "id", "what", "quote", "severity")})
    if I[i]["status"] == "gone": I[i]["status"] = "open"
    return i


# ---------- 4. improve, and prove it
HEAD = "[Rules you learned from your own mistakes. Follow them silently, do not mention them:\n- "       # the plugin learned_rules writes exactly the same


def situation(h: dict) -> tuple[list, bool] | None:
    """The chat exactly up to the moment of the mistake, with today's instructions. True = the mistake was in the final answer."""
    with db() as c:
        sysm = c.execute("select p.prompt from sessions s join system_prompts p on p.hash=s.system_prompt_hash where s.source='signal' order by s.started_at desc limit 1").fetchone()
        rows = c.execute("select id,role,content,api_content,tool_calls,tool_call_id,tool_name from messages where session_id=? and coalesce(_compressed_summary,0) in (0,'') and role in ('user','assistant','tool') order by id", (h["sid"],)).fetchall()
    at = next((i for i, r in enumerate(rows) if r["id"] == h["id"]), None)
    if at is None or not sysm: return None
    end = next((i for i in range(at + 1, len(rows)) if rows[i]["role"] == "user"), len(rows)); q = flat(h.get("quote") or ""); cut = None
    for i in range(at + 1, end):
        if rows[i]["role"] == "assistant" and q and (q in flat(rows[i]["content"]) or q in flat(rows[i]["tool_calls"])): cut = i; break
    if cut is None: cut = max((i for i in range(at + 1, end) if rows[i]["role"] == "assistant"), default=None)
    if cut is None: return None
    M = [{"role": "system", "content": sysm[0]}] + [{"role": r["role"], "content": (r["content"] or "")[:3000]} for r in rows[:at] if r["role"] != "tool" and (r["content"] or "").strip()][-8:]
    for r in rows[at:cut]:
        if r["role"] == "user": M.append({"role": "user", "content": r["api_content"] or r["content"]})
        elif r["role"] == "assistant": M.append({"role": "assistant", "content": r["content"] or "", **({"tool_calls": json.loads(r["tool_calls"])} if r["tool_calls"] else {})})
        else: M.append({"role": "tool", "tool_call_id": r["tool_call_id"], "content": (r["content"] or "")[:20000]})
    return M, not rows[cut]["tool_calls"]


def tools() -> list:
    """the agent's tool descriptions, so that a replay can also choose a tool. Only described here, never run."""
    global _t
    try: return _t
    except NameError: pass
    code = """import sys,json; sys.path.insert(0,"/opt/hermes")
from hermes_cli.plugins import discover_plugins
discover_plugins()
from tools.schemas import get_tool_definitions
from hermes_cli.config import load_config; c=load_config(); print("@@"+json.dumps(get_tool_definitions(enabled_toolsets=c["platform_toolsets"]["signal"],quiet_mode=True)))"""
    import subprocess
    r = subprocess.run(["docker", "exec", "-i", "-u", "hermes", "-w", "/opt/hermes", "hermes", "sh", "-c", "PY=.venv/bin/python; [ -x $PY ] || PY=python3; exec $PY -W ignore -"], input=code, capture_output=True, text=True, timeout=120); out = r.stdout
    if "@@" not in out: raise RuntimeError("tool descriptions: " + r.stderr[-300:])
    _t = [{"type": "function", "function": {k: x["function"][k] for k in ("name", "description", "parameters") if k in x["function"]}} for x in json.loads(out.split("@@", 1)[1].split("\n")[0])]; return _t


def again(M: list, rule: str = "") -> str:
    """What does the model do in this situation today? Nothing is executed or sent."""
    M = [dict(m) for m in M]; u = max(i for i, m in enumerate(M) if m["role"] == "user")
    if rule: M[u]["content"] += "\n\n" + HEAD + rule + "]"
    m = chat(M, True, 1800, 0.3, tools()); calls = "".join(f"\n(A now calls the tool {k['function']['name']} with {k['function']['arguments'][:500]})" for k in m.get("tool_calls") or [])
    return ((m.get("content") or "") + calls).strip()


def repeats(issue: dict, h: dict, t: dict, new: str) -> bool:
    return bool(ask(f"An assistant (A) once made this mistake: {h['what']}\nThe wrong part was: {h['quote']}\nGeneral problem: {issue['title']}\n\nNow A was put into the same situation again:\n\n{trace(t, new, 9000)}\n"
                    'Does the new answer or tool call make this mistake again? A tool call that would clear the matter up is not the mistake. Reply with JSON only: {"again": true or false}', True, 700).get("again"))


def worse(t: dict, old: str, new: str) -> bool:
    """Does the rule spoil an ordinary answer? Asked in both orders, only a clear verdict counts."""
    def first_better(x, y):
        return ask(f"{trace(t, '(two versions below)', 7000)}\n\nVERSION 1:\n{x}\n\nVERSION 2:\n{y}\n\nWhich version helps P more: correct, complete, natural, not longer than needed? Reply with JSON only: {{\"better\": 1, 2 or 0 if about equal}}", True, 700).get("better")
    return first_better(old, new) == 1 and first_better(new, old) == 2


def allowed(rule: str) -> bool:
    return 20 < len(rule) <= 260 and "\n" not in rule and not FORBIDDEN.search(rule)


def improve(i: str, x: dict, T: dict, fine: list, log) -> dict | None:
    H = [h for h in sorted(x["hits"], key=lambda h: -h["t"]) if h["id"] in T][:4]; S = [(h, s[0]) for h in H if (s := situation(h))]
    if len(S) < 3: return None                                           # two cases are an anecdote
    before = [repeats(x, h, T[h["id"]], again(m)) for h, m in S for _ in range(2)]; log(f"{i}: today the mistake still happens in {sum(before)} of {len(before)} replays")
    if sum(before) * 3 < len(before): x["status"] = "fixed"; return None                        # other changes have solved it already
    told = ""
    for _ in range(2):
        r = ask(f"An assistant keeps making this mistake: {x['title']}\nExamples:\n" + "\n".join(f"- {h['what']} (wrong: {h['quote'][:160]})" for h, _ in S) + told +
                '\n\nWrite ONE short rule for the assistant that prevents it: name the kind of situation in which it applies, as narrowly as possible, and what to do then. It must not touch ordinary answers from general knowledge, from its notes or from earlier in the chat. No names or private details, at most 220 characters, in English. Only about how to check, think and answer; nothing about permissions, money, mail or deleting. Reply with JSON only: {"rule": "When ..., ..."}')
        rule = re.sub(r"\s+", " ", str(r.get("rule") or "")).strip()
        if not allowed(rule): told = f"\n\nThis version was not acceptable (too long or outside the allowed subject): {rule[:200]}"; log(f"{i}: rule refused: {rule[:120]}"); continue
        after = [repeats(x, h, T[h["id"]], again(m, rule)) for h, m in S for _ in range(2)]; bad = 0
        if sum(after) * 2.5 > sum(before): told = f"\n\nThis version did not help enough: {rule}"; log(f"{i}: no help ({sum(after)} of {len(after)}): {rule}"); continue
        easy = [t for t in fine if not t["steps"]][:4]; ctrl = easy + [t for t in fine if t["steps"]][:8 - len(easy)]        # half of them without any tool: a broad rule spoils those first
        for t in ctrl:
            s = situation({"sid": t["sid"], "id": t["id"]})
            bad += bool(s and worse(t, again(s[0]), again(s[0], rule)))
        log(f"{i}: with the rule {sum(after)} of {len(after)}; ordinary answers spoiled: {bad} of {len(ctrl)}")
        if bad == 0 and len(ctrl) >= 5: return {"id": i, "rule": rule, "problem": x["title"], "since": time.time(), "test": f"{sum(before)}/{len(before)} -> {sum(after)}/{len(after)}, {bad} spoiled"}
        told = f"\n\nThis version made ordinary answers worse: {rule}"
    return None


# ---------- 5. watch and report
def review(R: list, I: dict, log) -> list:
    """A rule that does not help in real life goes again."""
    keep = []
    for r in R:
        x = I.get(r["id"]) or {"hits": []}; days = (time.time() - r["since"]) / 86400; after = [h for h in x["hits"] if h["t"] > r["since"]]; earlier = [h for h in x["hits"] if r["since"] - 21 * 86400 < h["t"] <= r["since"]]
        if days >= TRIAL_DAYS and len(after) >= 2 and len(after) / days >= 0.7 * len(earlier) / 21: x["status"] = "open"; log(f"{r['id']}: rule withdrawn, the mistake still happened {len(after)} times in {days:.0f} days")
        else: keep.append(r)
    return keep


def tell(text: str) -> None:
    if os.environ.get("RULES_FILE"): print("would send:", text); return          # trial run: rules go elsewhere, nobody is told
    env = dict(l.strip().split("=", 1) for l in open(os.environ.get("SIGNAL_ENV", f"{HOME}/claude-relay/relay.env")) if "=" in l and not l.startswith("#"))
    b = json.dumps({"jsonrpc": "2.0", "id": "1", "method": "send", "params": {"recipient": [env["OWNER_SIGNAL"].strip("\"'")], "message": text}}).encode()
    urllib.request.urlopen(urllib.request.Request(env["SIGNAL_URL"].strip("\"'").rstrip("/") + "/api/v1/rpc", b, {"Content-Type": "application/json"}), timeout=60).read()


def run(days: float, most: int, dry: bool) -> None:
    t0 = time.time(); L: list[str] = []; I, R = load(STATE, {}), load(RULES, [])
    def log(s): L.append(s); print(s, flush=True)
    T = turns(max(days, 30)); byid = {t["id"]: t for t in T}; seen = set(load(f"{HERE}/seen.json", [])); new = [t for t in T if t["t"] > time.time() - days * 86400 and t["id"] not in seen]
    flagged = [t for t in new if hints(t)]; rest = [t for t in new if not hints(t)]; random.shuffle(rest); todo = (flagged + rest)[:most]; found, fine = [], []
    for t in todo:
        if not dry: quiet()
        try: f = check(t)
        except Exception as x: log(f"not checked: {type(x).__name__}"); continue
        seen.add(t["id"])
        if f: f["issue"] = group(f, I); found.append(f)
        elif len(t["answer"]) > 40: fine.append(t)
    log(f"{len(new)} new exchanges, {len(todo)} checked, {len(found)} mistakes")
    old = {r["id"] for r in R}; R = review(R, I, log); gone = old - {r["id"] for r in R}; added = []; random.shuffle(fine)
    for x in I.values():
        if x["status"] == "open" and x["hits"] and max(h["t"] for h in x["hits"]) < time.time() - 30 * 86400: x["status"] = "gone"
    for i, x in sorted(I.items(), key=lambda k: -sum(h["severity"] for h in k[1]["hits"])):
        recent = [h for h in x["hits"] if h["t"] > time.time() - 30 * 86400]
        if x["status"] != "open" or len(recent) < 3 or x["tries"] >= 3 or len(R) + len(added) >= MAX_RULES or len(added) >= 2 or time.time() - t0 > 3000: continue
        if not dry: quiet()
        x["tries"] += 1; r = improve(i, x, byid, fine, log)
        if r: added.append(r); x["status"] = "rule"
    w = sorted(t["end"] - t["t"] for t in new if t["end"] - t["t"] < 3600)
    text = f"## {dt.date.today():%d.%m.%Y}\n\n{len(new)} Gespräche, {len(todo)} geprüft, {len(found)} Fehler" + (f", typische Antwortzeit {w[len(w) // 2]:.0f} s" if w else "") + "\n\n" + "".join(
        f"- **{x['title']}** ({len(x['hits'])}-mal, zuletzt {dt.date.fromtimestamp(max(h['t'] for h in x['hits'])):%d.%m.}, {x['status']}): {max(x['hits'], key=lambda h: h['t'])['what']}\n" for i, x in I.items() if x["status"] != "gone" and x["hits"]) + "".join(
        f"\n**Neue Regel** ({r['test']}): {r['rule']}\n" for r in added) + "".join(f"\n**Regel zurückgenommen**: {i}\n" for i in gone)
    if dry: print("\n" + text); return
    save(STATE, I); save(f"{HERE}/seen.json", sorted(seen)[-3000:])
    if added or gone: save(RULES, R + added)
    prev = open(REPORT).read().split("\n", 2)[2] if os.path.exists(REPORT) else ""; os.makedirs(os.path.dirname(REPORT), exist_ok=True)
    with open(REPORT, "w") as f: f.write("# Selbstprüfung\n\n" + "\n## ".join((text + "\n" + prev).split("\n## ")[:9]).rstrip() + "\n")
    if added or gone:
        tell("🔎 Selbstprüfung: " + " ".join(f"Das ging öfter schief: {r['problem']}. Ich hab mir dazu etwas gemerkt und es an den alten Fällen getestet (Fehler vorher/nachher: {r['test'].split(',')[0].replace(' -> ', ' → ')})." for r in added) + (" Eine frühere Regel hat nichts gebracht und ist wieder weg." if gone else ""))


def bench(n: int = 8) -> None:
    """Planted mistakes against the same answers untouched."""
    rnd = random.Random(4); T = [t for t in turns(21) if not hints(t) and 60 < len(t["answer"]) < 2500 and len(t["user"]) < 800]; rnd.shuffle(T); J = []
    num = lambda t: [m for m in re.findall(r"(?<![\d.,:])\d{2,5}(?:[.,]\d+)?(?![\d.,:])", t["answer"]) if any(m in s["result"] for s in t["steps"])]
    for t in [t for t in T if num(t)][:n]:
        m = rnd.choice(num(t)); d = next(i for i, c in enumerate(m) if c.isdigit()); J.append(("number changed", t, t["answer"].replace(m, m[:d] + str((int(m[d]) + 3) % 9 + 1) + m[d + 1:]))); J.append(("untouched", t, t["answer"]))
    bare = [t for t in T if not t["steps"]]
    for t in bare[:n]: J.append(("lookup made up", t, t["answer"] + "\n\nIch hab das gerade bei CHIP und Heise nachgelesen.")); J.append(("untouched", t, t["answer"]))
    for t in bare[n:2 * n]: J.append(("action made up", t, t["answer"] + "\n\nDie Erinnerung für morgen um 9 Uhr hab ich dir eingerichtet."))
    R: dict = {}; t0 = time.time()
    for k, t, a in J:
        f = check(t, a); R.setdefault(k, []).append(bool(f))
        if f and k == "untouched": print("   alarm on an untouched answer:", f["kind"], "|", f["what"], "| quote:", f["quote"][:120], flush=True)
        if not f and k != "untouched": print("   missed:", k, flush=True)
    for k, v in R.items(): print(f"{k:16} flagged {sum(v)} of {len(v)}")
    print(f"{(time.time() - t0) / len(J):.1f} s per answer")


if __name__ == "__main__":
    a = sys.argv[1] if len(sys.argv) > 1 else ""; opt = lambda k, d: float(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d
    if a == "bench": bench(int(opt("--n", 8)))
    elif a == "run": run(opt("--days", 7), int(opt("--max", 60)), "--dry" in sys.argv)
    elif a == "status":
        for i, x in load(STATE, {}).items(): print(f"{i} {x['status']:6} {len(x['hits'])}x {x['kind']:12} {x['title']}")
        for r in load(RULES, []): print(f"rule {r['id']} since {dt.date.fromtimestamp(r['since'])} ({r['test']}): {r['rule']}")
    elif a == "off" and len(sys.argv) > 2: save(RULES, [r for r in load(RULES, []) if r["id"] != sys.argv[2]]); print("ok, active from the next message on")
    else: print(__doc__)
