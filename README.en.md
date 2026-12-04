# AI Dungeon Master (ai-textrpg)

[简体中文](README.md) | English

A local text adventure: the browser handles display and input, while a Python backend runs a local GGUF model with llama.cpp as the dungeon master. No cloud API, no keys, no network calls.

The DM reply is generated in full and returned as one block, so a screen reader can read it without being interrupted mid-generation. The UI is one input box and one body of text.

## Requirements

- Python 3.10 or newer
- `llama-cpp-python`
- A GGUF instruction model (not included)

## Model

Recommended: **Qwen3-4B-Instruct-2507** `Q4_K_M`, Apache-2.0, small enough to run on CPU.

The original demo used Qwen2.5-3B-Instruct, which is under the **Qwen Research License (non-commercial, research/evaluation only)**. Use an Apache-2.0 model instead if you need commercial use.

Download the weights yourself and put them under `models/`, or pass `--model`. No weights are included in this repository.

## Quick start

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# Linux / macOS
# source .venv/bin/activate

pip install -r requirements.txt
python app.py --model models/qwen3-4b-instruct-2507-q4_k_m.gguf
```

Then open <http://127.0.0.1:8080/>.

The first load takes a few seconds to tens of seconds, depending on disk and model size.

## Options

| Option | Default | Description |
|---|---|---|
| `--host` | `127.0.0.1` | Listen address; localhost only by default |
| `--port` | `8080` | Listen port |
| `--model` | `models/qwen3-4b-instruct-2507-q4_k_m.gguf` | GGUF model path |
| `--threads` | `4` | CPU threads |
| `--ctx` | `2048` | Context size |
| `--no-db` | off | Do not write logs even if `TEXTRPG_DSN` is set |

Environment variables: `TEXTRPG_MODEL`, `TEXTRPG_HOST`, `TEXTRPG_PORT`.

## Optional: log conversations to PostgreSQL

Logging is off by default. It is enabled only when `TEXTRPG_DSN` is set; database failures are logged and do not affect gameplay.

```bash
psql -d textrpg -f schema.sql
set TEXTRPG_DSN=postgresql://user:password@127.0.0.1:5432/textrpg
python app.py --model models/qwen3-4b-instruct-2507-q4_k_m.gguf
```

**Privacy default**: the client IP is not stored. It is written to `conversations.ip` only when `TEXTRPG_STORE_IP=1` is also set.

If you enable logging, you are responsible for informing players, stating the purpose and retention period, and providing a deletion path. `schema.sql` only creates the table; it does not expire old rows.

## Security

- Listens on `127.0.0.1` by default; not reachable from the LAN or the internet.
- No authentication, no rate limiting, no CORS. For public deployment, put it behind a reverse proxy with auth and rate limits.
- Inference is CPU/GPU heavy; exposing it publicly invites abuse.

## Layout

| Path | Purpose |
|---|---|
| `app.py` | HTTP server, llama.cpp inference, optional PostgreSQL logging |
| `index.html` | Single-page frontend, plain JS, no build step |
| `schema.sql` | Optional conversation log table |
| `requirements.txt` | Python dependencies |
| `tools/check_repo.py` | Pre-publish secret and local-path check |

## License

Apache License 2.0. See [NOTICE](NOTICE) for model and dependency licenses.
