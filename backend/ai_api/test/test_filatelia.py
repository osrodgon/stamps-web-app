"""Tests for the price source (plan step A7).

`filatelia.online` answers with asking prices and a condition; getting either wrong
is worse than not asking, so both are pinned here.
"""

from decimal import Decimal

import httpx
import pytest

from ai_api.sources.filatelia import FilateliaCatalogue
from ai_api.sources.http import HttpClient


ROOT = "https://filatelia.online/wp-json/wc/store/v1"


def product(name="Prueba Oficial 100", price="1000", estado="Nuevo (sin circular), Sin charnela", year="2009"):
    """One shop product, the way the Store API returns it."""
    return {
        "id": 6210,
        "name": name,
        "permalink": "https://filatelia.online/tienda/sello/prueba-oficial-100/",
        "prices": {
            "price": price,
            "currency_code": "EUR",
            "currency_minor_unit": 2,
        },
        "attributes": [
            {"name": "Nº Edifil", "terms": [{"name": "100"}]},
            {"name": "Estado", "terms": [{"name": estado}]},
            {"name": "Año", "terms": [{"name": year}]},
        ],
    }


def shop(handler) -> FilateliaCatalogue:
    """The shop over a fake transport."""
    client = HttpClient(
        allowed_hosts=["filatelia.online"],
        transport=httpx.MockTransport(handler),
        cache_ttl=0,
    )
    return FilateliaCatalogue(client=client)


def router(term_id=429, products=None, year_term=7):
    """Answer the three calls the source makes."""
    products = products if products is not None else [product()]

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/attributes/45/terms"):
            return httpx.Response(
                200, json=[{"id": term_id, "name": "100"}] if term_id else []
            )
        if request.url.path.endswith("/attributes/2/terms"):
            return httpx.Response(
                200,
                json=[{"id": year_term, "name": "2009"}] if year_term is not None else [],
            )
        if request.url.path.endswith("/products"):
            return httpx.Response(200, json=products)
        return httpx.Response(404)

    return handler


class TestPrices:
    """A code in, one observation per product out."""

    def test_a_price_becomes_an_observation(self):
        observations = shop(router()).prices("100")

        assert len(observations) == 1
        observation = observations[0]
        assert observation.price == Decimal("10.00")  # minor units: 1000 = 10.00 €
        assert observation.currency == "EUR"
        assert observation.kind == "ask"
        assert observation.subject_code == "100"
        assert observation.url.startswith("https://filatelia.online/")

    def test_an_unstocked_code_is_no_answer(self):
        assert shop(router(term_id=None)).prices("2867") == []

    def test_an_empty_code_asks_nothing(self):
        calls = []
        handler = lambda request: calls.append(request.url) or httpx.Response(200, json=[])

        assert shop(handler).prices("") == []
        assert calls == []

    def test_a_product_without_a_price_is_not_zero(self):
        observations = shop(router(products=[product(price="")])).prices("100")

        assert observations == []

    def test_the_year_is_used_as_a_filter(self):
        seen = {}

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path.endswith("/products"):
                seen.update(dict(request.url.params))
            return router()(request)

        shop(handler).prices("100", "2009")

        assert seen["attributes[1][attribute]"] == "pa_sello-ano"
        assert seen["attributes[1][term_id]"] == "7"


class TestCondition:
    """The shop's wording decides which condition the price belongs to."""

    @pytest.mark.parametrize(
        "estado,condition",
        [
            ("Nuevo (sin circular), Sin charnela", "mnh"),
            ("Nuevo, sin fijasellos", "mnh"),
            ("Nuevo con charnela", "mh"),
            ("Nuevo con fijasellos", "mh"),
            ("Usado", "used"),
            ("Usado, matasellado", "used"),
            ("Sin datos", "unknown"),
            ("", "unknown"),
        ],
    )
    def test_the_wording_is_mapped(self, estado, condition):
        assert FilateliaCatalogue.condition_of(estado) == condition

    def test_the_observation_carries_the_condition(self):
        observations = shop(router(products=[product(estado="Usado")])).prices("100")

        assert observations[0].condition == "used"

    def test_an_unknown_condition_is_kept_as_unknown(self):
        observations = shop(router(products=[product(estado="")])).prices("100")

        assert observations[0].condition == "unknown"


def proof_product(
    sku: str = "PRUEBA OFICIAL 21",
    name: str = "Prueba Oficial 21 &#8211; EXFILNA 90 Zaragoza &#8211; Año 1990",
    short: str = "Prueba Oficial de Artista número 21. EXFILNA 1990",
    description: str = (
        "<p>Fecha de puesta en circulación: 25 de mayo de 1990</p>"
    ),
    edifil: str = "21",
    year: str = "1990",
) -> dict:
    """One official-proof product as the Store API returns it."""
    return {
        "id": 1,
        "sku": sku,
        "name": name,
        "permalink": "https://filatelia.online/tienda/sello/prueba/",
        "short_description": short,
        "description": description,
        "attributes": [
            {"name": "Nº Edifil", "terms": [{"name": edifil}]},
            {"name": "Año", "terms": [{"name": year}]},
        ],
    }


def proof_router(products=None, year_term=7):
    """Answer the year-term and category calls the proofs lookup makes."""
    products = products if products is not None else [proof_product()]

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/attributes/2/terms"):
            wanted = request.url.params.get("search", "1990")
            return httpx.Response(
                200,
                json=[{"id": year_term, "name": wanted}]
                if year_term is not None
                else [],
            )
        if request.url.path.endswith("/products"):
            return httpx.Response(200, json=products)
        return httpx.Response(404)

    return handler


