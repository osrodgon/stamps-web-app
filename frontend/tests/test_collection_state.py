"""The collection state carried through the valuation screens."""

from core.collection_state import CollectionListState


class TestCollectionListState:
    def test_it_reads_the_query(self) -> None:
        state = CollectionListState.from_query(
            {
                "name": "Isabel",
                "year": "1975-1980",
                "sort": "name",
                "completion": "open",
                "page": "2",
                "size": "30",
            }
        )

        assert state.name == "Isabel"
        assert state.year == "1975-1980"
        assert state.sort == "name"
        assert state.completion == "open"
        assert state.page == 2
        assert state.size == 30

    def test_loaded_rows_travel_in_the_query(self) -> None:
        state = CollectionListState.from_query({"loaded": "40"})

        assert state.loaded == 40
        assert state.query()["loaded"] == 40

    def test_loaded_rows_stay_out_when_zero(self) -> None:
        state = CollectionListState.from_query({})

        assert state.loaded == 0
        assert "loaded" not in state.query()

    def test_invalid_loaded_rows_fall_back_to_zero(self) -> None:
        assert CollectionListState.from_query({"loaded": "abc"}).loaded == 0
        assert CollectionListState.from_query({"loaded": "-5"}).loaded == 0

    def test_scroll_offset_travels_in_the_query(self) -> None:
        state = CollectionListState.from_query({"scroll": "420"})

        assert state.scroll == 420
        assert state.query()["scroll"] == 420

    def test_scroll_offset_stays_out_when_zero(self) -> None:
        state = CollectionListState.from_query({})

        assert state.scroll == 0
        assert "scroll" not in state.query()

    def test_invalid_scroll_offset_falls_back_to_zero(self) -> None:
        assert CollectionListState.from_query({"scroll": "abc"}).scroll == 0
        assert CollectionListState.from_query({"scroll": "-5"}).scroll == 0

    def test_it_uses_the_defaults_when_absent(self) -> None:
        state = CollectionListState.from_query({})

        assert state.name == ""
        assert state.sort == "date_asc"
        assert state.completion == "all"
        assert state.page == 1
        assert state.size == 5

    def test_it_builds_the_collection_route(self) -> None:
        state = CollectionListState(
            name="Isabel", sort="name", completion="open", page=2, size=30
        )

        route = state.collection_route(7)

        assert route.startswith("/collections/7?")
        assert "name=Isabel" in route
        assert "sort=name" in route
        assert "completion=open" in route
        assert "page=2" in route
        assert "size=30" in route

    def test_it_builds_a_valuation_route(self) -> None:
        state = CollectionListState(name="Isabel", page=2)

        route = state.valuation_route(7, "stamps")

        assert route.startswith("/collections/7/valuation/stamps?")
        assert "name=Isabel" in route
        assert "page=2" in route

    def test_the_year_filter_splits_into_its_boxes(self) -> None:
        assert CollectionListState(year="1975-1980").year_parts() == (
            "1975",
            "1980",
        )
        assert CollectionListState(year="1975").year_parts() == ("1975", "")
        assert CollectionListState(year="").year_parts() == ("", "")
