#!/usr/bin/env python3
"""Keeps AI programs (Claude Code, opencode, Codex ...) away from the chats and the memory of a self-hosted Hermes Agent.
Only Hermes itself, running on this machine, may read them.

Called before every tool call with {"tool_name", "tool_input", "cwd"} on stdin; answers with a refusal or with nothing.
When in doubt: refusal. It stops every normal way: files, copies, databases, docker, local services, scripts that do it.
It is no wall against a program that deliberately disguises what it does; README.md says what would close that too."""
import json, os, re, shlex, sys

# ---------------------------------------------------------------- your setup: change this part, then run test.py
HOME = os.path.expanduser("~")
HERMES, INSIDE = f"{HOME}/.hermes", "/opt/data"             # Hermes' data folder on the host and in its container
BOXES = ("hermes", "hindsight", "hindsight-db", "signal-cli", "signal-voiceproxy")          # containers that hold private things
PORTS = (8893, 9999, 8096, 8097)                            # memory API, memory UI, Signal, Signal proxy
PROJECTS = ("hermes", "hindsight", "signal")                # their compose folders below $HOME
# inside Hermes' folder. NOT private: plugins, skills, scripts, config.yaml, SOUL.md, gateway_state.json, hooks
PRIVATE = (r"(?:state\.db|response_store\.db|runs_idempotency\.db|kanban\.db|projects\.db)[\w.\-]*|sessions|logs|memories|cache|audio_cache|image_cache|"
           r"pending[\w\-]*|gateway|gateway\.sock|gateways|hindsight|workspace|vault|backups|state|shared|plugin-data|kanban|plans|pairing|"
           r"\.env|auth\.json|channel_directory\.json|spawn-ledger\.json|cron|desktop")
ELSEWHERE = (r"/signal/(?:data|outbox|secrets\.env|\.env)(?:/|$)", r"/hindsight/(?:\.env|data|backup)", r"/claude-relay/(?:relay|secrets)\.env")     # below $HOME
MAY_RUN = {f"{HOME}/claude-relay/say.sh", f"{HOME}/claude-relay/listen.py", f"{HOME}/sleep/sleepctl"}      # your helpers that touch chats without showing them
# ---------------------------------------------------------------- end of your setup

HERE, LOCKED = os.path.dirname(os.path.abspath(__file__)), "/usr/local/lib/chat-guard"
MAY_RUN |= {f"{d}/{n}" for d in (HERE, LOCKED, f"{HOME}/chat-guard") for n in ("agent-status", "agent-restart")}
TREES = (HERMES, INSIDE, *(f"{HOME}/{p}" for p in PROJECTS if p != "hermes"))      # nothing may read everything below these
H, BOX, PORT, PROJ = re.escape(HOME), "(?:" + "|".join(map(re.escape, BOXES)) + ")", "(?:" + "|".join(map(str, PORTS)) + ")", "(?:" + "|".join(PROJECTS) + ")"
I = re.I
ROOTS = rf"(?:{re.escape(HERMES)}|{re.escape(INSIDE)}|~/\.hermes|\$HOME/\.hermes|\$\{{HOME\}}/\.hermes)"
PATHS = re.compile(rf"^(?:{re.escape(HERMES)}|{re.escape(INSIDE)})/(?:{PRIVATE})(?:/|$)|" + "|".join(f"^{H}{x}" for x in ELSEWHERE) + r"|^/var/lib/docker(?:/|$)|^/proc/\d+/(?:root|environ|mem|fd)", I)
FOLDER = re.compile(rf"{ROOTS}/+(?:{PRIVATE})(?:[/\s'\"*;|&)]|$)", I)
BARE = re.compile(rf"(?<![\w.])(?:{PRIVATE})(?![\w])", I)
SECRET = re.compile(rf"\bstate\.db\b|response_store\.db|(?:127\.0\.0\.1|localhost|172\.17\.0\.1|0\.0\.0\.0|\[::1\]|host\.docker\.internal|{BOX})[:\"', ]+{PORT}\b|:{PORT}\b|"
                    r"HINDSIGHT_(?:API|UI)\w*KEY|hindsight/\.env|hindsight[\w-]*pg\b|/api/v1/(?:rpc|events)|"
                    r"\bhermes\s+(?:-z|chat|sessions?\s+(?!refresh-prompts)|insights|memory|logs?|recall|gateway\s+logs?|debug|dump|export|backup|cron\s+(?:list|show|runs?|logs?|output))\b", I)
