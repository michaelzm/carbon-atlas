# carbon-shelf

> Photograph your bookshelves and talk to your library: a local vision model reads the spines, library catalogues confirm the
> books, unclear ones come back as a picture you answer in plain words. Lives in its own repository:
> **[michaelzm/carbon-shelf](https://github.com/michaelzm/carbon-shelf)** (it used to be called BookHawk).

## Why
"Do I own anything by X?", "what haven't I read yet?", "who has my copy of Y?" need an inventory, and nobody types one. Carbon Shelf makes it
from photos and hands it to the agent: tool `books`, command `/books`, a skill, and the whole library as one HTML file for the phone.

On four phone photos of a packed shelf with 316 spines: 255 right, 54 asked instead of guessed, 7 unreadable for a person too, no wrong book.

## Depends on
- `inference-ninfer`: any OpenAI-compatible server with a vision model works; Qwen4 is what it was built with.
- `hermes-core`, `signal`: chat commands, photo sessions, quoted replies. Without them it still has web pages and an HTTP API.
- Optional: `embeddings` (search by meaning), SearXNG from `host` (web search for spines no catalogue explains), `sleep` (keep-awake).
- About 80 MB of memory when idle, no GPU of its own.

## Files
None here. Everything is in the Carbon Shelf repository, including the Hermes plugin (`hermes-plugin/`) and an `AGENTS.md`.

## Install
```bash
git clone https://github.com/michaelzm/carbon-shelf.git ~/carbon-shelf && cd ~/carbon-shelf
cp .env.example .env && chmod 600 .env && mkdir -m 700 data
```
In `.env`:
```bash
SHELF_MODEL_URL=http://host.docker.internal:8000/v1
SHELF_MODEL=qwen4
SHELF_EMBED_URL=http://host.docker.internal:8091/v1        # components/embeddings
SHELF_SEARXNG_URL=http://host.docker.internal:8888         # components/host
SHELF_SIGNAL_URL=http://host.docker.internal:8096          # components/signal
SHELF_SIGNAL_OWNER=<OWNER_SIGNAL_NUMBER>
SHELF_UI_URL=http://<HOST>:8100
```
`compose.override.yaml` next to it (ignored by git) for what is special in this setup:
```yaml
services:
  carbon-shelf:
    volumes:
      - ../sleep/holds:/holds            # keep-awake requests for components/sleep (mkdir -m 700 ~/sleep/holds)
    ports:
      - "172.17.0.1:8101:8101"           # Hermes runs in Docker
```
Then `docker compose up -d --build`, and the plugin:
```bash
docker exec -u hermes hermes hermes plugins install michaelzm/carbon-shelf/hermes-plugin --enable
```
Set `api_url: http://host.docker.internal:8101` in the plugin's settings, add the toolset `carbon-shelf` to the platforms that should have it, restart Hermes.
Ask the owner before publishing `:8100` on the LAN: the pages have no login.

Any other agent that speaks MCP gets the same tool without the plugin, for example Claude Code:
```bash
claude mcp add carbon-shelf -- python3 ~/carbon-shelf/tools/mcp_server.py
```
If the model of that agent runs in a cloud, the answers about the books go there too.

## Verify
`curl -s localhost:8101/api/state` returns JSON. In the chat `/books` answers without the model. `python3 tools/demo_shelf.py shelf.jpg` draws a test shelf.

## Rollback
`cd ~/carbon-shelf && docker compose down` (data stays in `data/`), `hermes plugins disable carbon-shelf`.

## Gotchas
- With `sleep`: Carbon Shelf writes `~/sleep/holds/carbon-shelf.json` while it works, so the box does not suspend in the middle of a shelf.
- The Signal proxy passes its commands, session photos and quoted replies on at once instead of holding them until the model is loaded. In the proxy the setting is
  still called `BOOKHAWK_API`; it is only needed if the API is not at `http://host.docker.internal:8101`.
- One or two shelf boards per photo, straight from the front, no zoom. Signal's "HD" photo quality makes a visible difference.
- Coming from BookHawk: the database is the same and old `BOOKHAWK_…` settings still count. The plugin has a new name, so its settings have to be copied once.
