import json

from openai import OpenAI

from . import prompts
from .logger import logger


def parse_reply(raw):
    """Accept raw JSON, fenced JSON, or plain text from the model."""
    text = (raw or "").strip()
    if text.startswith("```"):
        text = text.strip("`").strip()
        if text.lower().startswith("json"):
            text = text[4:].strip()
    try:
        data = json.loads(text)
        if isinstance(data, dict) and "success" in data:
            return {"success": bool(data["success"]), "message": str(data.get("message", ""))}
    except ValueError:
        pass
    if text:
        return {"success": True, "message": text}
    return {"success": False, "message": "The translation service returned an empty reply."}


class Translator:
    """OpenAI-compatible client with multi-key rotation.

    Keys share one endpoint. A failed call rotates to the next key and
    retries, for up to `rounds` full passes over the key list.
    """

    def __init__(self, api_keys, base_url="", client_factory=None, rounds=2):
        keys = [k.strip() for k in api_keys if k and k.strip()] if isinstance(api_keys, (list, tuple)) else [
            k.strip() for k in (api_keys or "").split(",") if k.strip()
        ]
        if not keys:
            raise ValueError("Missing API key")
        self._keys = keys
        self._pos = 0
        self._rounds = max(1, rounds)
        factory = client_factory or OpenAI
        kwargs = {"api_key": keys[0]}
        if base_url:
            kwargs["base_url"] = base_url
        self._client = factory(**kwargs)

    @property
    def key_count(self):
        return len(self._keys)

    def _call(self, prompt, model):
        attempts = len(self._keys) * self._rounds
        last_err = None
        for _ in range(attempts):
            try:
                response = self._client.chat.completions.create(
                    model=model, messages=[{"role": "user", "content": prompt}]
                )
                return parse_reply(response.choices[0].message.content)
            except Exception as err:
                last_err = err
                if len(self._keys) > 1:
                    self._pos = (self._pos + 1) % len(self._keys)
                    try:
                        self._client.api_key = self._keys[self._pos]
                    except Exception:
                        pass
        logger.error("Translation API failed after %s attempt(s): %s", attempts, last_err)
        return {"success": False, "message": f"Translation service unavailable: {last_err}"}

    def list_models(self):
        """Model names from the endpoint itself; [] when it does not offer them."""
        try:
            page = self._client.models.list()
            names = [item.id for item in page.data if getattr(item, "id", None)]
            return sorted(names)
        except Exception:
            return []

    def quick_translate(self, text, target, model):
        return self._call(prompts.QUICK.format(target=target, text=text), model)

    def translate(self, text, from_lang, to_lang, model):
        return self._call(prompts.TRANSLATE.format(from_lang=from_lang, to_lang=to_lang, text=text), model)

    def translate_session(self, text, lang1, lang2, model):
        return self._call(prompts.SESSION.format(lang1=lang1, lang2=lang2, text=text), model)

    def word_card(self, text, lang1, lang2, model):
        return self._call(prompts.WORDCARD.format(lang1=lang1, lang2=lang2, text=text), model)
