"""The DataDesk dashboard: how complete the catalogue is, and where to type next.

The page no longer draws six cards of what is missing. It measures the catalogue
— one bar and one percentage per column — and keeps the catalogue prices as the
one job with its own block. Both readings come from counters the workbench
already asks for, so the dashboard and the filtered grid cannot disagree.
"""

from typing import Any

from django.views.generic import TemplateView

from datadesk.health import CatalogueHealth
from datadesk.mixins import DataDeskAccessMixin
from datadesk.prices import PriceQueue
from datadesk.service import dashboard_queues
from datadesk.texts import NumberText
from issues_api.models import Issue
from stamps_api.models import Stamp


class DashboardView(DataDeskAccessMixin, TemplateView):
    """Renders the landing page of DataDesk for staff users.

    Attributes:
        template_name (str): Template rendered by the view.
    """

    template_name = "datadesk/dashboard.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        """Adds the catalogue totals and the three measured groups.

        The queue counters are the same ones the workbench filters by; the two
        totals and the two price counters are the queries the page already made
        for its v2 cards. Nothing here scans a table to draw a bar.
        """
        context = super().get_context_data(**kwargs)

        cards = dashboard_queues()
        series_total = Issue.objects.count()
        stamp_total = Stamp.objects.count()
        queue = PriceQueue()
        series_left = queue.series_count()
        stamps_left = queue.stamp_count()

        health = CatalogueHealth(
            cards=cards,
            series_total=series_total,
            stamp_total=stamp_total,
            series_left=series_left,
            stamps_left=stamps_left,
        )

        context.update(
            totals={
                "issues": NumberText.of(series_total),
                "stamps": NumberText.of(stamp_total),
            },
            health=health.groups(),
            prices=health.prices(),
        )
        return context
