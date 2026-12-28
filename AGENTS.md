# AGENTS.md: start here

You are an AI agent and someone handed you this repository. Carbon Atlas is a field guide to a personal AI agent that
runs at home: 23 places (components), each a small, documented, reversible change with the reason, the measurements
and what did not help. The worked example is a self-hosted **Hermes Agent** (NousResearch) with a local model on one
24 GB GPU, reached over Signal. The owner may use another agent, another card or another messenger: see
"Another agent than Hermes" below, and ask before you install Hermes for them.

Read this file, then only the component READMEs you need. Each component README has the same sections
(see `docs/component-template.md`): Why, Depends on, Files, Install, Configuration, Verify, Rollback, Gotchas.

## What do you need to do?

| Task | Read |
|---|---|
| Improve an existing agent, Hermes or not | the table below; pick components, respect "Needs" |
| Explain an idea without installing anything | `README.md` ("Ten things worth knowing", "What did not help"), then the component's "Why" |
| Build the whole setup from scratch | `docs/architecture.md`, then the install order below |
| Know how good it is | `docs/results.md`, and the tests in the component |
| Restore the original machine after a failure | `docs/restore.md`, then `components/backup` |

## Components

| Folder | What it gives you | Needs |
|---|---|---|
| `components/host` | Headless host, SearXNG web search, host fixes (DNS, linger, suspend) | Ubuntu + Docker |
| `components/inference-ninfer` | Qwen4-35B-A3B on one RTX 3090: 262k context, MTP + vision together, chat-template fix, RAM-locked draft table, watchdog, rollback to HyperQwen | NVIDIA GPU 24 GB |
| `components/embeddings` | Multilingual CPU embeddings (harrier-oss-v1-0.6b) for memory and archive search | — |
| `components/signal` | signal-cli daemon + voice proxy (iOS-playable voice notes, German notices) | a phone number for the bot |
| `components/hermes-core` | Hermes compose + the config changes that matter (reasoning, quiet chat, local STT/TTS, session reset), behaviour rules template | inference, signal |
| `components/memory-hindsight` | Long-term memory with Hindsight, local-only; Qwen4 query rewrite + Qwen4 pick instead of the slow CPU reranker (0.7–1.3 s instead of 6–9 s) | inference, embeddings, hermes-core |
| `components/web-evidence` | Web search that returns the sections answering the question (SearXNG + Exa + Parallel, local cross-encoder ranking on the CPU, reads pages when needed, warns when nothing fits); page reader; Reddit threads with comments; note on where facts come from | host, hermes-core |
| `components/tts` | Local German TTS (KittenTTS 2) behind an OpenAI-compatible API | hermes-core |
| `components/approvals-freigabe` | Host-side approvals: owner reacts 👍/👎 on a Signal card; the agent can never approve itself | signal |
| `components/mail` | Agent mailbox: read, search, attachments, drafts; sending only after approval; email-drafting skill | approvals-freigabe |
| `components/browser` | Shared Chromium the agent drives via CDP and the owner can take over; checkout locked by policy; login vault commands | approvals-freigabe |
| `components/archive-paperless` | Paperless-ngx archive; `/archivan … /archivaus` photo intake over Signal with automatic stack splitting; PaddleOCR + Qwen4 validator; read-only archive tools | inference, embeddings, signal |
| `components/home-assistant` | Home Assistant + Matter/Thread; heating schedule as helpers; agent admin plugin and handbook skill; watchdogs | hermes-core |
| `components/chat-guard` | Keeps coding agents (you!) out of the owner's chats and the assistant's memory: a guard before every tool call, an administrator lock, health and restart tools that show no contents | hermes-core |
| `components/writing-style` | Replies that do not sound like AI, by default: a section for `SOUL.md` compared with five humanizer skills on a local model, with a repeatable test | hermes-core |
| `components/carbon-twin` | The agent learns to write like its owner (own repository michaelzm/carbon-twin, plugin `carbon-twin`, command `/twin`): look, words and ways, tested daily, old habits are forgotten; the profile is private like the chats | inference, hermes-core |
| `components/outside-skills` | Skills from other repositories (Anthropic, UI/UX Pro Max), updated daily with a waiting time and a scan, mounted read-only; own skill for HTML pages and charts that work in the iPhone preview | hermes-core, browser (for the page check) |
| `components/self-check` | Weekly self-check: grades past chats with the local model, groups mistakes, proves a rule by replay before it is used | inference-ninfer, hermes-core, signal |
| `components/backup` | Encrypted restic backup to iCloud Drive via rclone; restore procedure; backup watchdog | — |
| `components/claude-relay` | Optional: talk to Claude Code on the box from Signal (`/claudean`, `/claudeaus`) | signal |
| `components/sleep` | Suspend when idle, timer wakes (5 min day / 30 min night + cron jobs + HA time triggers), model loaded on demand through a gate on :8000; agent tool `wachplan` | inference-ninfer, signal, hermes-core |
| `components/esp-wake` | Optional: ESP32 as a linked Signal device that wakes the sleeping box by Wake-on-LAN within seconds of a message; OLED status | sleep, an ESP32 |
| `components/carbon-shelf` | Optional: home library from shelf photos (own repository michaelzm/carbon-shelf, plugin `carbon-shelf`: tool `books`, command `/books`), LAN web UI, HTML export; used to be called BookHawk | inference, signal, hermes-core |

