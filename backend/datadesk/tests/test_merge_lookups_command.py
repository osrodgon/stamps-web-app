"""The production cleanup for case-duplicate rows of the reference tables."""

from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from colors_api.models import Color
from datadesk.models import DataDeskChange
from issues_api.models import Issue
from stamp_types_api.models import StampType
from stamps_api.models import Stamp
from years_api.models import Year


@pytest.fixture
def duplicates(db) -> dict:
    """A colour and a stamp type repeated only by case, both in use."""
    year = Year.objects.create(year=1987)
    upper = StampType.objects.create(name="Sello")
    lower = StampType.objects.create(name="sello")
    issue = Issue.objects.create(year=year, name="Serie", stamp_type=lower)
    Issue.objects.create(year=year, name="Otra serie", stamp_type=upper)
    negro = Color.objects.create(name="Negro")
    lower = Color.objects.create(name="negro")
    first = Stamp.objects.create(issue=issue, name="Uno", face_value="1")
    second = Stamp.objects.create(issue=issue, name="Dos", face_value="1")
    first.colors.set([negro])
    second.colors.set([negro, lower])
    return {
        "issue": issue,
        "upper_type": upper,
        "lower_type": lower,
        "negro": negro,
        "lower": lower,
        "first": first,
        "second": second,
    }


def run(*args: str) -> str:
    """Runs the command and returns what it printed."""
    out = StringIO()
    call_command("datadesk_merge_lookups", *args, stdout=out)
    return out.getvalue()


@pytest.mark.django_db
class TestDryRun:
    """Without --apply the command only lists the duplicates."""

    def test_lists_the_duplicates_and_changes_nothing(self, duplicates) -> None:
        output = run()

        assert "color:" in output
        assert "stamp_type:" in output
        assert Color.objects.count() == 2
        assert StampType.objects.count() == 2
        assert DataDeskChange.objects.count() == 0

    def test_a_single_key_checks_only_that_table(self, duplicates) -> None:
        output = run("color")

        assert "color:" in output
        assert "stamp_type:" not in output

    def test_an_unknown_key_is_refused(self, db) -> None:
        with pytest.raises(CommandError):
            run("planet")

    def test_no_duplicates_says_so(self, db) -> None:
        Color.objects.create(name="Negro")

        assert "No duplicate lookup rows found." in run("color")


@pytest.mark.django_db
class TestApply:
    """--apply merges every duplicate into its survivor."""

    def test_merges_into_the_most_used_and_keeps_references(
        self, duplicates
    ) -> None:
        output = run("--apply")

        assert "Merged 2 duplicate row(s)." in output
        colours = list(Color.objects.all())
        assert [row.name for row in colours] == ["Negro"]
        assert [row.name for row in StampType.objects.all()] == ["Sello"]
        duplicates["issue"].refresh_from_db()
        assert duplicates["issue"].stamp_type.name == "Sello"
        for stamp in (duplicates["first"], duplicates["second"]):
            assert list(stamp.colors.values_list("name", flat=True)) == ["Negro"]

    def test_the_merge_is_audited(self, duplicates) -> None:
        run("--apply")

        merges = DataDeskChange.objects.filter(operation=DataDeskChange.MERGE)
        assert merges.count() == 2
        assert all(change.user is None for change in merges)

    def test_running_it_again_finds_nothing(self, duplicates) -> None:
        run("--apply")

        assert "No duplicate lookup rows found." in run("--apply")
        assert Color.objects.count() == 1
        assert StampType.objects.count() == 1