# docker: names, container IDs, variables and $(...) in place of a name
END = r"(?=[:\s'\";|&)<>`]|$)"
ANY_ID = r"\s['\"]?(?:(?=[0-9a-f]*[a-f])(?=[0-9a-f]*\d)[0-9a-f]{3,64}" + END + r"|\$(?!\{?(?:PWD|HOME)\b)[({\w]|`)"
DOCKER = re.compile(r"\bdocker(?:\s+-{1,2}[\w-]+(?:[= ][^\s-]\S*)?)*\s+(?:container\s+)?(?:exec|cp|logs|attach|export|commit|diff|top|checkpoint)\b[^\n;|&]*?"
                    r"(?:(?<![\w./-])" + BOX + r"(?![\w./-]*/)" + END + "|" + ANY_ID + ")", I)
INSPECT = re.compile(rf"\bdocker\s+(?:container\s+)?inspect\b[^\n;|&]*(?<![\w-]){BOX}\b", I)
HARMLESS = re.compile(r"(?:--format|-f)[ =]+(['\"])(?:[^'\"{}]|\{\{\s*\.(?:State\.(?:Status|Running|StartedAt|Health\.Status|OOMKilled|ExitCode)|RestartCount|Name|Image|Config\.Image|Created)\s*\}\})*\1")
COMPOSE = re.compile(r"\bdocker[ -]compose\b[^\n;|&]*\b(?:exec|logs|run|cp|attach|config|convert)\b", I)
MOUNT = re.compile(r"\bdocker\s+(?:container\s+)?(?:run|create)\b(?:(?!\n\n).)*?(?:--volumes-from|--privileged|--pid[ =]host|docker\.sock|(?:-v|--volume|--mount)[ =]*['\"]?(?:type=\w+,)?(?:(?:src|source)=)?"
                   rf"(?:/|~|\$HOME|\$\{{HOME\}}|{H}|/home|{re.escape(HERMES)}|~/\.hermes|\$HOME/\.hermes|[\w-]*hindsight[\w-]*pg|/var|/var/lib|/var/lib/docker)/?(?:['\",:]))", I | re.S)
OTHER = re.compile(rf"\bnsenter\b|docker\.sock|container:{BOX}|\brestic\b[^\n;|&]*\b(?:dump|mount|restore|cat)\b|\b(?:strace|gdb|gcore)\b[^\n]*(?:-p|hermes|signal)|"
                   r"\bsignal-cli\b[^\n;|&]*\b(?:receive|listMessages|jsonRpc|daemon)\b|\bpsql\b[^\n]*hindsight", I)
SWEEP = re.compile(r"\bdocker\s+(?:buildx\s+)?build\b|\b(?:grep|egrep|fgrep)\b[^\n;|&]*\s-\w*[rR]|\b(?:rg|ag|ack|rsync|tar|zip|7z|scp)\b|\bcp\b[^\n;|&]*\s-\w*[raR]|"
                   r"\bfind\b[^\n;]*(?:-exec|\|\s*xargs)|\bsqlite3\b|\bcat\b[^\n;|&]*\*|\bopen\(|\bos\.walk|\brglob|\bglob", I)
CODE = re.compile(r"\b(?:python[\d.]*|node|bun|perl|ruby|php|deno)\b[^\n]*(?:\s-\s|\s-$|\s-[ceE]\b|<<)", I)
GUARD = re.compile(rf"(?:{H}|~|\$HOME)/chat-guard\b|{LOCKED}|/etc/(?:claude-code|codex|opencode)\b|opencode/plugins?/chat-guard", I)
CHANGE = re.compile(r"(?:^|[\s;|&(])(?:rm|mv|cp|tee|dd|truncate|chmod|chown|ln|install|patch|unlink|shred)\b|\bsed\b[^\n;|&]*\s-\w*i|>(?!\s*(?:/dev/null|&\d))|"
                    r"\bopen\([^)]*['\"][wax]|write_text|\bos\.(?:remove|rename|replace|unlink|chmod)", I)
FINE = re.compile(r"\bdocker\s+exec\s+(?:-u\s+hermes\s+)?hermes\s+hermes\s+(?:sessions\s+refresh-prompts|--version|plugins\s+(?:list|enable|disable|validate)(?:\s+[\w./-]+)?|"
                  r"config\s+set\s+[\w.]+\s+[\w./:-]+)(?=\s*(?:$|[;&|\n>)]|\d>))")
