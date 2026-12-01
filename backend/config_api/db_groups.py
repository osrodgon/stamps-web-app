"""Which apps each database group holds, for backup, restore and clear.

One list for the three commands. They used to keep their own copy and drifted:
`datadesk` was truncated by `stamps_clear_data` (it enumerates the installed
apps) but absent from every `stamps` backup, so the audit trail could be wiped
and never restored; `health_api`, which has no models, was carried around for
nothing.
"""

from __future__ import annotations


class AppGroups:
    """The two families of apps the maintenance commands work with."""

    #: Django's own tables: users, permissions, content types, sessions, keys.
    SYSTEM: tuple[str, ...] = (
        "admin",
        "auth",
        "contenttypes",
        "sessions",
        "rest_framework_api_key",
    )

    #: The catalogue and everything derived from it, `datadesk`'s audit included.
    STAMPS: tuple[str, ...] = (
        "config_api",
        "stamp_types_api",
        "locations_api",
        "print_types_api",
        "countries_api",
        "colors_api",
        "stamps_api",
        "issues_api",
        "years_api",
        "collections_api",
        "collection_items_api",
        "condition_types_api",
        "users_api",
        "artists_api",
        "paper_types_api",
        "printers_api",
        "ai_api",
        "datadesk",
    )

    #: What each `--mode` of the backup and the restore means.
    MODES: dict[str, tuple[str, ...]] = {
        "system": SYSTEM,
        "stamps": STAMPS,
        "full": SYSTEM + STAMPS,
    }

    @classmethod
    def apps(cls, mode: str) -> tuple[str, ...]:
        """The apps a mode covers, in a stable order."""
        return cls.MODES[mode]

    @classmethod
    def labels(cls) -> set[str]:
        """Every app label the commands know about."""
        return set(cls.SYSTEM) | set(cls.STAMPS)
