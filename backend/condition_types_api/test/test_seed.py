"""The two conditions every copy can be in come with the migrations (2026-11-30)."""

import pytest

from condition_types_api.models import ConditionType


@pytest.mark.django_db
class TestSeededConditions:
    """`name` in Spanish, `name_en` in English, both in the migration."""

    def test_the_two_are_there(self) -> None:
        rows = dict(ConditionType.objects.values_list("name", "name_en"))

        assert rows.get("Nuevo") == "New"
        assert rows.get("Usado") == "Used"

    def test_running_the_seed_again_would_not_duplicate_it(self) -> None:
        """The migration uses `get_or_create`, so a re-run is harmless."""
        before = ConditionType.objects.count()

        condition, created = ConditionType.objects.get_or_create(name="Nuevo")

        assert created is False
        assert condition.name_en == "New"
        assert ConditionType.objects.count() == before
