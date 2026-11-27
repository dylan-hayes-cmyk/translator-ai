# Changelog

## 1.0.0 — 2026-11-27

First release.

### Interface
- Menu-first `/start` with inline buttons for every mode.
- Guided flows: pick a mode, pick or type a language pair, send the text.
- Result cards with Swap languages and Translate another buttons.
- HTML display system with full escaping; results in tap-to-copy
  blockquotes, originals in expandable quotes.
- Swap languages button inside live sessions and word-card mode.

### Translation
- Any OpenAI-compatible endpoint (`OPENAI_BASE_URL`), any model name.
- Multi-key rotation for `OPENAI_TOKEN`.
- Model list fetched from the endpoint (`/v1/models`) when available,
  with the configured list as fallback; custom model names always work.
- Quick translate: plain messages with no mode active are translated
  automatically into a per-user target language (`/quick` to set it).
- Inline mode: use the bot from any chat via `@yourbot <text>`.
- Word cards: meanings, example sentences, and related words.

### Internals
- Per-chat state in a single SQLite database, with recent language
  pairs remembered per chat.
- Shared translation cache (SQLite): identical requests are served
  without a second API call.
- Per-chat translation limits with overrides.
- `/stats` for admins (`ADMIN_IDS`): chats, translations served, cache
  size and hit/miss counts.
- The bot token is never written to logs.
- Offline smoke test suite, run in CI on every push.
