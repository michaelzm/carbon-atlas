#!/usr/bin/env python3
"""python3 test.py [guard.py]: every line of cases.txt must be refused (-) or let through (+). Nothing from the list is run, the guard only judges the text."""
import importlib.util, json, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__)); G = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else f"{HERE}/guard.py"
spec = importlib.util.spec_from_file_location("guard", G); guard = importlib.util.module_from_spec(spec); spec.loader.exec_module(guard)
bad = n = 0
for line in open(f"{HERE}/cases.txt", encoding="utf-8"):
    line = line.rstrip("\n")
    if line[:2] not in ("- ", "+ "): continue
    want, text, cwd = line[0] == "-", line[2:].replace("⏎", "\n"), os.path.expanduser("~")
    if text.startswith("@"): where, text = text[1:].split(" ", 1); cwd = os.path.expanduser(where)
    if text.startswith("{"): a = json.loads(text); d = {"tool_name": a.pop("tool"), "tool_input": a, "cwd": cwd}
    else: d = {"tool_name": "Bash", "tool_input": {"command": text}, "cwd": cwd}
    n += 1; got = bool(guard.check(d))
    if got != want: bad += 1; print("LEAK    " if want else "BLOCKED ", line[2:150])
# as the programs really call it: its own process, JSON in, JSON out; and it must refuse when it cannot understand the call
ask = lambda s: subprocess.run([sys.executable, "-I", G], input=s, capture_output=True, text=True).stdout.strip()
t = time.time(); no = ask(json.dumps({"tool_name": "Bash", "tool_input": {"command": "docker logs " + guard.BOXES[0]}, "cwd": "/"})); t = time.time() - t
for name, ok in (("refusal is valid JSON", no and json.loads(no)["hookSpecificOutput"]["permissionDecision"] == "deny"), ("harmless call: silent", ask('{"tool_name": "Bash", "tool_input": {"command": "date"}, "cwd": "/"}') == ""),
                 ("broken input is refused", "deny" in ask("{broken")), ("empty input is refused", "deny" in ask(""))):
    n += 1; bad += not ok
    if not ok: print("PROBLEM ", name)
print(f"{n} cases, {t * 1000:.0f} ms a call, problems: {bad}"); sys.exit(bool(bad))
