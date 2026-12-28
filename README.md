<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/hero-dark.svg">
    <img src="docs/images/hero-light.svg" width="840" alt="Carbon Atlas: a field guide to your own local AI agent. A pin travels over a map. Web search: 29 → 45 of 49 questions right with the same model. Memory: 6–9 s → 1 s. Long chats: 14,000 tokens fewer. Approvals: 0 mails leave without your thumbs up. Sleep: awake in 4 s.">
  </picture>
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-1f6fcb" alt="MIT license"></a>
  <img src="https://img.shields.io/badge/runs-at_home-1f6fcb" alt="runs at home">
  <img src="https://img.shields.io/badge/measured_on-one_RTX_3090-1f6fcb" alt="measured on one RTX 3090">
  <a href="#all-23-places"><img src="https://img.shields.io/badge/for-any_agent-1f6fcb" alt="for any agent"></a>
  <a href="AGENTS.md"><img src="https://img.shields.io/badge/written_for-people_and_agents-1f6fcb" alt="written for people and for AI agents"></a>
</p>

# Carbon Atlas: a field guide to your own local AI agent

An AI agent at home is easy to start and hard to live with. It forgets what you told it. It searches the web and misses the answer. It sounds like a brochure, keeps the computer running all night, and you are never quite sure what it might send without asking.

**This is the map of how each of these was solved, on one computer with one graphics card.** 23 places, and for each one: why it is needed, what was tried, what was measured, what did not help, and the files to install. Take one idea, one place, or the whole route.

