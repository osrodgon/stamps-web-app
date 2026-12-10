"""JSON write endpoints of DataDesk.

Plain Django views, like the grid endpoint: this is not the public API, it is
the maintenance UI talking to its own server, so nothing here goes near DRF's
view layer or ``/api/v1/``. The DRF serializers are used for validation only.

Every view answers with the same envelope — ``success``, ``message``, ``errors``,
``commit_id`` and the operation's own keys. Status codes are reserved for what
the client cannot decide from the body: 400 for an unusable request, 401/403 for
the staff gate, 404 for a row that no longer exists.

Deleting a series is the one operation with a preview in front of it, so the
read that feeds that preview lives here too: the two are one decision and
splitting them across modules would hide that the delete endpoint recounts what
the preview reported.
"""

from datetime import datetime
from io import StringIO
from typing import Any

from django.conf import settings
from django.core.management import call_command
from django.http import HttpRequest, JsonResponse
from django.urls import reverse
from django.views import View

from datadesk.dependencies import (
    dependency_warning,
    series_dependencies,
    stamp_dependencies,
    stamp_warning,
)
from datadesk.mixins import DataDeskAccessMixin
from datadesk.palette import tone_for
from datadesk.service import issue_queryset, search_lookups
from datadesk.transfer import SeriesSearch, StampTransfer, TransferError
from datadesk.views.envelope import JsonPostView, failure, written
from datadesk.write import (
    ApplyResult,
    CreatedSeries,
    DeletedSeries,
    DeletedStamp,
    LookupResult,
    TransferredStamps,
    WriteError,
    apply_changes,
    clone_series,
    create_lookup,
    create_series,
    delete_series,
    delete_stamp,
    transfer_stamps,
)
from stamps_api.models import Stamp


class IssueCreateJsonView(JsonPostView):
    """Creates one series with its stamps, all or nothing."""

    def handle(
        self, payload: dict[str, Any], request: HttpRequest, *args, **kwargs
    ) -> JsonResponse:
        """Writes the series and answers with the ids the client needs."""
        series: CreatedSeries = create_series(payload, request.user)
        return written(
            "The series was created.", series.as_dict(), commit_id=series.commit_id
        )


class IssueCloneJsonView(JsonPostView):
    """Copies a series with its stamps and answers where the copy lives."""

    def handle(
        self, payload: dict[str, Any], request: HttpRequest, *args, **kwargs
    ) -> JsonResponse:
        """Clones the series and returns the URL that opens the copy."""
        series: CreatedSeries = clone_series(
            int(kwargs["pk"]), _overrides(payload), request.user
        )
        body = series.as_dict()
        body["data"]["url"] = reverse(
            "datadesk:issue_workspace", args=[series.issue.pk]
        )
        return written("The series was cloned.", body, commit_id=series.commit_id)


class IssueDependenciesJsonView(DataDeskAccessMixin, View):
    """Reports what deleting a series would take with it.

    A GET because it reads, and separate from the delete endpoint because it
    runs before the user has decided. Both live in this module: the delete
    recounts inside its transaction instead of trusting these numbers.
    """

    def get(self, request: HttpRequest, *args, **kwargs) -> JsonResponse:
        """Returns the counts, the identity of the series and the warning."""
        issue = issue_queryset().filter(pk=kwargs["pk"]).first()
        if issue is None:
            return JsonResponse(
                {
                    "success": False,
                    "message": "The series does not exist.",
                    "errors": {},
                    "data": None,
                },
                status=404,
            )

        dependencies = series_dependencies(issue)
        return JsonResponse(
            {
                "success": True,
                "message": "Preview.",
                "errors": {},
                "data": {
                    "id": issue.pk,
                    "year": issue.year.year,
                    "name": issue.name,
                    "warning": dependency_warning(dependencies),
                    **dependencies.as_dict(),
                },
            }
        )


class IssueDeleteJsonView(JsonPostView):
    """Deletes a series once the typed year matches."""

    def handle(
        self, payload: dict[str, Any], request: HttpRequest, *args, **kwargs
    ) -> JsonResponse:
        """Deletes the series and reports what the cascade took with it."""
        result: DeletedSeries = delete_series(
            int(kwargs["pk"]), payload.get("confirm"), request.user
        )
        return written(
            "The series was deleted.", result.as_dict(), commit_id=result.commit_id
        )


