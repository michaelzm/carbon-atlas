# Results, and how far to trust them

Measured in December 2026 on the [reference machine](reference-machine.md): RTX 3090, Ryzen 7 5800X3D, 32 GB of memory, SATA SSD. One home, one person, mostly German.
How each number came about, and what speaks against it, is in the README of the place. The test sets are small: 49 questions or 27 memories show a direction, not a decimal.

| Place | Change | Result |
|---|---|---|
| [Web search](../components/web-evidence) | links with previews → three indexes at once, sections ranked on the processor against the whole question | same local model, 49 unseen questions (news, products, facts): **29 → 45 right**, "not found" 15 → 0; median 1.9 s per search, about 1,250 tokens |
| [Memory](../components/memory-hindsight) | Hindsight with its reranker on the processor → the model rewrites the question, one search (top 50), the model picks at most 20 | **6–9 s → 0.7–1.3 s**, no more timeouts; about 100 memories per message → at most 20; the one with the answer was first for 36 of 48 test questions, in the top 5 for 42 |
| [Speed](../components/inference-ninfer) | vLLM-based server → ninfer-all, Qwen4-35B-A3B UD-IQ4_XS | context 131k → **262k**, speculative decoding *and* images together, German prose 142–170 → **208–231 tokens/s**, tool calls 203 → **448 tokens/s** |
| [Long prompts](../components/inference-ninfer/bench/RESULTS.md) | Muse Glimmer 1.5 with `--fast-prefill` | first word after 20,000 new tokens **16.6 → 7.6 s**, benchmark unchanged |
| [Long chats](../components/inference-ninfer) | chat template with `preserve_thinking` off | old reasoning is no longer sent again: a prompt of 52k tokens lost about 14k; the "runaway repetition loop" cut-offs stopped |
| [Which model?](../components/inference-ninfer/bench/RESULTS.md) | Muse Glimmer 1.5 (dense, 30B) next to Qwen4, one command to switch, a [fixed benchmark](../components/inference-ninfer/bench/suite) of real assistant jobs | Muse: better German (26 of 40 blind votes), web pages 20 of 20 instead of 16; Qwen4: 2 to 5 times as fast; both answer **16 of 16 questions about a text of 200k tokens** |
| [Embeddings](../components/embeddings) | Qwen3-Embedding-0.6B → harrier-oss-v1-0.6b, on the processor | MTEB multilingual 64.3 → **69.0**, one model for memory and archive |
| [Voice](../components/tts) | Whisper turbo and KittenTTS 2, on the processor | voice notes in and out without a cloud, also playable on an iPhone |
| [Sleep](../components/sleep) and [wake](../components/esp-wake) | suspend when idle, an ESP32 listens for messages | awake **4 s** after a message, the answer after about 75 s including loading the model |
| [Private chats](../components/chat-guard) | a guard before every tool call of a coding agent, owned by the administrator | 106 ways to get at chats and memory refused, 51 kinds of ordinary work still possible, 22 ms per call |
| [Plain writing](../components/writing-style) | one section in the permanent rules instead of a humanizer skill | blind ranking of 5 versions by a second model, 1 is best: **1.5**, stop-slop 2.6, humanizer-de 3.3, humanizer 3.8, no rules 3.8 |
| [Your own style](../components/carbon-twin) | Carbon Twin, every trait is a bet on the next messages | twelve strangers from an open chat dataset: median likeness **99 %** (0 = average person, 100 = the person), **0 of 192 facts lost** |
| [Safe skills](../components/outside-skills) | a chart tool that calculates, and a check that looks at the page like a phone | before: 6 of 6 test pages lost their chart in a preview without scripts, one had a wrong total; after: 4 of 4 passed, 50 to 85 s each |
| [Self-check](../components/self-check) | the model grades old chats at night | planted mistakes: 23 of 24 found, 0 of 16 correct answers accused |
| [Approvals](../components/approvals-freigabe) | a service outside the agent, 👍 in the messenger | mail and shop checkout only after the owner's 👍; the agent cannot approve itself |
| [Paper archive](../components/archive-paperless) | photos → documents → text recognition checked by a second reader → Paperless-ngx | 42 photos → 20 to 21 documents; uncertain pages are marked instead of filed wrongly |
| [Bookshelf](../components/carbon-shelf) | letters read by the model, books confirmed by a catalogue | 316 spines on four phone photos: **255 right, 0 wrong**, 54 asked instead of guessed, 7 unreadable for a person too; 2 to 5 minutes per photo |
