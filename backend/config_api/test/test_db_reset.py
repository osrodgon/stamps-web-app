"""Tests for `stamps_db_reset`, the last-resort rebuild (D5b, 2026-11-30).

The command drops every table, so `handle()` is never run against the test
database: the destructive parts are mocked and what is checked is the order,
the refusals and the file helpers.
"""

from io import StringIO
from pathlib import Path
from unittest.mock import MagicMock, call

import pytest
from django.core.management.base import CommandError

from config_api.management.commands.stamps_db_reset import Command


@pytest.fixture
def command() -> Command:
    """A command that writes nowhere."""
    return Command(stdout=StringIO(), stderr=StringIO())


class TestConfirmation:
    """The command must be impossible to trigger by accident."""

    def test_noinput_without_yes_refuses(self, command, mocker) -> None:
        mocker.patch.object(Command, "database_label", return_value='"db" on host')
        command._drop_tables = MagicMock()

        with pytest.raises(CommandError):
            command._confirm("db", noinput=True, accepted=False)

        command._drop_tables.assert_not_called()

    def test_noinput_with_yes_passes(self, command) -> None:
        command._confirm("db", noinput=True, accepted=True)

    def test_typing_the_name_passes(self, command, mocker) -> None:
        mocker.patch.object(Command, "database_label", return_value='"db" on host')
        mocker.patch("builtins.input", return_value="db")

        command._confirm("db", noinput=False, accepted=False)

    def test_another_name_refuses(self, command, mocker) -> None:
        mocker.patch.object(Command, "database_label", return_value='"db" on host')
        mocker.patch("builtins.input", return_value="production")

        with pytest.raises(CommandError):
            command._confirm("db", noinput=False, accepted=False)

    def test_an_empty_answer_refuses(self, command, mocker) -> None:
        """A stray Enter is the accident this guard exists for."""
        mocker.patch.object(Command, "database_label", return_value='"db" on host')
        mocker.patch("builtins.input", return_value="")

        with pytest.raises(CommandError):
            command._confirm("db", noinput=False, accepted=False)


class TestOrder:
    """Drop, rebuild, apply — in that order."""

    @pytest.fixture
    def steps(self, command, mocker) -> dict:
        mocker.patch.object(command, "_confirm")
        mocker.patch.object(command, "_drop_tables", return_value=12)
        mocker.patch.object(command, "_clean_migrations", return_value=20)
        return {
            "run": mocker.patch(
                "config_api.management.commands.stamps_db_reset.call_command"
            )
        }

    def test_the_four_steps_run_in_order(self, command, steps, mocker) -> None:
        mocker.patch.object(Command, "has_migrations", return_value=True)

        command.handle(noinput=True, yes=True, regenerate=True)

        command._drop_tables.assert_called_once()
        command._clean_migrations.assert_called_once()
        assert steps["run"].call_args_list == [
            call("makemigrations", verbosity=1),
            call("migrate", interactive=False),
        ]

    def test_committed_migrations_are_applied_as_they_are(
        self, command, steps, mocker
    ) -> None:
        mocker.patch.object(Command, "has_migrations", return_value=True)

        command.handle(noinput=True, yes=True, regenerate=False)

        command._drop_tables.assert_called_once()
        command._clean_migrations.assert_not_called()
        assert steps["run"].call_args_list == [call("migrate", interactive=False)]

    def test_no_migrations_and_no_flag_refuses_before_dropping(
        self, command, steps, mocker
    ) -> None:
        """Without migration files `migrate` would leave an empty database."""
        mocker.patch.object(Command, "has_migrations", return_value=False)

        with pytest.raises(CommandError):
            command.handle(noinput=True, yes=True, regenerate=False)

        command._drop_tables.assert_not_called()
        steps["run"].assert_not_called()

    def test_no_migrations_with_the_flag_regenerates_them(
        self, command, steps, mocker
    ) -> None:
        mocker.patch.object(Command, "has_migrations", return_value=False)

        command.handle(noinput=True, yes=True, regenerate=True)

        command._clean_migrations.assert_called_once()
        assert steps["run"].call_args_list[0] == call("makemigrations", verbosity=1)


class TestMigrationFiles:
    """Only the project's own migrations are touched."""

    @staticmethod
    def package(root: Path) -> Path:
        folder = root / "migrations"
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    def test_python_files_are_removed(self, tmp_path) -> None:
        folder = self.package(tmp_path)
        (folder / "0001_initial.py").write_text("")
        (folder / "0002_more.py").write_text("")

        assert [path.name for path in Command.migration_files(folder)] == [
            "0001_initial.py",
            "0002_more.py",
        ]

    def test_the_package_marker_is_kept(self, tmp_path) -> None:
        folder = self.package(tmp_path)
        (folder / "__init__.py").write_text("")

        assert Command.migration_files(folder) == []

    def test_other_files_are_kept(self, tmp_path) -> None:
        folder = self.package(tmp_path)
        (folder / "notes.txt").write_text("")
        (folder / "__pycache__").mkdir()

        assert Command.migration_files(folder) == []

    def test_a_sitepackage_is_not_the_project(self, tmp_path) -> None:
        folder = self.package(tmp_path)

        assert Command._is_project_folder(folder) is False

    def test_a_folder_inside_the_project_is_its_own(self, tmp_path, settings) -> None:
        settings.BASE_DIR = tmp_path
        folder = self.package(tmp_path / "issues_api")

        assert Command._is_project_folder(folder) is True


class TestConnections:
    """The workers have to let go of the tables before they are dropped."""

    def test_sqlite_has_nothing_to_terminate(self, command, mocker) -> None:
        connection = mocker.patch(
            "config_api.management.commands.stamps_db_reset.connection"
        )
        connection.vendor = "sqlite"

        command._close_other_connections()

        connection.cursor.assert_not_called()