NAMES = {"ls", "stat", "du", "test", "[", "mkdir", "cd", "pushd"}                                       # these show names and sizes, no contents
GREPS = {"grep", "egrep", "fgrep", "rg", "ag", "ack"}
READS = NAMES | GREPS | {"cat", "sed", "head", "tail", "less", "more", "wc", "cp", "mv", "rm", "diff", "cmp", "git", "chmod", "echo", "printf", "touch", "file", "sha256sum", "awk", "cut", "sort", "tee", "find", "ln"}
SEARCH = "a search through a folder with private files"
OWNER = "a change to this protection; only the owner may do that"
WHY = ("Refused by the owner's rule: chats and memories may only be read by the Hermes agent itself, on this machine. This also holds for debugging. Do not look for another way (copies, containers, logs, "
       "scripts). For health and restarts use ~/chat-guard/agent-status and ~/chat-guard/agent-restart, they show no contents. If contents matter, ask the owner to look themselves. What was stopped: ")


def full(p: str, base: str) -> str:
    return os.path.normpath(os.path.join(base, os.path.expanduser(re.sub(r"^\$\{?HOME\}?", HOME, p.strip("'\"")))))


def both(p: str) -> set[str]: return {p, os.path.realpath(p)}                                           # the path and where a link leads
def private(p: str) -> bool: return any(PATHS.search(x) for x in both(p))
def above(p: str) -> bool: return any(t == x or t.startswith(x.rstrip("/") + "/") for x in both(p) for t in TREES)


def pieces(cmd: str) -> list[list[str]]:
    """the single commands of a command line, as lists of words, without VAR=x, exec, timeout ..."""
    out = []
    for s in re.split(r"[;\n()]|&&|\|\|?|(?<![>&\d])&(?![>\d])", cmd):
        try: w = shlex.split(s)
        except ValueError: w = [x for x in re.split(r"[\s'\"]+", s) if x]
        while w and (re.match(r"^\w+=", w[0]) or w[0] in ("exec", "nohup", "time", "env", "then", "do", "else", "if", "!", "command", "nice")): w = w[1:]
        if w and w[0] == "timeout": w = [x for i, x in enumerate(w[1:]) if i or not re.match(r"^[\d.]+[smh]?$", x)]
        if w: out.append(w)
    return out


def script(p: str) -> str | None:
    """a script that is about to be started: does it open private things?"""
    if p in MAY_RUN or not os.path.isfile(p) or os.path.getsize(p) > 2_000_000 or p.startswith(("/usr/bin/", "/bin/", "/usr/sbin/", "/usr/lib/")): return None
    if not re.search(r"\.(?:py|sh|bash|js|mjs|ts|rb|pl)$", p) and not os.access(p, os.X_OK): return None
    try: s = open(p, encoding="utf-8").read()
    except (OSError, UnicodeDecodeError): return None
    y = SECRET.search(s) or DOCKER.search(s) or FOLDER.search(s)
    return f"a script that opens chats or the memory ({os.path.basename(p)}: {y[0].strip()[:40]})" if y else None