class StampDependenciesJsonView(DataDeskAccessMixin, View):
    """Reports what deleting one stamp would take with it."""

    def get(self, request: HttpRequest, *args, **kwargs) -> JsonResponse:
        """Returns the counts, the identity of the stamp and the warning."""
        stamp = Stamp.objects.filter(pk=kwargs["pk"]).first()
        if stamp is None:
            return JsonResponse(
                {
                    "success": False,
                    "message": "The stamp does not exist.",
                    "errors": {},
                    "data": None,
                },
                status=404,
            )

        dependencies = stamp_dependencies(stamp)
        return JsonResponse(
            {
                "success": True,
                "message": "Preview.",
                "errors": {},
                "data": {
                    "id": stamp.pk,
                    "name": stamp.name,
                    "code": stamp.edifil_code or stamp.fesofi_code or "",
                    "warning": stamp_warning(dependencies),
                    **dependencies.as_dict(),
                },
            }
        )


class StampDeleteJsonView(JsonPostView):
    """Deletes one stamp and reports what the cascade took with it."""

    def handle(
        self, payload: dict[str, Any], request: HttpRequest, *args, **kwargs
    ) -> JsonResponse:
        """Deletes the stamp and returns its identity and the counts."""
        result: DeletedStamp = delete_stamp(kwargs["pk"], request.user)
        return written(
            "The stamp was deleted.", result.as_dict(), commit_id=result.commit_id
        )


class SeriesSearchJsonView(DataDeskAccessMixin, View):
    """Returns the series the transfer selectors offer for a typed query."""

    def get(self, request: HttpRequest, *args, **kwargs) -> JsonResponse:
        """Searches by name, Edifil, Fesofi or stamp name; at most ten rows."""
        results = SeriesSearch.find(request.GET.get("q", ""))
        return JsonResponse(
            {
                "success": True,
                "message": "",
                "errors": {},
                "data": {"results": [row.as_dict() for row in results]},
            }
        )


class TransferPreviewJsonView(JsonPostView):
    """Resolves the codes of a transfer and answers what it would touch."""

    def handle(
        self, payload: dict[str, Any], request: HttpRequest, *args, **kwargs
    ) -> JsonResponse:
        """Builds the preview; the writes are a separate T3 endpoint."""
        try:
            preview = StampTransfer.preview(
                payload.get("source"),
                payload.get("target"),
                payload.get("text"),
                payload.get("mode"),
            )
        except TransferError as error:
            return failure(error)
        return written("Preview.", {"data": preview.as_dict()})


class TransferStampsJsonView(DataDeskAccessMixin, View):
    """Lists the source series' stamps for the transfer table."""

    def get(self, request: HttpRequest, *args, **kwargs) -> JsonResponse:
        """Answers every stamp, optionally checked against the target."""
        try:
            listing = StampTransfer.stamps(
                request.GET.get("source"),
                request.GET.get("target") or None,
                request.GET.get("mode") or "move",
            )
        except TransferError as error:
            return failure(error)
        return JsonResponse(
            {
                "success": True,
                "message": "",
                "errors": {},
                "data": listing.as_dict(),
            }
        )


class TransferJsonView(JsonPostView):
    """Moves or copies the selected stamps between two series, one commit."""

    def handle(
        self, payload: dict[str, Any], request: HttpRequest, *args, **kwargs
    ) -> JsonResponse:
        """Writes the transfer and answers what was moved or copied."""
        result: TransferredStamps = transfer_stamps(
            payload.get("source"),
            payload.get("target"),
            payload.get("stamps"),
            payload.get("mode"),
            request.user,
        )
        verb = "moved" if result.mode == "move" else "copied"
        noun = "stamp" if result.written == 1 else "stamps"
        message = (
            f"{result.written} {noun} {verb}."
            if result.written
            else "Nothing to transfer."
        )
        if result.ignored:
            message += f" {result.ignored} ignored."
        return written(
            message,
            result.as_dict(),
            commit_id=result.commit_id,
        )


