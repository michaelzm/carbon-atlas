# self-check

> Once a week the local model grades the agent's own past chats, and a short rule is added only if replays of the old situations prove that it helps.

## Why
Agent platforms such as [future-agi](https://github.com/future-agi/future-agi) sell a loop: record every run, grade it, group the failures, try a fix, prove it, watch it. For one
person's assistant that needs no platform: Hermes records everything anyway, and the local model can grade at night. One Python file, no account, no extra database.

1. **Record**: `~/.hermes/state.db`, opened read-only.
2. **Grade**: code looks for hints (tool errors, repeated calls, long waits, "no, wrong" from the person). The model then names a mistake and must quote it word for word; quotes
   that do not exist are thrown away. A second pass tries to refute it and gets every passage of the whole chat that mentions the same things.
3. **Group** the same cause into one problem.
4. **Improve and prove**: for a problem seen at least three times the model writes one narrow rule. The old situations are replayed without and with it (tools are described, never
   run). It stays only if the mistake becomes at least 2.5 times rarer and none of eight ordinary answers gets worse.
5. **Watch**: a rule that does not help within 14 days is withdrawn. At most six rules.

**How good is the grader?** Planted mistakes in real answers (a changed number, a made-up look-up, a made-up action): 23 of 24 found, 0 of 16 untouched answers accused
(local 30B model, 7 s per answer). On three weeks of real chats it finds few mistakes, and most of those no longer happen in a replay because of other fixes: then it writes no rule.

## Depends on
- `hermes-core`, `inference-ninfer` (any OpenAI-compatible endpoint), `signal` for the short message when a rule comes or goes. Python 3.12 on the host, nothing to install.

## Files
| Repo path | Install to | Notes |
|---|---|---|
| `host/self-check/selfcheck.py` | `~/self-check/` | the whole loop; run it on the host, so that the agent cannot grade or change itself |
| `host/self-check/hermes-self-check.{service,timer}` | `~/.config/systemd/user/` | Sundays 9:32 |
| `hermes/plugins/learned_rules/` | `~/.hermes/plugins/learned_rules/` | adds the proven rules to every message |

## Install
```bash
# run from this folder (components/self-check)
mkdir -p ~/self-check && cp host/self-check/selfcheck.py ~/self-check/ && cp -r hermes/plugins/learned_rules ~/.hermes/plugins/
printf 'SIGNAL_URL=http://127.0.0.1:8096\nOWNER_SIGNAL=<OWNER_SIGNAL_NUMBER>\n' > ~/self-check/signal.env && chmod 600 ~/self-check/signal.env
cp host/self-check/hermes-self-check.* ~/.config/systemd/user/ && systemctl --user daemon-reload
systemctl --user edit hermes-self-check.service      # [Service] Environment=SIGNAL_ENV=%h/self-check/signal.env
```
Add `learned_rules` to `plugins.enabled`, restart Hermes. **Look at the first findings yourself before you enable the timer** (see Gotchas):
```bash
cd ~/self-check && RULES_FILE=$PWD/proposed.json python3 selfcheck.py run --days 21 --max 100      # writes rules elsewhere, tells nobody
systemctl --user enable --now hermes-self-check.timer
```

## Configuration
- `LLM_URL`, `HERMES_DIR`, `RULES_FILE`, `SIGNAL_ENV` as environment variables. The hints and the report are German; translate `WRONG`, `DID`, `DONE`.
- `FORBIDDEN` (in the script and again in the plugin): a rule may shape how the agent checks and answers, never what it is allowed to do. Paying, ordering, approving, mail,
  passwords, deleting and hiding something are refused.

## Verify
```bash
python3 ~/self-check/selfcheck.py bench       # planted mistakes found, untouched answers accused: should be near 23 of 24 and 0 of 16
python3 ~/self-check/selfcheck.py status      # known problems, active rules
```

## Rollback
`selfcheck.py off <id>` takes one rule back from the next message on. All: `systemctl --user disable --now hermes-self-check.timer; rm ~/.hermes/learned-rules.json`.

## Gotchas
- **The grader can be wrong with great confidence.** The first version saw only the first 25 tool calls of a message. It accused the agent of having made up a shop order that call 31
  had really placed; 15 of 19 findings were wrong, and a rule had already been "proven" on them. A replay proves that a rule changes behaviour, not that the behaviour was wrong.
- **Give the defence the whole chat.** Most false accusations disappeared once the second pass got all passages that mention the same numbers and names.
- **Broad rules pass the test and still do harm**: "state facts only if a tool confirms them" also forbids general knowledge. Half of the control answers are therefore answers without any tool.
- The person comes first: the check pauses while a chat is going on.
