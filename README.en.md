# ai-worldbook-engine

A dependency-free, locally-hosted role-play engine driven by **world books**.

Most tavern-style frontends keep world books, character cards and memory in one global state, so switching stories contaminates everything. This engine isolates data per **book**: characters, world books, chats, memory, persona and avatars live in separate directories and never leak into each other.

## Features

- **Multi-book libraries** — create / switch / delete books; every API call carries the active book.
- **World books** — entries are either `constant` (always injected) or `keywords`-triggered.
- **Long-term memory** — keyword recall plus constant entries, capped at 6 items per turn.
- **Trigger window** — the last 6 messages plus the unsent input form the recall corpus.
- **Two backends** — `--engine ollama` or `--engine llamacpp`.
- **Auth** — with `--password`, every `/api/*` call requires a `Bearer` token.
- **PWA** — scan a QR code to connect a phone, or run the model on-device.

## Quick start

```bash
ollama serve   # or llama.cpp server on :8080

python mobile_server.py --engine ollama --port 8090 --data ./data \
  --password yourpass --model qwen35-9b:q8 \
  --ollama-url http://127.0.0.1:11434
```

Open `http://127.0.0.1:8090`, pick a book, start chatting.

## How the prompt is assembled

`buildSystem()` builds the system prompt in a fixed order: role-play preamble → character description / personality / scene / speech style → user persona → world-book hits → long-term memory (≤ 6) → dialogue examples → output requirements.

World-book hits: `constant` entries are always injected; the rest are substring-matched (case-insensitive) against the last 6 messages plus the current input. See `docs/prompt-pipeline.md` and `docs/worldbook-schema.md`.

## Why it is portable

`build_lore_text()` and `build_system()` are pure functions — no DOM, no network. That is what makes the same behaviour reproducible inside a CLI or a Kaggle notebook without a browser.

## Known limits

- Keyword matching is plain substring matching; no tokenisation or synonym expansion.
- The recall window is fixed at 6 messages; early lore falls out of long conversations unless marked `constant`.
- Traffic is plain HTTP inside the LAN — trusted networks only.

## License

MIT
