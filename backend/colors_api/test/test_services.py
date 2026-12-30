"""The shared colour-name parser used by research, imports and collection ingest."""

from colors_api.services import ColorNames


class TestColorNamesSplit:
    """Compound source strings become individual, capitalised colour names."""

    def test_conjunction_splits_two_colours(self) -> None:
        assert ColorNames.split("Azul cobalto y Oro") == [
            "Azul cobalto",
            "Oro",
        ]

    def test_lowercase_part_gets_its_first_letter_capitalised(self) -> None:
        assert ColorNames.split("Azul cobalto y oro") == ["Azul cobalto", "Oro"]

    def test_commas_and_conjunctions_combine(self) -> None:
        assert ColorNames.split("rojo, verde y azul") == [
            "Rojo",
            "Verde",
            "Azul",
        ]

    def test_spanish_e_conjunction_is_split(self) -> None:
        assert ColorNames.split("Plata e Hierro") == ["Plata", "Hierro"]

    def test_duplicates_are_folded_ignoring_case_and_accents(self) -> None:
        assert ColorNames.split("Carmín y carmin") == ["Carmín"]

    def test_a_plain_colour_stays_one(self) -> None:
        assert ColorNames.split("Azul oscuro") == ["Azul oscuro"]

    def test_empty_values_return_no_colours(self) -> None:
        assert ColorNames.split("") == []
        assert ColorNames.split(None) == []
        assert ColorNames.split("n/a") == []


class TestColorNamesAtomic:
    """Multi-colour terms describe the stamp as a whole and stay one row."""

    def test_multicolor_with_conjunction_stays_whole(self) -> None:
        value = "Multicolor (tonos rojizos y ocres)"

        assert ColorNames.split(value) == [value]

    def test_policromia_variants_stay_whole(self) -> None:
        for value in (
            "Policromía (tonos azules, dorados y rojos)",
            "Policromático (tonos ocre, verde y azul)",
        ):
            assert ColorNames.split(value) == [value]

    def test_multicolor_over_a_background_stays_whole(self) -> None:
        value = "Multicolor sobre fondo amarillento con sobrecarga negra"

        assert ColorNames.split(value) == [value]

    def test_cuatricomia_stays_whole(self) -> None:
        assert ColorNames.split("Cuatricomía") == ["Cuatricomía"]


class TestColorNamesHelpers:
    """The display text and id resolution reuse the same split rule."""

    def test_text_joins_the_split_names(self) -> None:
        assert ColorNames.text("Azul cobalto y oro") == "Azul cobalto, Oro"

    def test_ids_resolve_each_name_through_color_lookup(self) -> None:
        calls = []

        def resolve(key: str, name: str) -> int:
            calls.append((key, name))
            return len(calls)

        assert ColorNames.ids("Azul cobalto y Oro", resolve) == [1, 2]
        assert calls == [
            ("color", "Azul cobalto"),
            ("color", "Oro"),
        ]

    def test_ids_deduplicate_the_resolved_rows(self) -> None:
        assert ColorNames.ids("Rojo y rojo", lambda key, name: 7) == [7]
