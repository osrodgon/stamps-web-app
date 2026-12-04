"""The catalogue order of the stamps inside a series (2026-12-04).

The workspace grid and the prices screen listed a series' stamps by primary key,
which is the order they were inserted. A collector reads them by catalogue code:
Fesofi first, Edifil when Fesofi is empty (the same choice `catalogue_code()` makes
for the series, and 61 stamps lack Fesofi against 2,761 that lack Edifil).

The comparison is **natural and alphanumeric** because the codes are not all plain
numbers: `3793P`, `SPD 2008/10`, `2019*069` and the sheet-block codes `HB1234A` /
`HB1234B` all exist. Every run of digits is zero-padded before comparing, so
`HB9A` comes before `HB10A` and `5696` before `2018042`, while letters and
punctuation compare as text. A code with the same key twice (two stamps sharing
3199) is settled by the other catalogue code and, in the end, by the pk.
"""

from __future__ import annotations

import re
from typing import Iterable, List

from stamps_api.models import Stamp


class StampOrder:
    """Sorts stamps by their catalogue code, naturally and deterministically."""

    #: Digits are padded to this width before comparing: wide enough for the
    #: longest code in the catalogue (`1998042`) and for the years to come.
    WIDTH: int = 12

    DIGITS = re.compile(r"(\d+)")

    @staticmethod
    def codes_for(edifil: str, fesofi: str) -> tuple[str, str]:
        """The primary code and the fallback, from the two columns."""
        edifil = (edifil or "").strip()
        fesofi = (fesofi or "").strip()
        return (fesofi or edifil, edifil if fesofi else "")

    @classmethod
    def codes(cls, stamp: Stamp) -> tuple[str, str]:
        """The primary code and the fallback of one stamp."""
        return cls.codes_for(stamp.edifil_code, stamp.fesofi_code)

    @classmethod
    def natural(cls, code: str) -> str:
        """The code ready to compare: digits padded, text case-folded.

        `HB9A`, `HB10A` and `HB1234B` become `hb000…009a`, `hb000…010a` and
        `hb000…1234b`, so the embedded number decides before the suffix. A plain
        `0001` and a `1` share the key; the raw code breaks that tie.
        """
        parts: List[str] = []
        for part in cls.DIGITS.split(code):
            if not part:
                continue
            parts.append(
                f"{int(part):0{cls.WIDTH}d}" if part.isdigit() else part.casefold()
            )
        return "".join(parts)

    @classmethod
    def key_for(cls, edifil: str, fesofi: str, tie: int = 0) -> tuple:
        """The sort key of one code pair, for a row that is not a Stamp yet."""
        primary, fallback = cls.codes_for(edifil, fesofi)
        return (
            not primary,
            cls.natural(primary),
            primary.casefold(),
            cls.natural(fallback),
            tie,
        )

    @classmethod
    def key(cls, stamp: Stamp) -> tuple:
        """The sort key of one stamp: no code last, then natural, then stable."""
        return cls.key_for(stamp.edifil_code, stamp.fesofi_code, stamp.pk)

    @classmethod
    def sorted(cls, stamps: Iterable[Stamp]) -> list[Stamp]:
        """The stamps in catalogue order."""
        return sorted(stamps, key=cls.key)
