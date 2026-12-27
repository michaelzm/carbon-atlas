#!/usr/bin/env python3
"""Keeps outside skills for Hermes up to date, by itself.   update.py [run|status|back <source>]

Once a day: look for new versions -> wait 3 days (a hijacked version is usually noticed by then) -> Hermes' own skill
scanner and a comparison with the running version -> try it out -> swap in one step. If anything is odd, the running
version stays and the reason is in current/STATUS.md, which Hermes can read too.
The folder current/ is mounted read-only into Hermes's container; this program never opens Hermes's own data."""
import fcntl, json, os, re, shutil, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

B = Path(__file__).resolve().parent
LIVE, REPOS, OLD, NEW, STATE = B / "current", B / "repos", B / "previous", B / "new", B / "state.json"
IMAGE, WAIT = "nousresearch/hermes-agent:stable", 3 * 86400
SOURCES = {
    "anthropic": dict(repo="anthropics/skills", path="skills",
                      take=["frontend-design", "canvas-design", "theme-factory", "algorithmic-art", "doc-coauthoring", "mcp-builder"]),
    "uiux": dict(repo="nextlevelbuilder/ui-ux-pro-max-skill", path=".claude/skills", take=["ui-ux-pro-max"]),
}
CODE = (".py", ".js", ".mjs", ".cjs", ".ts", ".sh")
NET = re.compile(rb"\b(urllib\.request|requests\.(?:get|post)|httpx|aiohttp|socket\.|curl |wget |fetch\(|XMLHttpRequest|"
                 rb"child_process|subprocess|os\.system|eval\(|exec\(|base64|npx |pip install|npm install)")
SCAN = """import sys, json
sys.path.insert(0, "/opt/hermes")
from pathlib import Path
from tools.skills_guard import scan_skill
from agent.skill_utils import parse_frontmatter
out = {}
for d in sorted(p.parent for p in Path("/n").glob("*/SKILL.md")):
    r = scan_skill(d, source=sys.argv[1])
    fm, body = parse_frontmatter((d / "SKILL.md").read_text(encoding="utf-8"))
    out[d.name] = dict(verdict=r.verdict, high=sorted({f"{f.pattern_id} {f.file}" for f in r.findings if f.severity in ("high", "critical")}),
                       ok=fm.get("name") == d.name and len(str(fm.get("description") or "")) > 20 and len(body) > 300)
print(json.dumps(out))"""
ENV = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}


def sh(*a, t=180, **k):
    return subprocess.run([str(x) for x in a], capture_output=True, text=True, timeout=t, **k)


def git(s, *a):
    r = sh("git", "-c", "core.hooksPath=/dev/null", "-C", REPOS / s, *a, env=ENV)
    if r.returncode:
        raise RuntimeError(f"git {a[0]}: {r.stderr.strip()[-160:]}")
    return r.stdout.strip()


def load():
    try:
        return json.loads(STATE.read_text())
    except FileNotFoundError:
        return {}


def save(o):
    x = STATE.with_suffix(".tmp")
    x.write_text(json.dumps(o, indent=1, ensure_ascii=False))
    x.replace(STATE)


def day(t):
    return time.strftime("%Y-%m-%d %H:%M", time.localtime(t)) if t else "never"


def unpack(s, c, commit):
    """the chosen skills of one version: only plain files, no links, no tests, no hidden files"""
    out = NEW / s
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    tree = [x for x in git(s, "ls-tree", "-r", "-z", commit, "--", *[f"{c['path']}/{n}" for n in c["take"]]).split("\0") if x]
    have = sh("git", "-C", REPOS / s, "cat-file", "--batch-check", "--batch-all-objects").stdout
    miss = {b for b in (x.split("\t")[0].split()[2] for x in tree) if b not in have}
    if miss:  # all missing files in one go instead of one connection each
        q = sh("git", "-C", REPOS / s, "fetch", "-q", "--no-tags", "--no-write-fetch-head", "--filter=blob:none", "--stdin", "origin", input="\n".join(miss) + "\n", env=ENV)
        if q.returncode:
            raise RuntimeError(f"loading files: {q.stderr.strip()[-160:]}")
    for line in tree:
        meta, name = line.split("\t", 1)
        mode, _, blob = meta.split()
        rel = Path(name).relative_to(c["path"])
        if mode not in ("100644", "100755") or ".." in rel.parts or "tests" in rel.parts or any(p.startswith(".") for p in rel.parts):
            continue
        f = out / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        with f.open("wb") as w:
            subprocess.run(["git", "-C", str(REPOS / s), "cat-file", "blob", blob], stdout=w, check=True, timeout=60, env=ENV)
    return out


def risky(d):
    return {f"{f.relative_to(d)}: {m.decode()}" for f in d.rglob("*") if f.is_file() and f.suffix in CODE for m in set(NET.findall(f.read_bytes()))}


