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
    catalogue.covers.return_value = []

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

    def test_the_covers_of_the_series_are_asked_by_its_edifil_codes(
        self, collaborators, series_extraction_cleaned_data
    ) -> None:
        """The store lists covers without series attributes: the codes find them."""
        collaborators["scavenger"].clean_scraped_data.return_value = {
            **series_extraction_cleaned_data,
            "stamps": [{"edifil_code": "4349"}, {"edifil_code": ""}],
        }
        collaborators["catalogue"].covers.return_value = [
            {
                "code": "SPD4349",
                "codes": ["4349"],
                "format": "170 x 100 mm",
                "sku": "1950005",
            }
        ]

        answer = SeriesResearch().research("castillos 2007", "2007")

        collaborators["catalogue"].covers.assert_called_once_with(["4349"])
        assert answer["covers"] == [
            {
                "code": "SPD4349",
                "codes": ["4349"],
                "format": "170 x 100 mm",
                "sku": "1950005",
            }
        ]

    def test_a_stamp_keeps_the_emission_date_of_its_code(
        self, collaborators, series_extraction_cleaned_data
    ) -> None:
        """Two series under one title: the code's own emission tells them apart."""
        collaborators["scavenger"].clean_scraped_data.return_value = {
            **series_extraction_cleaned_data,
            "stamps": [{"edifil_code": "4349", "issue_date": "17-jul-75"}],
        }

        answer = SeriesResearch().research("castillos 2007", "2007")

        assert answer["stamps"][0]["issue_date"] == "17-jul-75"

    def test_the_model_gets_the_budget_and_not_its_own_120s(
        self, collaborators
    ) -> None:
        """The one call that carries the answer is bounded by the request (A8)."""
        from django.conf import settings

        SeriesResearch().research("castillos 2007", "2007")

        timeout = collaborators["model"].set_timeout.call_args.args[0]
        assert 0 < timeout <= settings.AI_MODEL_TIMEOUT

    def test_a_code_identifies_the_series_instead_of_the_name(
        self, collaborators
    ) -> None:
        """R5: the sheet carries a code, and the term search is not asked."""
        collaborators["catalogue"].by_code.return_value = Match(
            products=[{"permalink": "x"}], term={"name": "Castillos"}, score=1.0
        )
        # The facts are what supports the name: without them the validator drops it.
        collaborators["catalogue"].facts.return_value = {
            "serie_info": {"issue_name": "Castillos", "issue_date": "2007-09-10"},
            "stamps": [],
        }

        answer = SeriesResearch().research("", "", "4604")

        collaborators["catalogue"].by_code.assert_called_once_with("4604")
        collaborators["catalogue"].identify.assert_not_called()
        assert answer["issue_name"] == "Castillos"

    def test_a_code_the_catalogue_does_not_have_is_not_found(
        self, collaborators
    ) -> None:
        collaborators["catalogue"].by_code.return_value = Match(
            gap="The catalogue has no product for the code 9999."
        )

        with pytest.raises(SourceNotFound) as found:
            SeriesResearch().research("", "", "9999")

        assert "9999" in str(found.value)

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
