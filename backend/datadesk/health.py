"""How much of the catalogue is described, column by column.

The dashboard used to lead with six counters of what is missing. It now measures
the catalogue: the same counters and the two totals, turned into a percentage and
a bar per column. Nothing new is asked of the database — a percentage is a
subtraction, and the page already counts both numbers for the workbench — so this
module only decides what each row says.

Completeness is a state, and the page paints it green only when there is nothing
left to type; the bars of a column with work in it are the same green of the
queues, and the prices keep the amber they have everywhere in DataDesk.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable

from django.utils.translation import gettext as _
from django.utils.translation import ngettext

from datadesk.service import QueueCard
from datadesk.texts import NumberText

#: The series columns, in the order the panel draws them.
SERIES_COLUMNS: tuple[str, ...] = (
    "issues_without_country",
    "issues_without_date",
    "issues_without_stamps",
)

#: The stamp columns, in the order the panel draws them: the two gaps first.
STAMP_COLUMNS: tuple[str, ...] = (
    "stamps_without_colors",
    "stamps_without_image",
    "stamps_without_face_value",
)


@dataclass(frozen=True)
class HealthRow:
    """One column of the catalogue, with what is done and what is missing.

    The note is built by :class:`CatalogueHealth` because the stamp rows carry
    the series the gaps live in and the price rows say "waiting" or "to type";
    the row only knows how to turn its two counts into a bar.
    """

    key: str
    column: str
    attention: str
    done: int
    total: int
    missing: int
    note: str

    @property
    def pct(self) -> float:
        """The done share, from 0 to 100; an empty catalogue counts as done."""
        if not self.total:
            return 100.0
        return round(100.0 * self.done / self.total, 1)

    @property
    def width(self) -> str:
        """The same share as a CSS width (a dot, never the locale's comma)."""
        return f"{self.pct:.1f}"

    @property
    def pct_text(self) -> str:
        """The share as the page writes it, localized."""
        return NumberText.percent(self.pct)

    @property
    def complete(self) -> bool:
        """True when the column has nothing left to type."""
        return self.missing == 0


@dataclass(frozen=True)
class HealthGroup:
    """A panel of the dashboard: its title, its rows and, for a record, its size."""

    key: str
    title: Any
    rows: list[HealthRow]
    total_text: str = ""


class CatalogueHealth:
    """Builds the three groups the dashboard draws from the six queues.

    Args:
        cards: The counters, already resolved by ``dashboard_queues()``.
        series_total: Series in the catalogue.
        stamp_total: Stamps in the catalogue.
        series_left: Series still owed catalogue prices.
        stamps_left: Stamps still owed catalogue prices.
    """

    def __init__(
        self,
        cards: Iterable[QueueCard],
        series_total: int,
        stamp_total: int,
        series_left: int,
        stamps_left: int,
    ) -> None:
        self.cards = {card.key: card for card in cards}
        self.series_total = series_total
        self.stamp_total = stamp_total
        self.series_left = series_left
        self.stamps_left = stamps_left

    def groups(self) -> list[HealthGroup]:
        """The two record panels, series first and stamps second."""
        return [self.__series(), self.__stamps()]

    def prices(self) -> HealthGroup:
        """The catalogue-price panel: the one job, measured as two rows."""
        rows = [
            self.__price_row(
                "series_priced",
                str(_("Series priced")),
                self.series_total,
                self.series_left,
                ngettext("%(count)s waiting", "%(count)s waiting", self.series_left),
            ),
            self.__price_row(
                "stamps_priced",
                str(_("Stamps priced")),
                self.stamp_total,
                self.stamps_left,
                _("%(count)s to type"),
            ),
        ]
        return HealthGroup(
            key="prices",
            title=_("Catalogue prices"),
            rows=rows,
        )

    def __series(self) -> HealthGroup:
        return HealthGroup(
            key="series",
            title=_("Series records"),
            total_text=self.__series_text(self.series_total),
            rows=[
                self.__row(self.cards[key], self.series_total)
                for key in SERIES_COLUMNS
            ],
        )

    def __stamps(self) -> HealthGroup:
        return HealthGroup(
            key="stamps",
            title=_("Stamp records"),
            total_text=self.__stamp_text(self.stamp_total),
            rows=[
                self.__row(self.cards[key], self.stamp_total)
                for key in STAMP_COLUMNS
            ],
        )

    def __row(self, card: QueueCard, total: int) -> HealthRow:
        """One record row: the column, its done share and the series behind a gap."""
        missing = card.count
        done = max(total - missing, 0)
        note = self.__done_of(done, total)
        if missing:
            gap = ngettext(
                "%(count)s missing", "%(count)s missing", missing
            ) % {"count": NumberText.of(missing)}
            if card.issues:
                gap += " " + ngettext(
                    "in %(count)s series", "in %(count)s series", card.issues
                ) % {"count": NumberText.of(card.issues)}
            note += f" · {gap}"
        else:
            note += f" · {_('nothing to do')}"
        return HealthRow(
            key=card.key,
            column=card.column,
            attention=card.attention,
            done=done,
            total=total,
            missing=missing,
            note=note,
        )

    def __price_row(
        self, key: str, column: str, total: int, left: int, left_note: str
    ) -> HealthRow:
        """One price row: the done share and what is still waiting."""
        done = max(total - left, 0)
        note = self.__done_of(done, total)
        if left:
            note += " · " + left_note % {"count": NumberText.of(left)}
        else:
            note += f" · {_('nothing to do')}"
        return HealthRow(
            key=key,
            column=column,
            attention="",
            done=done,
            total=total,
            missing=left,
            note=note,
        )

    @staticmethod
    def __done_of(done: int, total: int) -> str:
        """``7,855 of 9,496``, grouped by the active language."""
        return _("%(done)s of %(total)s") % {
            "done": NumberText.of(done),
            "total": NumberText.of(total),
        }

    @staticmethod
    def __series_text(total: int) -> str:
        return ngettext(
            "%(count)s series", "%(count)s series", total
        ) % {"count": NumberText.of(total)}

    @staticmethod
    def __stamp_text(total: int) -> str:
        return ngettext(
            "%(count)s stamp", "%(count)s stamps", total
        ) % {"count": NumberText.of(total)}
