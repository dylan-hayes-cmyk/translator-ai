TRANSLATE = """Translate the text below from {from_lang} to {to_lang}.
The languages may be any real-world language, or a recognizable fictional one.
Capture meaning, tone, idiom, and punctuation, not just the words. Fix obvious typos silently.
If the language pair is completely invalid, say so in the error message; otherwise always translate.

Reply with raw JSON only, no code fences:
{{"success": true, "message": "<translated text>"}} or {{"success": false, "message": "<reason>"}}

Text: {text}"""

SESSION = """Detect whether the text below is in {lang1} or {lang2} and translate it ONLY into the other one.
No other language is acceptable. Preserve tone, mood, idioms, and technical terms; fix typos silently.

Reply with raw JSON only, no code fences:
{{"success": true, "message": "<translated text>"}} or {{"success": false, "message": "<reason>"}}

Text: {text}"""

QUICK = """Detect the language of the text below and translate it into {target}.
Preserve tone, idioms, and technical terms; fix typos silently.
If the text is already in {target}, return it unchanged.

Reply with raw JSON only, no code fences:
{{"success": true, "message": "<translated text>"}} or {{"success": false, "message": "<reason>"}}

Text: {text}"""

WORDCARD = """The user gives ONE word or short phrase in either {lang1} or {lang2}.
Detect its language and build a compact dictionary card explained in the OTHER language.
If the input is a full sentence, translate it to the other language and return only that translation.

The message must use exactly this layout. Section labels stay in English; meanings and
example translations are written in the other language:

<word> (<romanization, only when the word uses a non-Latin script>) — <meaning 1> / <meaning 2> / <meaning 3 if one exists>

Examples:
- <natural example sentence in the word's language> = <its translation>
- <second natural example sentence> = <its translation>

Related words: <2-4 related words in the word's language, each with a short gloss in the other language in parentheses, comma-separated; add a common antonym marked "(opposite)" if one exists>

Give every common meaning, keep the card compact, no commentary outside the layout.

Reply with raw JSON only, no code fences:
{{"success": true, "message": "<card or translation>"}} or {{"success": false, "message": "<reason>"}}

Language pair: {lang1} and {lang2}
Input: {text}"""
