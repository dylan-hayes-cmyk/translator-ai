"""Offline smoke tests: python3 tests/smoke_test.py
No network, no real tokens. Telegram sends are captured, the AI client is stubbed.
"""
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.chdir(tempfile.mkdtemp(prefix="translator-ai-new-"))

failures = []


def check(name, ok, detail=""):
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}")
    if not ok:
        failures.append(name)


from src.bot import TranslatorBot, parse_pair, parse_translate_args
from src.cache import TranslationCache
from src.config import Settings
from src.store import ChatStore
from src.translator import Translator, parse_reply
from src import ui

# parsing
check("parse pair", parse_pair("Korean - Indonesian") == ("Korean", "Indonesian"))
check("parse /t args", parse_translate_args("/t English - Indonesian - hello - world") == ("English", "Indonesian", "hello - world"))
try:
    parse_pair("Korean")
    check("parse pair malformed raises", False)
except ValueError:
    check("parse pair malformed raises", True)

# config
os.environ.update({"BOT_TOKEN": "dummy", "OPENAI_TOKEN": "k1, k2", "DEFAULT_MODEL": "my-model", "AVAILABLE_MODELS": "a,b", "ADMIN_IDS": "7"})
settings = Settings.from_env()
check("config keys", settings.api_keys == ["k1", "k2"], str(settings.api_keys))
check("config models", settings.models[0] == "my-model" and "a" in settings.models, str(settings.models))
del os.environ["BOT_TOKEN"]
try:
    Settings.from_env()
    check("config missing var raises", False)
except ValueError:
    check("config missing var raises", True)
os.environ["BOT_TOKEN"] = "dummy"

# store round-trip + defaults + clearing via None (SQLite)
store = ChatStore("test.db", "my-model")
data = store.update(7, session={"lang1": "Korean", "lang2": "Indonesian"})
check("store session", store.get(7)["session"]["lang1"] == "Korean")
check("store default model", store.get(7)["model"] == "my-model")
store.update(7, session=None)
check("store clear via None", "session" not in store.get(7))
recent = store.remember_pair(7, "Korean", "Indonesian")
store.remember_pair(7, "English", "Spanish")
recent = store.remember_pair(7, "Korean", "Indonesian")
check("recent pairs dedup + newest first", recent[0] == ["Korean", "Indonesian"] and len(recent) == 2, str(recent))
check("store stats", store.stats()["chats"] >= 1)

# cache: miss, put, hit, case-insensitive pair key
cache = TranslationCache("test.db")
check("cache miss", cache.get("translate", "English", "Indonesian", "m", "hello") is None)
cache.put("translate", "English", "Indonesian", "m", "hello", "halo")
check("cache hit", cache.get("translate", "english", "indonesian", "m", "hello") == "halo")
check("cache counters", cache.hits == 1 and cache.misses == 1 and cache.size() == 1)

# translator: rotation + reply parsing
check("parse raw json", parse_reply('{"success": true, "message": "halo"}')["message"] == "halo")
check("parse fenced json", parse_reply('```json\n{"success": true, "message": "halo"}\n```')["success"])
check("parse plain text fallback", parse_reply("halo") == {"success": True, "message": "halo"})

calls = []


class FakeClient:
    def __init__(self, api_key, base_url=None):
        self.api_key = api_key
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))
        self.models = SimpleNamespace(list=lambda: SimpleNamespace(data=[SimpleNamespace(id="zeta-model"), SimpleNamespace(id="alpha-model")]))

    def _create(self, model, messages):
        calls.append(self.api_key)
        if len(calls) == 1:
            raise RuntimeError("boom")
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content='{"success": true, "message": "halo"}'))])


tr = Translator("k1, k2 ,k3", client_factory=FakeClient)
check("translator keys", tr.key_count == 3)
out = tr.translate("hello", "English", "Indonesian", "any-model")
check("translator rotates on failure", calls == ["k1", "k2"], str(calls))
check("translator output", out == {"success": True, "message": "halo"}, str(out))
check("list_models from endpoint", tr.list_models() == ["alpha-model", "zeta-model"], str(tr.list_models()))

# ui: HTML escaping is the regression guard for the old raw-placeholder 400s
rendered = ui.translate_result("En<glish", "Indonesian", "<b>hi</b>", "halo & salam")
check("ui escapes user text", "<b>hi</b>" not in rendered and "&lt;b&gt;" in rendered and "&amp;" in rendered, rendered[:80])
check("ui result uses blockquote", "<blockquote>halo &amp; salam</blockquote>" in rendered)
check("ui keyboards build", ui.main_menu() is not None and ui.pair_picker("translate") is not None and ui.models_markup(["m1"], "m1") is not None)
contact = ui.contact_text("MyBot", "Frenz", "https://t.me/example")
check("contact shows owner", "Frenz" in contact and "https://t.me/example" in contact, contact[:60])
check("contact default has no hard-coded links", "http" not in ui.contact_text("MyBot"))

