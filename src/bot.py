from telebot import TeleBot, types

from . import ui


def parse_pair(text):
    parts = [p.strip() for p in text.split("-", 1)]
    if len(parts) != 2 or not parts[0] or not parts[1]:
        raise ValueError("Expected: Language 1 - Language 2")
    return parts[0], parts[1]


def parse_translate_args(text):
    rest = text.split(" ", 1)
    if len(rest) != 2:
        raise ValueError("Expected: /t Source - Target - text")
    parts = [p.strip() for p in rest[1].split("-", 2)]
    if len(parts) != 3 or not all(parts):
        raise ValueError("Expected: /t Source - Target - text")
    return parts[0], parts[1], parts[2]


def message_text(message):
    return message.text if message.content_type == "text" else message.caption


class TranslatorBot(TeleBot):
    def __init__(self, settings, translator, store, cache=None):
        super().__init__(token=settings.bot_token, parse_mode="HTML")
        self.settings = settings
        self.translator = translator
        self.store = store
        self.cache = cache
        self._register()

    def _cached(self, mode, lang1, lang2, model, text, call):
        if self.cache is not None:
            hit = self.cache.get(mode, lang1, lang2, model, text)
            if hit is not None:
                return {"success": True, "message": hit}
        data = call()
        if self.cache is not None and data.get("success"):
            self.cache.put(mode, lang1, lang2, model, text, data["message"])
        return data

    def _model(self, chat_id):
        return self.store.get(chat_id)["model"]

    def _limit_ok(self, chat_id):
        limit = self.settings.limit_for(chat_id)
        if not limit:
            return True
        return self.store.get(chat_id)["translations_count"] < limit

    def _count(self, chat_id):
        data = self.store.get(chat_id)
        data["translations_count"] = data.get("translations_count", 0) + 1
        self.store.save(chat_id, data)

    def _bot_name(self):
        try:
            return self.get_me().first_name
        except Exception:
            return "Translator AI"

    def _register(self):
        @self.message_handler(commands=["start", "menu"])
        def on_start(message):
            self.store.update(message.chat.id, pending=None)
            self.send_message(
                message.chat.id,
                ui.welcome_text(self._bot_name(), self._model(message.chat.id)),
                reply_markup=ui.main_menu(),
            )

        @self.message_handler(commands=["help"])
        def on_help(message):
            self.reply_to(message, ui.help_text(self._bot_name()), reply_markup=ui.main_menu())

        @self.message_handler(commands=["contact"])
        def on_contact(message):
            self.reply_to(message, ui.contact_text(self._bot_name(), self.settings.owner_name, self.settings.contact_url))

        @self.message_handler(commands=["t", "translate"])
        def on_translate(message):
            try:
                from_lang, to_lang, text = parse_translate_args(message.text)
            except ValueError as err:
                self.reply_to(message, ui.error_text("Invalid format", str(err)))
                return
            self._do_translate(message, from_lang, to_lang, text)

        @self.message_handler(commands=["session", "s"])
        def on_session(message):
            try:
                lang1, lang2 = parse_pair(message.text.split(" ", 1)[1])
            except Exception:
                self._ask_pair(message.chat.id, "session", "Live Session")
                return
            self._start_session(message.chat.id, lang1, lang2, reply_to=message)

        @self.message_handler(commands=["modecard"])
        def on_modecard(message):
            try:
                lang1, lang2 = parse_pair(message.text.split(" ", 1)[1])
            except Exception:
                self._ask_pair(message.chat.id, "modecard", "Word-Card Mode")
                return
            self._start_card(message.chat.id, lang1, lang2, reply_to=message)

        @self.message_handler(commands=["models", "m"])
        def on_models(message):
            self._show_models(message.chat.id, reply_to=message)

        @self.message_handler(commands=["quick"])
        def on_quick(message):
            self.reply_to(
                message,
                "<b>Quick translate</b>\nPick the language that plain messages "
                "(sent with no mode active) are translated into. "
                "You can also just type the language name.",
                reply_markup=ui.target_picker(),
            )
            data = self.store.get(message.chat.id)
            pending = data.get("pending") or {}
            pending.update({"kind": "quick_target", "text": pending.get("text", "")})
            self.store.update(message.chat.id, pending=pending)

        @self.message_handler(commands=["stats"])
        def on_stats(message):
            self._stats(message)

        @self.inline_handler(func=lambda query: True)
        def on_inline(query):
            self._handle_inline(query)

        @self.message_handler(commands=["q", "quit"])
        def on_quit(message):
            self._quit(message.chat.id, reply_to=message)

        @self.message_handler(content_types=["text", "photo", "document", "audio", "video", "voice", "location", "contact", "sticker"])
        def on_any(message):
            if message.content_type == "text" and (message.text or "").startswith("/"):
                return
            self._handle_free(message)

        @self.callback_query_handler(func=lambda call: True)
        def on_callback(call):
            self._handle_callback(call)

    def _ask_pair(self, chat_id, action, label):
        self.store.update(chat_id, pending={"kind": f"{action}_pair"})
        recent = self.store.get(chat_id).get("recent_pairs", [])
        self.send_message(chat_id, ui.pair_prompt(label), reply_markup=ui.pair_picker(action, recent))

    def _available_models(self):
        fetched = []
        if hasattr(self.translator, "list_models"):
            fetched = self.translator.list_models()
        models = fetched or list(self.settings.models)
        return models

    def _show_models(self, chat_id, reply_to=None):
        text = (
            f"{ui.header('AI Model', 'Applies to your translations only')}\n"
            f"Current model\n<code>{ui.esc(self._model(chat_id))}</code>\n\nSelect a model to switch:"
        )
        markup = ui.models_markup(self._available_models(), self._model(chat_id))
        if reply_to is not None:
            self.reply_to(reply_to, text, reply_markup=markup)
        else:
            self.send_message(chat_id, text, reply_markup=markup)

    def _start_session(self, chat_id, lang1, lang2, reply_to=None):
        self.store.update(chat_id, session={"lang1": lang1, "lang2": lang2}, card=None, pending=None)
        self.store.remember_pair(chat_id, lang1, lang2)
        text = ui.session_started(lang1, lang2)
        if reply_to is not None:
            self.reply_to(reply_to, text, reply_markup=ui.session_markup())
        else:
            self.send_message(chat_id, text, reply_markup=ui.session_markup())

    def _start_card(self, chat_id, lang1, lang2, reply_to=None):
        self.store.update(chat_id, card={"lang1": lang1, "lang2": lang2}, session=None, pending=None)
        self.store.remember_pair(chat_id, lang1, lang2)
        text = ui.card_started(lang1, lang2)
        if reply_to is not None:
            self.reply_to(reply_to, text, reply_markup=ui.card_markup())
        else:
            self.send_message(chat_id, text, reply_markup=ui.card_markup())

    def _quit(self, chat_id, reply_to=None):
        data = self.store.get(chat_id)
        label = None
        if data.get("card"):
            label = f"Word-Card Mode ended — {data['card']['lang1']} ↔ {data['card']['lang2']}"
        elif data.get("session"):
            label = f"Session ended — {data['session']['lang1']} ↔ {data['session']['lang2']}"
        self.store.update(chat_id, session=None, card=None, pending=None)
        text = f"<b>{ui.esc(label)}</b>" if label else "<b>Nothing is active.</b>\nNo session or word-card mode is running in this chat."
        if reply_to is not None:
            self.reply_to(reply_to, text, reply_markup=ui.main_menu())
        else:
            self.send_message(chat_id, text, reply_markup=ui.main_menu())

    def _do_translate(self, message, from_lang, to_lang, text):
        chat_id = message.chat.id
        if not self._limit_ok(chat_id):
            self.reply_to(message, ui.limit_text())
            return
        processing = self.reply_to(message, "<i>Translating…</i>")
        model = self._model(message.from_user.id)
        data = self._cached(
            "translate", from_lang, to_lang, model, text,
            lambda: self.translator.translate(text, from_lang, to_lang, model),
        )
        if data["success"]:
            self.store.remember_pair(chat_id, from_lang, to_lang)
        if data["success"]:
            self._count(chat_id)
            self.edit_message_text(
                ui.translate_result(from_lang, to_lang, text, data["message"]),
                chat_id=chat_id,
                message_id=processing.message_id,
                reply_markup=ui.after_translate_markup(from_lang, to_lang),
            )
        else:
            self.edit_message_text(
                ui.error_text("Translation failed", data["message"]),
                chat_id=chat_id,
                message_id=processing.message_id,
            )

    def _handle_free(self, message):
        chat_id = message.chat.id
        text = message_text(message)
        if not text:
            return
        data = self.store.get(chat_id)

        pending = data.get("pending") or {}
        kind = pending.get("kind")
        if kind == "quick_target":
            target = text.strip()
            self.store.update(chat_id, pending=None, quick_target=target)
            stored_text = pending.get("text") or ""
            if stored_text:
                self._do_quick(message, stored_text, target)
            else:
                self.reply_to(message, f"<b>Quick translate set</b>\nPlain messages will be translated into <b>{ui.esc(target)}</b>.")
            return
        if kind in ("session_pair", "modecard_pair", "translate_pair"):
            try:
                lang1, lang2 = parse_pair(text)
            except ValueError as err:
                self.reply_to(message, ui.error_text("Invalid language pair", str(err)))
                return
            action = kind.split("_")[0]
            if action == "session":
                self._start_session(chat_id, lang1, lang2, reply_to=message)
            elif action == "modecard":
                self._start_card(chat_id, lang1, lang2, reply_to=message)
            else:
                self.store.update(chat_id, pending={"kind": "translate_text", "from": lang1, "to": lang2})
                self.reply_to(message, f"<b>{ui.esc(lang1)} → {ui.esc(lang2)}</b>\nNow send the text to translate.")
            return
        if kind == "translate_text":
            self.store.update(chat_id, pending=None)
            self._do_translate(message, pending["from"], pending["to"], text)
            return
        if kind == "custom_model":
            model = text.strip()
            self.store.update(chat_id, pending=None, model=model)
            if model not in self.settings.models:
                self.settings.models.append(model)
            self.reply_to(message, f"<b>Model switched</b>\nCurrent model\n<code>{ui.esc(model)}</code>", reply_markup=ui.main_menu())
            return

        if data.get("card"):
            self._run_mode(message, data["card"], card=True)
            return
        if data.get("session"):
            self._run_mode(message, data["session"], card=False)
            return

        target = data.get("quick_target") or self.settings.default_target
        if target:
            self._do_quick(message, text, target)
            return
        self.store.update(chat_id, pending={"kind": "quick_target", "text": text})
        self.reply_to(
            message,
            "<b>Quick translate</b>\nPick the language to translate your message into — "
            "this becomes your default for plain messages. Or tap a mode in the menu instead.",
            reply_markup=ui.target_picker(),
        )

    def _do_quick(self, message, text, target, user_id=None):
        chat_id = message.chat.id
        if not self._limit_ok(chat_id):
            self.reply_to(message, ui.limit_text())
            return
        processing = self.reply_to(message, "<i>Translating…</i>")
        model = self._model(user_id or message.from_user.id)
        data = self._cached(
            "quick", "auto", target, model, text,
            lambda: self.translator.quick_translate(text, target, model),
        )
        if data["success"]:
            self._count(chat_id)
            self.edit_message_text(
                f"<b>Auto → {ui.esc(target)}</b>\n{ui.DIVIDER}\n{ui.plain_result(data['message'])}",
                chat_id=chat_id,
                message_id=processing.message_id,
            )
        else:
            self.edit_message_text(
                ui.error_text("Translation failed", data["message"]),
                chat_id=chat_id,
                message_id=processing.message_id,
            )

    def _stats(self, message):
        if not self.settings.admin_ids:
            self.reply_to(message, "<b>Stats are disabled.</b>\nSet ADMIN_IDS in .env to enable /stats.")
            return
        allowed = {str(message.from_user.id), str(message.chat.id)}
        if not allowed.intersection(self.settings.admin_ids):
            self.reply_to(message, "<b>Not authorised.</b>")
            return
        stats = self.store.stats()
        cache_line = "disabled"
        if self.cache is not None:
            cache_line = f"{self.cache.size()} entries, {self.cache.hits} hits / {self.cache.misses} misses"
        self.reply_to(
            message,
            f"<b>Bot statistics</b>\n{ui.DIVIDER}\n"
            f"Chats: <b>{stats['chats']}</b>\n"
            f"Translations served: <b>{stats['translations']}</b>\n"
            f"Cache: {ui.esc(cache_line)}\n"
            f"Default model: <code>{ui.esc(self.settings.default_model)}</code>\n"
            f"API keys configured: <b>{len(self.settings.api_keys)}</b>",
        )

    def _handle_inline(self, query):
        text = (query.query or "").strip()
        user_id = query.from_user.id
        if len(text) < 2:
            self.answer_inline_query(
                query.id, [],
                switch_pm_text="Type at least 2 characters to translate",
                switch_pm_parameter="start",
            )
            return
        data = self.store.get(user_id)
        target = data.get("quick_target") or self.settings.default_target
        if not target:
            self.answer_inline_query(
                query.id, [],
                switch_pm_text="Set your quick-translate language first",
                switch_pm_parameter="start",
            )
            return
        model = data["model"]
        result = self._cached(
            "quick", "auto", target, model, text,
            lambda: self.translator.quick_translate(text, target, model),
        )
        if not result["success"]:
            self.answer_inline_query(query.id, [], switch_pm_text="Translation failed", switch_pm_parameter="start")
            return
        article = types.InlineQueryResultArticle(
            id="1",
            title=f"Translate → {target}",
            description=result["message"][:100],
            input_message_content=types.InputTextMessageContent(result["message"]),
        )
        self.answer_inline_query(query.id, [article], cache_time=60)

    def _run_mode(self, message, pair, card):
        chat_id = message.chat.id
        if not self._limit_ok(chat_id):
            self.reply_to(message, ui.limit_text())
            return
        text = message_text(message)
        waiting = "<i>Building your word card…</i>" if card else "<i>Translating…</i>"
        processing = self.reply_to(message, waiting)
        model = self._model(message.from_user.id)
        if card:
            data = self._cached(
                "card", pair["lang1"], pair["lang2"], model, text,
                lambda: self.translator.word_card(text, pair["lang1"], pair["lang2"], model),
            )
            render = ui.card_result
        else:
            data = self._cached(
                "session", pair["lang1"], pair["lang2"], model, text,
                lambda: self.translator.translate_session(text, pair["lang1"], pair["lang2"], model),
            )
            render = ui.plain_result
        if data["success"]:
            self._count(chat_id)
            self.edit_message_text(render(data["message"]), chat_id=chat_id, message_id=processing.message_id)
        else:
            self.edit_message_text(
                ui.error_text("Translation failed", data["message"]),
                chat_id=chat_id,
                message_id=processing.message_id,
            )

    def _handle_callback(self, call):
        chat_id = call.message.chat.id
        data = call.data or ""
        try:
            if data == "menu:home":
                self.store.update(chat_id, pending=None)
                self.send_message(chat_id, ui.welcome_text(self._bot_name(), self._model(chat_id)), reply_markup=ui.main_menu())
            elif data == "menu:translate":
                self._ask_pair(chat_id, "translate", "Translate")
            elif data == "menu:session":
                self._ask_pair(chat_id, "session", "Live Session")
            elif data == "menu:modecard":
                self._ask_pair(chat_id, "modecard", "Word-Card Mode")
            elif data == "menu:models":
                self._show_models(chat_id)
            elif data == "menu:custom_model":
                self.store.update(chat_id, pending={"kind": "custom_model"})
                self.send_message(chat_id, "<b>Custom model</b>\nSend the exact model name your endpoint provides.")
            elif data == "menu:help":
                self.send_message(chat_id, ui.help_text(self._bot_name()), reply_markup=ui.main_menu())
            elif data == "menu:contact":
                self.send_message(chat_id, ui.contact_text(self._bot_name(), self.settings.owner_name, self.settings.contact_url))
            elif data == "menu:quit":
                self._quit(chat_id)
            elif data.startswith("target:"):
                target = data.split(":", 1)[1]
                pending = self.store.get(chat_id).get("pending") or {}
                stored_text = pending.get("text") or "" if pending.get("kind") == "quick_target" else ""
                self.store.update(chat_id, pending=None, quick_target=target)
                if stored_text:
                    self._do_quick(call.message, stored_text, target, user_id=call.from_user.id)
                else:
                    self.send_message(chat_id, f"<b>Quick translate set</b>\nPlain messages will be translated into <b>{ui.esc(target)}</b>.")
            elif data.startswith("mode_swap:"):
                which = data.split(":", 1)[1]
                state = self.store.get(chat_id)
                key = "card" if which == "card" else "session"
                pair = state.get(key)
                if pair:
                    swapped = {"lang1": pair["lang2"], "lang2": pair["lang1"]}
                    self.store.update(chat_id, **{key: swapped})
                    self.store.remember_pair(chat_id, swapped["lang1"], swapped["lang2"])
                    if key == "card":
                        self._start_card(chat_id, swapped["lang1"], swapped["lang2"])
                    else:
                        self._start_session(chat_id, swapped["lang1"], swapped["lang2"])
            elif data.startswith("pair:"):
                _, action, pair = data.split(":", 2)
                lang1, lang2 = pair.split("|", 1)
                if action == "session":
                    self._start_session(chat_id, lang1, lang2)
                elif action == "modecard":
                    self._start_card(chat_id, lang1, lang2)
                else:
                    self.store.update(chat_id, pending={"kind": "translate_text", "from": lang1, "to": lang2})
                    self.send_message(chat_id, f"<b>{ui.esc(lang1)} → {ui.esc(lang2)}</b>\nNow send the text to translate.")
            elif data.startswith("swap:"):
                lang1, lang2 = data[len("swap:"):].split("|", 1)
                self.store.update(chat_id, pending={"kind": "translate_text", "from": lang2, "to": lang1})
                self.send_message(chat_id, f"<b>{ui.esc(lang2)} → {ui.esc(lang1)}</b>\nNow send the text to translate.")
            elif data.startswith("model:"):
                model = data.split(":", 1)[1]
                self.store.update(chat_id, model=model)
                self.answer_callback_query(call.id, text=f"Switched to {model}")
                self._show_models(chat_id)
                return
            else:
                return
            self.answer_callback_query(call.id)
        except Exception as err:
            self.answer_callback_query(call.id, text=f"Error: {err}", show_alert=True)
