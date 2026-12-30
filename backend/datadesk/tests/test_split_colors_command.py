"""The production cleanup for compound colour rows written by research."""

from io import StringIO

import pytest
from django.core.management import call_command

from colors_api.models import Color
from datadesk.models import DataDeskChange
from issues_api.models import Issue
from stamps_api.models import Stamp
from years_api.models import Year


@pytest.fixture
def compound(db) -> dict:
    """A compound colour in use, another stamp already carrying one part, and a multi-colour term."""
    year = Year.objects.create(year=1995)
    issue = Issue.objects.create(year=year, name="Serie")
    blue = Color.objects.create(name="Azul cobalto")
    gold = Color.objects.create(name="Oro")
    joined = Color.objects.create(name="Azul cobalto y oro")
    multi = Color.objects.create(name="Multicolor (tonos rojizos y ocres)")

    first = Stamp.objects.create(issue=issue, name="Uno", face_value="1")
    first.colors.set([joined])
    second = Stamp.objects.create(issue=issue, name="Dos", face_value="1")
    second.colors.set([joined, blue])
    multicolour = Stamp.objects.create(issue=issue, name="Tres", face_value="1")
    multicolour.colors.set([multi])
    return {
        "blue": blue,
        "gold": gold,
        "joined": joined,
        "multi": multi,
        "first": first,
        "second": second,
        "multicolour": multicolour,
    }


class CommandRunner:
    """Runs the split command and returns what it printed."""

    @staticmethod
    def run(*args: str) -> str:
        """Invoke ``datadesk_split_colors`` with ``args`` and capture output."""
        out = StringIO()
        call_command("datadesk_split_colors", *args, stdout=out)
        return out.getvalue()


@pytest.mark.django_db
class TestDryRun:
    """Without --apply the command only lists the compound rows."""

    def test_lists_the_rows_and_changes_nothing(self, compound) -> None:
        output = CommandRunner.run()

        assert "Azul cobalto y oro" in output
        assert "2 stamps" in output
        assert "Azul cobalto, Oro" in output
        assert "Multicolor" not in output
        assert Color.objects.filter(pk=compound["joined"].pk).exists()
        assert set(
            compound["first"].colors.values_list("name", flat=True)
        ) == {"Azul cobalto y oro"}
        assert DataDeskChange.objects.count() == 0

    def test_no_compound_rows_says_so(self, db) -> None:
        Color.objects.create(name="Multicolor (tonos rojizos y ocres)")

        assert "No compound colour rows found." in CommandRunner.run()


@pytest.mark.django_db
class TestApply:
    """--apply splits every compound row and reassigns its stamps."""

    def test_moves_stamps_to_the_individual_colours(self, compound) -> None:
        output = CommandRunner.run("--apply")

        assert "Split 1 colour row(s)." in output
        assert not Color.objects.filter(pk=compound["joined"].pk).exists()
        assert list(
            compound["first"].colors.values_list("name", flat=True)
        ) == ["Azul cobalto", "Oro"]
        assert set(
            compound["second"].colors.values_list("name", flat=True)
        ) == {"Azul cobalto", "Oro"}
        assert list(
            compound["multicolour"].colors.values_list("name", flat=True)
        ) == ["Multicolor (tonos rojizos y ocres)"]
        assert set(Color.objects.values_list("name", flat=True)) == {
            "Azul cobalto",
            "Oro",
            "Multicolor (tonos rojizos y ocres)",
        }

    def test_the_split_is_audited(self, compound) -> None:
        CommandRunner.run("--apply")

        changes = DataDeskChange.objects.all()
        assert changes.filter(operation=DataDeskChange.UPDATE).count() == 2
        assert changes.filter(operation=DataDeskChange.DELETE).count() == 1
        assert all(change.user is None for change in changes)

    def test_running_it_again_finds_nothing(self, compound) -> None:
        CommandRunner.run("--apply")

        assert "No compound colour rows found." in CommandRunner.run("--apply")
        assert Color.objects.count() == 3