def check(s, c, d, known):
    """(reasons against this version, serious findings); known = findings of the running version, None at the first installation"""
    bad = [f"{n} is missing" for n in c["take"] if not (d / n / "SKILL.md").is_file()]
    size = sum(f.stat().st_size for f in d.rglob("*") if f.is_file())
    if size > 40e6:
        bad.append(f"too large ({size / 1e6:.0f} MB)")
    r = sh("docker", "run", "--rm", "-i", "--network", "none", "--memory", "1g", "-v", f"{d}:/n:ro", "--entrypoint", "sh", IMAGE,
           "-c", 'P=/opt/hermes/.venv/bin/python; [ -x $P ] || P=python3; exec $P - "$0"', c["repo"], input=SCAN)
    try:
        res = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return bad + [f"the scanner did not run: {r.stderr.strip()[-120:]}"], []
    high = sorted(f"{n}: {h}" for n, x in res.items() for h in x["high"])
    bad += [f"{n}: rated dangerous by the scanner" for n, x in res.items() if x["verdict"] == "dangerous"]
    bad += [f"{n}: SKILL.md incomplete" for n, x in res.items() if not x["ok"]]
    if known is not None:
        bad += [f"new finding: {h}" for h in high if h not in known][:5]
        bad += [f"new in a program: {x}" for x in sorted(risky(d) - risky(LIVE / s))][:5]
    if s == "uiux":
        for q in (["part of a whole", "--domain", "chart"], ["travel checklist", "--design-system"]):
            t = sh("docker", "run", "--rm", "--network", "none", "--read-only", "-u", "1000", "-v", f"{d}:/n:ro", "--entrypoint", "python3",
                   IMAGE, "/n/ui-ux-pro-max/scripts/search.py", *q)
            if t.returncode or len(t.stdout) < 400:
                bad.append(f"the search no longer works ({q[-1]})")
    return bad, high


def swap(s, d):
    OLD.mkdir(exist_ok=True)
    LIVE.mkdir(exist_ok=True)
    if (LIVE / s).exists():
        shutil.rmtree(OLD / s, ignore_errors=True)
        (LIVE / s).rename(OLD / s)
    d.rename(LIVE / s)


def one(s, c, x):
    now, r, first = time.time(), REPOS / s, not (LIVE / s).is_dir()
    if not (r / "HEAD").is_file():
        REPOS.mkdir(exist_ok=True)
        shutil.rmtree(r, ignore_errors=True)
        q = sh("git", "clone", "-q", "--bare", "--filter=blob:none", c.get("url") or f"https://github.com/{c['repo']}", r, t=300, env=ENV)
        if q.returncode:
            raise RuntimeError(q.stderr.strip()[-160:])
    branch = git(s, "symbolic-ref", "--short", "HEAD")
    git(s, "fetch", "-q", "origin", f"+{branch}:{branch}")
    head = git(s, "rev-parse", branch)
    x["looked"] = now
    seen = x.setdefault("seen", {})
    seen.setdefault(head, now)  # when WE saw it first: the dates inside a commit can be faked
    if first:
        want = git(s, "rev-list", "-1", f"--before={int(now - WAIT)}", branch) or head
        seen.setdefault(want, now - WAIT)
    else:
        ripe = [k for k, t in seen.items() if now - t >= WAIT and t > seen.get(x.get("commit"), 0)]
        want = max(ripe, key=seen.get) if ripe else None
    if want and want not in (x.get("commit"), x.get("refused")):
        d = unpack(s, c, want)
        same = not first and sh("diff", "-rq", d, LIVE / s).returncode == 0
        bad, high = ([], x.get("high", [])) if same else check(s, c, d, None if first else x.get("high", []))
        if bad:
            x.update(refused=want, why=bad)
        else:
            if not same:
                swap(s, d)
                x["changed"] = now
            x.update(commit=want, high=high, why=None, refused=None)
    x["waiting"] = head if head not in (x.get("commit"), x.get("refused")) else None
    x["seen"] = dict(sorted(seen.items(), key=lambda k: k[1])[-40:])
    x["error"] = None


def report(st):
    L = ["# Outside skills: status", "", "Checked every day by itself. New versions wait 3 days and then have to pass the checks, otherwise the old one stays.", ""]
    for s, c in SOURCES.items():
        x = st.get(s, {})
        L.append(f"- **{c['repo']}**: version {(x.get('commit') or '?')[:9]}, last renewed {day(x.get('changed'))}, last looked {day(x.get('looked'))}. Skills: {', '.join(c['take'])}.")
        if x.get("waiting"):
            L.append(f"  - A newer version {x['waiting'][:9]} is still waiting.")
        if x.get("why"):
            L.append(f"  - Version {x['refused'][:9]} NOT adopted: {'; '.join(x['why'])}")
        if x.get("error"):
            L.append(f"  - The last attempt failed: {x['error']}")
    t = "\n".join(L) + "\n"
    if LIVE.is_dir():
        (LIVE / "STATUS.md").write_text(t)
    return t


def main():
    a = sys.argv[1:] or ["status"]
    with open(B / ".lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        st, fail = load(), 0
        if a[0] == "run":
            def safe(s):
                try:
                    one(s, SOURCES[s], st.setdefault(s, {}))
                except Exception as e:
                    st[s]["error"] = f"{type(e).__name__}: {str(e)[:200]}"
            with ThreadPoolExecutor(len(SOURCES)) as pool:
                list(pool.map(safe, SOURCES))
            save(st)
            fail = int(any(x.get("error") for x in st.values()))
            shutil.rmtree(NEW, ignore_errors=True)
        elif a[0] == "back" and len(a) == 2 and a[1] in SOURCES and (OLD / a[1]).is_dir():
            s, t = a[1], OLD / f"{a[1]}.t"
            (LIVE / s).rename(t)
            (OLD / s).rename(LIVE / s)
            t.rename(OLD / s)
            st[s].update(refused=st[s].get("commit"), why=["taken back by hand"], commit=None, changed=time.time())
            save(st)
        elif a[0] != "status":
            sys.exit(__doc__)
        print(report(st))
    sys.exit(fail)


if __name__ == "__main__":
    main()
