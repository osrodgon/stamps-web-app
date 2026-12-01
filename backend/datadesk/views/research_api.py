"""The batch: one query in, one series written with the defaults, per request.

The browser walks a list of names, one request each, so the 25 s budget of the
pipeline covers one series rather than a batch, the page can say where it is and a
`Stop` leaves what is already done. What gets written is `Proposal.ticks()` — the
same rows the panel ticks by itself: only fields the series has empty and only
stamps it already has. A name that is not in the database, one with two candidates,
or a series with nothing left to fill is **skipped and said**, never created and
never overwritten.
"""

from typing import Any, Dict

from django.http import HttpRequest, JsonResponse
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from common.log.logger import Logger
from datadesk.research import LookupResolver, Proposal, SeriesMatch
from datadesk.views.envelope import JsonPostView, WriteError, written
from datadesk.write import apply_changes
from ai_api.services.research import SeriesResearch
from ai_api.sources.errors import SourceError, SourceNotFound


class ResearchOneJsonView(JsonPostView, Logger):
    """Researches one name and applies the defaults; one series, one commit."""

    def handle(
        self, payload: Dict[str, Any], request: HttpRequest, *args: Any, **kwargs: Any
    ) -> JsonResponse:
        """Answers `status` (`updated` / `skipped` / `failed`), `label` and `reason`."""
        query = str(payload.get("query") or "").strip()
        if not query:
            raise WriteError(
                str(_("Write the name of a series.")),
                errors={"query": [str(_("This field is required."))]},
            )

        # A line of digits is a code: a name search for "4604" would match the
        # first title that happens to contain those digits.
        code = query if query.isdigit() else ""
        try:
            answer = SeriesResearch().research("" if code else query, "", code)
        except SourceNotFound as error:
            return self.__skipped(_("Not in the catalogue"), str(error))
        except SourceError as error:
            self.log.warning(f"Batch research failed for {query}: {error}")
            return self.__failed(_("The sources could not be reached"), str(error))
        except Exception as error:  # noqa: BLE001 — the pipeline raises its own errors
            self.log.error(f"Batch research failed for {query}: {error}")
            return self.__failed(
                _("The research could not be completed"),
                _("The model answer could not be used."),
            )

        match = SeriesMatch(answer)
        candidates = match.candidates()
        if not candidates:
            return self.__skipped(
                _("Not in the database"), _("No series matches that name.")
            )
        if len(candidates) > 1:
            return self.__skipped(
                _("Two candidates"),
                _("More than one series could be the one; research it on its own."),
            )

        issue = candidates[0]
        proposal = Proposal(answer, issue, LookupResolver(request.user))
        facts, stamps = proposal.ticks()
        changes = proposal.changes(facts, stamps)
        if not changes:
            return self.__skipped(
                _("Nothing to write"),
                _("Every field it could fill already has a value."),
                issue,
            )

        try:
            result = apply_changes(changes, request.user)
        except WriteError as error:
            return self.__failed(_("Refused"), str(error), issue)

        return written(
            str(_("Applied.")),
            {
                "status": "updated",
                "label": str(_("Updated")),
                "reason": "",
                "series": issue.name,
                "url": reverse("datadesk:issue_workspace", args=[issue.pk]),
                "applied": result.applied,
                "rejected": len(result.rejected),
            },
            commit_id=result.commit_id,
        )

    def __skipped(self, label: Any, reason: Any, issue=None) -> JsonResponse:
        """A line that was looked at and left alone, which is not a failure."""
        return written(
            str(reason),
            {
                "status": "skipped",
                "label": str(label),
                "reason": str(reason),
                "series": issue.name if issue else "",
                "url": (
                    reverse("datadesk:issue_workspace", args=[issue.pk])
                    if issue
                    else ""
                ),
            },
        )

    def __failed(self, label: Any, reason: Any, issue=None) -> JsonResponse:
        """A line that could not be done: the loop goes on, the row says why."""
        return written(
            str(reason),
            {
                "status": "failed",
                "label": str(label),
                "reason": str(reason),
                "series": issue.name if issue else "",
                "url": (
                    reverse("datadesk:issue_workspace", args=[issue.pk])
                    if issue
                    else ""
                ),
            },
            success=False,
        )
