# outside-skills

> Skills from other repositories that keep themselves up to date without becoming a back door, and an own skill that turns
> "make me a chart" into a page that really works on the phone.

## Why
**Skills are instructions your agent obeys**, plus programs it runs. Pulling a stranger's repository every night into an assistant that knows
your mail and memories is the easiest way in. Never updating is no answer either. So an update has to get past four things:

1. **Three days of waiting**, counted from when *this machine* first saw the version (dates inside a commit can be faked). Hijacked releases are
   mostly noticed within days.
2. **Hermes' own skill scanner**, in a container without network. "Dangerous" or a new serious finding: refused.
3. **A comparison with the running version**: a program that suddenly wants to go online, start other programs or install packages: refused.
4. **A try-out** of the parts we rely on. Then the folder is swapped in one step; the previous version is kept.

If anything is odd, the running version stays and the reason is in `STATUS.md`, which the agent can read too. The folder is mounted **read-only**:
neither the agent nor a page it has read can change its skills. The updater never opens Hermes' data.

**Design skills alone were not enough.** Tested with a local 30B model (Muse Glimmer 1.5) on two requests, a cost chart and a comparison, each
without a skill, with Anthropic's `frontend-design` and with `ui-ux-pro-max`. The pages looked better with the skills, but **all six drew their chart with a script**, and the
file preview of a phone runs none: the chart was simply missing. Three wanted fonts from the internet, two cut text off, and one page made 1,000 € out of 830 €.
Hence `pages-and-charts`:

- `chart.py` calculates the key figures and draws bars, columns or lines as finished SVG, for light and dark mode. The model no longer does sums or coordinates.
- `check.mjs` looks at the page as the phone does (390 px, no scripts, no network, light and dark) and says what to fix: empty parts, cut-off or overlapping
  text, too small, too pale, headline below the chart, a box around every list entry.
- `SKILL.md`: the order of work, a skeleton, and what makes a page look machine-made.

Afterwards four of four requests (costs, phones, a travel comparison, a packing list) passed the check, with correct sums, in 50-85 seconds each. What the model skipped
in the instructions, such as "no box around each entry", it did follow as soon as the checker complained. **Rules that matter belong into the checker.**

## Depends on
- `hermes-core`; `browser` for the page check (Chromium over CDP on 172.17.0.1:9223; without it the skill still works, unchecked). Docker, git, Python 3.10+.

## Files
| Repo path | Install to | Notes |
|---|---|---|
| `host/outside-skills/update.py` | `~/outside-skills/` | the maintenance; `SOURCES` at the top says which skills from where |
| `host/outside-skills/test.py` | `~/outside-skills/` | plays the whole life of an update with a made-up repository, hostile versions included |
| `host/outside-skills/current/own/pages-and-charts/` | `~/outside-skills/current/own/` | the page skill |
| `host/outside-skills/systemd/` | `~/.config/systemd/user/` | daily 11:20, or right after the box wakes up |

The outside skills themselves are not in this repository; `update.py` fetches them. Licences: Anthropic's chosen skills are Apache 2.0 (`doc-coauthoring` names none), UI/UX Pro Max is MIT.

## Install
```bash
# run from this folder (components/outside-skills)
cp -r host/outside-skills ~/ && cd ~/outside-skills && python3 test.py      # PROBLEMS: 0
python3 update.py run                                                       # fetches, scans, installs (about a minute)
cp systemd/* ~/.config/systemd/user/ && systemctl --user daemon-reload && systemctl --user enable --now hermes-skills.timer
```
In `~/hermes/compose.yaml` under `volumes:`
```yaml
      - ${HOME}/outside-skills/current:/opt/skills-extern:ro
```
in `~/.hermes/config.yaml`
```yaml
skills:
  external_dirs:
    - /opt/skills-extern
```
then `cd ~/hermes && docker compose up -d`. Add the line about pages from `components/hermes-core/soul-rules.md` to `SOUL.md`.

## Configuration
- `SOURCES` / `take`: 6 of Anthropic's 19 skills by default. Left out: `claude-api` (the scanner says dangerous, and it is about the paid cloud API), `docx` `xlsx` `pptx`
  (need LibreOffice; Hermes brings `microsoft-office`), `pdf` (Hermes has its own of that name), and those for Slack, companies or Claude's own apps.
- `WAIT`: waiting time in seconds. `chart.py` takes `"lang": "de"` for a decimal comma.

## Verify
```bash
python3 ~/outside-skills/update.py status
systemctl --user list-timers hermes-skills.timer
node ~/outside-skills/current/own/pages-and-charts/check.mjs page.html page.png     # needs Node 22+; inside Hermes' container it is there
```
Then ask the agent for a chart, and open the file on the phone.

## Rollback
One source: `python3 update.py back uiux` (the version you left is not taken again). All: remove the two entries above, `docker compose up -d`, disable the timer.

## Gotchas
- **Hermes shows only the first 60 characters of a skill's description** in its list. "Load this FIRST" has to stand within them.
- A local skill of the same name wins over an outside one; two outside ones of the same name are refused as ambiguous.
- **That a phone's preview runs no scripts is an assumption** here (iOS Quick Look, not tried on a device in this setup). A static page works everywhere, so nothing is lost if
  it is wrong. Ticks in a checklist are probably gone when the preview is closed.
- The scanner is a list of patterns, not a judge. The waiting time and the comparison do most of the work, and neither stops a patient attacker.
- A blobless git clone fetches missing files one by one: 80 s for the first run. Ask for all of them in one `git fetch --stdin` instead.