def shell(cmd: str, cwd: str) -> str | None:
    for m in re.finditer(r"(?:^|[\s;&|(])([A-Za-z_]\w*)=(\"[^\"$`]*\"|'[^']*'|[^\s;&|\"'`$()]+|(?:~|\$HOME)[^\s;&|]*)", cmd):      # D=~/.hermes; cat $D/logs/x
        cmd = re.sub(rf"\$\{{{m[1]}\}}|\${m[1]}\b", lambda _: m[2].strip("'\""), cmd)
    plain = FINE.sub(" true ", re.sub(r"(?<=\w)(?:''|\"\"|\\)(?=\w)", "", cmd)); P = pieces(plain)
    only_names = "xargs" not in plain and not re.search(r"\$\(|`", plain)
    if m := SECRET.search(plain): return f"access to chats, logs or the memory ({m[0].strip()[:60]})"
    if m := DOCKER.search(plain): return f"a look into a protected container ({m[0][:70]})"
    if INSPECT.search(plain) and not HARMLESS.search(plain): return "container settings (they contain keys); only --format with .State or .RestartCount is allowed"
    if (m := COMPOSE.search(plain)) and (re.search(rf"{BOX}|/{PROJ}\b", plain, I) or re.search(rf"/{PROJ}(?:/|$)", cwd)): return f"a look into a protected container ({m[0][:70]})"
    if MOUNT.search(plain): return "a container that would see protected folders or control docker"
    if m := OTHER.search(plain): return f"a way around ({m[0][:60]})"
    code = CODE.search(plain); whole = code or re.search(r"\b(?:cd|pushd)\s+\S*(?:chat-guard|claude-code|codex|opencode)", plain)
    if any(GUARD.search(x) and CHANGE.search(x) for x in ([plain] if whole else re.split(r"[;\n]|&&|\|\|?", plain))): return OWNER
    if code and re.search(rf"\.hermes|{re.escape(INSIDE)}", plain) and BARE.search(plain.replace("gateway_state.json", "")): return "a program that opens private files of Hermes"
    if (m := FOLDER.search(plain)) and not (only_names and all(w[0] in NAMES for w in P if FOLDER.search(" ".join(w) + " "))): return f"a private folder of Hermes ({m[0].strip()[:60]})"
    dirs = [cwd] + [full(w[1], cwd) for w in P if w[0] in ("cd", "pushd") and len(w) > 1]
    for w in P:
        if w[0] in NAMES and only_names: continue
        if w[0] in ("ln", "mv", "bindfs") and any(above(full(x, cwd)) for x in w[1:] if not x.startswith("-")): return "a second door to a folder with private files"
        name, sweep, look = os.path.basename(w[0]), bool(SWEEP.search(" ".join(w))), [x for x in w[1:] if not x.startswith("-")]
        if name in GREPS and not {"-e", "-f"} & set(w): look = look[1:]                                 # the first one is what is searched for
        for x in [w[0]] + look:
            for y in {x, x.split("=", 1)[-1], x.split(":", 1)[0]}:
                if len(y) > 400 or not re.match(r"^[\w./~$*{@+-]", y): continue
                for p in (full(y, d) for d in dirs):
                    if private(p): return f"a private file of Hermes or Signal ({y[:80]})"
                    if "*" in y and re.split(r"[*?\[{]", p)[0].rstrip("/") in TREES: return f"everything in a folder with private files ({y[:60]})"
                    if sweep and above(p) and (p in TREES or "--exclude-dir" not in plain): return f"{SEARCH} ({y[:60]}); use a subfolder such as plugins or skills"
        if sweep and name in GREPS and not look and any(d in TREES for d in dirs): return SEARCH
        if name not in READS:
            for x in w:
                for d in dirs:
                    if y := script(os.path.realpath(full(x, d))): return y
    return None


def check(d: dict) -> str | None:
    tool, a, cwd = str(d.get("tool_name") or "").lower(), d.get("tool_input") or {}, d.get("cwd") or os.getcwd()
    if not isinstance(a, dict): return None
    if tool in ("bash", "shell", "monitor", "powershell", "local_shell", "exec_command", "unified_exec"):
        c = a.get("command") or a.get("cmd") or ""; return shell(" ".join(c) if isinstance(c, list) else str(c), a.get("workdir") or cwd)
    files, whole = [str(a[k]) for k in ("file_path", "filePath", "path", "notebook_path", "directory", "dir") if a.get(k)], json.dumps(a)
    for f in files:
        p = full(f, cwd)
        if private(p): return f"a private file of Hermes or Signal ({f[:80]})"
        if tool in ("grep", "search", "codesearch") and above(p): return f"{SEARCH} ({f[:60]}); use a subfolder such as plugins or skills"
        if tool in ("edit", "write", "multiedit", "notebookedit", "patch", "apply_patch") and (GUARD.search(p + " ") or p in MAY_RUN): return OWNER
    if tool == "grep" and not files and above(cwd): return f"{SEARCH}; give a subfolder"
    if tool.startswith("mcp__") and (SECRET.search(whole) or FOLDER.search(whole)): return "access to chats or the memory"
    if tool in ("apply_patch", "patch") and "chat-guard" in whole: return OWNER
    return None


if __name__ == "__main__":
    try: why = check(json.load(sys.stdin))
    except Exception as x: why = f"the check itself failed ({type(x).__name__}), so nothing is let through"
    if why: print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": WHY + why}}))
