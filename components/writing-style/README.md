# writing-style

> Replies that read like a person typed them, by default and without calling a skill: one section of about 3,000
> characters for `SOUL.md`, compared with five "humanizer" skills on a local model.

## Why
The owner found many replies far too AI-like. The words were mostly fine, the shape was not: a bold label in front of
every point, bullet lists for a simple recommendation, dashes as glue, a recap at the end and an offer to do more.
Hermes' own line about Signal even asks for it ("use bullets or labeled lines").

Skills against this exist, but they are guides for **editing** a finished, mostly English text, and a skill only works
when the agent decides to load it. We put each one into the permanent prompt of Muse Glimmer 1.5 (temperature 0.3,
reasoning low) on top of the real rules of this setup and let it answer made-up everyday requests, almost all German.

**Blind ranking** (2026-12-27, 10 requests, 5 versions each under random letters; 1 = most natural, 5 = most AI-like):

| Version | Mean place | First | Marks per 100 words | Words | Seconds |
|---|---|---|---|---|---|
| **this section** | **1.5** | **8 of 10** | **0.6** | 72 | 3.0 |
| [stop-slop](https://github.com/hardikpandya/stop-slop) | 2.6 | 0 | 5.3 | 74 | 3.9 |
| [humanizer-de](https://github.com/marmbiz/humanizer-de) | 3.3 | 1 | 7.2 | 96 | 4.7 |
| [humanizer](https://github.com/blader/humanizer) 5.0.2 | 3.8 | 1 | 8.4 | 88 | 4.8 |
| no writing rules | 3.8 | 0 | 7.6 | 93 | 4.2 |

"Marks" are bold text, list entries, dashes, headings, labels, offers, "not X but Y" and words of praise.

- First round, 8 other requests, marks per 100 words: no rules 10.5, humanizer-de 7.3, humanizer 7.2,
  [unslop_ai](https://github.com/jlwin/unslop_ai) 6.3, [no-ai-slop](https://github.com/petergyang/no-ai-slop) 5.7, stop-slop 3.7,
  first draft of this section 0.5.
- As a **second pass** over the finished reply, the way they are meant, humanizer, humanizer-de and stop-slop changed little
  (8.4 to 8.8 instead of 10.5) and cost 2 to 3 seconds more per reply.
- The note "general knowledge, not looked up" came in 8 of 9 replies that needed it, before in 2 of 9.

How far to trust this:
- The ranking was done by one reader, and that was another AI model (Claude), not a person.
- It judged the version before the last one. After it we changed four things it had criticised (repeated question, stiff nouns,
  a lost "no payment found", the source note as an opening line). The final text was read and counted (1.1 marks per 100 words on the same requests), not ranked again.
- The counter looks for what this section forbids, so a low number shows that the rules are followed, no more.
- One run per request, one model. The skills may do better with a large model or on English articles.

The rules are written by us; most ideas come from the pattern catalogue of humanizer-de (MIT, Martin Moeller, based on
humanizer by Siqi Chen). It is worth reading if you edit long German texts.

## Depends on
- `hermes-core` (`SOUL.md`). Nothing else, no plugin and no second model call.
- The line about sources refers to the "Web search" rules of `web-evidence`. Without that component drop the words
  "so wie unter „Web search“ beschrieben".

## Files
| Repo path | Install to | Notes |
|---|---|---|
| `writing-style.md` | end of `~/.hermes/SOUL.md` | the section itself, German, also applies to English replies |
| `test/style_test.py` | — | compares rule files on 8 made-up requests, needs only Python and the model |

## Install
```bash
cp ~/.hermes/SOUL.md ~/SOUL.before-writing-style.md
grep -q "^# So schreibst du" ~/.hermes/SOUL.md || (echo; cat components/writing-style/writing-style.md) >> ~/.hermes/SOUL.md
```
Then the owner sends `/new`: a running chat keeps its old rules.

## Configuration
- **A sentence still sounds wrong?** Add a short rule or a before/after pair from another topic, then run the test. Pairs work
  better than long lists of forbidden words.
- **It should sound like you, not only natural?** `carbon-twin` learns that from your own messages and goes on top of this section.
- **Another language:** translate the section including the example, adapt the requests in the test and run it. We only tested
  the German text.
- Keep it at the end of `SOUL.md`; that is where it was tested.

## Verify
```bash
python3 components/writing-style/test/style_test.py --show                      # without and with the rules, about a minute
python3 components/writing-style/test/style_test.py --soul ~/.hermes/SOUL.md --rules mine.md --blind mixed.md
```
The second form tests a new draft (`mine.md`) on top of your own rules; take this section out of the copy of `SOUL.md` you test
with. The last run here, on top of the full rules: marks 9.5 → 0.2 per 100 words, facts kept 12 of 12 both times. Read the replies
as well, above all numbers, warnings and open points.

## Rollback
Delete everything from `# So schreibst du` to the end of `SOUL.md`, or copy the backup back. Then `/new`.

## Gotchas
- **Style rules eat facts.** Every shorter version lost something at first: an open payment, a warning, where a fact came from.
  That is why the section says what must always stay, and why the test checks facts.
- **"Mention the source in passing, not always in the same words" made the note vanish completely** (0 of 4). Asking for one short
  last sentence brought it back, but the wording now repeats.
- **The agent imitates its own earlier messages.** The rules hold after old-style messages too (tested), a fresh chat is still better.
- **It does not repair language mistakes** or wrong facts of the model.
- Long skills cost time and helped less here: 10,000 to 63,000 characters in the prompt against 3,000.
