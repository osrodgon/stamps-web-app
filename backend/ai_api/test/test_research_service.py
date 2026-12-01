"""The research pipeline, called as a service (plan R1).

The point of moving the pipeline out of the view is that two callers use it: the
API and the screen that maintains the catalogue. These tests call it the way
DataDesk will — `SeriesResearch().research(name, date)`, with no request, no HTTP
client and no master key — and pin that the answer is the contract's and that the
errors are the ones the view maps to status codes.
"""

from unittest.mock import Mock, patch

import pytest

from ai_api.services.research import ResearchContractError, SeriesResearch
from ai_api.sources.errors import SourceNotFound
from ai_api.sources.fesofi import Match
from common.test.ai_api_test_data import (  # noqa: F401 — pytest fixtures
    series_extraction_cleaned_data,
    series_extraction_response_data,
)


@pytest.fixture
def collaborators(series_extraction_cleaned_data, series_extraction_response_data):
    """A catalogue that finds nothing, a search with no page and a model with an answer.

    The model's answer is the smallest one the contract accepts, so the tests are
    about the pipeline and not about the prompt.
    """
    catalogue = Mock()
    catalogue.identify.return_value = Match(gap="not in the catalogue")
    catalogue.facts.return_value = {}

    search = Mock()
    search.prices.return_value = []

    locator = Mock()
    locator.find_series_url.return_value = "http://example.test/serie"

    shop = Mock()
    shop.prices.return_value = []

    scavenger = Mock()
    scavenger.extract_links.return_value = []
    scavenger.scrape_content.return_value = "page"
    scavenger.clean_scraped_data.return_value = series_extraction_cleaned_data

    model = Mock()
    model.series_extract.return_value = {
        **series_extraction_response_data,
        "description_source": "llm",
    }

    with patch(
        "ai_api.services.research.FesofiCatalogue", return_value=catalogue
    ), patch(
        "ai_api.services.research.SearchService", return_value=locator
    ), patch(
        "ai_api.services.research.FilateliaCatalogue", return_value=shop
    ), patch(
        "ai_api.services.research.SearchPrices", return_value=search
    ), patch(
        "ai_api.services.research.ScrapingService", return_value=scavenger
    ), patch(
        "ai_api.services.research.LLMService", return_value=model
    ):
        yield {
            "catalogue": catalogue,
            "locator": locator,
            "search": search,
            "shop": shop,
            "scavenger": scavenger,
            "model": model,
        }


class TestTheService:
    """The pipeline answers with the contract, and with no transport in between."""

    def test_it_answers_with_the_response_contract(self, collaborators) -> None:
        answer = SeriesResearch().research("castillos 2007", "2007")

        assert answer["issue_name"] == "Castillos"
        assert answer["issue_date"] == "2007-09-10"
        assert answer["description_source"] == "llm"
        assert answer["partial"] is False
        assert isinstance(answer["sources"], list)
        assert answer["valuation"] is None

    def test_no_request_and_no_key_are_needed(self, collaborators) -> None:
        """A shell and DataDesk call it with two strings; nothing else."""
        answer = SeriesResearch().research("castillos 2007", "2007")

        assert "sources" in answer

    def test_nothing_found_is_not_found_and_says_why(self, collaborators) -> None:
        collaborators["locator"].find_series_url.return_value = None

        with pytest.raises(SourceNotFound) as found:
            SeriesResearch().research("zzzz", "1986")

        assert "not in the catalogue" in str(found.value)

    def test_an_unusable_answer_raises_the_contract_error(self, collaborators) -> None:
        """The model wrote something the response cannot hold: 422 with its fields."""
        collaborators["model"].series_extract.return_value = {"invalid": "data"}
        with pytest.raises(ResearchContractError) as error:
            SeriesResearch().research("castillos 2007", "2007")

        assert "issue_name" in error.value.errors

    def test_a_url_outside_the_allowlist_is_refused(self) -> None:
        from ai_api.sources.errors import SourceNotAllowed

        with pytest.raises(SourceNotAllowed):
            SeriesResearch().research("http://evil.example/x", "0")

    def test_the_allowlist_is_asked_and_not_guessed(self) -> None:
        """`get_client().is_allowed` decides; the service has no list of its own."""
        client = Mock()
        client.is_allowed.return_value = False

        with patch("ai_api.services.research.get_client", return_value=client):
            from ai_api.sources.errors import SourceNotAllowed

            with pytest.raises(SourceNotAllowed):
                SeriesResearch().research("https://fesofi.es/producto/x", "0")

        client.is_allowed.assert_called_once_with("https://fesofi.es/producto/x")