class ApplyJsonView(JsonPostView):
    """Applies a batch of edits to existing rows, one savepoint each."""

    def handle(
        self, payload: dict[str, Any], request: HttpRequest, *args, **kwargs
    ) -> JsonResponse:
        """Applies the change set and reports what was refused."""
        result: ApplyResult = apply_changes(payload.get("changes"), request.user)
        return written(
            _batch_message(result),
            result.as_dict(),
            commit_id=result.commit_id,
            success=result.success,
        )


class LookupSearchJsonView(DataDeskAccessMixin, View):
    """Returns the lookup rows that match what is being typed in the strip.

    Read-only, and the reason the page never ships a whole reference table: the
    field asks as the user types and gets a short list back.
    """

    def get(self, request: HttpRequest, *args, **kwargs) -> JsonResponse:
        """Searches one lookup and answers with ``{value, label}`` rows."""
        try:
            results = search_lookups(kwargs["key"], request.GET.get("q", ""))
        except KeyError:
            return JsonResponse(
                {
                    "success": False,
                    "message": "Unknown lookup.",
                    "errors": {},
                    "data": None,
                },
                status=404,
            )

        return JsonResponse(
            {
                "success": True,
                "message": "",
                "errors": {},
                "data": {"results": results},
            }
        )


class LookupCreateJsonView(JsonPostView):
    """Returns a lookup row, creating it when the name is new."""

    def handle(
        self, payload: dict[str, Any], request: HttpRequest, *args, **kwargs
    ) -> JsonResponse:
        """Creates or reuses the lookup and answers with its id and name."""
        result: LookupResult = create_lookup(
            kwargs["key"], payload.get("value"), request.user
        )
        message = "Created." if result.created else "Already exists."
        body = result.as_dict()
        if kwargs["key"] == "color":
            # The cell paints the chip from the tone, and a colour created here
            # has no row in the page configuration to borrow one from.
            body["data"]["tone"] = tone_for(body["data"]["name"])
        return written(message, body, commit_id=result.commit_id)


class BackupJsonView(DataDeskAccessMixin, View):
    """Writes a dump of the stamps database before a large commit.

    The command already exists (``stamps_db_backup``) and is interactive, so it
    is called non-interactively with a generated name and the ``stamps`` mode.
    The panel offers this once the change set passes the threshold; it is never
    automatic, because writing a file is a side effect the user did not ask for.
    """

    def post(self, request: HttpRequest, *args, **kwargs) -> JsonResponse:
        """Runs the dump and answers with the file it wrote."""
        name = f"datadesk-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
        try:
            call_command("stamps_db_backup", name, mode="stamps", stdout=StringIO())
        except Exception as error:  # noqa: BLE001 - the reason goes to the panel
            return JsonResponse(
                {
                    "success": False,
                    "message": f"The backup failed: {error}",
                    "errors": {},
                    "data": None,
                },
                status=500,
            )

        dump = settings.BASE_DIR / "backups" / f"{name}__stamps.json"
        if not dump.exists():
            return JsonResponse(
                {
                    "success": False,
                    "message": "The backup command did not write a file.",
                    "errors": {},
                    "data": None,
                },
                status=500,
            )

        return JsonResponse(
            {
                "success": True,
                "message": "Backup written.",
                "errors": {},
                "data": {"file": str(dump.relative_to(settings.BASE_DIR))},
            }
        )


def _overrides(payload: dict[str, Any]) -> dict[str, Any]:
    """Takes the values a clone may override, leaving out anything else.

    Absent and empty mean different things — no ``date`` key copies the origin's
    date, ``date: null`` clears it — so the keys are filtered, not read with
    ``get()``.
    """
    return {key: payload[key] for key in ("year", "date") if key in payload}


def _batch_message(result: ApplyResult) -> str:
    """Describes the outcome of a change set in one line."""
    total = result.applied + len(result.rejected)
    if result.success:
        return f"Applied {result.applied} changes."
    return f"Applied {result.applied} of {total} changes."
