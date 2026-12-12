"""Guard the script used in authored prose. IDs and source material stay verbatim."""

import unicodedata


def english_text(value):
    # Do not guess the language of Latin-script names or reject Unicode punctuation.
    return any(c.isascii() and c.isalpha() for c in value) and all(
        c.isascii() or not c.isalpha() or "LATIN" in unicodedata.name(c, "")
        for c in value
    )


def require_english(value, field):
    if not english_text(value):
        raise ValueError(
            f"{field} 항목은 영어로 작성해 주세요. Use English for {field}."
        )
