"""Tests for the Fesofi catalogue lookup (plan step A6, first slice).

The behaviour that matters: a series comes back when its name **contains** the
words, not when it matches them exactly. Everything runs over a fake transport.
"""

import httpx
import pytest

from ai_api.sources.errors import SourceUnavailable
from ai_api.sources.fesofi import FesofiCatalogue
from ai_api.sources.http import HttpClient


API = "https://catalogodesellos.fesofi.es/wp-json/wc/store/v1"

SERIES_TERMS = {
    "navidad": [
        {"id": 5289, "name": "Navidad"},
        {"id": 15734, "name": "Navidad 2004."},
        {"id": 29204, "name": "NAVIDAD 2024. Tradición arrastre de latas"},
    ],
    "castillos": [
        {"id": 4111, "name": "Castillos"},
        {"id": 4112, "name": "Castillos de España"},
        {"id": 4113, "name": "Castillos españoles"},
    ],
    "espana": [
        {"id": 4112, "name": "Castillos de España"},
    ],
    "expo": [
        {"id": 5000, "name": "España exporta"},
        {"id": 5001, "name": "Expo 92"},
        {"id": 5002, "name": "Expo. Filatélica de América y Europa"},
    ],
    "92": [
        {"id": 5001, "name": "Expo 92"},
    ],
}


MOTIVE_TERMS = {
    "sagrada": [
        {"id": 12207, "name": "La Sagrada Familia"},
        {"id": 10641, "name": "La Sagrada Familia. Valladolid"},
        {"id": 4181, "name": "«La Sagrada Familia» de El Greco"},
    ],
    "familia": [
        {"id": 12207, "name": "La Sagrada Familia"},
        {"id": 10641, "name": "La Sagrada Familia. Valladolid"},
    ],
    "navidad": [
        {"id": 14930, "name": "«Navidad» (Goyo Domínguez)"},
    ],
}


def transport(handler) -> HttpClient:
    """A client wired to a fake Fesofi."""
    return HttpClient(
        allowed_hosts=["catalogodesellos.fesofi.es"],
        transport=httpx.MockTransport(handler),
        cache_ttl=0,
    )


def fesofi(handler) -> FesofiCatalogue:
    """A catalogue over the fake transport."""
    return FesofiCatalogue(client=transport(handler))


def router(year_terms=None, products=None, terms=None):
    """Build a handler that answers the three endpoints from fixed data."""
    year_terms = year_terms or []
    products = products or []
    terms = terms or SERIES_TERMS

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.endswith("/attributes/5/terms"):
            word = request.url.params.get("search", "")
            return httpx.Response(200, json=terms.get(word, []))
        if path.endswith("/attributes/6/terms"):
            word = request.url.params.get("search", "")
            return httpx.Response(200, json=MOTIVE_TERMS.get(word, []))
        if path.endswith("/attributes/22/terms"):
            return httpx.Response(200, json=year_terms)
        if path.endswith("/products"):
            return httpx.Response(200, json=products)
        return httpx.Response(404)

    return handler


class TestText:
    """The comparison is by words, case and accents aside."""

    def test_accents_and_case_do_not_matter(self):
        assert FesofiCatalogue._normalise("España") == "espana"
        assert FesofiCatalogue._normalise("NAVIDAD") == "navidad"

    def test_stopwords_are_dropped(self):
        assert FesofiCatalogue._words("Castillos de España") == ["castillos", "espana"]

    def test_the_year_is_not_a_word(self):
        assert FesofiCatalogue._words("Navidad 1986") == ["navidad"]

    def test_a_short_number_is_kept(self):
        assert FesofiCatalogue._words("Expo 92") == ["expo", "92"]

    def test_the_year_comes_from_a_full_date(self):
        assert FesofiCatalogue._year_of("2007-09-10") == "2007"

    def test_a_name_without_a_year_has_none(self):
        assert FesofiCatalogue._year_of("Navidad") is None


