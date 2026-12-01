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
from django.utils.translation import get_language, gettext_lazy as _
from django.views.generic import TemplateView

from datadesk.mixins import DataDeskAccessMixin
from datadesk.prices import PriceQueue, PriceTotals
from datadesk.service import Issue, serialize_stamp, stamp_queryset
from datadesk.texts import date_text


class PricesView(DataDeskAccessMixin, TemplateView):
    """Renders one series to type its catalogue prices into.

    ``/datadesk/prices/`` sends the browser to the first pending series, so the
    address bar always names the series on screen and a reload lands on the same
    one. ``?all=1`` walks every series instead of the pending ones, which is how
    an already written price is corrected.

    Attributes:
        template_name: The template rendered.
    """

    template_name = "datadesk/prices.html"

    def get(
        self, request: HttpRequest, pk: Optional[int] = None, *args: Any, **kwargs: Any
    ) -> HttpResponse:
        """Redirects to the first pending series, or renders it when it is named."""
        self.everything = request.GET.get("all") == "1"
        self.queue = PriceQueue(everything=self.everything)

        if pk is None:
            first = self.queue.first()
            if first is None:
                return self.render_to_response(self.empty_context())
            return HttpResponseRedirect(self.__url(first.pk))

        return self.render_to_response(self.series_context(pk))

    def series_context(self, pk: int) -> dict[str, Any]:
        """What the screen shows for one series."""
        issue = Issue.objects.filter(pk=pk).first()
        if issue is None:
            return self.empty_context()

        stamps = list(stamp_queryset(issue.pk))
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

    def empty_context(self) -> dict[str, Any]:
        """The page with nothing to type: the queue is done, or the id is gone."""
        return {
            "issue": None,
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
            "previous_url": (
                self.__url(place["previous"]) if place["previous"] else None
            ),
            "next_url": self.__url(place["next"]) if place["next"] else None,
        }

    def __counts(self) -> dict[str, Any]:
        """How much is left, for the card that keeps the session honest."""
        pending = PriceQueue()
        series = pending.series_count()
        total = PriceQueue(everything=True).series_count()
        return {
            "series": series,
            "stamps": pending.stamp_count(),
            "total_series": total,
            "progress": round(100 * (total - series) / total) if total else 100,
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

    @staticmethod
    def __url(pk: int) -> str:
        """The screen's own URL for one series."""
        return reverse("datadesk:prices", args=[pk])


def _amount(value: Any) -> str:
    """Returns a decimal as the string a box shows, or ``""`` when unset."""
    return "" if value is None else str(value)
