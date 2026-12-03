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

FACE_EURO = re.compile(
    r"(?P<amount>\d+(?:[.,]\d+)?)\s*(?:€|euros?\b|eur\b)", re.IGNORECASE
)
"""The euro figure of a catalogue face value, wherever it is written."""

FACE_TOKEN = re.compile(
    r"(?P<amount>\d+(?:[.,]\d+)?)|(?P<unit>ptas?|pts?|cts?)",
    re.IGNORECASE,
)
"""The numbers and the currency of a face value, in the order they are written."""

FACE_SUM = re.compile(r"[\d.,+\sy]+", re.IGNORECASE)
"""A bare sum — `20 + 5`, `1 + 1` — whose unit the catalogue left implicit."""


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

    @classmethod
    def from_face_value(cls, text: str) -> Optional[Decimal]:
        """The euros a catalogue face value is worth, or None when it is not money.

        The catalogue writes face values as ``1 pta``, ``0,26 €``, ``4,60 euros``,
        ``40 pta (0,24 €)`` and sometimes as a sum — ``20 + 5 pta``, ``40 cts +
        10 cts``, ``7+12+17+30+35+45 pta`` — whose values are added up. The euro
        wins when both currencies are written, because it is the figure the
        catalogue already worked out. A value that is not money (``6 cuartos``,
        ``Falta valor facial``, ``Tarifa A``) answers None and the copy is created
        without a price, which the collector fills in later.
        """
        euro = FACE_EURO.search(text or "")
        if euro is not None:
            amount = Decimal(euro.group("amount").replace(",", "."))
            return amount.quantize(cls.THIRD, rounding=ROUND_HALF_UP)

        pesetas = cls.__pesetas_sum(text or "")
        if pesetas is not None:
            return (pesetas / cls.PESETAS_PER_EURO).quantize(
                cls.THIRD, rounding=ROUND_HALF_UP
            )
        return None

    @classmethod
    def __pesetas_sum(cls, text: str) -> Optional[Decimal]:
        """The pesetas a face value adds up to, or None when it names none.

        The unit is written once and applies to the amounts before it: in
        ``20 + 5 pta`` both are pesetas and in ``40 cts + 10 cts`` both are
        céntimos, which are hundredths of a peseta. A trailing amount with no unit
        takes the last unit seen (``1 pta + 5``); a bare sum of numbers
        (``20 + 5``, ``1 + 1``) is read as pesetas, which is what the old face
        values mean. A text with anything else (``1,35 x 2``) is not read.
        """
        total = Decimal("0")
        pending: list[Decimal] = []
        unit: Optional[Decimal] = None
        for token in FACE_TOKEN.finditer(text):
            amount = token.group("amount")
            if amount is not None:
                pending.append(Decimal(amount.replace(",", ".")))
                continue
            name = token.group("unit").lower()
            unit = (
                Decimal("1")
                if name.startswith(("pta", "pt"))
                else Decimal("0.01")
            )
            for value in pending:
                total += value * unit
            pending = []

        if unit is None:
            if pending and FACE_SUM.fullmatch(text.strip()):
                return sum(pending, Decimal("0"))
            return None
        for value in pending:
            total += value * unit
        return total
