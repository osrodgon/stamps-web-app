"""Tests for the maintenance commands and the app registry (D5b, 2026-11-30).

Nothing here touches the database: the destructive parts are mocked and what is
checked is the registry, the flags passed to `dumpdata`/`loaddata`, the refuse
paths and the content-type repair.
"""

import json
from io import StringIO
from pathlib import Path
from unittest.mock import MagicMock, call

import pytest
from django.apps import apps
from django.core.management.base import CommandError

from config_api.db_groups import AppGroups
from config_api.management.commands import (
    stamps_clear_data,
    stamps_db_backup,
    stamps_db_vacuum,
)
from config_api.management.commands.stamps_clear_data import (
    Command as ClearCommand,
)
from config_api.management.commands.stamps_db_backup import Command as BackupCommand
from config_api.management.commands.stamps_db_restore import Command as RestoreCommand
from config_api.management.commands.stamps_db_vacuum import (
    Command as VacuumCommand,
)


@pytest.fixture
def folder(tmp_path, monkeypatch) -> Path:
    """Put the backups of every command in a folder of the test's own."""
    monkeypatch.setattr(stamps_db_backup, "BACKUP_DIR", tmp_path)
    module = __import__(
        "config_api.management.commands.stamps_db_restore", fromlist=["BACKUP_DIR"]
    )
    monkeypatch.setattr(module, "BACKUP_DIR", tmp_path)
    return tmp_path


class TestRegistry:
    """One list for backup, restore and clear."""

    def test_the_three_modes(self) -> None:
        assert AppGroups.apps("system") == AppGroups.SYSTEM
        assert AppGroups.apps("stamps") == AppGroups.STAMPS
        assert AppGroups.apps("full") == AppGroups.SYSTEM + AppGroups.STAMPS

    def test_the_audit_trail_travels_with_the_stamps(self) -> None:
        """It was truncated but never backed up, so it was lost for good."""
        assert "datadesk" in AppGroups.apps("stamps")

    def test_the_project_settings_and_tokens_stay_inside(self) -> None:
        assert "users_api" in AppGroups.apps("stamps")
        assert "config_api" in AppGroups.apps("stamps")

    def test_an_app_without_models_is_not_carried_around(self) -> None:
        assert "health_api" not in AppGroups.apps("stamps")

    def test_every_installed_model_belongs_to_a_group(self) -> None:
        """A new app must be placed, or the commands would silently skip it."""
        with_models = {
            config.label
            for config in apps.get_app_configs()
            if list(config.get_models())
        }
        assert with_models <= AppGroups.labels(), (
            "not in any group: "
            f"{sorted(with_models - AppGroups.labels())}"
        )


class TestBackup:
    """A dump that can be loaded somewhere else."""

    def test_the_dump_uses_natural_keys_on_both_sides(self, folder, mocker) -> None:
        run = mocker.patch.object(stamps_db_backup, "call_command")

        BackupCommand(stdout=StringIO()).handle(name="probe", mode="system")

        _, kwargs = run.call_args
        assert kwargs["natural_foreign"] is True
        assert kwargs["natural_primary"] is True

    def test_stamps_carries_every_project_app(self, folder, mocker) -> None:
        run = mocker.patch.object(stamps_db_backup, "call_command")

        BackupCommand(stdout=StringIO()).handle(name="probe", mode="stamps")

        apps_dumped = run.call_args.args[1:]
        assert "datadesk" in apps_dumped
        assert "issues_api" in apps_dumped