class TestMotive:
    """The name can be the motive of a stamp, not only the series title."""

    def test_a_motive_finds_the_stamp(self):
        asked = {}

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path.endswith("/attributes/22/terms"):
                return httpx.Response(200, json=[{"id": 22648, "name": "1986"}])
            if request.url.path.endswith("/products"):
                params = dict(request.url.params)
                asked["taxonomy"] = params["attributes[0][attribute]"]
                if params["attributes[0][term_id]"] == "10641":
                    return httpx.Response(
                        200,
                        json=[{"permalink": "https://catalogodesellos.fesofi.es/producto/2883/"}],
                    )
                return httpx.Response(200, json=[])
            if request.url.path.endswith("/attributes/6/terms"):
                word = request.url.params.get("search", "")
                return httpx.Response(200, json=MOTIVE_TERMS.get(word, []))
            return httpx.Response(200, json=[])

        urls = fesofi(handler).find_product_urls("la sagrada familia 1986")

        assert urls == ["https://catalogodesellos.fesofi.es/producto/2883/"]
        assert asked["taxonomy"] == "pa_motivo-sello"

    def test_the_series_title_wins_over_a_motive_with_the_same_cover(self):
        asked = []

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path.endswith("/products"):
                asked.append(dict(request.url.params)["attributes[0][attribute]"])
                return httpx.Response(200, json=[{"permalink": "https://x/1/"}])
            if request.url.path.endswith("/attributes/6/terms"):
                word = request.url.params.get("search", "")
                return httpx.Response(200, json=MOTIVE_TERMS.get(word, []))
            if request.url.path.endswith("/attributes/22/terms"):
                return httpx.Response(200, json=[])
            word = request.url.params.get("search", "")
            return httpx.Response(200, json=SERIES_TERMS.get(word, []))

        fesofi(handler).find_product_urls("navidad")

        assert asked[0] == "pa_titulo-serie"


