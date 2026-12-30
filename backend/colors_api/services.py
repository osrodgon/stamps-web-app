"""Colour-name parsing shared by every writer that receives a source string.

The catalogue stores one row per colour and links stamps to several through
``Stamp.colors``. A source can write several colours in one string
("Azul cobalto y Oro"), but values that describe a multi-colour stamp as a
whole ("Multicolor", "Policromía", "Policromático", "Cuatricomía") are one
row and must not be broken apart.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any, Callable


class ColorNames:
    """Turns a source colour string into the individual catalogue names."""

    #: Prefixes (case and accent insensitive) that describe the stamp as a
    #: whole and stay one row even when their text contains a conjunction.
    ATOMIC_PREFIXES: tuple[str, ...] = ("multicolor", "policrom", "cuatri")

    #: Values that mean "no colour", never written as a name.
    EMPTY: frozenset[str] = frozenset({"", "n/a", "na", "none", "null", "-", "—"})

    #: Commas, semicolons and the Spanish conjunctions "y" / "e".
    SEPARATORS = re.compile(r"\s*[,;]\s*|\s+(?:y|e)\s+", re.IGNORECASE)

    @classmethod
    def split(cls, value: Any) -> list[str]:
        """Return the individual colour names carried by ``value``.

        Atomic multi-colour terms stay whole; the rest are split on commas,
        semicolons and the conjunctions "y" / "e". Names are trimmed, empty
        values dropped, duplicates folded ignoring case and accents, and each
        name capitalised the way ``create_lookup`` writes a new row.
        """
        text = str(value).strip() if value is not None else ""
        if not text or text.lower() in cls.EMPTY:
            return []

        parts = [text] if cls.is_atomic(text) else cls.SEPARATORS.split(text)
        names: list[str] = []
        seen: set[str] = set()
        for part in parts:
            name = " ".join(str(part).split())
            if not name or name.lower() in cls.EMPTY:
                continue
            key = cls.key(name)
            if key in seen:
                continue
            seen.add(key)
            names.append(name[:1].upper() + name[1:])
        return names

    @classmethod
    def text(cls, value: Any) -> str:
        """Return the normalised colour string shown in panels (comma joined)."""
        return ", ".join(cls.split(value))

    @classmethod
    def ids(
        cls, value: Any, resolve: Callable[[str, str], int]
    ) -> list[int]:
        """Resolve every colour name of ``value`` to its lookup row id."""
        resolved: list[int] = []
        seen: set[int] = set()
        for name in cls.split(value):
            pk = resolve("color", name)
            if pk not in seen:
                seen.add(pk)
                resolved.append(pk)
        return resolved

    @classmethod
    def is_atomic(cls, name: Any) -> bool:
        """Whether the name describes a multi-colour stamp as one lookup row."""
        return cls.key(name).startswith(cls.ATOMIC_PREFIXES)

    @staticmethod
    def key(value: Any) -> str:
        """Lowercase, accent-free, single-spaced key for comparisons."""
        decomposed = unicodedata.normalize("NFD", str(value or ""))
        without_accents = "".join(
            char for char in decomposed if unicodedata.category(char) != "Mn"
        )
        return " ".join(without_accents.lower().split())