# bot flow: bare instance + captured sends, stub translator
bot = object.__new__(TranslatorBot)
bot.settings = settings
bot.store = store
bot.translator = tr
bot.cache = cache
sent = []
bot.reply_to = lambda message, text, **kw: sent.append(("reply", text, kw)) or SimpleNamespace(message_id=99)
bot.send_message = lambda chat_id, text, **kw: sent.append(("send", text, kw))
bot.edit_message_text = lambda text, chat_id=None, message_id=None, **kw: sent.append(("edit", text, kw))
bot.answer_inline_query = lambda qid, results, **kw: sent.append(("inline", str(results), kw))

msg = SimpleNamespace(chat=SimpleNamespace(id=7), from_user=SimpleNamespace(id=7), content_type="text", text="Korean - Indonesian", caption=None)
store.update(7, pending={"kind": "session_pair"})
bot._handle_free(msg)
check("guided pair starts session", store.get(7).get("session") == {"lang1": "Korean", "lang2": "Indonesian"}, str(store.get(7)))
check("session card sent", any("Live Session" in text for _, text, _ in sent))

calls.clear()
session_calls = []
def fake_session(text, a, b, model):
    session_calls.append(text)
    return {"success": True, "message": "안녕"}
bot.translator = SimpleNamespace(
    translate_session=fake_session,
    quick_translate=lambda text, target, model: {"success": True, "message": f"[{target}] {text}"},
    list_models=lambda: [],
)
msg2 = SimpleNamespace(chat=SimpleNamespace(id=7), from_user=SimpleNamespace(id=7), content_type="text", text="halo", caption=None)
bot._handle_free(msg2)
check("session message translated", any("안녕" in text for _, text, _ in sent), str(sent[-1:]))
check("counter increments", store.get(7)["translations_count"] >= 1)
bot._handle_free(msg2)
check("cache serves repeat without API", len(session_calls) == 1, str(session_calls))

# swap inside session via callback
call = SimpleNamespace(id="c1", data="mode_swap:session", message=SimpleNamespace(chat=SimpleNamespace(id=7)), from_user=SimpleNamespace(id=7))
bot.answer_callback_query = lambda cid, **kw: None
bot._handle_callback(call)
check("session swap", store.get(7)["session"] == {"lang1": "Indonesian", "lang2": "Korean"}, str(store.get(7).get("session")))

bot._quit(7)
check("quit clears session", store.get(7).get("session") is None)

# quick translate: first plain message asks for a target, typing it translates the stored text
msg3 = SimpleNamespace(chat=SimpleNamespace(id=7), from_user=SimpleNamespace(id=7), content_type="text", text="good morning", caption=None)
bot._handle_free(msg3)
check("quick asks target first", (store.get(7).get("pending") or {}).get("kind") == "quick_target")
msg4 = SimpleNamespace(chat=SimpleNamespace(id=7), from_user=SimpleNamespace(id=7), content_type="text", text="Indonesian", caption=None)
bot._handle_free(msg4)
check("quick target stored", store.get(7).get("quick_target") == "Indonesian")
check("quick stored text translated", any("[Indonesian] good morning" in text for _, text, _ in sent), str(sent[-2:]))
bot._handle_free(msg3)
check("quick direct once target set", any("[Indonesian] good morning" in text for _, text, _ in sent))

# stats: admin allowed, non-admin refused
bot._stats(msg3)
check("stats for admin", any("Bot statistics" in text for _, text, _ in sent))
msg_other = SimpleNamespace(chat=SimpleNamespace(id=99), from_user=SimpleNamespace(id=99), content_type="text", text="x", caption=None)
before = len(sent)
bot._stats(msg_other)
check("stats refused for non-admin", any("Not authorised" in text for _, text, _ in sent[before:]))

# inline mode: translates with the user's quick target
query = SimpleNamespace(id="q1", query="hello world", from_user=SimpleNamespace(id=7))
bot._handle_inline(query)
check("inline answers with result", any(kind == "inline" and "Translate" in text or kind == "inline" and kw.get("switch_pm_text") is None for kind, text, kw in sent if kind == "inline"), str([s for s in sent if s[0] == "inline"][-1:]))

# source guards
root = Path(__file__).resolve().parent.parent
all_src = "\n".join(p.read_text() for p in (root / "src").glob("*.py"))
log_lines = [ln for ln in all_src.splitlines() if "logger." in ln or "logging" in ln]
check("guard: token never logged", not any("token" in ln.lower() for ln in log_lines), str(log_lines))
import re
check("guard: no bare except", not re.findall(r"^\s*except\s*:", all_src, flags=re.M))

print()
if failures:
    print(f"SMOKE FAIL ({len(failures)}): {failures}")
    sys.exit(1)
print("SMOKE PASS (all groups)")