## Another agent than Hermes

Without changes: `host`, `inference-ninfer`, `embeddings`, `tts` (OpenAI-compatible APIs), `writing-style` (text for the system prompt, German),
`backup`, `esp-wake`, `claude-relay`. Only for Hermes: `hermes-core`, `carbon-twin`, `self-check`. The others are local services, and the owner's agent needs a connector:

| Component | Keep | Connect |
|---|---|---|
| `web-evidence` | the service on :8102 | a tool that sends `POST /search {"query", "question"}` and `POST /read {"urls", "question"}` (its README, "Configuration"). Pass the person's whole question, it stays on the machine and decides what fits |
| `memory-hindsight` | Hindsight and its settings | before a turn: let the model rewrite the question, one search for 50 candidates, let the model pick at most 20. Both prompts are in `qwen_pick.py` |
| `mail`, `approvals-freigabe` | both services | tools that make the HTTP calls in `hermes/plugins/mail` and `hermes/plugins/freigabe`. The agent gets its own token, never the internal one |
| `browser` | Chromium and its policy | the agent's browser tool, pointed at the CDP address |
| `archive-paperless` | Paperless and the second reader | a search tool for the Paperless API as in `hermes/plugins/paperless`, with a user that may view and add but not change; photo intake: `hermes/plugins/archiv` |
| `home-assistant` | automations and helpers | Home Assistant's API for control; `hermes/plugins/ha_admin` shows how to check, copy and take back a change |
| `carbon-shelf` | the app | nothing to build: `tools/mcp_server.py` in its repository is an MCP server with the same tool `books` |
| `signal` | signal-cli and the voice proxy | the agent's Signal adapter, pointed at the proxy |
| `sleep` | the model gate on :8000 | the agent's model address. A file in `~/sleep/holds/` keeps the box awake, see its README |
| `outside-skills` | the folder of skills and its updater | mount the folder read-only where the agent looks for `SKILL.md` files |
| `chat-guard` | the guard and the lock | the lists at the top of `guard.py`: folders, containers and ports of the owner's agent, then add cases to `cases.txt` |

## Install order (fresh machine)

1. `host` → 2. `inference-ninfer` → 3. `embeddings` → 4. `signal` → 5. `hermes-core` →
6. `memory-hindsight` → 7. `web-evidence`, `tts`, `writing-style` → 8. `approvals-freigabe` → 9. `mail`, `browser` →
10. `archive-paperless` → 11. `home-assistant` → 12. `backup` → 13. `claude-relay` (optional) →
14. `sleep` (optional, last: it moves the model behind its gate; needs `sudo` once) → 15. `esp-wake` (optional) →
16. `carbon-shelf` (optional) → 17. `outside-skills` (optional) → 18. `self-check` (optional, after some weeks of chats) →
19. `carbon-twin` (optional) → 20. `chat-guard` (recommended, last: afterwards you can no longer read logs and chats of Hermes).

