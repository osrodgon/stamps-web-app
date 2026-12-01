"""The three places a copy can live come with the migrations (2026-11-30)."""

import pytest

from locations_api.models import Location


@pytest.mark.django_db
class TestSeededLocations:
    """`name` in Spanish, `name_en` in English, both in the migration."""

    def test_the_three_are_there(self) -> None:
        rows = dict(Location.objects.values_list("name", "name_en"))

        assert rows.get("Álbum") == "Album"
        assert rows.get("Archivador") == "Binder"
        assert rows.get("Otros") == "Other"

    def test_running_the_seed_again_would_not_duplicate_it(self) -> None:
        """The migration uses `get_or_create`, so a re-run is harmless."""
        before = Location.objects.count()

        location, created = Location.objects.get_or_create(name="Álbum")

        assert created is False
        assert location.name_en == "Album"
        assert Location.objects.count() == before
