"""The lookups screen and the operations behind it.

One module, because it is one screen: the reference tables are listed, one
of them is browsed, and its rows can be renamed, merged or deleted. The work is
in ``datadesk.lookups``; this is the HTTP and the words.
"""

from typing import Any

from django.http import HttpRequest, Http404, JsonResponse
from django.utils.http import urlencode
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.views import View
from django.views.generic import TemplateView

from datadesk.lookups import (
    DEFAULT_SIZE,
    NEXT_YEARS,
    MergeResult,
    create_next_years,
    delete_lookup,
    lookup_page,
    merge_lookups,
    rename_lookup,
)
from datadesk.mixins import DataDeskAccessMixin
from datadesk.registry import LOOKUPS, get_lookup
from datadesk.rules import series_year_bounds
from datadesk.texts import plural_forms
from datadesk.views.envelope import JsonPostView, written
from datadesk.write import WriteError

TAB_ORDER = tuple(LOOKUPS)
"""The tabs in registry order: the years first, the classifications after."""


class LookupIndexView(DataDeskAccessMixin, TemplateView):
    """The reference tables, with their size, as links."""

    template_name = "datadesk/lookups_index.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        """Lists every lookup, in the two groups that mean something.

        A series has a country, an artist and a print type; a copy has a condition
        and a location. The registry already says which is which
        (``series_linked``), so the index shows it instead of ten equal boxes.
        """
        context = super().get_context_data(**kwargs)

        rows = [
            {
                "key": key,
                "label": lookup.label,
                "about": lookup.about,
                "rows": lookup.model.objects.count(),
                "url": reverse("datadesk:lookups_table", args=[key]),
            }
            for key, lookup in LOOKUPS.items()
        ]
        rows.sort(key=lambda row: (-row["rows"], str(row["label"])))

        context.update(
            series=[row for row in rows if LOOKUPS[row["key"]].series_linked],
            copies=[row for row in rows if not LOOKUPS[row["key"]].series_linked],
            total=sum(row["rows"] for row in rows),
            tables=len(rows),
        )
        return context


class LookupTableView(DataDeskAccessMixin, TemplateView):
    """One lookup: its rows, and the four things they can do."""

    template_name = "datadesk/lookups.html"

    def get(self, request: HttpRequest, *args, **kwargs) -> Any:
        """Refuses a key nobody registered, before rendering anything."""
        if kwargs["key"] not in LOOKUPS:
            raise Http404("Unknown lookup")
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        """Adds the tabs, the label and the configuration the grid reads."""
        context = super().get_context_data(**kwargs)
        key = kwargs.get("key") or self.kwargs["key"]
        lookup = get_lookup(key)
        context.update(
            key=key,
            label=lookup.label,
            is_years=key == "year",
            tabs=[
                {
                    "key": name,
                    "label": LOOKUPS[name].label,
                    "active": name == key,
                    "url": reverse("datadesk:lookups_table", args=[name]),
                }
                for name in TAB_ORDER
            ],
            config=lookup_config(key),
        )
        return context


class LookupRowsJsonView(DataDeskAccessMixin, View):
    """One page of a lookup, with the usage counts in the rows."""

    def get(self, request: HttpRequest, *args, **kwargs) -> JsonResponse:
        """Returns the page in the shape Tabulator's remote mode expects."""
        try:
            page = lookup_page(
                kwargs["key"],
                request.GET.get("q", ""),
                _int(request, "page") or 1,
                _int(request, "size") or DEFAULT_SIZE,
            )
        except KeyError:
            return JsonResponse(
                {"success": False, "message": "Unknown lookup"}, status=404
            )
        payload = page.as_dict()
        payload["data"] = with_filter_url(payload["data"])
        return JsonResponse(payload)


class LookupRenameJsonView(JsonPostView):
    """Renames one row; a name already taken answers 409 and its id."""

    def handle(
        self, payload: dict[str, Any], request: HttpRequest, *args, **kwargs
    ) -> JsonResponse:
        """Writes the new name and returns the row as the grid reads it."""
        row = rename_lookup(
            _key(kwargs["key"]),
            payload.get("id"),
            payload.get("name"),
            request.user,
            english=payload.get("name_en"),
        )
        return written("Saved.", {"data": with_filter_url([row])[0]})


class LookupDeleteJsonView(JsonPostView):
    """Deletes a row nobody points at."""

    def handle(
        self, payload: dict[str, Any], request: HttpRequest, *args, **kwargs
    ) -> JsonResponse:
        """Removes the row, or refuses with its usage count."""
        row = delete_lookup(_key(kwargs["key"]), payload.get("id"), request.user)
        return written("The row was deleted.", {"data": row})


class LookupMergeJsonView(JsonPostView):
    """Moves every reference from one row to another and deletes the first."""

    def handle(
        self, payload: dict[str, Any], request: HttpRequest, *args, **kwargs
    ) -> JsonResponse:
        """Merges the two rows and reports how many references moved."""
        result: MergeResult = merge_lookups(
            _key(str(payload.get("table", ""))),
            payload.get("from_id"),
            payload.get("to_id"),
            payload.get("keep_name_from"),
            request.user,
        )
        return written(
            f"Merged {result.moved} references.",
            result.as_dict(),
            commit_id=result.commit_id,
        )