class TestProofs:
    """Official proofs are looked up in their category by year and date."""

    def test_a_proof_carries_its_po_code_type_and_date(self):
        rows = shop(proof_router()).proofs("Exfilna 90", "1990-05-25")

        assert rows == [
            {
                "code": "PO21",
                "number": "21",
                "title": "EXFILNA 90 Zaragoza",
                "type": "Prueba de artista",
                "date": "1990-05-25",
                "sku": "PRUEBA OFICIAL 21",
                "description": "",
                "print_type": "",
                "printer": "",
                "total_printed": None,
                "perforation": "",
                "format": "",
            }
        ]

    def test_the_technical_details_and_description_are_read(self):
        description = (
            "<h2>Monasterio de San Millán de Yuso</h2>"
            "<p><strong>Prueba Oficial de Artista número 70</strong> "
            "(catálogo Edifil), del año 1999.</p>"
            "<h2>Bienes Culturales y Naturales Patrimonio Mundial "
            "de la Humanidad.</h2>"
            "<p>La <strong>UNESCO</strong> incluyó los Monasterios riojanos.</p>"
            "<p>San Millán de Yuso se alza en un profundo valle.</p>"
            "<h2>Datos técnicos de la Prueba Oficial nº 70</h2>"
            "<ul>"
            "<li>Fecha de puesta en circulación: 8 de octubre de 1999</li>"
            "<li>Procedimiento de impresión: Calcografía y Offset</li>"
            "<li>Impresas en la F.N.M.T.</li>"
            "<li>Dentado: sin dentar</li>"
            "<li>Formato: 106 x 78 mm ( horizontal )</li>"
            "<li>Tirada: 55.000</li>"
            "<li>Nº Control en el anverso</li>"
            "</ul>"
        )
        product = proof_product(
            sku="PRUEBA OFICIAL 70",
            name="Prueba Oficial 70 &#8211; Monasterio de San Millán de Yuso "
            "&#8211; Año 1999",
            description=description,
            edifil="70",
            year="1999",
        )

        rows = shop(proof_router([product])).proofs(
            "Monasterio de San Millán de Yuso", "1999-10-08"
        )

        row = rows[0]
        assert row["description"] == (
            "La UNESCO incluyó los Monasterios riojanos. "
            "San Millán de Yuso se alza en un profundo valle."
        )
        assert row["print_type"] == "Calcografía + Offset"
        assert row["printer"] == "Fábrica Nacional de Moneda y Timbre"
        assert row["total_printed"] == 55000
        assert row["perforation"] == "Sin dentar"
        assert row["format"] == "106 x 78 mm (horizontal)"

    def test_the_category_and_year_are_asked(self):
        seen = {}

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path.endswith("/products"):
                seen.update(dict(request.url.params))
            return proof_router()(request)

        shop(handler).proofs("Exfilna 90", "1990-05-25")

        assert seen["category"] == "114"
        assert seen["attributes[0][attribute]"] == "pa_sello-ano"
        assert seen["attributes[0][term_id]"] == "7"

    def test_lujo_and_artista_are_kept_and_color_is_skipped(self):
        products = [
            proof_product(edifil="82", sku="PRUEBA OFICIAL 82",
                          name="Prueba Oficial 82 &#8211; Centenario &#8211; Año 1990",
                          short="Prueba Oficial de Lujo nº 20, nº 82."),
            proof_product(edifil="95", sku="PRUEBA OFICIAL 95",
                          name="Prueba Oficial 95 &#8211; Vidrieras &#8211; Año 1990",
                          short="Prueba Oficial de Color número 95."),
            proof_product(edifil="", sku="PESP",
                          name="Pruebas Oficiales de España por Años Completos"),
        ]

        rows = shop(proof_router(products)).proofs(
            "Centenario", "1990-05-25"
        )

        assert [(row["code"], row["type"]) for row in rows] == [
            ("PO82", "Prueba de lujo")
        ]

    def test_a_proof_for_another_date_is_not_matched(self):
        product = proof_product(
            edifil="26",
            sku="PRUEBA OFICIAL 26",
            name="Prueba Oficial 26 &#8211; OLYMPHILEX 92 Barcelona &#8211; Año 1990",
            short="Prueba Oficial de Artista número 26 OLYMPHILEX 92",
            description="<p>Fecha de puesta en circulación: 29 de julio de 1992</p>",
        )

        rows = shop(proof_router([product], year_term=60)).proofs(
            "Barcelona 92", "1992-03-06"
        )

        assert rows == []

    def test_a_multi_number_proof_keeps_both_numbers_in_the_code(self):
        product = proof_product(
            edifil="12, 13",
            sku="PRUEBA OFICIAL 12-13",
            name="Prueba Oficial 12/13 &#8211; ESPAMER 87 &#8211; Año 1990",
            short="Prueba Oficial número 12 y 13.",
            description="<p>Fecha de puesta en circulación: 2 de octubre de 1990</p>",
        )

        rows = shop(proof_router([product])).proofs("Espamer 87", "1990-10-02")

        assert rows[0]["code"] == "PO12/13"

    def test_a_year_is_required_to_ask(self):
        calls = []
        handler = lambda request: calls.append(request.url) or httpx.Response(200, json=[])

        assert shop(handler).proofs("Exfilna 90", "") == []
        assert calls == []