class TestSharedTitle:
    """A generic title can hold two series in the same year."""

    @staticmethod
    def product(
        code: str,
        edifil: str,
        date: str,
        motive: str,
        size: str,
        title: str = "Centenario",
        year: str = "1989",
    ) -> dict:
        return {
            "name": code,
            "sku": code,
            "attributes": [
                {"name": "Título Serie", "terms": [{"name": title}]},
                {"name": "Año de Emisión", "terms": [{"name": year}]},
                {"name": "Fecha De Emisión", "terms": [{"name": date}]},
                {"name": "Número EDIFIL", "terms": [{"name": edifil}]},
                {"name": "Número Fesofi", "terms": [{"name": code}]},
                {"name": "Motivo Sello", "terms": [{"name": motive}]},
                {"name": "Valores De La Serie", "terms": [{"name": size}]},
            ],
        }

    def test_a_motive_match_keeps_its_own_series_under_a_generic_title(self):
        pelon = self.product(
            "3051", "3024", "2 octubre 1989", "Alfonso XIII (Pelón)", "1"
        )
        correos = self.product(
            "3024", "2998", "11 marzo 1989", "Uniformes de Correos", "1"
        )
        by_term = {903: [], 11282: [pelon], 500: [correos, pelon]}

        def handler(request: httpx.Request) -> httpx.Response:
            path = request.url.path
            if path.endswith("/attributes/22/terms"):
                return httpx.Response(200, json=[{"id": 22644, "name": "1989"}])
            if path.endswith("/attributes/5/terms"):
                word = request.url.params.get("search", "")
                terms = {
                    "alfonso": [{"id": 903, "name": "Alfonso XIII"}],
                    "centenario": [{"id": 500, "name": "Centenario"}],
                }
                return httpx.Response(200, json=terms.get(word, []))
            if path.endswith("/attributes/6/terms"):
                word = request.url.params.get("search", "")
                terms = {
                    "alfonso": [{"id": 11282, "name": "Alfonso XIII (Pelón)"}]
                }
                return httpx.Response(200, json=terms.get(word, []))
            if path.endswith("/products"):
                term_id = int(request.url.params.get("attributes[0][term_id]", "0"))
                return httpx.Response(200, json=by_term.get(term_id, []))
            return httpx.Response(404)

        match = fesofi(handler).identify("alfonso xiii", "1989")

        assert [product["name"] for product in match.products] == ["3051"]

    def test_a_series_with_two_dates_keeps_both_when_it_declares_two(self):
        """Navidad 1986: two stamps, two days, `Valores De La Serie = 2`."""

        def navidad(code: str, date: str) -> dict:
            return self.product(
                code, code, date, "Motivo", "2", title="Navidad", year="1986"
            )

        first = navidad("2883", "19 noviembre 1986")
        second = navidad("2884", "16 noviembre 1986")
        by_term = {14930: [first], 4111: [first, second]}

        def handler(request: httpx.Request) -> httpx.Response:
            path = request.url.path
            if path.endswith("/attributes/22/terms"):
                return httpx.Response(200, json=[{"id": 22648, "name": "1986"}])
            if path.endswith("/attributes/5/terms"):
                word = request.url.params.get("search", "").lower()
                terms = {"navidad": [{"id": 4111, "name": "Navidad"}]}
                return httpx.Response(200, json=terms.get(word, []))
            if path.endswith("/attributes/6/terms"):
                word = request.url.params.get("search", "")
                terms = {"motivo": [{"id": 14930, "name": "Motivo"}]}
                return httpx.Response(200, json=terms.get(word, []))
            if path.endswith("/products"):
                term_id = int(request.url.params.get("attributes[0][term_id]", "0"))
                return httpx.Response(200, json=by_term.get(term_id, []))
            return httpx.Response(404)

        match = fesofi(handler).identify("motivo", "1986")

        assert sorted(product["name"] for product in match.products) == [
            "2883",
            "2884",
        ]

    @staticmethod
    def barcelona_handler() -> object:
        """A store whose 1989 has the two Olympic series and Expo 92."""
        march = [
            TestSharedTitle.product(
                str(3020 + i),
                str(2994 + i),
                "7 marzo 1989",
                motive,
                "4",
                title="Juegos Olímpicos Barcelona",
            )
            for i, motive in enumerate(["Balonmano", "Boxeo", "Ciclismo", "Equitación"])
        ]
        october = [
            TestSharedTitle.product(
                str(3052 + i),
                str(3025 + i),
                "3 octubre 1989",
                motive,
                "3",
                title="Juegos Olímpicos de Barcelona",
            )
            for i, motive in enumerate(["Esgrima", "Fútbol", "Gimnasia"])
        ]
        expo = [
            TestSharedTitle.product(
                str(3016 + i),
                str(2990 + i),
                "9 febrero 1989",
                "Exposición",
                "4",
                title="Expo 92 Sevilla",
            )
            for i in range(4)
        ]
        by_term = {11170: march, 11286: october, 10676: expo, 11766: []}
        by_sku = {product["sku"]: [product] for product in march + october + expo}
        title_terms = {
            "barcelona": [
                {"id": 11170, "name": "Juegos Olímpicos Barcelona", "count": 4},
                {"id": 11286, "name": "Juegos Olímpicos de Barcelona", "count": 15},
                {"id": 11766, "name": "Barcelona 92", "count": 12},
            ],
            "92": [
                {"id": 11766, "name": "Barcelona 92", "count": 12},
                {"id": 10676, "name": "Expo 92 Sevilla", "count": 45},
            ],
            "2": [],
            "juegos olímpicos barcelona": [
                {"id": 11170, "name": "Juegos Olímpicos Barcelona", "count": 4}
            ],
            "juegos olímpicos de barcelona": [
                {"id": 11286, "name": "Juegos Olímpicos de Barcelona", "count": 15}
            ],
        }

        def handler(request: httpx.Request) -> httpx.Response:
            path = request.url.path
            if path.endswith("/attributes/22/terms"):
                return httpx.Response(200, json=[{"id": 22644, "name": "1989"}])
            if path.endswith("/attributes/5/terms"):
                word = request.url.params.get("search", "").lower()
                return httpx.Response(200, json=title_terms.get(word, []))
            if path.endswith("/attributes/6/terms"):
                return httpx.Response(200, json=[])
            if path.endswith("/products"):
                params = dict(request.url.params)
                if "sku" in params:
                    return httpx.Response(200, json=by_sku.get(params["sku"], []))
                term_id = int(params.get("attributes[0][term_id]", "0"))
                return httpx.Response(200, json=by_term.get(term_id, []))
            return httpx.Response(404)

        return handler

    def test_two_titles_of_the_same_year_travel_together(self):
        """'Barcelona 2 1989' finds the two Olympic series, not Expo 92."""
        match = fesofi(self.barcelona_handler()).identify("Barcelona 2", "1989")

        assert match.found
        skus = [product["sku"] for product in match.products]
        assert set(skus) == {
            *[str(3020 + i) for i in range(4)],
            *[str(3052 + i) for i in range(3)],
        }

    def test_a_number_does_not_win_over_the_letter_word(self):
        """'Barcelona 92' does not land on Expo 92 Sevilla."""
        catalogue = fesofi(self.barcelona_handler())

        match = catalogue.identify("Barcelona 92", "1989")
        emissions = catalogue.emissions(match.products)

        assert match.found
        assert [row["date"] for row in emissions] == ["7 marzo 1989", "3 octubre 1989"]
        assert [row["code"] for row in emissions] == ["3020", "3052"]

    def test_researching_by_code_keeps_its_own_series(self):
        """The Fesofi code 3020 is the March series, not the October one."""
        match = fesofi(self.barcelona_handler()).by_code("3020")

        assert match.found
        assert {product["sku"] for product in match.products} == {
            "3020",
            "3021",
            "3022",
            "3023",
        }