Install folders differ from component names, because scripts and units refer to them. Each component
README's "Files" table gives the exact target. Usual targets: `inference-ninfer` → `~/ninfer-all`,
`embeddings` → `~/embeddings`, `memory-hindsight` → `~/hindsight`, `hermes-core` → `~/hermes`,
`approvals-freigabe` → `~/freigabe`, `archive-paperless` → `~/paperless` + `~/archivki`,
`home-assistant` → `~/homeassistant`, `host` → `~/desktop` + `~/searxng`; others `~/<name>`.
Hermes plugins, skills and scripts go into `~/.hermes/` (mounted as `/opt/data` in the Hermes container).
In component folders, `host/<dir>` installs to `~/<dir>` and `hermes/...` to `~/.hermes/...`.

## Conventions

- **Placeholders**: personal values are `<UPPER_SNAKE>` (list: `docs/placeholders.md`). Replace them
  before installing: `grep -rnoE '<[A-Z][A-Z0-9_]+>' components/<name>`.
- **Secrets**: never in the repo. Each component has `*.env.example` with the variable names. Create
  the real `.env` next to the compose file, `chmod 600`. Shared tokens must match on both sides (the
  README says which).
- **Paths**: `$HOME` / `${HOME}`; Hermes data is `~/.hermes` on the host, `/opt/data` in the container.
- **Ports**: services bind `127.0.0.1` and `172.17.0.1` (the Docker bridge gateway); Hermes reaches them as
  `host.docker.internal:<port>`. Port table: `docs/architecture.md`.
- **Language**: user-facing texts (Signal notices, approval cards, skills) are German.
- **Model**: everything that calls an LLM uses the local OpenAI-compatible endpoint
  `http://host.docker.internal:8000/v1`, model id `qwen4`, usually with
  `chat_template_kwargs: {"enable_thinking": false}` for small helper calls.

## Rules for agents working with the Atlas

- **Ask the owner** before anything outward-facing or hard to undo: sending mail, ordering, deleting data,
  exposing a port to the LAN, pushing to a public repository.
- **Secrets are typed by the owner**, never pasted into chat or logs: Apple ID / iCloud login, restic
  password, Signal registration codes, passwords for the vault. Never print a `.env` file.
- **Private chats are private.** Do not read the owner's messages, Hermes' logs, sessions, notes or the memory, not even for
  debugging, unless the owner asks for exactly that. If `~/chat-guard` exists, use `agent-status` and `agent-restart` from there and
  do not look for a way around it. Installing or changing it is up to the owner.
- **Approvals stay host-side.** Do not move an approval check into a Hermes plugin; the agent has a
  terminal and tokens inside its container.
- **No bot-check bypass** (no CAPTCHA solvers, no stealth plugins). The owner solves checks in the viewer.
- **Hindsight**: after a test with `hermes -z` (its answer can contain memories; `chat-guard` refuses it), delete the test's document
  (`DELETE /v1/default/banks/<bank>/documents/<id>`). Never call `DELETE …/banks/<bank>/memories`: it
  wipes the whole bank.
- **GPU**: only one inference server at a time. Do not restart Qwen4 while a desktop session holds VRAM.
- **Before committing to this repo**: `sh scripts/privacy-scan.sh` must print `privacy scan: clean`.

## Verify the whole setup

```bash
docker ps --format '{{.Names}}\t{{.Status}}' | sort          # all containers Up
curl -s localhost:8000/v1/models                               # qwen4, context 262144
curl -s localhost:8091/health                                  # embeddings ok
curl -s -o /dev/null -w '%{http_code}\n' localhost:8893/health # 200 (Hindsight)
docker exec -u hermes hermes hermes memory status              # hindsight available
grep qwen_pick ~/.hermes/logs/agent.log | tail -2              # "installed" + "picked, N of 50"
```

With `chat-guard` installed the last three lines are refused; `~/chat-guard/agent-status` replaces them.

Then send the bot a Signal message and a voice note; expect a German text answer and a playable voice reply.
Each component's README has its own Verify section with more checks.
