from html import escape

from telebot import types

DIVIDER = "─" * 24

QUICK_PAIRS = [
    ("English", "Indonesian"),
    ("English", "Spanish"),
    ("Korean", "Indonesian"),
    ("Japanese", "Indonesian"),
    ("English", "Japanese"),
    ("Arabic", "Indonesian"),
]


def esc(value):
    return escape(str(value), quote=False)


def header(title, subtitle=""):
    text = f"<b>{esc(title)}</b>"
    if subtitle:
        text += f"\n<i>{esc(subtitle)}</i>"
    return text + f"\n{DIVIDER}"


def main_menu():
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("Translate", callback_data="menu:translate"),
        types.InlineKeyboardButton("Live Session", callback_data="menu:session"),
        types.InlineKeyboardButton("Word Cards", callback_data="menu:modecard"),
        types.InlineKeyboardButton("AI Model", callback_data="menu:models"),
        types.InlineKeyboardButton("Help", callback_data="menu:help"),
        types.InlineKeyboardButton("Contact", callback_data="menu:contact"),
    )
    return markup


def pair_picker(action, recent=None):
    pairs = []
    for pair in (recent or []):
        pair = tuple(pair)
        if pair not in pairs:
            pairs.append(pair)
    for pair in QUICK_PAIRS:
        if pair not in pairs:
            pairs.append(pair)
    markup = types.InlineKeyboardMarkup(row_width=2)
    buttons = [
        types.InlineKeyboardButton(
            f"{a} ↔ {b}", callback_data=f"pair:{action}:{a}|{b}"
        )
        for a, b in pairs[:8]
    ]
    markup.add(*buttons)
    markup.add(types.InlineKeyboardButton("Main menu", callback_data="menu:home"))
    return markup


TARGET_LANGS = ["Indonesian", "English", "Spanish", "Korean", "Japanese", "Arabic", "French", "German"]


def target_picker():
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(*[
        types.InlineKeyboardButton(lang, callback_data=f"target:{lang}")
        for lang in TARGET_LANGS
    ])
    return markup


def after_translate_markup(from_lang, to_lang):
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("Swap languages", callback_data=f"swap:{from_lang}|{to_lang}"),
        types.InlineKeyboardButton("Translate another", callback_data="menu:translate"),
        types.InlineKeyboardButton("Main menu", callback_data="menu:home"),
    )
    return markup


def session_markup():
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("Swap languages", callback_data="mode_swap:session"),
        types.InlineKeyboardButton("End session", callback_data="menu:quit"),
    )
    return markup


def card_markup():
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("Swap languages", callback_data="mode_swap:card"),
        types.InlineKeyboardButton("End word-card mode", callback_data="menu:quit"),
    )
    return markup


def models_markup(models, current):
    markup = types.InlineKeyboardMarkup(row_width=1)
    for model in models:
        label = f"● {model}" if model == current else model
        markup.add(types.InlineKeyboardButton(label, callback_data=f"model:{model}"))
    markup.add(
        types.InlineKeyboardButton("Use a custom model name…", callback_data="menu:custom_model"),
        types.InlineKeyboardButton("Main menu", callback_data="menu:home"),
    )
    return markup


def welcome_text(bot_name, model):
    return (
        f"{header(bot_name, 'AI translation for every language pair')}\n"
        "Translate in both directions, run a live two-way session, "
        "or learn vocabulary with full word cards.\n\n"
        f"<b>Current model</b>\n<code>{esc(model)}</code>\n\n"
        "Pick what you want to do, or type a command — /help lists them all."
    )


def help_text(bot_name):
    return (
        f"{header(bot_name, 'Command reference')}\n"
        "<b>Translate once</b>\n"
        "<code>/t English - Indonesian - Good morning</code>\n\n"
        "<b>Live session</b> — every message is translated between two languages\n"
        "<code>/session English - Indonesian</code>\n\n"
        "<b>Word cards</b> — meanings, examples, and related words for single words\n"
        "<code>/modecard Korean - Indonesian</code>\n\n"
        "<b>Quick translate</b> — plain messages (no mode active) are translated "
        "into one target language automatically\n"
        "<code>/quick</code> to set that language\n\n"
        "<b>Model</b> — view or change the AI model\n"
        "<code>/models</code>\n\n"
        "<b>End</b> — stop the active session or word-card mode\n"
        "<code>/q</code>\n\n"
        "The menu buttons do the same things without typing the syntax."
    )


def contact_text(bot_name, owner_name="", contact_url=""):
    lines = [header(bot_name, "Contact & support")]
    if owner_name:
        lines.append(f"This bot is run by <b>{esc(owner_name)}</b>.")
    if contact_url:
        lines.append(f'Questions and feedback:\n<a href="{esc(contact_url)}">{esc(contact_url)}</a>')
    else:
        lines.append("Questions and feedback: contact the bot owner through the channel where you received this bot.")
    return "\n\n".join(lines)


def pair_prompt(action_label):
    return (
        f"<b>{esc(action_label)}</b>\n{DIVIDER}\n"
        "Choose a language pair below, or type your own in this form:\n"
        "<code>Language 1 - Language 2</code>\n"
        "For example: <code>French - Indonesian</code>"
    )


def translate_result(from_lang, to_lang, original, translated):
    return (
        f"<b>{esc(from_lang)} → {esc(to_lang)}</b>\n{DIVIDER}\n"
        f"<blockquote>{esc(translated)}</blockquote>\n"
        f"<b>Original</b>\n<blockquote expandable>{esc(original)}</blockquote>\n"
        "<i>Tap the result to copy it.</i>"
    )


def session_started(lang1, lang2):
    return (
        f"<b>Live Session — {esc(lang1)} ↔ {esc(lang2)}</b>\n{DIVIDER}\n"
        "Every message you send now is translated automatically into the other language.\n\n"
        "Send /q or tap below to end the session."
    )


def card_started(lang1, lang2):
    return (
        f"<b>Word-Card Mode — {esc(lang1)} ↔ {esc(lang2)}</b>\n{DIVIDER}\n"
        "Send a single word and you get a full card: meanings, example sentences, "
        "and related words. Full sentences are translated plainly.\n\n"
        "Send /q or tap below to end this mode."
    )


def plain_result(translated):
    return f"<blockquote>{esc(translated)}</blockquote>\n<i>Tap the result to copy it.</i>"


def card_result(text):
    return esc(text)


def error_text(title, detail):
    return (
        f"<b>{esc(title)}</b>\n{DIVIDER}\n{esc(detail)}\n\n"
        "<b>Check</b>\n"
        "1. The language names are valid.\n"
        "2. The format matches /help.\n"
        "3. If it keeps failing, the service may be down — try again shortly."
    )


def limit_text():
    return (
        f"<b>Translation limit reached</b>\n{DIVIDER}\n"
        "This chat has used its translation allowance. Use /contact to request more."
    )