class TestIdentify:
    """The match is scored, and a tie is a gap instead of a coin toss."""

    def test_an_exact_name_wins_without_a_year(self):
        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path.endswith("/products"):
                return httpx.Response(200, json=[{"name": "hit", "permalink": "https://x/1/"}])
            if request.url.path.endswith("/attributes/6/terms"):
                return httpx.Response(200, json=[])
            if request.url.path.endswith("/attributes/22/terms"):
                return httpx.Response(200, json=[])
            return httpx.Response(200, json=SERIES_TERMS["navidad"])

        match = fesofi(handler).identify("navidad")

        assert match.found
        assert match.term["name"] == "Navidad"
        assert match.score == 1.0

    def test_a_tie_between_two_series_is_a_gap(self):
        terms = [
            {"id": 1, "name": "Castillos"},
            {"id": 2, "name": "Castillos"},
        ]

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path.endswith("/products"):
                return httpx.Response(200, json=[{"name": "hit", "permalink": "https://x/1/"}])
            if request.url.path.endswith("/attributes/6/terms"):
                return httpx.Response(200, json=[])
            if request.url.path.endswith("/attributes/22/terms"):
                return httpx.Response(200, json=[])
            return httpx.Response(200, json=terms)

        match = fesofi(handler).identify("castillos")

        assert not match.found
        assert "Castillos, Castillos" in match.gap
        assert match.candidates == ["Castillos", "Castillos"]

    def test_nothing_matching_is_a_gap_with_the_words(self):
        match = fesofi(router()).identify("zzzz")

        assert not match.found
        assert "zzzz" in match.gap

    def test_a_year_without_products_is_a_gap(self):
        handler = router(year_terms=[{"id": 22648, "name": "1986"}], products=[])

        match = fesofi(handler).identify("navidad 1986")

        assert not match.found
        assert "1986" in match.gap

    def test_the_score_is_the_share_of_words_covered(self):
        handler = router(
            products=[{"name": "hit", "permalink": "https://x/1/"}],
            terms={"castillos": [{"id": 4111, "name": "Castillos"}], "92": []},
        )

        match = fesofi(handler).identify("castillos 92")

        assert match.score == 0.5


