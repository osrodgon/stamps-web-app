"""The Transfer stamps page (T4).

The screen is deliberately standalone: two series selectors, the Move/Copy
decision, a box of catalogue codes, and the preview T2 already knows how to build.
The page carries the URLs and the interface texts as JSON; ``transfer.js`` only
talks to the endpoints and paints the answer.
"""

from __future__ import annotations

from typing import Any, Optional

from django.urls import reverse
from django.utils.translation import get_language, gettext_lazy as _
from django.views.generic import TemplateView

from datadesk.mixins import DataDeskAccessMixin
from datadesk.service import issue_queryset
from datadesk.transfer import TransferSeries


class TransferPageView(DataDeskAccessMixin, TemplateView):
    """Renders the empty transfer page, optionally with one end pre-filled."""

    template_name = "datadesk/transfer.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        """Adds the two prefilled series and the JSON the script reads."""
        context = super().get_context_data(**kwargs)
        source = self.__series(self.request.GET.get("from"))
        target = self.__series(self.request.GET.get("to"))
        context["config"] = {
            "searchUrl": reverse("datadesk:series_search"),
            "stampsUrl": reverse("datadesk:transfer_stamps"),
            "applyUrl": reverse("datadesk:transfer_apply"),
            "activityUrl": reverse("datadesk:activity"),
            "workspaceUrl": reverse("datadesk:issue_workspace", args=[0]),
            "lang": get_language() or "en",
            "source": source.as_dict() if source else None,
            "target": target.as_dict() if target else None,
            "text": self.__text(),
        }
        return context

    @staticmethod
    def __series(value: Optional[str]) -> Optional[TransferSeries]:
        """Reads an optional series id from the address, ignoring a bad one."""
        try:
            pk = int(value or "")
        except (TypeError, ValueError):
            return None
        issue = issue_queryset().filter(pk=pk).first()
        return TransferSeries.of(issue) if issue else None

    @staticmethod
    def __text() -> dict[str, str]:
        """The interface strings the script needs, resolved for this language."""
        return {
            "searching": str(_("Searching…")),
            "noSeries": str(_("No series matches.")),
            "searchFailed": str(_("The series could not be searched.")),
            "chooseSeries": str(_("Choose the source and the target series.")),
            "chooseTarget": str(_("Choose the target series.")),
            "nothingSelected": str(_("Tick at least one stamp.")),
            "listFailed": str(_("The stamps could not be loaded.")),
            "applyFailed": str(_("The transfer could not be written.")),
            "found": str(_("Found")),
            "ignored": str(_("Ignored · target has it")),
            "ambiguous": str(_("%(count)s stamps share it")),
            "missing": str(_("Not found")),
            "choose": str(_("Choose…")),
            "pictureYes": str(_("Yes")),
            "pictureNo": str(_("No")),
            "stampOne": str(_("%(count)s stamp")),
            "stampMany": str(_("%(count)s stamps")),
            "noPicture": str(_("No picture in %(year)s")),
            "codesFound": str(_("%(located)s of %(codes)s codes found")),
            "codesFoundOne": str(_("1 of 1 code found")),
            "selected": str(_("%(count)s selected")),
            "ignoredCount": str(_("%(count)s ignored")),
            "items": str(
                _("%(count)s collection items in %(collections)s collections")
            ),
            "itemsOne": str(_("1 collection item in %(collections)s collections")),
            "itemsStay": str(
                _("%(count)s collection items stay with the originals")
            ),
            "itemsStayOne": str(_("1 collection item stays with the originals")),
            "pictures": str(_("%(count)s pictures now")),
            "picturesOne": str(_("1 picture now")),
            "nothingWritten": str(_("Nothing is written yet.")),
            "sourceKeeps": str(_("The source keeps %(count)s stamps.")),
            "sourceKeepsOne": str(_("The source keeps 1 stamp.")),
            "sourceEmpty": str(_("The source would be left with no stamps.")),
            "ignoredWarning": str(
                _("%(count)s codes are already in the target and will be ignored.")
            ),
            "ignoredWarningOne": str(
                _("1 code is already in the target and will be ignored.")
            ),
            "ambiguousWarning": str(
                _("%(count)s codes match more than one stamp; choose one.")
            ),
            "ambiguousWarningOne": str(
                _("1 code matches more than one stamp; choose one.")
            ),
            "missingWarning": str(_("%(count)s codes were not found.")),
            "missingWarningOne": str(_("1 code was not found.")),
            "noPictureWarning": str(
                _(
                    "No picture will show for %(codes)s in %(year)s — images are "
                    "files and DataDesk does not move them."
                )
            ),
            "moveButton": str(_("Move %(count)s stamps")),
            "moveButtonOne": str(_("Move 1 stamp")),
            "copyButton": str(_("Copy %(count)s stamps")),
            "copyButtonOne": str(_("Copy 1 stamp")),
            "movedOne": str(_("1 stamp moved.")),
            "movedMany": str(_("%(count)s stamps moved.")),
            "copiedOne": str(_("1 stamp copied.")),
            "copiedMany": str(_("%(count)s stamps copied.")),
            "nothing": str(_("Nothing to transfer.")),
            "resultIgnored": str(_("%(count)s ignored.")),
            "sourceLink": str(_("Open the source series")),
            "targetLink": str(_("Open the target series")),
            "activityLink": str(_("See the activity log")),
            "working": str(_("Working…")),
        }
