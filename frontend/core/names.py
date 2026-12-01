"""The label of a reference row in the language on screen.

The catalogue keeps its labels in Spanish (`ConditionType.name`, `Location.name`),
as every other lookup does, and an optional English one in `name_en`. The screens
read both and pick here, so a row that has not been translated yet still shows
something instead of an empty option.
"""

from __future__ import annotations

import unicodedata


class LocalizedName:
    """Picks the label a record has for a language."""

    @staticmethod
    def of(record: dict, lang: str) -> str:
        """The record's label in `lang`, falling back to the Spanish one.

        Args:
            record: a row from the API (`{id, name, name_en}`).
            lang: the active language, `"en"` or `"es"`.
        """
        if lang == "en":
            english = (record.get("name_en") or "").strip()
            if english:
                return english
        return record.get("name") or ""

    @staticmethod
    def key(record: dict, lang: str) -> str:
        """The label ready to be sorted: lowercase and without accents.

        `sorted` alone puts `Álbum` after `Otros`, because it compares code
        points: the dropdowns have to read in the order a person expects, and that
        is the accented letter's place, not the end of the list.
        """
        label = LocalizedName.of(record, lang)
        plain = unicodedata.normalize("NFKD", label)
        return "".join(character for character in plain if not unicodedata.combining(character)).lower()