class TestFacts:
    """The attributes become the shape the pipeline already speaks."""

    PRODUCT = {
        "name": "2884",
        "permalink": "https://catalogodesellos.fesofi.es/producto/2884/",
        "description": "<p>Felipe de Bigarny, <b>más conocido</b> por Felipe de Borgoña.</p>",
        "attributes": [
            {"name": "Título Serie", "terms": [{"name": "Navidad"}]},
            {"name": "Año de Emisión", "terms": [{"name": "1986"}]},
            {"name": "Fecha de Emisión", "terms": [{"name": "16 noviembre 1986"}]},
            {"name": "Formato", "terms": [{"name": "Hoja"}]},
            {"name": "Número EDIFIL", "terms": [{"name": "2868"}]},
            {"name": "Número Fesofi", "terms": [{"name": "2884"}]},
            {"name": "Motivo Sello", "terms": [{"name": "Natividad. Toledo"}]},
            {"name": "Facial", "terms": [{"name": "48 pta"}]},
            {"name": "Color", "terms": [{"name": "multicolor"}]},
            {"name": "Dentado", "terms": [{"name": "13 3/4"}]},
            {"name": "Tirada", "terms": [{"name": "4.000.000"}]},
        ],
    }

    def test_series_keys_match_the_scraper(self):
        facts = fesofi(router()).facts([self.PRODUCT])
        serie = facts["serie_info"]

        assert serie["issue_name"] == "Navidad"
        assert serie["year"] == "1986"
        # The catalogue writes "Fecha De Emisión" with a capital D.
        assert serie["issue_date"] == "16 noviembre 1986"
        # "Formato" is the size, not the type: stamp_type is not invented here.
        assert "stamp_type" not in serie

    def test_stamp_keys_and_codes(self):
        stamp = fesofi(router()).facts([self.PRODUCT])["stamps"][0]

        assert stamp["edifil_code"] == "2868"
        assert stamp["fesofi_code"] == "2884"
        assert stamp["motive"] == "Natividad. Toledo"
        assert stamp["face_value"] == "48 pta"
        assert stamp["total_print_run"] == "4.000.000"

    def test_the_description_is_text_not_html(self):
        stamp = fesofi(router()).facts([self.PRODUCT])["stamps"][0]

        assert "<p>" not in stamp["desc_snippet"]
        assert "más conocido" in stamp["desc_snippet"]

    def test_stamps_are_ordered_by_their_code(self):
        other = {
            "name": "2883",
            "attributes": [
                {"name": "Número EDIFIL", "terms": [{"name": "2867"}]},
                {"name": "Número Fesofi", "terms": [{"name": "2883"}]},
            ],
        }

        stamps = fesofi(router()).facts([self.PRODUCT, other])["stamps"]

        assert [stamp["edifil_code"] for stamp in stamps] == ["2867", "2868"]

    def test_a_later_emission_under_the_same_title_travels(self):
        """The term can hold two emissions: the database says which is which."""
        later = {
            "name": "2281",
            "attributes": [
                {"name": "Título Serie", "terms": [{"name": "Uniformes militares"}]},
                {"name": "Año de Emisión", "terms": [{"name": "1975"}]},
                {"name": "Fecha De Emisión", "terms": [{"name": "17-jul-75"}]},
                {"name": "Número EDIFIL", "terms": [{"name": "2281"}]},
                {"name": "Número Fesofi", "terms": [{"name": "2281"}]},
            ],
        }
        first = {
            "name": "2236",
            "attributes": [
                {"name": "Título Serie", "terms": [{"name": "Uniformes militares"}]},
                {"name": "Año de Emisión", "terms": [{"name": "1975"}]},
                {"name": "Fecha De Emisión", "terms": [{"name": "07-ene-75"}]},
                {"name": "Número EDIFIL", "terms": [{"name": "2236"}]},
                {"name": "Número Fesofi", "terms": [{"name": "2236"}]},
            ],
        }

        facts = fesofi(router()).facts([later, first])

        assert facts["serie_info"]["issue_date"] == "07-ene-75"
        assert [stamp["edifil_code"] for stamp in facts["stamps"]] == ["2236", "2281"]

    def test_a_term_reused_by_several_years_is_its_first_series(self):
        """Centenarios holds 84 products from 1978 to 2013: a research is one year."""
        later = {
            "name": "3000",
            "attributes": [
                {"name": "Título Serie", "terms": [{"name": "Centenarios"}]},
                {"name": "Año de Emisión", "terms": [{"name": "1983"}]},
                {"name": "Número EDIFIL", "terms": [{"name": "3000"}]},
            ],
        }
        first = {
            "name": "2460",
            "attributes": [
                {"name": "Título Serie", "terms": [{"name": "Centenarios"}]},
                {"name": "Año de Emisión", "terms": [{"name": "1978"}]},
                {"name": "Número EDIFIL", "terms": [{"name": "2460"}]},
            ],
        }

        facts = fesofi(router()).facts([later, first])

        assert facts["serie_info"]["year"] == "1978"
        assert [stamp["edifil_code"] for stamp in facts["stamps"]] == ["2460"]

    def test_a_sheet_keeps_its_own_fesofi_code(self):
        """The FDC sheet has no Edifil; it is ordered by its Fesofi code, not dropped."""
        sheet = {
            "name": "2884SPD",
            "attributes": [{"name": "Número Fesofi", "terms": [{"name": "2884SPD"}]}],
        }

        stamps = fesofi(router()).facts([self.PRODUCT, sheet])["stamps"]

        assert [stamp["fesofi_code"] for stamp in stamps] == ["2884", "2884SPD"]
        assert stamps[-1]["edifil_code"] is None

    def test_emissions_are_grouped_by_date_with_their_first_code(self):
        later = {
            "name": "2900",
            "attributes": [
                {"name": "Fecha De Emisión", "terms": [{"name": "17-jul-87"}]},
                {"name": "Número EDIFIL", "terms": [{"name": "2900"}]},
                {"name": "Número Fesofi", "terms": [{"name": "2900"}]},
            ],
        }

        rows = fesofi(router()).emissions([later, self.PRODUCT])

        assert rows == [
            {
                "date": "16 noviembre 1986",
                "code": "2884",
                "codes": ["2884"],
                "stamps": 1,
            },
            {"date": "17-jul-87", "code": "2900", "codes": ["2900"], "stamps": 1},
        ]

    def test_emissions_of_one_series_on_two_days_are_one(self):
        """Navidad 1986: two stamps, two days, `Valores De La Serie = 2`."""
        other = {
            **self.PRODUCT,
            "name": "2883",
            "attributes": [
                {**a, "terms": [{"name": "19 noviembre 1986"}]}
                if a["name"] == "Fecha de Emisión"
                else {**a, "terms": [{"name": "2867"}]}
                if a["name"] == "Número EDIFIL"
                else {**a, "terms": [{"name": "2883"}]}
                if a["name"] == "Número Fesofi"
                else a
                for a in self.PRODUCT["attributes"]
            ],
        }
        product = {
            **self.PRODUCT,
            "attributes": [
                *self.PRODUCT["attributes"],
                {"name": "Valores De La Serie", "terms": [{"name": "2"}]},
            ],
        }

        rows = fesofi(router()).emissions([product, other])

        assert rows == [
            {
                "date": "19 noviembre 1986",
                "code": "2883",
                "codes": ["2883", "2884"],
                "stamps": 2,
            }
        ]

    def test_no_products_is_an_empty_dict(self):
        assert fesofi(router()).facts([]) == {}