**You do not need the same setup.** The one behind it runs every day: [Hermes Agent](https://github.com/NousResearch/hermes-agent) with a local model on an RTX 3090, reached over Signal. But 8 of the 23 places work with any agent as they are, 12 are ordinary local services with a ready connector for Hermes, and only 3 need Hermes itself.

[The map](#the-map) · [Ten things worth knowing](#ten-things-worth-knowing-before-you-build-your-own) · [What did not help](#what-did-not-help) · [Start](#start) · [All 23 places](#all-23-places) · [Questions](#questions)

## The map

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/map-dark.svg">
  <img src="docs/images/map-light.svg" width="840" alt="Seven regions with 23 places. 1 Think: server and GPU, local model, embeddings, agent settings. 2 Know: memory, web search, paper archive, bookshelf. 3 Talk: Signal, voice, plain writing, your own style. 4 Act: mail, browser, smart home. 5 Stay yours: approvals, private chats, backup. 6 Rest: sleep, wake on message. 7 Grow: self-check, safe skills, repair by chat.">
</picture>

Some of what changed on the way:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/changes-dark.svg">
  <img src="docs/images/changes-light.svg" width="840" alt="Before and after. Questions right with web search: 29, then 45 of 49. Wait for the memory: 6–9 s, then 0.7–1.3 s. Context on one 24 GB card: 131k, then 262k tokens. First word after 20,000 new tokens: 16.6 s, then 7.6 s. Natural tone, mean place of 5: 3.8, then 1.5. Pages whose chart shows on the phone: 0 of 6, then 4 of 4.">
</picture>

All results, and how far to trust them: [docs/results.md](docs/results.md).

## Ten things worth knowing before you build your own

They hold for any agent, whichever one you use.

### 1. Give the model the paragraph, not the link

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/paragraph-dark.svg">
  <img src="docs/images/paragraph-light.svg" width="840" alt="Usual: ten links with short previews, 29 of 49 questions right. Better: the paragraphs that hold the answer, with source and date, 45 of 49 right with the same model.">
</picture>

A small model is as good as what you put in front of it. Ask several search engines at once, cut the pages into sections, and let a small ranking model on the processor compare each one with the whole question. Same local model, 49 questions it had never seen: 45 right instead of 29. → [web-evidence](components/web-evidence)

### 2. Fewer memories are better memories

A hundred loosely related facts in every message slow the model down and bury the right one. Let the model rewrite the question, search once, and pick twenty at most. That takes about a second instead of six to nine. → [memory-hindsight](components/memory-hindsight)

### 3. Do not send old thoughts again

Many chat templates repeat what the model was thinking in every earlier turn. In one real chat that was 14,000 of 52,000 tokens, and the reason why it got caught in loops. One switch in the template ends it. → [inference-ninfer](components/inference-ninfer)

### 4. Approvals belong outside the agent

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/approval-dark.svg">
  <img src="docs/images/approval-light.svg" width="840" alt="The agent may only ask. A small service outside, which holds the only key to send, asks you on your phone, reads your answer straight from the messenger, and then acts. You decide.">
</picture>

An "are you sure?" inside the agent is a sentence, and the agent is good with sentences. A small service outside holds the key, shows you the mail on your phone, and sends it only after your 👍. → [approvals-freigabe](components/approvals-freigabe)

### 5. A rule is not a lock

Ask a cloud coding agent to repair your assistant, and the first thing it does is look into the records, with your private chats in them. It means no harm, it is simply the quickest way. A line in its instructions helps. What holds is a guard that is asked before every tool call and belongs to the administrator. → [chat-guard](components/chat-guard)

### 6. Keep the graphics card for the language model

Embeddings, speech in both directions, text recognition and ranking are fast enough on the processor. Then the model has all 24 GB for itself and its context. → [embeddings](components/embeddings), [tts](components/tts)

### 7. Let it sleep

The assistant of one person has nothing to do for most of the day. The computer suspends itself when it is idle and wakes for its appointments. An ESP32 for a few euros wakes it within 4 seconds when you write. → [sleep](components/sleep), [esp-wake](components/esp-wake)

### 8. Let it ask instead of guess

A question costs you five seconds. A wrong entry that nobody notices costs your trust in everything else. When Carbon Shelf read 316 book spines, it asked 54 times and put no wrong book in the library. → [carbon-shelf](components/carbon-shelf), [archive-paperless](components/archive-paperless)

### 9. Put the rules that matter into a check

What the model skipped in its instructions, it did as soon as a small program complained. Pages whose chart shows up on a phone: 0 of 6 before, 4 of 4 with a chart tool and a check. → [outside-skills](components/outside-skills)

### 10. The AI tone is in the shape, not in the words

Bold labels, lists for everything, a summary, an offer to do more. One short section in the permanent rules beat three popular "humanizer" skills in a blind reading. → [writing-style](components/writing-style). Or let your agent write like you. → [carbon-twin](components/carbon-twin)

## What did not help

All of it sounded good, so it was tried. You can skip it:

| Idea | What happened |
|---|---|
| A second, larger ranking model for web search | no gain, 2 to 7 times as slow |
| Firecrawl to read web pages, self-hosted | the answer was there for 39 of 43 questions instead of 40, at 1 to 2 s per page instead of 0.1 s and 3 to 4 GB of memory |
| A reranker for the memory | the best one put the answer first for 21 of 27 questions, in 3.7 s. The language model itself: 24 of 27 in half a second |
| Humanizer skills as a second pass over a finished reply | a little less AI tone (10.5 → 8.4 telltale marks per 100 words at best), 2 to 3 seconds more for every reply |
| More thinking for better mails | the highest setting was about as good as "high". A second look by a proofreader is what helped |
| Object detection for book spines (YOLO, SAM) | merges or halves thin neighbours. Letting the vision model read large pieces of the photo works |
| An ESP8266 to listen for messages | cannot agree on encryption with Signal's server. An ESP32 can |
| Asking the model first whether a message stands on its own | 42 instead of 41 of 53, which is luck |

## Start

**With a coding agent.** The Atlas is written for them too. Clone it onto your machine and say what you want:

```text
Read AGENTS.md. I use <my agent> with <my model server>.
I want <better web search, a memory that works, approvals ...>.
Check what is already there, install what fits, and show me
the result of each Verify section.
```

**By hand.** Pick a place below. Every README has the same sections: why, what it depends on, files, install, configuration, verify, rollback and the traps. Personal values are marked `<LIKE_THIS>`, the list is in [docs/placeholders.md](docs/placeholders.md).

**From scratch.** A bare Ubuntu machine with a 24 GB card becomes the whole setup in this order:
`host` → `inference-ninfer` → `embeddings` → `signal` → `hermes-core` → `memory-hindsight` → `web-evidence` → `tts` → `writing-style` → `approvals-freigabe` → `mail`, `browser` → `archive-paperless` → `home-assistant` → `backup` → `claude-relay` → `sleep` → `esp-wake` → `carbon-shelf` → `outside-skills` → `self-check` → `carbon-twin` → `chat-guard`

## All 23 places

🌍 works with any agent · 🔌 a local service or tool for any agent, with a ready connector for Hermes · 🪽 needs Hermes

| | Place | What you get |
|---|---|---|
| | **1 Think** | |
| 🌍 | [`host`](components/host) | a headless Ubuntu box with Docker, a private search engine (SearXNG) and the fixes it needed |
| 🌍 | [`inference-ninfer`](components/inference-ninfer) | the local model: 262k context, images and speculative decoding on one RTX 3090, behind an OpenAI-compatible API, with a benchmark of real assistant jobs |
| 🌍 | [`embeddings`](components/embeddings) | a multilingual embedding model on the processor, OpenAI-compatible |
| 🪽 | [`hermes-core`](components/hermes-core) | Hermes in Docker with the settings that matter for a local model, a quiet chat and local speech recognition |
| | **2 Know** | |
| 🔌 | [`memory-hindsight`](components/memory-hindsight) | a long-term memory that finds the right thing in about a second, with the tests behind it |
| 🔌 | [`web-evidence`](components/web-evidence) | web search that brings the paragraphs with the answer, opinions from forums, news by date, and a page reader |
| 🔌 | [`archive-paperless`](components/archive-paperless) | photograph your mail: split into documents, read twice, filed in Paperless-ngx, searchable for the agent |
| 🔌 | [`carbon-shelf`](components/carbon-shelf) | photograph your bookshelves and ask for any book you own ([own repository](https://github.com/michaelzm/carbon-shelf)) |
| | **3 Talk** | |
| 🔌 | [`signal`](components/signal) | your agent as a contact in Signal, with voice notes that also play on an iPhone |
| 🌍 | [`tts`](components/tts) | a natural voice on the processor, behind the usual speech API. Set up for German |
| 🌍 | [`writing-style`](components/writing-style) | replies that do not sound like AI, by default, with a repeatable test. The rules are in German and work for English replies too |
| 🪽 | [`carbon-twin`](components/carbon-twin) | an agent that learns how you write and answers the same way ([own repository](https://github.com/michaelzm/carbon-twin)) |
| | **4 Act** | |
| 🔌 | [`mail`](components/mail) | a mailbox to read, search and draft in. Sending needs your 👍 |
| 🔌 | [`browser`](components/browser) | one Chromium for you and the agent. It fills the basket, checkout stays locked until you say so |
| 🔌 | [`home-assistant`](components/home-assistant) | lights, heating and schedules, with a check, a copy and a way back for every change the agent makes |
| | **5 Stay yours** | |
| 🔌 | [`approvals-freigabe`](components/approvals-freigabe) | 👍 or 👎 in the messenger, enforced outside the agent |
| 🔌 | [`chat-guard`](components/chat-guard) | keeps Claude Code, opencode and Codex out of your chats and memories, and gives them health checks without contents instead |
| 🌍 | [`backup`](components/backup) | an encrypted copy of everything every night, and a warning if it fails |
| | **6 Rest** | |
| 🔌 | [`sleep`](components/sleep) | suspends when idle, wakes for messages, jobs and the heating, and loads the model only when it is needed |
| 🌍 | [`esp-wake`](components/esp-wake) | an ESP32 that sees a Signal message arrive and wakes the computer, without being able to read it |
| | **7 Grow** | |
| 🪽 | [`self-check`](components/self-check) | grades old chats once a week and adds a rule only if a replay proves that it helps |
| 🔌 | [`outside-skills`](components/outside-skills) | skills from other people that update themselves: three days of waiting, a scan, read-only. And one for pages and charts that work on the phone |
| 🌍 | [`claude-relay`](components/claude-relay) | write to Claude Code on the server from Signal, when something needs repair and you are not at home |

**You use another agent?** Take a 🔌 service as it is. Its connector is usually one small file in `hermes/plugins/` that calls the service over HTTP. It shows you, or your coding agent, which calls your own tool has to make. Carbon Shelf already comes with an MCP server.

## How it fits together

Only the language model uses the graphics card. Every service listens on this machine only, unless its README says otherwise. Nothing with consequences happens without a gate outside the agent.

<details>
<summary>The whole setup as a diagram</summary>

```mermaid
flowchart LR
    phone([Phone · Signal]) --> signal[signal-cli + voice proxy]
    phone -. message while asleep .-> esp[ESP32 linked device] -. Wake-on-LAN .-> box
    signal --> hermes[Agent: Hermes<br/>Docker]
    signal --> freigabe[Approvals 👍/👎<br/>outside the agent]
    subgraph box [One Linux box · RTX 3090]
        hermes --> gate[Model gate :8000<br/>sleep controller] --> llm[Local model<br/>ninfer-all · GPU]
        hermes --> mem[Hindsight memory] --> emb[Embeddings · CPU]
        hermes --> tts[Voice · CPU]
        hermes --> web[Web evidence · CPU<br/>several indexes → ranked paragraphs]
        hermes --> paperless[Paperless-ngx]
        hermes --> shelf[Carbon Shelf]
        hermes --> ha[Home Assistant]
        hermes --> browser[Chromium · CDP]
        hermes --> mail[Mail service]
        freigabe --> mail
        freigabe --> browser
    end
```

</details>

Ports, data flows and trust boundaries: [docs/architecture.md](docs/architecture.md). The machine, and who uses how much of it: [docs/reference-machine.md](docs/reference-machine.md).

## Questions

**Can Hermes Agent run fully local, without OpenAI or Anthropic?**
Yes, that is what the whole route is. Hermes talks to any OpenAI-compatible server. Here that is a local model on one RTX 3090; embeddings, speech, text recognition and memory run on the processor of the same machine.

**Which local model for an agent with 24 GB?**
Two were good enough for every day. Muse Glimmer 1.5 (30B) understands better and writes better German, Qwen4-35B-A3B is 2 to 5 times as fast. Both work with 262k tokens of context, and both answered 16 of 16 questions about a text of 200k. The [benchmark](components/inference-ninfer/bench/suite) is there for the next one.

**What leaves the machine?**
Search words, book titles, the address of a page: what you look something up with. The question itself stays here, and so do chats, documents and memories. The backup is encrypted before it goes to the cloud. If you let a cloud agent help you build, what it reads goes to its cloud, see number 5.

**I have less than 24 GB, or another card.**
Only [`inference-ninfer`](components/inference-ninfer) changes. Everything else runs on the processor and does not care which model answers, as long as it speaks the OpenAI API and is good at calling tools.

**How do I connect an agent to Signal?**
With signal-cli as a small service and a number of its own. A proxy makes the voice replies playable on iOS. → [signal](components/signal)

**My agent gets slow or loops in long chats.**
Look at the chat template first, number 3 above. Then at how many memories go into each message, number 2.

**How do I give a coding agent access to the server, but not to my life?**
With [chat-guard](components/chat-guard). Its README also says what it cannot stop.

**Is it hard to undo?**
Every place has a rollback section, and says which others it touches.

**In which language is it?**
The guide is in English. What the setup says to its owner is in German, and so are the writing rules and some prompts. They are short and easy to translate.

## The other Carbon tools

- [Carbon Twin](https://github.com/michaelzm/carbon-twin): your agent learns how you write and answers the same way
- [Carbon Shelf](https://github.com/michaelzm/carbon-shelf): photograph your bookshelves, then just ask

## Been somewhere that is not on the map?

Measurements on other cards, other agents, other messengers, a place that is missing, or an idea that did *not* help: [open an issue](https://github.com/michaelzm/carbon-atlas/issues) or a pull request. A new place follows [docs/component-template.md](docs/component-template.md), and `sh scripts/privacy-scan.sh` keeps personal data out.

The Atlas used to be called *Hermes Improvement Kit*. It is one person's setup, shared as it is. What is marked *planned* is not built yet.

---

If it saved you an evening, leave a ⭐. It helps the next person find the map. [MIT license](LICENSE); files from other projects keep their own terms: `components/inference-ninfer/chat_template.jinja` is the model's own template with one default changed, `components/esp-wake/fw/main/signal-ca.pem` is Signal's public root certificate from [libsignal](https://github.com/signalapp/libsignal).