class TestRestore:
    """Old dumps keep loading, and the target's content types stop colliding."""

    @staticmethod
    def fixture(folder: Path, objects: list[dict]) -> Path:
        path = folder / "probe__system.json"
        path.write_text(json.dumps(objects))
        return path

    @staticmethod
    def dump_with_content_types() -> list[dict]:
        return [
            {
                "model": "contenttypes.contenttype",
                "pk": 25,
                "fields": {"app_label": "datadesk", "model": "datadeskchange"},
            },
            {
                "model": "auth.permission",
                "fields": {
                    "name": "Can change",
                    "content_type": ["datadesk", "datadeskchange"],
                    "codename": "change_datadeskchange",
                },
            },
        ]

    def test_a_dump_with_content_types_clears_them_first(self, folder, mocker) -> None:
        self.fixture(folder, self.dump_with_content_types())
        run = mocker.patch(
            "config_api.management.commands.stamps_db_restore.call_command"
        )
        command = RestoreCommand(stdout=StringIO())
        command._clear_content_types = MagicMock(return_value=26)

        command.handle(name="probe", noinput=True, no_backup=True)

        command._clear_content_types.assert_called_once()
        assert run.call_args_list[-2:] == [
            call("loaddata", str(folder / "probe__system.json"), ignorenonexistent=True),
            call("migrate", interactive=False),
        ]

    def test_a_stamps_dump_leaves_the_content_types_alone(self, folder, mocker) -> None:
        self.fixture(
            folder,
            [{"model": "issues_api.issue", "pk": 1, "fields": {"name": "x"}}],
        )
        mocker.patch("config_api.management.commands.stamps_db_restore.call_command")
        command = RestoreCommand(stdout=StringIO())
        command._clear_content_types = MagicMock()

        command.handle(name="probe", noinput=True, no_backup=True)

        command._clear_content_types.assert_not_called()

    def test_the_safety_dump_comes_before_anything_else(self, folder, mocker) -> None:
        self.fixture(folder, self.dump_with_content_types())
        run = mocker.patch(
            "config_api.management.commands.stamps_db_restore.call_command"
        )
        command = RestoreCommand(stdout=StringIO())
        command._clear_content_types = MagicMock()

        command.handle(name="probe", noinput=True, no_backup=False)

        assert run.call_args_list[0].args[0] == "stamps_db_backup"

    def test_a_failed_safety_dump_stops_the_restore(self, folder, mocker) -> None:
        self.fixture(folder, self.dump_with_content_types())
        run = mocker.patch(
            "config_api.management.commands.stamps_db_restore.call_command",
            side_effect=CommandError("disco lleno"),
        )
        command = RestoreCommand(stdout=StringIO())
        command._clear_content_types = MagicMock()

        with pytest.raises(CommandError):
            command.handle(name="probe", noinput=True, no_backup=False)

        command._clear_content_types.assert_not_called()

    def test_a_name_does_not_match_by_substring(self, folder, mocker) -> None:
        """`*name*` could pick the wrong dump, and a restore does not guess."""
        (folder / "backup_20261127__full.json").write_text("[]")
        command = RestoreCommand(stdout=StringIO())

        with pytest.raises(CommandError):
            command._find_backup("backup_2026")

    def test_a_broken_file_is_reported(self, folder) -> None:
        path = folder / "probe__stamps.json"
        path.write_text("{not json")

        with pytest.raises(CommandError):
            RestoreCommand._read_fixture(path)