class LookupNextYearsJsonView(JsonPostView):
    """Writes the years after the newest one."""

    def handle(
        self, payload: dict[str, Any], request: HttpRequest, *args, **kwargs
    ) -> JsonResponse:
        """Creates the years the screen asked for and reports how many are new."""
        created = create_next_years(payload.get("count", NEXT_YEARS))
        return written(f"Created {created} years.", {"created": created})


def with_filter_url(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Turns each row's filter parameters into the workbench URL it links to.

    Here and not in ``datadesk.lookups``: the service is reachable without the
    app mounted, where the ``datadesk`` namespace does not exist and ``reverse``
    raises. The view only runs when the screen can be reached.
    """
    base = reverse("datadesk:issues")
    for row in rows:
        query = row.pop("filter", None)
        if query:
            row["filter_url"] = f"{base}?{urlencode(query)}"
    return rows


def lookup_config(key: str) -> dict[str, Any]:
    """Returns what the grid script needs: URLs, columns and every text.

    ``dataKey`` is the column the rename writes and the rows are sorted by;
    ``numeric`` tells the script to edit it as a number (the years). No UI text
    is hardcoded in the script: all of it travels here, translated.
    """
    lookup = get_lookup(key)
    return {
        "key": key,
        "nameField": lookup.name_field,
        "numeric": lookup.numeric,
        "translated": lookup.translated,
        "rowsUrl": reverse("datadesk:lookup_rows", args=[key]),
        "createUrl": reverse("datadesk:lookup_create", args=[key]),
        "renameUrl": reverse("datadesk:lookup_rename", args=[key]),
        "deleteUrl": reverse("datadesk:lookup_delete", args=[key]),
        "mergeUrl": reverse("datadesk:lookup_merge"),
        "nextYearsUrl": (
            reverse("datadesk:lookup_next_years") if key == "year" else None
        ),
        "nextYears": NEXT_YEARS,
        "pageSize": DEFAULT_SIZE,
        "texts": {
            "name": str(_("Name")),
            "english": str(_("English")),
            "usage": str(_("Used by")),
            "series": str(_("Series")),
            # A lookup that is not a series attribute counts copies, not series.
            "usageTitle": str(_("Series") if lookup.series_linked else _("Rows")),
            "seeSeries": str(_("See the series that use it")),
            "empty": str(_("No rows yet.")),
            "delete": str(_("Delete")),
            "inUse": str(_("In use: merge it into another row")),
            "merge": str(_("Merge two rows")),
            "keepName": str(_("Keep this name")),
            "mergeWarning": str(
                _("The references move for good: this cannot be undone. Back up first.")
            ),
            "confirmMerge": str(_("Merge and delete the other row")),
            "confirmDelete": str(_("Delete the row")),
            "nextYears": str(_("Create the next %(count)s years")),
            "search": str(_("Search")),
            "duplicate": str(
                _("That name already exists. Merge the two rows instead?")
            ),
            "saved": str(_("Saved.")),
            "deleted": str(_("The row was deleted.")),
            "failed": str(_("The change was refused.")),
            "selectTwo": str(_("Select exactly two rows to merge.")),
            "cancel": str(_("Cancel")),
            "close": str(_("Close")),
            "deleteTitle": str(_("Delete this row")),
            "removed": str(_("Source row: it disappears after the merge.")),
            "survivor": str(_("Surviving row: it keeps every reference.")),
            "newRow": str(_("New row")),
            "createRow": str(_("Create the row")),
            "rowCreated": str(_("The row was created.")),
            "rowExists": str(_("That row already existed.")),
        },
        # The years are a number and a typo in one is 20.216: the dialog carries
        # the same bounds the workspace uses, both from datadesk.rules.
        "bounds": (
            dict(zip(("min", "max"), series_year_bounds())) if lookup.numeric else {}
        ),
        "plurals": {
            "usage": plural_forms("Used by %(count)s row", "Used by %(count)s rows"),
            "series": plural_forms("%(count)s series", "%(count)s series"),
            "rows": plural_forms("%(count)s row", "%(count)s rows"),
            "moved": plural_forms(
                "Moved %(count)s reference", "Moved %(count)s references"
            ),
            "created": plural_forms(
                "Created %(count)s year", "Created %(count)s years"
            ),
        },
    }


def _key(value: str) -> str:
    """Refuses a registry key nobody registered, as a 404."""
    if value not in LOOKUPS:
        raise WriteError("Unknown lookup.", status=404)
    return value


def _int(request: HttpRequest, name: str) -> int | None:
    """Returns an integer query parameter, or ``None`` when absent or invalid."""
    raw = request.GET.get(name, "").strip()
    if raw == "":
        return None
    try:
        return int(raw)
    except ValueError:
        return None
