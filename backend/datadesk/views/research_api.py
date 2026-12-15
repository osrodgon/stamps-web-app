"""The batch: one query in, one series written with the defaults, per request.

The browser walks a list of names, one request each, so the 25 s budget of the
pipeline covers one series rather than a batch, the page can say where it is and a
`Stop` leaves what is already done. What gets written is `Proposal.ticks()` — the
same rows the panel ticks by itself: only fields the series has empty and only
stamps it already has. A name that is not in the database, one with two candidates,
or a series with nothing left to fill is **skipped and said**, never created and
never overwritten.
"""

from typing import Any, Dict, List
import re

from django.http import HttpRequest, JsonResponse
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from common.log.logger import Logger
from datadesk.research import (
    LookupResolver,
    Proposal,
    SeriesCode,
    SeriesEmissions,
    SeriesMatch,
)
from datadesk.search import IssueSearch
from datadesk.service import Issue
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
        # first title that happens to contain those digits. A stamp's name is
        # resolved to its series before the pipeline is asked (2026-12-04).
        research = SeriesResearch()
        code = query if query.isdigit() else ""
        target = None
        if not code:
            # Research comes first: the line is asked as typed. The series holding
            # a stamp with that name is only the fallback when the store has
            # nothing for it (2026-12-15).
            target = IssueSearch.series_for(query)
            duplicates = self.__same_name(query)
            if len(duplicates) > 1:
                # One line is one series: a title and year that name two must not
                # pick the first and leave the other unspoken (2026-12-14).
                labels = "; ".join(
                    self.__candidate_label(issue) for issue in duplicates
                )
                reason = _("More than one series could be the one: %(series)s.") % {
                    "series": labels
                }
                return written(
                    str(reason),
                    {
                        "status": "skipped",
                        "label": str(_("Two candidates")),
                        "reason": str(reason),
                        "codes": [SeriesCode.of(issue) for issue in duplicates],
                        "series": "",
                        "url": "",
                    },
                )

            # A store title can hold two emissions — and two series in the
            # catalogue. The catalogue is asked without the model, and the browser
            # then researches each emission by its own code (2026-12-14).
            name, year = self.__split_year(query)
            emissions = research.emissions(name, str(year or ""))
            if not emissions and target is not None and target.name != name:
                name, year = self.__split_year(target.name)
                emissions = research.emissions(name, str(year or ""))
            if not isinstance(emissions, list):
                emissions = []
            # Two dates under one title are two series only if the database says
            # so: Navidad 1986 went out on two days and is one series.
            emissions = SeriesEmissions.collapse(emissions)
            if len(emissions) > 1:
                return written(
                    str(_("More than one series")),
                    {
                        "status": "expand",
                        "label": str(_("More than one series")),
                        "reason": "; ".join(
                            f"{row['code']} ({row['date']})" for row in emissions
                        ),
                        "candidates": emissions,
                        "codes": [row["code"] for row in emissions],
                        "series": "",
                        "url": "",
                    },
                )
        attempts = [query] if code else [query] + (
            [target.name] if target is not None else []
        )
        answer: Any = None
        for index, asked in enumerate(attempts):
            try:
                answer = research.research("" if code else asked, "", code)
                if not code:
                    query = asked
                break
            except SourceNotFound as error:
                if index + 1 < len(attempts):
                    continue
                return self.__skipped(_("Not in the catalogue"), str(error))
            except SourceError as error:
                self.log.warning(f"Batch research failed for {query}: {error}")
                return self.__failed(
                    _("The sources could not be reached"), str(error)
                )
            except Exception as error:  # noqa: BLE001 — the pipeline raises its own errors
                self.log.error(f"Batch research failed for {query}: {error}")
                return self.__failed(
                    _("The research could not be completed"),
                    _("The model answer could not be used."),
                )

        match = SeriesMatch(answer, allow_name=not code, code=code)
        candidates = match.candidates()
        if not candidates:
            # The catalogue did identify a series, so its codes are known even
            # though we hold nothing: a range walk can skip them instead of asking
            # for each one again.
            return self.__skipped(
                _("Not in the database"),
                _("No series matches that name."),
                codes=self.__codes(answer),
            )
        if len(candidates) > 1:
            labels = "; ".join(
                self.__candidate_label(issue) for issue in candidates
            )
            return self.__skipped(
                _("Two candidates"),
                _("More than one series could be the one: %(series)s.")
                % {"series": labels},
                codes=self.__codes(answer),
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
                self.__codes(answer, issue),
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
                "codes": self.__codes(answer, issue),
                "url": reverse("datadesk:issue_workspace", args=[issue.pk]),
                "applied": result.applied,
                "rejected": len(result.rejected),
            },
            commit_id=result.commit_id,
        )

    @staticmethod
    def __candidate_label(issue) -> str:
        """`Name (year) [code]`: what tells two same-name series apart in a line."""
        code = SeriesCode.of(issue)
        year = issue.year.year if issue.year_id else ""
        label = f"{issue.name} ({year})"
        return f"{label} [{code}]" if code else label

    @classmethod
    def __same_name(cls, query: str) -> List[Any]:
        """The series in the database a line names, with its trailing year.

        One line is one series: two with the same name and year must be named and
        skipped, not silently reduced to the first (2026-12-14).
        """
        name, year = cls.__split_year(query)
        found = Issue.objects.filter(name__iexact=name)
        if year is not None:
            found = found.filter(year__year=year)
        return list(found.order_by("pk")[:10])

    @staticmethod
    def __split_year(query: str) -> tuple:
        """`uniformes militares 1975` → its name and the year it ends with."""
        match = re.search(r"\b(1[89]\d{2}|20\d{2})\b\s*$", query)
        if match is None:
            return query.strip(), None
        name = query[: match.start()].strip(" ,.-")
        return (name or query.strip()), int(match.group(1))

    @staticmethod
    def __codes(answer: Dict[str, Any], issue=None) -> List[str]:
        """The Fesofi codes the series carries, ours first.

        A range walk marks them covered with one answer: that is what turns 60 codes
        into as many requests as series. The stamps we already hold are the
        authoritative list — the model copies codes and can leave one out — so they
        are asked first and the answer only adds what we do not have.
        """
        codes: List[str] = []
        if issue is not None:
            for code in issue.stamps.values_list("fesofi_code", flat=True):
                text = str(code or "").strip()
                if text and text not in codes:
                    codes.append(text)
        for stamp in answer.get("stamps") or []:
            code = str(stamp.get("fesofi_code") or "").strip()
            if code and code not in codes:
                codes.append(code)
        return codes

    def __skipped(self, label: Any, reason: Any, issue=None, codes=None) -> JsonResponse:
        """A line that was looked at and left alone, which is not a failure."""
        return written(
            str(reason),
            {
                "status": "skipped",
                "label": str(label),
                "reason": str(reason),
                "codes": codes or [],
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
