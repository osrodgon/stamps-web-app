"""Researching a series: identity, facts, prices, valuation and gaps.

This is the pipeline behind `POST /api/v1/issues/extraction/`, taken out of the
view so two callers can use the same implementation: the API, and the screen that
maintains the catalogue (DataDesk). It is called with two strings — no request, no
HTTP, no master key — and it returns the answer the response serializer already
speaks.

What stays in the view: validating the payload, the `@extend_schema`, and turning
the errors below into status codes. Everything else — which sources are asked, in
what order, how a price becomes a value, and what is left unsaid — lives here, so
there is one pipeline and not two that drift.

The model is not a source. It writes the text and normalises what the sources say;
`check_support()` then drops any code, date, number or print run the sources do not
carry, and `gaps` lists what nobody could back.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from django.conf import settings
from django.utils import timezone

from ai_api.api.serializers.series_extraction_response_serializer import (
    SeriesExtractionResponseSerializer,
)
from ai_api.budget import Budget, BudgetExpired
from ai_api.sources.base import Observation
from ai_api.sources.errors import (
    SourceError,
    SourceNotAllowed,
    SourceNotFound,
    SourceUnavailable,
)
from ai_api.sources.fesofi import FesofiCatalogue
from ai_api.sources.filatelia import FilateliaCatalogue
from ai_api.sources.http import get_client
from ai_api.sources.search_prices import SearchPrices
from ai_api.services.llm_service import LLMService
from ai_api.services.scraping_service import ScrapingService
from ai_api.services.search_service import SearchService
from ai_api.validation import IssueDates, check_support
from ai_api.valuation import MINIMUM_SAMPLE, value
from common.log.logger import Logger

#: What a series with no stamp type from the sources is: an ordinary stamp.
DEFAULT_STAMP_TYPE = "Sello"


class ResearchContractError(ValueError):
    """The model's answer does not fit the contract of the response.

    Carries the serializer's field errors so the view can answer 422 with them:
    "the model wrote something unusable" is not the same as "the request was
    wrong", and the caller has to be able to tell.

    Attributes:
        errors: The serializer errors, field by field.
    """

    def __init__(self, message: str, errors: Dict[str, Any]) -> None:
        super().__init__(message)
        self.errors = errors


@dataclass(frozen=True)
class PriceOutcome:
    """What pricing a series produced.

    Attributes:
        observations: Every price found, with its page and its condition.
        unfinished: True when the budget stopped the work before the last stamp.
        report: What each price source answered, in a stable order.
    """

    observations: List[Observation]
    unfinished: bool
    report: List[Dict[str, Any]]


class PriceResearch(Logger):
    """Prices for the stamps of a series: ask, keep apart and value them.

    Two sources, asked in that order because they charge differently: the shop
    answers with stock and a written condition, the search costs one query per
    stamp and is only asked when the shop did not give enough to estimate.

    Args:
        budget: The clock for the request; when it runs out, the answer is partial.
    """

    def __init__(self, budget: Budget) -> None:
        super().__init__()
        self.budget = budget

    def run(self, clean_data: dict) -> PriceOutcome:
        """Ask both sources for the first stamps of the series.

        Args:
            clean_data: The facts of the series, as `facts()` or the scraper left them.

        Returns:
            The observations, whether the budget cut the work short, and the report.
        """
        shop = FilateliaCatalogue()
        search = SearchPrices()

        stamps = (clean_data.get("stamps") or [])[: settings.AI_PRICE_STAMPS]
        serie = clean_data.get("serie_info") or {}
        year = str(serie.get("year") or "")
        label = str(serie.get("issue_name") or "")

        observations: List[Observation] = []
        seen = set()
        unfinished = False
        asked: Dict[str, int] = {}
        answered: Dict[str, int] = {}
        failed: set = set()

        for stamp in stamps:
            code = str(stamp.get("edifil_code") or "").strip()
            if not code:
                continue

            try:
                timeout = self.budget.timeout_for(settings.AI_SOURCE_TIMEOUT)
            except BudgetExpired:
                self.log.warning("Budget exhausted while pricing; answering what we have")
                unfinished = True
                break

            found = self.__asked(
                "filatelia", shop.prices, asked, answered, failed, code, year, timeout
            )
            if len(found) < MINIMUM_SAMPLE:
                found += self.__asked(
                    "search",
                    search.prices,
                    asked,
                    answered,
                    failed,
                    code,
                    label,
                    year,
                    timeout,
                )

            for observation in found:
                key = (observation.source, observation.url, observation.price)
                if key in seen:
                    continue
                seen.add(key)
                # The code we asked for is the link between a price and a stamp,
                # so it is set here even if a source forgets to carry it.
                observations.append(
                    observation
                    if observation.subject_code
                    else replace(observation, subject_code=code)
                )

        self.log.debug(f"{len(observations)} observation(s) for the series")
        return PriceOutcome(
            observations=observations,
            unfinished=unfinished,
            report=self.__price_report(asked, answered, failed),
        )

    @staticmethod
    def by_code(observations: List[Observation]) -> Dict[str, List[Observation]]:
        """Group the observations by the catalogue code they price."""
        grouped: Dict[str, List[Observation]] = {}
        for observation in observations:
            grouped.setdefault(observation.subject_code, []).append(observation)
        return grouped

    @staticmethod
    def value_of(
        grouped: Dict[str, List[Observation]], code: str, condition: str
    ) -> Optional[float]:
        """The valuation of one stamp in one condition, or None when unsupported."""
        estimate = value(grouped.get(code, []), condition=condition)
        if estimate.estimate is None:
            return None
        return float(estimate.estimate)

    def __asked(
        self,
        name: str,
        prices,
        asked: Dict[str, int],
        answered: Dict[str, int],
        failed: set,
        *args,
    ) -> List[Observation]:
        """Ask one source for one stamp, remembering how it answered.

        A failure is not an empty answer: "the shop is down" and "the shop has no
        stock" are different things to a client, and the report keeps them apart.
        """
        asked[name] = asked.get(name, 0) + 1
        try:
            found = list(prices(*args))
        except SourceError as error:
            failed.add(name)
            self.log.warning(f"Could not price {args[0]} with {name}: {error}")
            return []
        if found:
            answered[name] = answered.get(name, 0) + 1
        return found

    @staticmethod
    def __price_report(
        asked: Dict[str, int],
        answered: Dict[str, int],
        failed: set,
    ) -> List[Dict[str, Any]]:
        """Say what each price source answered, in a stable order.

        A source nobody asked is `skipped`, which is not the same as one that was
        asked and had nothing (`empty`), nor as one that broke (`error`): a client
        can tell "no stock" from "we stopped before asking" from "try later".
        """
        report = []
        for name in ("filatelia", "search"):
            if name not in asked:
                status = "skipped"
            elif name in failed and not answered.get(name):
                status = "error"
            else:
                status = "ok" if answered.get(name) else "empty"
            report.append(
                {
                    "source": name,
                    "status": status,
                    "url": "",
                    "fetched_at": timezone.now(),
                }
            )
        return report


class SeriesResearch(Logger):
    """One research run: from a name and a date to the answer the API returns."""

    def emissions(self, name: str, date: str = "") -> List[dict]:
        """The emissions the catalogue has under one title, each with its first code.

        It asks the catalogue only — no model — so the batch can turn a line that
        names a title into one research per emission (2026-12-14). A name that is
        not found is an empty list, not an error: the research that follows says
        so with its own message.

        Args:
            name: The series title.
            date: The year, when the line carries one.

        Returns:
            `[{"date", "code", "stamps"}, ...]`, ordered by catalogue code.
        """
        catalogue = FesofiCatalogue()
        try:
            match = catalogue.identify(name, date)
        except SourceError:
            return []
        if not match.found:
            return []
        return catalogue.emissions(match.products or [])

    def research(self, name: str = "", date: str = "", code: str = "") -> dict:
        """Research a series and return the answer the response contract speaks.

        Args:
            name: The series name, the motive of one of its stamps, or a catalogue
                URL when `date` is `"0"`.
            date: The publication date; a four-digit year is enough.
            code: A Fesofi code. When it is given, it identifies the series instead
                of the name, which is what the sheet a person is reading carries.

        Returns:
            The response body: the facts, `description_source`, `sources`,
            `observations`, `valuation`, `partial`, `gaps` and `stamps`.

        Raises:
            SourceNotAllowed: The name is a URL of a host the client may not reach.
            SourceNotFound: Nothing was found for the name and date.
            SourceUnavailable: A source could not be reached.
            ResearchContractError: The model's answer does not fit the contract.
            ValueError: The page yielded no catalogue data.
        """
        # The clock for this request: when it runs out, the answer is partial.
        budget = Budget(
            total=settings.AI_BUDGET_SECONDS,
            per_call=settings.AI_BUDGET_PER_CALL,
        )

        self.log.debug(f"Starting AI research for name: {name} ({date})")
        catalogue = FesofiCatalogue()
        # The catalogue has its own chain of calls; each one gets what the budget
        # allows, so a slow shop cannot hold the request forever.
        try:
            catalogue.timeout = budget.timeout_for(settings.AI_SOURCE_TIMEOUT)
        except BudgetExpired:
            catalogue.timeout = 0.5

        search_service = SearchService()
        scraping_service = ScrapingService()
        llm_service = LLMService()

        match = None
        identity_gap = None
        report: List[Dict[str, Any]] = []
        code = str(code or "").strip()

        # A URL plus date "0" skips every lookup, but only for a host the client
        # may fetch: accepting any URL here made the endpoint an authenticated
        # HTTP proxy (SSRF, §1 #3).
        if self.__is_url(name) and self.__is_zero_date(date):
            if not self.__is_source_url(name):
                raise SourceNotAllowed(
                    f"{urlparse(name).hostname or name} is not an allowed host."
                )
            self.log.debug(f"Using provided URL directly: {name}")
            report.append(self.__source_row("fesofi", "skipped"))
            clean_data = self.__scraped(scraping_service, name)
        elif code:
            # A code identifies the series by itself: nothing to search for, and a
            # number is never handed to the term search, which would match titles
            # that happen to contain those digits.
            match = catalogue.by_code(code)
            report.append(self.__source_row("fesofi", "ok" if match.found else "empty"))
            if match.found:
                clean_data = catalogue.facts(match.products)
            else:
                self.log.warning(f"Catalogue has no answer for the code {code}: {match.gap}")
                identity_gap = match.gap
                raise SourceNotFound(
                    f"No series was found for the Fesofi code {code}. {match.gap or ''}".strip()
                )
        else:
            # The catalogue answers with the facts themselves; the search and the
            # scraper are what is left when it does not.
            match = catalogue.identify(name, date)
            report.append(self.__source_row("fesofi", "ok" if match.found else "empty"))
            if match.found:
                term = (match.term or {}).get("name", "")
                self.log.debug(f"Catalogue match: '{term}' (score {match.score})")
                clean_data = catalogue.facts(match.products)
            else:
                self.log.warning(f"Catalogue has no answer: {match.gap}")
                identity_gap = match.gap
                url = search_service.find_series_url(name, date)
                if url is None:
                    message = (
                        f"Could not find anything for name: {name} and date: {date}"
                    )
                    if match.gap:
                        message = f"{message} ({match.gap})"
                    self.log.warning(message)
                    raise SourceNotFound(message)
                clean_data = self.__scraped(scraping_service, url)

        serie_info = clean_data.get("serie_info") or {}

        # The model writes the text from the facts; it is not asked anything else.
        # It is one call that carries the answer, so it gets what is left of the
        # budget (up to `AI_MODEL_TIMEOUT`) instead of a source's per-call cap; a
        # request that runs out of time says so instead of hanging (2026-12-14).
        try:
            model_timeout = budget.deadline_for(settings.AI_MODEL_TIMEOUT)
        except BudgetExpired as error:
            raise SourceUnavailable(
                f"The {budget.total:g}s budget ran out before the model could answer."
            ) from error
        if model_timeout < 3:
            raise SourceUnavailable(
                "The research ran out of time before the model could answer. "
                "Try again: the sources are cached."
            )
        llm_service.set_timeout(model_timeout)
        llm_service.set_deadline(model_timeout)
        llm_result = llm_service.series_extract(
            name=serie_info.get("issue_name"),
            date=serie_info.get("issue_date"),
            clean_data=str(clean_data),
        )

        response_serializer = SeriesExtractionResponseSerializer(data=llm_result)
        if not response_serializer.is_valid():
            self.log.error(f"AI response validation failed: {response_serializer.errors}")
            raise ResearchContractError(
                "The model answer does not fit the response contract.",
                response_serializer.errors,
            )

        validated = response_serializer.validated_data

        # A field the sources do not support is dropped and said (A9): an invented
        # code looks exactly like a real one.
        unsupported = check_support(validated, clean_data)

        # The sources have no stamp-type slot (Fesofi's "Formato" is the size),
        # so the literal support check drops an ordinary series' type. A series
        # with no type from the model is a stamp series; a specific type the
        # sources do support is kept.
        stamp_type = str(validated.get("stamp_type") or "").strip()
        if not stamp_type or stamp_type.lower() in ("n/a", "na", "none", "-"):
            validated["stamp_type"] = DEFAULT_STAMP_TYPE
            unsupported = [
                gap for gap in unsupported if gap.get("field") != "stamp_type"
            ]

        # The model paraphrases the title from the facts ("VI Cª" becomes
        # "VI Centenario de la Creación"), leaves it empty or answers "n/a"; the
        # support check drops a name it cannot match, and the source's title is
        # what a new series carries — without one the creation is refused
        # (2026-12-15).
        proposed_name = str(validated.get("issue_name") or "").strip()
        if (
            not proposed_name
            or proposed_name.lower() in ("n/a", "na", "none", "-")
        ) and serie_info.get("issue_name"):
            validated["issue_name"] = serie_info["issue_name"]
            unsupported = [
                gap for gap in unsupported if gap.get("field") != "issue_name"
            ]

        # Same for the date: a dropped date leaves a creation with no year.
        if not validated.get("issue_date") and serie_info.get("issue_date"):
            iso = IssueDates.iso(serie_info["issue_date"])
            if iso:
                validated["issue_date"] = iso
                unsupported = [
                    gap for gap in unsupported if gap.get("field") != "issue_date"
                ]

        # Every value comes from an observation: whatever the provider wrote is
        # overwritten with what the sources support, or with null.
        prices = PriceResearch(budget).run(clean_data)
        report.extend(prices.report)
        grouped = PriceResearch.by_code(prices.observations)

        for stamp in validated.get("stamps") or []:
            if not isinstance(stamp, dict):
                continue
            code = str(stamp.get("edifil_code") or "").strip()
            stamp["market_value_mnh"] = PriceResearch.value_of(grouped, code, "mnh")
            stamp["market_value_used"] = PriceResearch.value_of(grouped, code, "used")

        # A stamp's emission date, from the source facts: when a title holds two
        # series, the code that was asked keeps its own emission (2026-12-14).
        dates: Dict[str, str] = {}
        for source_stamp in clean_data.get("stamps") or []:
            for key in ("edifil_code", "fesofi_code"):
                value = str(source_stamp.get(key) or "").strip()
                if value and source_stamp.get("issue_date"):
                    dates[value] = source_stamp["issue_date"]
        for stamp in validated.get("stamps") or []:
            if not isinstance(stamp, dict):
                continue
            for key in ("edifil_code", "fesofi_code"):
                value = str(stamp.get(key) or "").strip()
                if value and dates.get(value):
                    stamp["issue_date"] = dates[value]
                    break

        # First-day covers of the series, by the Edifil codes the sources carry:
        # the store lists them without series attributes (2026-12-14).
        edifil_codes = [
            str(stamp.get("edifil_code") or "").strip()
            for stamp in clean_data.get("stamps") or []
            if stamp.get("edifil_code")
        ]
        validated["covers"] = catalogue.covers(edifil_codes) if edifil_codes else []

        # Official proofs (luxury/artist) live in the shop's own category, by
        # year and title; they are a series of their own, like covers.
        proof_name = str(
            serie_info.get("issue_name") or validated.get("issue_name") or ""
        ).strip()
        proof_date = str(
            validated.get("issue_date") or serie_info.get("issue_date") or ""
        ).strip()
        motives = [
            str(stamp.get("motive") or "").strip()
            for stamp in clean_data.get("stamps") or []
            if stamp.get("motive")
        ]
        try:
            proof_timeout = budget.timeout_for(settings.AI_SOURCE_TIMEOUT)
        except BudgetExpired:
            proof_timeout = 0.5
        try:
            validated["proofs"] = FilateliaCatalogue().proofs(
                name=proof_name,
                date=proof_date,
                motives=motives,
                timeout=proof_timeout,
            )
        except SourceError as error:
            self.log.warning(f"Could not look up proofs: {error}")
            validated["proofs"] = []

        # A series is not the sum of its stamps: without an observation of the
        # complete set there is no series value, and adding one up would be
        # inventing it.
        validated["market_value_mnh"] = None
        validated["market_value_used"] = None
        validated["sources"] = report
        validated["observations"] = [
            self.__observation_row(item) for item in prices.observations
        ]

        gaps = list(validated.get("gaps") or [])
        if identity_gap:
            gaps.append({"field": "identity", "reason": identity_gap})
        gaps.extend(unsupported)
        if prices.unfinished:
            gaps.append(
                {
                    "field": "budget",
                    "reason": (
                        f"The {budget.total:g}s budget ran out before pricing "
                        f"every stamp; ask again and the cache finishes it."
                    ),
                }
            )
        if not prices.observations:
            gaps.append(
                {
                    "field": "market_value",
                    "reason": "No price was found for any of the stamps.",
                }
            )
        validated["gaps"] = gaps
        validated["partial"] = bool(prices.unfinished)

        self.log.debug(
            f"AI series extraction completed for series: {validated.get('issue_name')}"
        )
        return dict(response_serializer.data)

    @staticmethod
    def __source_row(name: str, status: str) -> Dict[str, Any]:
        """One source report entry for a source that has no prices to show."""
        return {
            "source": name,
            "status": status,
            "url": "",
            "fetched_at": timezone.now(),
        }

    @staticmethod
    def __observation_row(observation: Observation) -> Dict[str, Any]:
        """Shape one observation the way the response contract speaks."""
        return {
            "source": observation.source,
            "external_id": observation.external_id,
            "url": observation.url,
            "kind": observation.kind,
            "price": observation.price,
            "currency": observation.currency,
            "condition": observation.condition,
            "observed_at": observation.observed_at,
            "subject_code": observation.subject_code,
        }

    def __scraped(self, scraping_service: ScrapingService, url: str) -> dict:
        """Fetch a series page and clean it, or fail with a reason (422)."""
        series_urls = scraping_service.extract_links(url)
        content = scraping_service.scrape_content(series_urls)
        clean_data = scraping_service.clean_scraped_data(content)

        if not content or not (clean_data.get("serie_info") or {}):
            # Nothing was scraped: that is a contract problem (422), not a
            # missing series (404) and not a crash behind a 500.
            self.log.warning(f"Nothing could be scraped from {url}")
            raise ValueError(f"No catalogue data could be read from {url}.")

        return clean_data

    @staticmethod
    def __is_url(name: str) -> bool:
        """Return True when the value carries an http(s) scheme."""
        if not name or not isinstance(name, str):
            return False

        return urlparse(name.strip()).scheme in ("http", "https")

    @staticmethod
    def __is_source_url(name: str) -> bool:
        """Whether the name is a URL of a host the client may fetch.

        The allowlist decides, not a regex: before this, any host was accepted and
        the endpoint worked as an authenticated HTTP proxy.
        """
        if not name or not isinstance(name, str):
            return False

        return get_client().is_allowed(name.strip())

    @staticmethod
    def __is_zero_date(date: str) -> bool:
        """Whether the date means "no date", which is what a URL shortcut needs."""
        if not date:
            return True

        zero_values = [
            "0",
            "00",
            "0000",
            "0000-00-00",
            "00/00/0000",
            "none",
            "null",
            "",
            "undefined",
            "n/a",
            "na",
        ]

        return str(date).strip().lower() in zero_values
