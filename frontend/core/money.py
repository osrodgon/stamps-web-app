"""The money a collection screen reads: euros today, pesetas in the past.

A copy's price paid often comes from the stamp's face value, and the old ones are
written in pesetas. The catalogue stores euros, so what the collector types has to
be read before it is sent: ``3p`` is 0.018 € at the irrevocable 166.386 pesetas per
euro, with the third decimal the collection keeps.
"""

from __future__ import annotations

import re
from decimal import ROUND_HALF_UP, Decimal
from typing import Optional

PESETA_AMOUNT = re.compile(
    r"^(?P<amount>\d+(?:[.,]\d+)?)\s*(?:p|pts?|ptas?|pesetas?)\.?$",
    re.IGNORECASE,
)
"""A number followed by the peseta, written any of the ways a collector writes it."""


class Money:
    """Reads a typed price the way the collection stores it."""

    PESETAS_PER_EURO: Decimal = Decimal("166.386")
    """The irrevocable rate: one euro is 166.386 pesetas."""

    THIRD: Decimal = Decimal("0.001")
    """The precision of ``CollectionItem.price_paid``."""

    @classmethod
    def pesetas(cls, text: str) -> Optional[Decimal]:
        """The euros a peseta amount is worth, or None when there is no suffix.

        ``3p``, ``3 pta``, ``3 ptas.`` and ``3 pesetas`` are all 0.018 €. A plain
        number is euros and answers None, so the caller keeps its own reading and
        a value already in euros is never touched. The amount may use a comma or a
        dot for its decimals, as the keyboard writes it.
        """
        match = PESETA_AMOUNT.fullmatch(text.strip())
        if match is None:
            return None
        amount = Decimal(match.group("amount").replace(",", "."))
        return (amount / cls.PESETAS_PER_EURO).quantize(
            cls.THIRD, rounding=ROUND_HALF_UP
        )
