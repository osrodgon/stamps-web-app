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
    shop.proofs.return_value = []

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

    def test_the_proofs_are_asked_by_name_date_and_motives(
        self, collaborators, series_extraction_cleaned_data
    ) -> None:
        collaborators["scavenger"].clean_scraped_data.return_value = {
            **series_extraction_cleaned_data,
            "stamps": [
                {"edifil_code": "4349", "motive": "Alcázar"},
                {"edifil_code": "", "motive": ""},
            ],
        }
        collaborators["shop"].proofs.return_value = [
            {
                "code": "PO21",
                "number": "21",
                "title": "EXFILNA 90 Zaragoza",
                "type": "Prueba de artista",
                "date": "1990-05-25",
                "sku": "PRUEBA OFICIAL 21",
            }
        ]

        answer = SeriesResearch().research("castillos 2007", "2007")

        collaborators["shop"].proofs.assert_called_once()
        call = collaborators["shop"].proofs.call_args.kwargs
        assert call["name"] == "Castillos"
        assert call["date"] == "2007-09-10"
        assert call["motives"] == ["Alcázar"]
        assert answer["proofs"][0]["code"] == "PO21"

    def test_a_failed_proof_lookup_does_not_fail_the_research(
        self, collaborators
    ) -> None:
        from ai_api.sources.errors import SourceUnavailable

        collaborators["shop"].proofs.side_effect = SourceUnavailable("down")

        answer = SeriesResearch().research("castillos 2007", "2007")

        assert answer["proofs"] == []

    def test_a_paraphrased_title_keeps_the_source_name(
        self, collaborators, series_extraction_cleaned_data
    ) -> None:
        """The model expands 'VI Cª' and the support check would drop the name."""
        collaborators["scavenger"].clean_scraped_data.return_value = {
            **series_extraction_cleaned_data,
            "serie_info": {
                "issue_name": "VI Cª Creación del Titulo de Príncipe de Asturias",
                "issue_date": "1988-10-26",
            },
            "stamps": [{"edifil_code": "2975", "fesofi_code": "3000"}],
        }
        collaborators["model"].series_extract.return_value = {
            "issue_name": (
                "VI Centenario de la Creación del Título de Príncipe de Asturias"
            ),
            "description": "n/a",
            "issue_date": "1988-10-26",
            "artist": "n/a",
            "printer": "n/a",
            "print_type": "n/a",
            "perforation": "n/a",
            "paper_type": "n/a",
            "stamp_type": "n/a",
            "notes": "n/a",
            "total_printed": None,
            "stamps": [
                {"edifil_code": "2975", "fesofi_code": "3000", "face_value": None}
            ],
        }

        answer = SeriesResearch().research("enrique iii", "1988")

        assert answer["issue_name"] == (
            "VI Cª Creación del Titulo de Príncipe de Asturias"
        )
        assert all(gap["field"] != "issue_name" for gap in answer["gaps"])

    def test_a_missing_name_and_date_fall_back_to_the_source(
        self, collaborators, series_extraction_cleaned_data
    ) -> None:
        """The model answers "n/a" and null: the source still has both."""
        collaborators["scavenger"].clean_scraped_data.return_value = {
            **series_extraction_cleaned_data,
            "serie_info": {"issue_name": "Día del Sello", "issue_date": "4 abril 1989"},
            "stamps": [{"edifil_code": "2999", "fesofi_code": "3025"}],
        }
        collaborators["model"].series_extract.return_value = {
            "issue_name": "n/a",
            "description": "n/a",
            "issue_date": None,
            "artist": "n/a",
            "printer": "n/a",
            "print_type": "n/a",
            "perforation": "n/a",
            "paper_type": "n/a",
            "stamp_type": "n/a",
            "notes": "n/a",
            "total_printed": None,
            "stamps": [{"edifil_code": "2999", "fesofi_code": "3025"}],
        }

        answer = SeriesResearch().research("villamediana", "1989")

        assert answer["issue_name"] == "Día del Sello"
        assert answer["issue_date"] == "1989-04-04"
        gaps = [gap["field"] for gap in answer["gaps"]]
        assert "issue_name" not in gaps
        assert "issue_date" not in gaps

    def test_a_series_without_a_type_is_a_sello(self, collaborators) -> None:
        """The sources have no type slot, so an ordinary series defaults to Sello."""
        collaborators["model"].series_extract.return_value = {
            **collaborators["model"].series_extract.return_value,
            "stamp_type": "n/a",
        }

        answer = SeriesResearch().research("castillos 2007", "2007")

        assert answer["stamp_type"] == "Sello"
        assert all(gap["field"] != "stamp_type" for gap in answer["gaps"])

    def test_a_supported_stamp_type_is_kept(
        self, collaborators, series_extraction_cleaned_data
    ) -> None:
        collaborators["scavenger"].clean_scraped_data.return_value = {
            **series_extraction_cleaned_data,
            "serie_info": {
                "issue_name": "Castillos",
                "issue_date": "2007-09-10",
                "notes": "Hoja bloque",
            },
        }
        collaborators["model"].series_extract.return_value = {
            **collaborators["model"].series_extract.return_value,
            "stamp_type": "Hoja bloque",
        }

        answer = SeriesResearch().research("castillos 2007", "2007")

        assert answer["stamp_type"] == "Hoja bloque"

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