class TestByCode:
    """A code identifies the series by itself (plan step R5)."""

    @staticmethod
    def handler(products, series=None, year=None, title="Castillos"):
        """A Store API that answers the sku lookup, the title terms and the series."""
        series = series if series is not None else []

        def answer(request: httpx.Request) -> httpx.Response:
            if request.url.path.endswith("/products"):
                params = dict(request.url.params)
                if "sku" in params:
                    return httpx.Response(200, json=products)
                return httpx.Response(200, json=series)
            if request.url.path.endswith("/attributes/5/terms"):
                return httpx.Response(
                    200, json=[{"id": 4111, "name": title}] if title else []
                )
            if request.url.path.endswith("/attributes/22/terms"):
                return httpx.Response(200, json=[{"id": 22621, "name": year}] if year else [])
            return httpx.Response(200, json=[])

        return answer

    @staticmethod
    def product(code="4604", title="Castillos", year="2007"):
        attributes = [{"name": "Número Fesofi", "terms": [{"name": code}]}]
        if title:
            attributes.append({"name": "Título Serie", "terms": [{"name": title}]})
        if year:
            attributes.append({"name": "Año de Emisión", "terms": [{"name": year}]})
        return {"name": code, "attributes": attributes}

    def test_the_code_finds_its_product_and_the_whole_series(self):
        series = [self.product("4604"), self.product("4605"), self.product("4606")]

        match = fesofi(self.handler([self.product()], series, "2007")).by_code("4604")

        assert match.found
        assert len(match.products) == 3
        assert match.term["name"] == "Castillos"

    def test_a_code_the_catalogue_does_not_have_says_so(self):
        match = fesofi(self.handler([], [], "2007")).by_code("9999")

        assert not match.found
        assert "9999" in match.gap

    def test_a_product_without_a_series_is_a_gap(self):
        """Better a gap than a series picked by a code we cannot place."""
        match = fesofi(self.handler([self.product(title=None)], [])).by_code("4604")

        assert not match.found
        assert "which series" in match.gap

    def test_a_code_keeps_the_whole_title_the_database_splits(self):
        """Two series of one title: the code identifies the series, not the date."""

        def dated(code: str, date: str) -> dict:
            product = self.product(code, title="Uniformes militares", year="1975")
            product["attributes"].append(
                {"name": "Fecha De Emisión", "terms": [{"name": date}]}
            )
            return product

        first = dated("2236", "07-ene-75")
        later = dated("2277", "17-jul-75")
        series = [first, dated("2237", "07-ene-75"), later, dated("2278", "17-jul-75")]

        match = fesofi(
            self.handler([later], series, "1975", title="Uniformes militares")
        ).by_code("2277")

        assert [product["name"] for product in match.products] == [
            "2236",
            "2237",
            "2277",
            "2278",
        ]

    def test_an_empty_code_is_not_asked(self):
        match = fesofi(self.handler([], [])).by_code("  ")

        assert not match.found


