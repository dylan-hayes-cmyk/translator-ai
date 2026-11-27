import os

from dotenv import load_dotenv
from telebot import types

from .bot import TranslatorBot
from .cache import TranslationCache
from .config import Settings
from .logger import logger
from .store import ChatStore
from .translator import Translator

COMMANDS = [
    ("start", "Open the main menu"),
    ("translate", "Translate a single text"),
    ("session", "Start a live two-way session"),
    ("modecard", "Start word-card mode"),
    ("quick", "Set the quick-translate target language"),
    ("models", "View or change the AI model"),
    ("quit", "End the active session or word-card mode"),
    ("help", "Command reference"),
    ("contact", "Contact and support"),
]


def main():
    load_dotenv()
    settings = Settings.from_env()
    db_path = os.path.join(os.getcwd(), "data", "translator.db")
    store = ChatStore(db_path, settings.default_model)
    cache = TranslationCache(db_path)
    translator = Translator(settings.api_keys, settings.base_url)
    bot = TranslatorBot(settings, translator, store, cache)
    bot.set_my_commands([types.BotCommand(name, desc) for name, desc in COMMANDS])
    logger.info(
        "Bot started (model=%s, keys=%s, base_url=%s)",
        settings.default_model,
        translator.key_count,
        settings.base_url or "default",
    )
    bot.infinity_polling(skip_pending=True)


if __name__ == "__main__":
    main()
