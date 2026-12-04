"""The catalogue-price entry screen: one series, four numbers per stamp.

The screen exists because the catalogue is a book. The workspace can already
write ``market_value_*``, but it buries those cells among fifteen columns and a
change set: fine to correct one value, useless to type four thousand. Here the
page is the series, the series' own two prices, and one row per stamp — and it
walks to the next pending series when it is saved.

Writing goes through the existing ``POST /datadesk/apply``: the audit trail, the
activity screen and the revert are the same ones, and a refused value leaves the
rest of the series untouched.
"""

from typing import Any, Optional

from django.conf import settings
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.urls import reverse
from django.utils.translation import get_language, gettext_lazy as _, ngettext
from django.views.generic import TemplateView

from datadesk.mixins import DataDeskAccessMixin
from datadesk.prices import PriceQueue, PriceTotals
from datadesk.service import Issue, serialize_stamp, stamps_in_catalogue_order
from datadesk.texts import NumberText, date_text


class PricesView(DataDeskAccessMixin, TemplateView):
    """Renders one series to type its catalogue prices into.

    ``/datadesk/prices/`` sends the browser to the first pending series, so the
    address bar always names the series on screen and a reload lands on the same
    one. ``?all=1`` walks every series instead of the pending ones, which is how
    an already written price is corrected. ``?year=1998`` and ``?q=…`` choose
    where the session starts without narrowing the queue: the counter and the
    arrows keep counting all of it.

    Attributes:
        template_name: The template rendered.
    """

    template_name = "datadesk/prices.html"

    def get(
        self, request: HttpRequest, pk: Optional[int] = None, *args: Any, **kwargs: Any
    ) -> HttpResponse:
        """Redirects to the chosen start, or renders the series it names."""
        self.everything = request.GET.get("all") == "1"
        self.queue = PriceQueue(everything=self.everything)
        self.query = request.GET.get("q", "").strip()

        if pk is not None:
            return self.render_to_response(self.series_context(pk))

        if self.query:
            matches = self.queue.search(self.query)
            if len(matches) == 1:
                return HttpResponseRedirect(self.__url(matches[0].pk))
            return self.render_to_response(self.matches_context(matches))

        year = self.__year(request)
        if year is not None:
            first = self.queue.first_from(year)
            if first is None:
                return self.render_to_response(self.empty_context(year=year))
            return HttpResponseRedirect(self.__url(first.pk))

        first = self.queue.first()
        if first is None:
            return self.render_to_response(self.empty_context())
        return HttpResponseRedirect(self.__url(first.pk))

    def series_context(self, pk: int) -> dict[str, Any]:
        """What the screen shows for one series."""
        issue = Issue.objects.filter(pk=pk).first()
        if issue is None:
            return self.empty_context()

        stamps = stamps_in_catalogue_order(issue.pk)
        return {
            "issue": issue,
            "date_text": date_text(issue.date) if issue.date else "",
            "series_prices": {
                "mnh": _amount(issue.market_value_mnh),
                "used": _amount(issue.market_value_used),
            },
            "totals": PriceTotals(stamps, issue).as_dict(),
            "stamps": self.__stamps(stamps, issue),
            "navigation": self.__navigation(issue),
            "queue": self.__counts(),
            "everything": self.everything,
            "config": self.__config(issue),
        }

    def empty_context(self, year: Optional[int] = None) -> dict[str, Any]:
        """The page with nothing to type: the queue is done, or the id is gone."""
        return {
            "issue": None,
            "queue": self.__counts(),
            "everything": self.everything,
            "from_year": year,
        }

    def matches_context(self, matches: list[Issue]) -> dict[str, Any]:
        """The chooser a search answers with: the matches, or the empty sentence."""
        return {
            "issue": None,
            "matches": matches,
            "query": self.query,
            "queue": self.__counts(),
            "everything": self.everything,
        }

    def __stamps(self, stamps: list, issue: Issue) -> list[dict[str, Any]]:
        """The stamps of the series, each with its two boxes and its picture."""
        rows = []
        for stamp in stamps:
            row = serialize_stamp(stamp, issue)
            row["image_url"] = (
                reverse("datadesk:stamp_image", args=[row["id"]])
                if row["has_image"]
                else None
            )
            rows.append(row)
        return rows

    def __navigation(self, issue: Issue) -> dict[str, Any]:
        """Where the series sits, with the two neighbours already turned into URLs."""
        place = self.queue.position(issue)
        return {
            **place,
            "position_text": NumberText.of(place["position"]),
            "total_text": NumberText.of(place["total"]),
            "previous_url": (
                self.__url(place["previous"]) if place["previous"] else None
            ),
            "next_url": self.__url(place["next"]) if place["next"] else None,
        }

    def __counts(self) -> dict[str, Any]:
        """How much is left, and the years a session can start from."""
        pending = PriceQueue()
        series = pending.series_count()
        total = PriceQueue(everything=True).series_count()
        stamps = pending.stamp_count()
        return {
            "series": series,
            "series_text": NumberText.of(series),
            "stamps": stamps,
            "stamps_note": ngettext(
                "%(count)s stamp to type", "%(count)s stamps to type", stamps
            )
            % {"count": NumberText.of(stamps)},
            "total_series": total,
            "total_note": _("of %(done)s series") % {"done": NumberText.of(total)},
            "progress": round(100 * (total - series) / total) if total else 100,
            "years": [
                {"year": option.year, "series": option.series}
                for option in self.queue.years()
            ],
        }

    def __config(self, issue: Issue) -> dict[str, Any]:
        """What the script needs: where to write, what to say, and the baseline.

        Titles and messages are resolved here so ``prices.js`` holds no interface
        text, the rule the workbench and the workspace already follow.
        """
        return {
            "issue": {
                "id": issue.pk,
                "updated_at": issue.updated_at.isoformat()
                if issue.updated_at
                else None,
            },
            "applyUrl": reverse("datadesk:apply"),
            "lang": get_language() or "en",
            "backUrl": reverse("datadesk:issues"),
            "edition": str(getattr(settings, "DATADESK_CATALOGUE_EDITION", "") or ""),
            "text": {
                "saved": str(_("Prices saved.")),
                "refused": str(
                    _("Some prices were refused. What is not marked was saved.")
                ),
                "nothing": str(_("There is nothing to save.")),
                "failed": str(_("The prices could not be saved.")),
                "invalid": str(_("That is not a price.")),
                "sumOfStamps": str(_("Sum of the stamps.")),
                "useSum": str(_("Use the sum (%(value)s)")),
                # Both forms travel: the count is only known in the browser, as
                # the table is typed. Picking one here would say "1 stamps".
                "missingOne": str(_("%(count)s stamp without a price")),
                "missingMany": str(_("%(count)s stamps without a price")),
                "dirty": str(_("There are prices typed but not saved on this series.")),
            },
        }

    def __url(self, pk: int) -> str:
        """The screen's own URL for one series, keeping the mode it was opened in.

        ``?all=1`` used to be lost on the first redirect, so "every series" was a
        button that opened the pending queue. The mode now travels with every
        arrow and with the save that follows.
        """
        url = reverse("datadesk:prices", args=[pk])
        return f"{url}?all=1" if self.everything else url

    @staticmethod
    def __year(request: HttpRequest) -> Optional[int]:
        """The year in the address, or None when it is absent or not a number."""
        raw = request.GET.get("year", "").strip()
        if not raw:
            return None
        try:
            return int(raw)
        except ValueError:
            return None


def _amount(value: Any) -> str:
    """Returns a decimal as the string a box shows, or ``""`` when unset."""
    return "" if value is None else str(value)