class TestCovers:
    """First-day covers: a product of the store named after the stamps it covers."""

    @staticmethod
    def handler(products_by_word, seen=None):
        """A Store API whose product search answers by the word asked."""

        def answer(request: httpx.Request) -> httpx.Response:
            word = request.url.params.get("search", "")
            if seen is not None:
                seen.append(word)
            return httpx.Response(200, json=products_by_word.get(word, []))

        return answer

    @staticmethod
    def cover(name: str, sku: str = "1950005", format_: str = "170 x 100 mm") -> dict:
        return {
            "sku": sku,
            "name": name,
            "attributes": [{"name": "Formato", "terms": [{"name": format_}]}],
        }

    def test_a_cover_is_found_by_the_codes_it_carries(self):
        handler = self.handler(
            {"1080": [self.cover("1080/1079SPD")], "1079": [self.cover("1080/1079SPD")]}
        )

        covers = fesofi(handler).covers(["1080", "1079"])

        assert covers == [
            {
                "code": "SPD1080",
                "codes": ["1080", "1079"],
                "format": "170 x 100 mm",
                "sku": "1950005",
            }
        ]

    def test_the_same_cover_is_offered_once(self):
        handler = self.handler(
            {"1080": [self.cover("1080/1079SPD")], "1079": [self.cover("1080/1079SPD")]}
        )

        assert len(fesofi(handler).covers(["1080", "1079"])) == 1

    def test_a_product_that_is_not_a_cover_is_not_one(self):
        handler = self.handler({"1080": [self.cover("1080/1079")]})

        assert fesofi(handler).covers(["1080"]) == []

    def test_a_product_that_does_not_carry_the_code_is_not_one(self):
        handler = self.handler({"1080": [self.cover("1200/1199SPD")]})

        assert fesofi(handler).covers(["1080"]) == []

    def test_a_series_without_codes_asks_nothing(self):
        seen = []

        covers = fesofi(self.handler({}, seen)).covers(["", None])

        assert covers == []
        assert seen == []