class TestVacuum:
    """VACUUM ANALYZE by default, VACUUM FULL only after confirmation."""

    @staticmethod
    def connection(mocker, vendor: str = "postgresql"):
        connection = mocker.patch.object(stamps_db_vacuum, "connection")
        connection.vendor = vendor
        connection.in_atomic_block = False
        connection.get_autocommit.return_value = True
        return connection

    def test_plain_vacuum_analyzes_without_asking(self, mocker) -> None:
        connection = self.connection(mocker)
        cursor = connection.cursor.return_value.__enter__.return_value

        VacuumCommand(stdout=StringIO()).handle(
            full=False, noinput=False, yes=False
        )

        assert cursor.execute.call_args.args[0] == "VACUUM (ANALYZE);"

    def test_full_vacuum_with_noinput_needs_yes(self, mocker) -> None:
        connection = self.connection(mocker)

        with pytest.raises(CommandError):
            VacuumCommand(stdout=StringIO()).handle(
                full=True, noinput=True, yes=False
            )

        connection.cursor.assert_not_called()

    def test_full_vacuum_runs_the_full_statement(self, mocker) -> None:
        connection = self.connection(mocker)
        cursor = connection.cursor.return_value.__enter__.return_value

        VacuumCommand(stdout=StringIO()).handle(full=True, noinput=True, yes=True)

        assert cursor.execute.call_args.args[0] == "VACUUM (FULL, ANALYZE);"

    def test_full_vacuum_interactive_can_be_refused(self, mocker) -> None:
        connection = self.connection(mocker)
        mocker.patch("builtins.input", return_value="n")

        with pytest.raises(CommandError):
            VacuumCommand(stdout=StringIO()).handle(
                full=True, noinput=False, yes=False
            )

        connection.cursor.assert_not_called()

    def test_full_vacuum_interactive_runs_on_yes(self, mocker) -> None:
        connection = self.connection(mocker)
        mocker.patch("builtins.input", return_value="y")

        VacuumCommand(stdout=StringIO()).handle(full=True, noinput=False, yes=False)

        connection.cursor.assert_called()

    def test_refuses_inside_a_transaction(self, mocker) -> None:
        connection = self.connection(mocker)
        connection.in_atomic_block = True

        with pytest.raises(CommandError):
            VacuumCommand(stdout=StringIO()).handle(
                full=False, noinput=False, yes=False
            )

        connection.cursor.assert_not_called()

    def test_sqlite_uses_plain_vacuum(self, mocker) -> None:
        connection = self.connection(mocker, vendor="sqlite")
        cursor = connection.cursor.return_value.__enter__.return_value

        VacuumCommand(stdout=StringIO()).handle(
            full=False, noinput=False, yes=False
        )

        assert cursor.execute.call_args.args[0] == "VACUUM;"

    def test_an_unsupported_engine_is_refused(self, mocker) -> None:
        self.connection(mocker, vendor="mysql")

        with pytest.raises(CommandError):
            VacuumCommand(stdout=StringIO()).handle(
                full=False, noinput=False, yes=False
            )


class TestClearData:
    """Only the catalogue goes, and never without saying so."""

    def test_the_tables_are_the_registrys(self) -> None:
        tables = ClearCommand.table_names()

        assert "datadesk_datadeskchange" in tables
        assert "issues_api_issue" in tables
        assert "auth_user" not in tables

    def test_noinput_without_yes_refuses(self, mocker) -> None:
        cursor = mocker.patch.object(stamps_clear_data, "connection")

        with pytest.raises(CommandError):
            ClearCommand(stdout=StringIO()).handle(noinput=True, yes=False)

        cursor.cursor.assert_not_called()

    def test_yes_truncates_the_catalogue_only(self, mocker) -> None:
        connection = mocker.patch.object(stamps_clear_data, "connection")
        cursor = connection.cursor.return_value.__enter__.return_value

        ClearCommand(stdout=StringIO()).handle(noinput=True, yes=True)

        query = cursor.execute.call_args.args[0]
        assert "issues_api_issue" in query
        assert "RESTART IDENTITY" in query
        assert "auth_user" not in query

    def test_the_interactive_path_offers_a_backup_first(self, mocker) -> None:
        connection = mocker.patch.object(stamps_clear_data, "connection")
        run = mocker.patch.object(stamps_clear_data, "call_command")
        mocker.patch("builtins.input", side_effect=["", "y"])

        ClearCommand(stdout=StringIO()).handle(noinput=False, yes=False)

        assert run.call_args.args[0] == "stamps_db_backup"
        connection.cursor.assert_called()

    def test_saying_no_stops_everything(self, mocker) -> None:
        connection = mocker.patch.object(stamps_clear_data, "connection")
        mocker.patch.object(stamps_clear_data, "call_command")
        mocker.patch("builtins.input", side_effect=["n", "n"])

        with pytest.raises(CommandError):
            ClearCommand(stdout=StringIO()).handle(noinput=False, yes=False)

        connection.cursor.assert_not_called()
