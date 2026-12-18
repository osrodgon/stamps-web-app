"""The research screen: ask the AI API about a series and apply what holds.

The pipeline (R1) is called in process, so the screen needs no HTTP client and no
master key; the writing goes through the same `apply_changes()` the rest of DataDesk
uses, so the audit trail, the activity screen and the revert are the same ones.

A research takes seconds and costs model calls, so it runs on the form post and the
page renders the answer — no polling, no JSON endpoint to keep in step. The answer
is kept in the session between the proposal and the apply, because the apply must
not pay for the research twice.
"""

import json
from typing import Any, Dict, List, Optional

from django.http import HttpRequest, HttpResponse
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.views.generic import TemplateView

from common.log.logger import Logger
from datadesk.mixins import DataDeskAccessMixin
from datadesk.research import (
    CodeRange,
    Creation,
    LookupResolver,
    Proposal,
    RelatedSeriesOffers,
    SeriesCode,
    SeriesEmissions,
    SeriesMatch,
)
from datadesk.search import IssueSearch
from datadesk.service import Issue
from datadesk.write import WriteError, apply_changes, create_series
from ai_api.services.research import SeriesResearch
from ai_api.sources.errors import SourceError, SourceNotFound

SESSION_KEY = "datadesk.research"


class ResearchView(DataDeskAccessMixin, Logger, TemplateView):
    """One screen, three states: the question, the proposal and the result."""

    template_name = "datadesk/research.html"

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        """Renders the question."""
        return self.render_to_response({"stage": "ask"})

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        """Researches a series, or applies the ticks of the proposal on screen."""
        action = request.POST.get("action")
        if action == "apply":
            return self.__apply(request)
        if action == "create":
            return self.__create(request)
        if action == "range":
            return self.__range(request)
        return self.__research(request)

    # ------------------------------------------------------------------
    # Research
    # ------------------------------------------------------------------

    def __research(self, request: HttpRequest) -> HttpResponse:
        """Calls the pipeline and renders what it answered."""
        name = (request.POST.get("name") or "").strip()
        date = (request.POST.get("date") or "").strip()
        code = (request.POST.get("code") or "").strip()
        if not name and not code:
            return self.render_to_response(
                {"stage": "ask", "error": _("Write the name of a series.")}
            )

        # Research comes first: the text typed is asked as it is. A stamp's name
        # is how a series is remembered when its title is not in the store, so
        # the series holding that stamp is only tried as a fallback (2026-12-15).
        target = IssueSearch.series_for(name)

        # A title the store has as more than one series (two emissions, or two
        # tied titles of one year) is said before spending a model call: the
        # emissions card offers each by its Fesofi code (2026-12-15).
        emissions = self.__emissions(code, name, date)
        if len(emissions) > 1:
            return self.render_to_response(
                {
                    "stage": "proposal",
                    "name": name,
                    "date": date,
                    "code": code,
                    "emissions": emissions,
                    "emissions_only": True,
                }
            )

        asked = name
        try:
            try:
                answer = SeriesResearch().research(name, date, code)
            except SourceNotFound:
                if target is None:
                    raise
                asked = target.name
                answer = SeriesResearch().research(target.name, date, code)
        except SourceNotFound as error:
            return self.render_to_response(
                {
                    "stage": "ask",
                    "name": name,
                    "date": date,
                    "code": code,
                    "error": str(error),
                }
            )
        except SourceError as error:
            self.log.warning(f"Research failed for {name}: {error}")
            return self.render_to_response(
                {
                    "stage": "ask",
                    "name": name,
                    "date": date,
                    "code": code,
                    "error": str(error),
                }
            )
        except ValueError as error:
            # The model wrote nothing usable or the page held no catalogue data:
            # say which instead of the generic "could not be completed".
            self.log.warning(f"Research failed for {name}: {error}")
            return self.render_to_response(
                {
                    "stage": "ask",
                    "name": name,
                    "date": date,
                    "code": code,
                    "error": str(error),
                }
            )
        except Exception as error:  # noqa: BLE001 — the pipeline raises its own errors
            self.log.error(f"Research failed for {name}: {error}")
            return self.render_to_response(
                {
                    "stage": "ask",
                    "name": name,
                    "date": date,
                    "error": _("The research could not be completed. Try again."),
                }
            )

        match = SeriesMatch(answer, allow_name=not code, code=code)
        candidates: List[Issue] = match.candidates()
        context: Dict[str, Any] = {
            "stage": "proposal",
            "name": name,
            "date": date,
            "answer": answer,
            "candidates": candidates,
            "candidate_rows": self.__candidate_rows(candidates),
            "emissions": (
                emissions
                if asked == name
                else self.__emissions(code, asked, date)
            ),
            "reason": match.reason(),
            "sources": Proposal(answer, candidates[0]).sources()
            if candidates
            else [],
            "gaps": Proposal(answer, candidates[0]).gaps() if candidates else [],
        }

        if not candidates:
            creation = Creation(answer, self.__resolve)
            context["creation"] = creation
            context["facts"] = creation.facts()
            context["stamps"] = creation.stamps()
            context["covers"] = creation.covers()
            context["proofs"] = creation.proofs()
            context["count"] = (
                len(creation.facts())
                + len(creation.stamps())
                + len([row for row in creation.covers() if row["ticked"]])
                + len([row for row in creation.proofs() if row["ticked"]])
            )
            request.session[SESSION_KEY] = json.dumps(answer, default=str)
            return self.render_to_response(context)

        if len(candidates) == 1:
            proposal = Proposal(answer, candidates[0], self.__resolve)
            context["issue"] = candidates[0]
            context["proposal"] = proposal
            context["facts"] = proposal.facts()
            context["stamps"] = proposal.stamps()
            context["covers"] = proposal.covers()
            context["proofs"] = proposal.proofs()
            context["count"] = proposal.count(*proposal.ticks())
            request.session[SESSION_KEY] = json.dumps(answer, default=str)

        return self.render_to_response(context)

    # ------------------------------------------------------------------
    # Apply
    # ------------------------------------------------------------------

    def __apply(self, request: HttpRequest) -> HttpResponse:
        """Writes the ticked rows of the proposal, one commit."""
        answer = self.__answer_from_session(request)
        issue = Issue.objects.filter(pk=self.__int(request.POST.get("issue"))).first()
        if answer is None or issue is None:
            return self.render_to_response(
                {
                    "stage": "ask",
                    "error": _("The proposal is gone. Research the series again."),
                }
            )

        proposal = Proposal(answer, issue, self.__resolve)
        facts = set(request.POST.getlist("fact"))
        stamps = {self.__int(value) for value in request.POST.getlist("stamp")}
        stamps.discard(None)
        new_stamps = {self.__int(value) for value in request.POST.getlist("new_stamp")}
        new_stamps.discard(None)
        changes = proposal.changes(facts, stamps, new_stamps)

        # The ticked covers are one series of their own, not a change to this one:
        # they are created after the write, in their own commit.
        covers = proposal.cover_offers()
        wanted_covers = request.POST.getlist("cover")
        proofs = proposal.proof_offers()
        wanted_proofs = request.POST.getlist("proof")

        if (
            not changes
            and covers.payload(wanted_covers) is None
            and proofs.payload(wanted_proofs) is None
        ):
            return self.__researched(
                request, issue, _("Nothing was ticked, so nothing was written.")
            )

        try:
            result = apply_changes(changes, request.user) if changes else None
            created_covers = self.__create_offers(
                covers, wanted_covers, request.user
            )
            created_proofs = self.__create_offers(
                proofs, wanted_proofs, request.user
            )
        except WriteError as error:
            return self.__researched(request, issue, str(error))

        context = self.__researched_context(issue)
        context.update(
            {
                "stage": "result",
                "issue": issue,
                "applied": result.applied if result else 0,
                "rejected": result.rejected if result else [],
                "commit_id": result.commit_id if result else "",
                "changes": changes,
                "covers": created_covers,
                "proofs": created_proofs,
                "refused": bool(result and result.rejected),
            }
        )
        return self.render_to_response(context)

    def __create_offers(
        self,
        offers: RelatedSeriesOffers,
        codes: List[str],
        user: Any,
    ) -> List[Issue]:
        """Creates the ticked covers or proofs as one audited series of their own."""
        payload = offers.payload(codes)
        if payload is None:
            return []
        return [create_series(payload, user).issue]

    # ------------------------------------------------------------------
    # Range
    # ------------------------------------------------------------------

    def __range(self, request: HttpRequest) -> HttpResponse:
        """Checks a range of Fesofi codes and hands the walk the list (R6).

        The walk itself is the browser's, one request per code not yet covered; the
        list is built here so the padding, the width and the cap live in one place
        and can be tested without a screen.
        """
        codes = CodeRange(request.POST.get("from"), request.POST.get("to"))
        error = codes.error()
        if error is not None:
            return self.render_to_response(
                {
                    "stage": "ask",
                    "range_error": error,
                    "range_from": codes.start,
                    "range_to": codes.end,
                }
            )

        return self.render_to_response(
            {
                "stage": "ask",
                "range_from": codes.start,
                "range_to": codes.end,
                "range_codes": codes.values(),
            }
        )

    # ------------------------------------------------------------------
    # Create
    # ------------------------------------------------------------------

    def __create(self, request: HttpRequest) -> HttpResponse:
        """Writes the series and its stamps, in one transaction (R3)."""
        answer = self.__answer_from_session(request)
        if answer is None:
            return self.render_to_response(
                {
                    "stage": "ask",
                    "error": _("The proposal is gone. Research the series again."),
                }
            )

        creation = Creation.from_post(answer, request.POST, self.__resolve)
        facts = set(request.POST.getlist("fact"))
        stamps = {self.__int(value) for value in request.POST.getlist("stamp")}
        stamps.discard(None)

        context = {
            "stage": "proposal",
            "answer": answer,
            "creation": creation,
            "facts": creation.facts(),
            "stamps": creation.stamps(),
            "covers": creation.covers(),
            "proofs": creation.proofs(),
            "count": len(facts) + len(stamps),
        }

        errors = creation.errors()
        if errors:
            context["error"] = errors[0]
            return self.render_to_response(context)

        payload = creation.payload(facts, stamps)

        if creation.missing():
            context["error"] = creation.missing()
            return self.render_to_response(context)

        duplicate = creation.duplicate()
        if duplicate is not None:
            context["error"] = _("That series already exists.")
            context["duplicate_url"] = reverse(
                "datadesk:issue_workspace", args=[duplicate.pk]
            )
            context["duplicate"] = duplicate
            return self.render_to_response(context)

        covers = creation.cover_offers()
        wanted_covers = request.POST.getlist("cover")
        proofs = creation.proof_offers()
        wanted_proofs = request.POST.getlist("proof")
        if (
            not payload["stamps"]
            and not facts
            and covers.payload(wanted_covers) is None
            and proofs.payload(wanted_proofs) is None
        ):
            context["error"] = _("Nothing was ticked, so nothing was written.")
            return self.render_to_response(context)

        try:
            created = create_series(payload, request.user)
            created_covers = self.__create_offers(
                covers, wanted_covers, request.user
            )
            created_proofs = self.__create_offers(
                proofs, wanted_proofs, request.user
            )
        except WriteError as error:
            context["error"] = str(error)
            return self.render_to_response(context)

        return self.render_to_response(
            {
                "stage": "result",
                "created": True,
                "issue": created.issue,
                "created_count": len(created.stamps),
                "covers": created_covers,
                "proofs": created_proofs,
                "series_url": reverse(
                    "datadesk:issue_workspace", args=[created.issue.pk]
                ),
                "activity_url": reverse("datadesk:activity"),
            }
        )

    # ------------------------------------------------------------------
    # Pieces
    # ------------------------------------------------------------------

    def __answer_from_session(self, request: HttpRequest) -> Optional[Dict[str, Any]]:
        """The answer kept between the proposal and the apply, if it is still there."""
        raw = request.session.get(SESSION_KEY)
        if not raw:
            return None
        try:
            return json.loads(raw)
        except (TypeError, ValueError):
            return None

    def __resolve(self, key: str, name: str) -> int:
        """Turns a name from the sources into the id of a reference row."""
        return LookupResolver(self.request.user)(key, name)

    def __emissions(self, code: str, name: str, date: str) -> List[dict]:
        """The title's emissions, when the sources hold more than one.

        The store labels two series with one title (Uniformes militares 1975); the
        panel says so and offers a code button for each (2026-12-14). A code
        search already identifies one, so nothing is added then.
        """
        if code or not name:
            return []
        try:
            found = SeriesResearch().emissions(name, date)
        except SourceError:
            return []
        if not isinstance(found, list):
            return []
        found = SeriesEmissions.collapse(found)
        return found if len(found) > 1 else []

    def __candidate_rows(self, candidates: List[Issue]) -> List[dict]:
        """The series a research could be, with what tells them apart.

        Two series of one year can share a name; the date and the first catalogue
        code are what the panel shows so a person can pick one, and the code is
        what the "Research this one" form sends back (2026-12-14).
        """
        return [
            {
                "issue": issue,
                "code": SeriesCode.of(issue),
                "count": issue.stamps.count(),
            }
            for issue in candidates
        ]

    def __researched(
        self, request: HttpRequest, issue: Issue, error: Any
    ) -> HttpResponse:
        """The proposal again, with something said on top."""
        answer = self.__answer_from_session(request) or {}
        proposal = Proposal(answer, issue, self.__resolve)
        context = {
            "stage": "proposal",
            "issue": issue,
            "proposal": proposal,
            "facts": proposal.facts(),
            "stamps": proposal.stamps(),
            "covers": proposal.covers(),
            "proofs": proposal.proofs(),
            "sources": proposal.sources(),
            "gaps": proposal.gaps(),
            "candidates": [issue],
            "reason": SeriesMatch(answer).reason() or "code",
            "count": proposal.count(*proposal.ticks()),
            "error": error,
        }
        return self.render_to_response(context)

    def __researched_context(self, issue: Issue) -> Dict[str, Any]:
        """What the result page needs about the series it wrote to."""
        return {
            "series_url": reverse("datadesk:issue_workspace", args=[issue.pk]),
            "activity_url": reverse("datadesk:activity"),
        }

    @staticmethod
    def __int(value: Any) -> Optional[int]:
        """An integer from the form, or None when it is not one."""
        try:
            return int(value)
        except (TypeError, ValueError):
            return None
