#!/bin/sh
# sh setup.sh                  personal settings: copies this folder to ~/chat-guard and connects Claude Code and opencode
# sudo sh setup.sh lock        everything belongs to the administrator: no AI program can change or switch it off (also Codex)
# sudo sh setup.sh unlock      takes the administrator lock away          sh setup.sh remove      takes the personal settings away
set -e
S=$(cd "$(dirname "$0")" && pwd); L=/usr/local/lib/chat-guard

connect() {      # $1 = add | remove: only our own entries in Claude Code's settings, everything else stays; a backup is kept
  mkdir -p "$HOME/.claude"; python3 - "$1" "$S/managed-settings.json" "$HOME/.claude/settings.json" <<'EOF'
import json, os, shutil, sys
mode, ours, target = sys.argv[1:]; new = json.load(open(ours)); old = json.load(open(target)) if os.path.exists(target) else {}
if os.path.exists(target) and not os.path.exists(target + ".before-chat-guard"): shutil.copy2(target, target + ".before-chat-guard")
command = f"/usr/bin/python3 -I {os.path.expanduser('~')}/chat-guard/guard.py"; rules = new["permissions"]["deny"]
deny = [x for x in old.get("permissions", {}).get("deny", []) if x not in rules]; hooks = [g for g in old.get("hooks", {}).get("PreToolUse", []) if not any("chat-guard" in h.get("command", "") for h in g.get("hooks", []))]
if mode == "add": deny += rules; hooks.append({"matcher": "*", "hooks": [{"type": "command", "command": command, "timeout": 20}]})
old.setdefault("permissions", {})["deny"] = deny; old.setdefault("hooks", {})["PreToolUse"] = hooks
with open(target + ".new", "w") as f: json.dump(old, f, indent=2, ensure_ascii=False)
os.chmod(target + ".new", 0o600); os.replace(target + ".new", target)
EOF
}

case "${1:-user}" in
user)
  [ "$(id -u)" != 0 ] || { echo "run this part without sudo"; exit 1; }
  T=$HOME/chat-guard; mkdir -p "$T"
  [ "$S" = "$T" ] || cp "$S"/guard.py "$S"/test.py "$S"/cases.txt "$S"/agent-status "$S"/agent-restart "$S"/opencode.js "$S"/managed-settings.json "$S"/codex-requirements.toml "$S"/RULE.md "$S"/README.md "$S"/setup.sh "$T/"
  chmod +x "$T/guard.py" "$T/agent-status" "$T/agent-restart"; python3 "$T/test.py"; connect add
  grep -q "chat-guard" "$HOME/.claude/CLAUDE.md" 2>/dev/null || { [ ! -s "$HOME/.claude/CLAUDE.md" ] || echo; cat "$S/RULE.md"; } >> "$HOME/.claude/CLAUDE.md"
  if [ -d "$HOME/.config/opencode" ]; then
    mkdir -p "$HOME/.config/opencode/plugin"; cp "$S/opencode.js" "$HOME/.config/opencode/plugin/chat-guard.js"
    grep -q "chat-guard" "$HOME/.config/opencode/AGENTS.md" 2>/dev/null || cat "$S/RULE.md" >> "$HOME/.config/opencode/AGENTS.md"
  fi
  echo "connected. Now:  sudo sh ~/chat-guard/setup.sh lock" ;;
remove)
  connect remove; rm -f "$HOME/.config/opencode/plugin/chat-guard.js"; echo "personal settings removed; ~/chat-guard and the text in ~/.claude/CLAUDE.md are still there" ;;
lock|unlock)
  [ "$(id -u)" = 0 ] || { echo "please run: sudo sh $0 $1"; exit 1; }
  U=${SUDO_USER:?run it with sudo}; H=$(getent passwd "$U" | cut -d: -f6); O=$H/.config/opencode/plugin/chat-guard.js; F="/etc/claude-code/managed-settings.json /etc/codex/requirements.toml"
  if [ "$1" = unlock ]; then
    chattr -i "$O" 2>/dev/null || true; rm -rf "$L"; for f in $F; do if grep -q "chat-guard" "$f" 2>/dev/null; then rm -f "$f"; fi; done
    echo "administrator lock removed; the personal settings stay (sh setup.sh remove)"; exit 0
  fi
  for f in $F; do if [ -e "$f" ] && ! grep -q "chat-guard" "$f"; then echo "$f exists already with other contents: merge by hand, nothing changed"; exit 1; fi; done
  su "$U" -c "python3 '$S/test.py'"
  install -d -o root -g root -m 755 "$L" /etc/claude-code /etc/codex
  for f in guard.py agent-status agent-restart; do install -o root -g root -m 755 "$S/$f" "$L/$f"; done
  install -o root -g root -m 644 "$S/managed-settings.json" /etc/claude-code/managed-settings.json
  install -o root -g root -m 644 "$S/codex-requirements.toml" /etc/codex/requirements.toml
  [ ! -f "$O" ] || chattr +i "$O" || true
  echo "done: the protection now belongs to the administrator" ;;
*) sed -n 2,4p "$0" ;;
esac
