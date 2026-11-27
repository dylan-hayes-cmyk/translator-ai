import os
from dataclasses import dataclass, field


def _split_csv(value):
    return [item.strip() for item in (value or "").split(",") if item.strip()]


@dataclass
class Settings:
    bot_token: str
    api_keys: list
    base_url: str = ""
    default_model: str = "gpt-4o-mini"
    models: list = field(default_factory=list)
    translation_limit: int = 0
    limit_exclusions: dict = field(default_factory=dict)
    admin_ids: list = field(default_factory=list)
    default_target: str = ""
    owner_name: str = ""
    contact_url: str = ""

    @classmethod
    def from_env(cls):
        bot_token = os.getenv("BOT_TOKEN", "").strip()
        api_keys = _split_csv(os.getenv("OPENAI_TOKEN", ""))
        missing = []
        if not bot_token:
            missing.append("BOT_TOKEN")
        if not api_keys:
            missing.append("OPENAI_TOKEN")
        if missing:
            raise ValueError("Missing environment variable(s): " + ", ".join(missing))

        default_model = os.getenv("DEFAULT_MODEL", "gpt-4o-mini").strip() or "gpt-4o-mini"
        models = _split_csv(os.getenv("AVAILABLE_MODELS", ""))
        if default_model not in models:
            models.insert(0, default_model)
        for fallback in ("gpt-4o",):
            if fallback not in models:
                models.append(fallback)

        exclusions = {}
        for part in _split_csv(os.getenv("TRANSLATION_LIMIT_EXCLUSIONS", "")):
            if ":" in part:
                chat_id, limit = part.rsplit(":", 1)
                try:
                    exclusions[chat_id.strip()] = int(limit)
                except ValueError:
                    pass

        try:
            limit = int(os.getenv("TRANSLATION_LIMIT", "0") or 0)
        except ValueError:
            limit = 0

        return cls(
            bot_token=bot_token,
            api_keys=api_keys,
            base_url=os.getenv("OPENAI_BASE_URL", "").strip(),
            default_model=default_model,
            models=models,
            translation_limit=limit,
            limit_exclusions=exclusions,
            admin_ids=_split_csv(os.getenv("ADMIN_IDS", "")),
            default_target=os.getenv("DEFAULT_TARGET_LANG", "").strip(),
            owner_name=os.getenv("OWNER_NAME", "").strip(),
            contact_url=os.getenv("CONTACT_URL", "").strip(),
        )

    def limit_for(self, chat_id):
        return self.limit_exclusions.get(str(chat_id), self.translation_limit)
