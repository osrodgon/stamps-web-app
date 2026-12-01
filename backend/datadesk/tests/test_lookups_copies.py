"""S19/S30 extended: a condition and a location are reference tables too.

They are not attributes of a series — they belong to the copy the user owns — so
they carry no workbench link and their count is copies, not series. Everything
else the screen does (rename, merge, delete) works the same, which is what this
file pins: the registry decides, and the service has to cope with a model that
has no `updated_at`.
"""

import pytest

from collection_items_api.models import CollectionItem
from collections_api.models import Collection
from condition_types_api.models import ConditionType
from datadesk.lookups import (
    filter_params,
    lookup_page,
    merge_lookups,
    rename_lookup,
)
from datadesk.registry import LOOKUPS
from datadesk.views.lookups import lookup_config
from issues_api.models import Issue
from locations_api.models import Location
from stamps_api.models import Stamp
from users_api.models import UserCollection
from years_api.models import Year


@pytest.fixture
def owner(db) -> UserCollection:
    """The user the copies belong to."""
    return UserCollection.objects.create(
        username="owner",
        email="owner@example.com",
        password_hash="x",
        first_name="Owner",
        last_name="Test",
    )


@pytest.fixture
def writer(db, django_user_model):
    """The user the service is called as."""
    return django_user_model.objects.create_user(
        username="writer", password="s3cret-pass", is_staff=True
    )


@pytest.fixture
def copy_stamp(db) -> Stamp:
    """One stamp, inside one series, so a copy can point at it."""
    issue = Issue.objects.create(year=Year.objects.create(year=1987), name="Serie")
    return Stamp.objects.create(issue=issue, name="Sello", face_value="1")


@pytest.fixture
def copies(db, owner, copy_stamp) -> Collection:
    """Two copies with a condition and a location each."""
    collection = Collection.objects.create(name="Mía", user=owner)
    condition = ConditionType.objects.get(name="Nuevo")
    location = Location.objects.get(name="Álbum")
    second = Stamp.objects.create(
        issue=copy_stamp.issue, name="Sello 2", face_value="1"
    )
    for stamp in (copy_stamp, second):
        CollectionItem.objects.create(
            collection=collection,
            stamp=stamp,
            condition_type=condition,
            location=location,
        )
    return collection


@pytest.mark.django_db
class TestTheRegistry:
    """Two more tables, and they say what they are not."""

    def test_the_two_are_registered(self) -> None:
        assert LOOKUPS["condition"].model is ConditionType
        assert LOOKUPS["location"].model is Location

    def test_they_are_not_series_attributes(self) -> None:
        assert LOOKUPS["condition"].series_linked is False
        assert LOOKUPS["location"].series_linked is False

    def test_the_others_still_are(self) -> None:
        assert LOOKUPS["artist"].series_linked is True


@pytest.mark.django_db
class TestTheGrid:
    """The count is copies, and there is no list of series behind it."""

    def test_the_usage_counts_the_copies(self, copies) -> None:
        row = next(
            r for r in lookup_page("condition").rows if r["name"] == "Nuevo"
        )

        assert row["usage"] == 2

    def test_there_is_no_series_and_no_filter(self, copies) -> None:
        row = next(
            r for r in lookup_page("condition").rows if r["name"] == "Nuevo"
        )

        assert row["series"] == 0
        assert row["filter"] == {}

    def test_a_location_says_the_same(self, copies) -> None:
        row = next(r for r in lookup_page("location").rows if r["name"] == "Álbum")

        assert row["usage"] == 2
        assert filter_params("location", row) == {}


@pytest.mark.django_db
class TestTheTwoLabels:
    """The row carries both names, and DataDesk can keep both."""

    def test_the_grid_sends_the_english_label(self, copies) -> None:
        row = next(
            r for r in lookup_page("location").rows if r["name"] == "Álbum"
        )

        assert row["name_en"] == "Album"

    def test_renaming_writes_both(self, copies, writer) -> None:
        location = Location.objects.get(name="Álbum")

        row = rename_lookup(
            "location", location.pk, "Estantería", writer, english="Shelf"
        )

        assert row["name"] == "Estantería"
        assert row["name_en"] == "Shelf"

    def test_renaming_the_spanish_one_keeps_the_english(self, copies, writer) -> None:
        location = Location.objects.get(name="Álbum")

        rename_lookup("location", location.pk, "Caja", writer, english="Album")

        assert Location.objects.get(pk=location.pk).name_en == "Album"

    def test_the_english_label_can_be_emptied(self, copies, writer) -> None:
        """Empty is allowed: the screens fall back to the Spanish one."""
        condition = ConditionType.objects.get(name="Usado")

        row = rename_lookup("condition", condition.pk, "Usado", writer, english="")

        assert row["name_en"] == ""

    def test_writing_the_same_pair_is_not_a_change(self, copies, writer) -> None:
        from datadesk.models import DataDeskChange

        condition = ConditionType.objects.get(name="Nuevo")
        before = DataDeskChange.objects.count()

        rename_lookup("condition", condition.pk, "Nuevo", writer, english="New")

        assert DataDeskChange.objects.count() == before


@pytest.mark.django_db
class TestTheScreen:
    """The grid is told to show the English column, and what to call it."""

    def test_the_condition_table_shows_two_columns(self, mounted) -> None:
        config = lookup_config("condition")

        assert config["translated"] is True
        assert config["texts"]["english"] == "English"

    def test_a_table_without_translation_does_not(self, mounted) -> None:
        config = lookup_config("artist")

        assert config["translated"] is False


@pytest.mark.django_db
class TestMerging:
    """A `CollectionItem` has no `updated_at`: the merge must not need one."""

    def test_the_copies_move_to_the_surviving_condition(
        self, copies, writer
    ) -> None:
        nuevo = ConditionType.objects.get(name="Nuevo")
        usado = ConditionType.objects.get(name="Usado")

        result = merge_lookups("condition", nuevo.pk, usado.pk, "a", writer)

        assert result.moved == 2
        assert CollectionItem.objects.filter(condition_type=usado).count() == 2
        assert ConditionType.objects.filter(name="Nuevo").exists() is False
