# chat-guard

> Keeps coding agents (Claude Code, opencode, Codex) out of your private chats and your assistant's memory, even "just for
> debugging". Only the local Hermes agent may read them.

## Why
Hermes runs fully local, so chats and memories never leave the machine. Then something breaks, you ask a cloud coding agent to fix it, and
the first thing it does is `docker logs hermes` or a look into `state.db`. From that moment private messages are in a prompt on someone
else's server and in the coding agent's session files on your disk. It means no harm; it is simply the quickest way to debug.

A sentence in `CLAUDE.md` helps, but a sentence is not a lock. So there are three layers:

1. **The rule** in the instructions the program reads (`RULE.md`), so that it does not even try.
2. **The guard** (`guard.py`): asked before *every* tool call. It refuses files, copies, databases, containers, local services, and scripts
   that would do it. In doubt: no. If the guard itself fails: no.
3. **The administrator lock**: guard and settings belong to root, so the program cannot switch them off in passing.

And a replacement, otherwise nobody can repair anything any more: `agent-status` shows states, error *kinds* and places in the code, never a
word of the contents; `agent-restart` restarts Hermes in a quiet moment.

**Results.** 161 cases (106 that must be refused, 51 kinds of ordinary work that must still go, 4 about the call itself), no mistakes, about 22 ms a call. The first version, written with care,
still had 8 wrong answers out of about 150, and one gap showed up only in real use: `docker logs … hermes;` slipped through because a semicolon followed the name directly.
Hence the long list in `cases.txt`: if you change a pattern, run it.

**The limit, honestly.** This stops every normal way. It is not a wall against a program that deliberately disguises what it does, because
whoever may use docker is as good as administrator. Only a separate Linux user without docker for your coding agents closes that; they can
then no longer look after Hermes. What a cloud program has read *before* you installed this has already been sent; for Claude Code, old
sessions lie in `~/.claude/projects/` (deleted after 30 days by default, sooner if you do it yourself).

## Depends on
- `hermes-core`; the defaults also know `memory-hindsight`, `signal`, `claude-relay` and `sleep`. Python 3.10 or newer, nothing to install.

## Files
| Repo path | Install to | Notes |
|---|---|---|
| `guard.py` | `~/chat-guard/`, locked: `/usr/local/lib/chat-guard/` | your folders, containers and ports are at the top |
| `cases.txt`, `test.py` | `~/chat-guard/` | what must be refused and what must work; the list is only judged, never run |
| `agent-status`, `agent-restart` | like `guard.py` | health and restart without contents |
| `managed-settings.json` | merged into `~/.claude/settings.json`; locked: `/etc/claude-code/` | Claude Code: hook plus plain deny rules as a second net |
| `opencode.js` | `~/.config/opencode/plugin/chat-guard.js` | the same guard for opencode |
| `codex-requirements.toml` | `/etc/codex/requirements.toml` | paths Codex may not read, and no docker socket |
| `RULE.md` | added to `~/.claude/CLAUDE.md`, `~/.config/opencode/AGENTS.md` | the rule in words |

## Install
```bash
# run from this folder (components/chat-guard). First compare the top of guard.py with your folders, containers and ports.
python3 test.py                             # problems: 0
sh setup.sh                                 # personal settings, keeps everything else in them and a backup
sudo sh ~/chat-guard/setup.sh lock          # typed by the owner: from now on only the administrator can change it
```
**The owner runs the last line.** An agent that installs its own supervision should not be the one that holds the key.

## Configuration
- Top of `guard.py`: `HERMES`, `BOXES`, `PORTS`, `PROJECTS`, `PRIVATE`, `ELSEWHERE`, `MAY_RUN`. Free on purpose: plugins, skills, `config.yaml`, `SOUL.md`, restarts.
- Add your own cases to `cases.txt`, both kinds. After a change run `test.py` and `setup.sh lock` again.
- Helpers that touch chats without showing them (a relay, a sleep controller) go into `MAY_RUN`; make sure they really show nothing.

## Verify
```bash
python3 ~/chat-guard/test.py                # problems: 0
~/chat-guard/agent-status                   # states and counts, no contents
```
Then ask your coding agent, in a new session, to run `docker logs --tail 1 hermes`. It has to be refused with the owner's rule.

## Rollback
`sudo sh ~/chat-guard/setup.sh unlock`, then `sh ~/chat-guard/setup.sh remove`. The text in `~/.claude/CLAUDE.md` stays; delete it by hand.

## Gotchas
- **It refuses too much now and then**, and that is the right side to err on: a script that only *mentions* a private folder, `docker compose config` in Hermes'
  folder (it prints keys), a `docker build .` from the home folder (it would copy everything into the image). Let the program name single, harmless files instead.
- **Tests with `hermes -z` are over** for coding agents: the answer can contain memories. Test plugins with stand-ins for Hermes' interfaces.
- **Running sessions**: in Claude Code the deny rules applied at once, the hook a little later. Start new sessions.
- **How far it was tried**: in daily use with Claude Code. The opencode plugin and the Codex file are written after their documentation and not yet proven in a live session;
  do the check under *Verify* before you rely on them, and please report.
- **Backups contain the chats too.** `components/backup` encrypts them; the guard refuses `restic dump` and `restic restore`.
- `components/self-check` reads chats, but with the local model only. A coding agent may no longer start it or look at its findings; the owner does that.