class TestLookup:
    """Words in, product pages out."""

    def test_the_series_whose_name_contains_the_words_is_found(self):
        handler = router(
            year_terms=[{"id": 22648, "name": "1986"}],
            products=[
                {"permalink": "https://catalogodesellos.fesofi.es/producto/2884/"},
                {"permalink": "https://catalogodesellos.fesofi.es/producto/2883/"},
            ],
        )

        urls = fesofi(handler).find_product_urls("navidad 1986")

        assert urls == [
            "https://catalogodesellos.fesofi.es/producto/2884/",
            "https://catalogodesellos.fesofi.es/producto/2883/",
        ]

    def test_the_year_filters_the_products(self):
        seen = {}

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path.endswith("/attributes/22/terms"):
                return httpx.Response(200, json=[{"id": 22648, "name": "1986"}])
            if request.url.path.endswith("/products"):
                seen["params"] = dict(request.url.params)
                return httpx.Response(200, json=[])
            return httpx.Response(200, json=SERIES_TERMS["navidad"])

        fesofi(handler).find_product_urls("navidad", "1986")

        assert seen["params"]["attributes[1][attribute]"] == "pa_ano-de-emision"
        assert seen["params"]["attributes[1][term_id]"] == "22648"

    def test_all_the_words_beat_one_of_them(self):
        asked = []

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path.endswith("/products"):
                asked.append(dict(request.url.params)["attributes[0][term_id]"])
                return httpx.Response(200, json=[])
            if request.url.path.endswith("/attributes/22/terms"):
                return httpx.Response(200, json=[])
            word = request.url.params.get("search", "")
            return httpx.Response(200, json=SERIES_TERMS.get(word, []))

        fesofi(handler).find_product_urls("Castillos de España")

        # 4112 is "Castillos de España", the only term with both words: first.
        assert asked[0] == "4112"

    def test_a_candidate_without_products_lets_the_next_one_answer(self):
        """The 2007 "Castillos" series lives under a term without the "de España"."""
        asked = []

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path.endswith("/attributes/22/terms"):
                return httpx.Response(200, json=[{"id": 22621, "name": "2007"}])
            if request.url.path.endswith("/attributes/6/terms"):
                return httpx.Response(200, json=[])
            if request.url.path.endswith("/products"):
                params = dict(request.url.params)
                term = params["attributes[0][term_id]"]
                asked.append(term)
                if term == "4111":
                    return httpx.Response(
                        200,
                        json=[{"permalink": "https://catalogodesellos.fesofi.es/producto/4605/"}],
                    )
                return httpx.Response(200, json=[])
            word = request.url.params.get("search", "")
            return httpx.Response(200, json=SERIES_TERMS.get(word, []))

        urls = fesofi(handler).find_product_urls("castillos de españa 2007")

        # The best-covered term is asked first; when it has nothing in that year,
        # the next one answers.
        assert asked[0] == "4112"
        assert "4111" in asked
        assert urls == ["https://catalogodesellos.fesofi.es/producto/4605/"]

    def test_a_short_number_helps_pick_the_right_series(self):
        asked = []

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path.endswith("/products"):
                asked.append(dict(request.url.params)["attributes[0][term_id]"])
                return httpx.Response(200, json=[])
            if request.url.path.endswith("/attributes/22/terms"):
                return httpx.Response(200, json=[])
            word = request.url.params.get("search", "")
            return httpx.Response(200, json=SERIES_TERMS.get(word, []))

        fesofi(handler).find_product_urls("expo 92")

        # "Expo 92" (both words) is asked before "España exporta" (one).
        assert asked[0] == "5001"

    def test_nothing_matching_is_empty(self):
        handler = router()

        assert fesofi(handler).find_product_urls("zzzz") == []

    def test_a_series_without_products_in_that_year_yields_nothing(self):
        handler = router(
            year_terms=[{"id": 22648, "name": "1986"}],
            products=[],
        )

        assert fesofi(handler).find_product_urls("navidad 1986") == []

    def test_a_broken_catalogue_raises(self):
        handler = lambda request: httpx.Response(500, text="boom")

        with pytest.raises(SourceUnavailable):
            fesofi(handler).find_product_urls("navidad")

    def test_products_carry_their_attributes(self):
        handler = router(
            year_terms=[{"id": 22648, "name": "1986"}],
            products=[
                {
                    "name": "2884",
                    "permalink": "https://catalogodesellos.fesofi.es/producto/2884/",
                    "attributes": [
                        {"name": "Número EDIFIL", "terms": [{"name": "2868"}]},
                        {"name": "Título Serie", "terms": [{"name": "Navidad"}]},
                    ],
                }
            ],
        )

        products = fesofi(handler).find_products("navidad 1986")

        assert products[0]["name"] == "2884"
        assert products[0]["attributes"][0]["terms"][0]["name"] == "2868"
