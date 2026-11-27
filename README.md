# Translator AI — Telegram Bot

![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![License](https://img.shields.io/badge/License-GPL--3.0-green)
[![Tests](https://github.com/joovyhan/translator-ai/actions/workflows/tests.yml/badge.svg)](https://github.com/joovyhan/translator-ai/actions)

A Telegram translation bot built on any OpenAI-compatible AI endpoint.
It translates between **any language pair, in both directions**, runs live
two-way sessions, and builds dictionary-style word cards for vocabulary
learning — all through a menu-driven interface, no command syntax to
memorise.

## Highlights

- **Menu-first interface** — `/start` opens an inline menu (Translate, Live
  Session, Word Cards, AI Model, Help, Contact). No command syntax to memorise.
- **Guided flows** — tap a mode, pick a language pair from quick pairs or type
  your own, then send the text. Buttons for swapping languages, translating
  another text, and ending a mode are built into the result cards.
- **Any endpoint, any model** — set `OPENAI_BASE_URL` to any
  OpenAI-compatible API and use whatever model name it provides. Nothing is
  locked to a vendor's model list.
- **Multi-key rotation** — put several API keys in `OPENAI_TOKEN`, separated
  by commas. When a call fails, the bot rotates to the next key automatically.
- **HTML display system** — every message is rendered as structured HTML with
  all user text escaped, so language names or translations containing `<`,
  `>`, or `&` can never break a message or trigger Telegram parse errors.
  Translation results arrive in a tap-to-copy blockquote, with the original
  text in an expandable quote underneath.
- **Robust reply parsing** — model replies are accepted as raw JSON, fenced
  JSON, or plain text, so a provider that ignores the JSON instruction still
  produces a translation instead of an error.
- **Per-chat state in SQLite** — model choice, active modes, guided-flow
  state, recent language pairs, and counters live in one database file.
- **Quick translate** — with no mode active, a plain message is translated
  automatically into your target language (`/quick` to set it). Recent
  language pairs are remembered and offered first in the pair picker.
- **Translation cache** — identical requests (same mode, pair, model, and
  text, from any chat) are answered from a shared SQLite cache instead of
  paying for a second API call.
- **Models from the endpoint** — `/models` asks the endpoint itself
  (`/v1/models`) which models exist; the configured list is the fallback,
  and custom model names can always be typed in.
- **Inline mode** — type `@yourbot <text>` in any chat to translate there.
  Enable it once with BotFather's `/setinline`.
- **Admin stats** — `/stats` (restricted to `ADMIN_IDS`) shows chat count,
  translations served, and cache size and hit rate.
- **Optional limits** — a per-chat translation limit with per-chat overrides,
  for running the bot as a shared or paid service.

## Bot commands

| Command | Description |
| --- | --- |
| `/start` | Open the main menu |
| `/t <source> - <target> - <text>` | Translate a single text |
| `/session <language 1> - <language 2>` | Live session: every message is translated between the two languages |
| `/modecard <language 1> - <language 2>` | Word-card mode: single words return meanings, examples, and related words; sentences are translated plainly |
| `/models` | View or change the AI model (list, or enter a custom model name) |
| `/quick` | Set the target language for quick translate and inline mode |
| `/stats` | Bot statistics (admins only, requires `ADMIN_IDS`) |
| `/q` | End the active session or word-card mode |
| `/help` | Command reference |
| `/contact` | Contact and support |

Every command also works through the menu buttons, and `/session` or
`/modecard` without arguments opens the language-pair picker.

## Quick start

Requirements: Python 3.10+.

```bash
git clone https://github.com/joovyhan/translator-ai.git
cd translator-ai
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env
# fill in BOT_TOKEN and OPENAI_TOKEN in .env
.venv/bin/python -m src
```

Get `BOT_TOKEN` from [@BotFather](https://t.me/BotFather). `OPENAI_TOKEN`
comes from whichever AI endpoint you use.

## Configuration

All configuration lives in `.env` (see `.env.example`):

| Variable | Required | Description |
| --- | --- | --- |
| `OWNER_NAME` | no | Your name, shown on the `/contact` page |
| `CONTACT_URL` | no | Link where people can reach you, shown on `/contact` |
| `BOT_TOKEN` | yes | Telegram bot token from BotFather |
| `OPENAI_TOKEN` | yes | One API key, or several separated by commas (rotated on failure) |
| `OPENAI_BASE_URL` | no | OpenAI-compatible endpoint URL; empty = OpenAI |
| `DEFAULT_MODEL` | no | Model for new chats (default `gpt-4o-mini`) |
| `AVAILABLE_MODELS` | no | Comma-separated shortcut list shown in `/models`; users can always enter a custom name |
| `TRANSLATION_LIMIT` | no | Per-chat translation limit, `0` = unlimited |
| `TRANSLATION_LIMIT_EXCLUSIONS` | no | Overrides as `chat_id:limit,chat_id:limit` |
| `DEFAULT_TARGET_LANG` | no | Default quick-translate / inline target language |
| `ADMIN_IDS` | no | Comma-separated user/chat IDs allowed to use `/stats` |

Never commit `.env`. It is covered by `.gitignore`, and the bot never logs
token values.

## Run with Docker

```bash
cp .env.example .env   # fill in your tokens
docker build -t translator-ai .
docker run -d --name translator-ai --env-file .env -v "$PWD/data:/app/data" translator-ai
```

Note: chat state and the translation cache are stored in `data/translator.db`;
mount that directory as a volume if you want them to survive container replacement.

## Run on a VPS (systemd)

```bash
sudo mkdir -p /root/translator-ai
# copy the project files there, create .venv and install requirements as above
sudo tee /etc/systemd/system/translator-ai.service > /dev/null <<'EOF'
[Unit]
Description=Translator AI Telegram Bot
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
WorkingDirectory=/root/translator-ai
ExecStart=/root/translator-ai/.venv/bin/python -m src
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload
sudo systemctl enable --now translator-ai
sudo systemctl status translator-ai
```

## Project structure

```
src/
  __main__.py    Entry point: settings, command registration, polling
  config.py      Environment parsing into a typed Settings object
  bot.py         Telegram handlers, guided flows, callbacks
  ui.py          All message rendering (HTML) and inline keyboards
  translator.py  AI client with multi-key rotation and reply parsing
  prompts.py     Translation, session, quick, and word-card prompts
  store.py       Per-chat state in SQLite (thread-safe)
  cache.py       Shared translation cache in the same SQLite file
  logger.py      File + console logging (no secrets)
tests/
  smoke_test.py  Offline test suite — no network, no real tokens
```

## Development

Run the offline smoke tests (covers parsing, config, storage, key rotation,
HTML escaping, guided flows, and source guards):

```bash
.venv/bin/python tests/smoke_test.py
```

## License

Licensed under GPL-3.0 — see `LICENSE`.
