# carbon-twin

> An agent that writes like you: it learns your words, slang, rhythm and way of reacting from your chats, tests itself every
> day and forgets what you no longer do. Lives in its own repository:
> **[michaelzm/carbon-twin](https://github.com/michaelzm/carbon-twin)**.

## Why
`writing-style` stops the agent from sounding like AI. It still sounds like nobody in particular. Carbon Twin goes one step further
and makes it sound like its owner, the way memory works: everything is learned from the chat and loaded by itself.

Asking a model to "describe my style" gives a nice text that is half wrong and never corrected. Here every trait is a **bet on the next
messages**: if it keeps showing up it stays, if not it is forgotten. An "average person" version of every message, written by the
model, shows what is typical and what everybody does.

Measured with Muse Glimmer 1.5 on twelve strangers from an open chat dataset (WildChat-1M, 48 to 168 messages each):

| Question | Result |
|---|---|
| Average texts rewritten by the twin (0 % = average person, 100 % = the person) | median **99 %** in 36 tests |
| Facts lost in replies | **0 of 192** |
| Whose twin wrote this? | a classifier that counts look and words: 110 of 144 right (chance: 72); a model as a blind judge: 43 of 72 (chance: 36) |
| Time | 0.1 s before the first reply of a chat, 5 to 18 ms before later ones; 10 to 20 s of model time per round of learning, once a day |

See it at work: the [README of the repository](https://github.com/michaelzm/carbon-twin#readme) shows the same question answered by the twins of six made-up people, in English, Spanish and German.

## Depends on
- `hermes-core`, Hermes 1.1.1 or newer (the README of the plugin names a version for 1.0.3 to 1.1.0).
- `inference-ninfer`: any model that Hermes can use and that answers in JSON. No second model, no embeddings, no extra service.
- `signal`: that is where it learns by default. Other chat platforms work too (setting `platforms`).
- `writing-style` is a good base below it: the card of the twin wins where the two differ.

## Files
None here. Everything is in the Carbon Twin repository, which is the plugin.

## Install
```bash
docker exec -u hermes hermes hermes plugins install michaelzm/carbon-twin --enable
```
With `chat-guard` a coding agent cannot run commands inside the Hermes container. Then on the host:
```bash
git clone https://github.com/michaelzm/carbon-twin.git ~/.hermes/plugins/carbon-twin
```
and add it in `~/.hermes/config.yaml`:
```yaml
plugins:
  enabled:
    - carbon-twin
  entries:
    carbon-twin:
      settings:
        language: de               # language of /twin and of the learned traits: auto, en, de
        platforms: [signal]        # where it learns and writes
```
Restart Hermes (`~/chat-guard/agent-restart` waits for a quiet moment).

## Configuration
- `quiet_minutes` (3): how long the chat has to be quiet before it learns.
- `read_archive` (false): it begins at zero and learns from new messages. The archive does not say who wrote a message, so an early start is up to the owner: `/twin import` asks first.
- `/twin light` keeps normal capitals and end marks and only takes over wording and manner, `/twin off` stops it but keeps learning.

## Verify
```bash
cd ~/.hermes/plugins/carbon-twin && python3 tests/test_twin.py        # PROBLEMS: 0 (made-up people, no model needed)
```
The owner sends `/twin`: an answer comes at once and without the model. Send one message, leave the chat alone for a few minutes, send
`/twin` again: it shows how many messages it learned from, the look and the words.

## Rollback
`/twin off`, or `hermes plugins disable carbon-twin` and restart. `/twin delete yes` deletes everything it has learned about a person.

## Gotchas
- **Ways of asking are not ways of answering.** People mostly ask an assistant for things, so "did you" and "can you" became favourite words,
  and one twin claimed that the owner had skipped a backup folder. Since then new expressions are sorted first: a manner of speaking may appear in answers, a way of asking may not.
- **Terse people lost facts.** Their twins wrote "rain is likely" instead of 90 %: 21 of 96 facts were gone in a test with made-up writers. One more line in the instruction
  (leave out none of the facts and figures you would give without the card) brought that to none. In a language or style of your own, check a few answers with figures.
- **The language has to be recognised**, otherwise the "average person" writes in another one and every word looks typical. 13 languages work since version 0.2.0; Chinese, Japanese
  and Thai do not, because they put no spaces between words.
- **How somebody argues and reacts takes weeks.** Look and words are there after the first rounds. Of 131 proposed ways only two had proven themselves after 48 to 168 messages.
- **The profile is as private as the chats.** It lies in `~/.hermes/plugin-data`, which `chat-guard` keeps coding agents out of. Ask the owner for the output of `/twin` instead.
  The nightly `backup` contains it, encrypted.
- **Voice notes** count for words and ways only: their capitals and commas come from the speech recogniser. Answers to voice notes keep normal spelling because they may be read aloud.
- `self-check` does not work against it: it grades wrong language and far too long answers, not slang or small letters.
- With `sleep`: the calls to the model count as activity, so the box does not suspend in the middle of a round.
