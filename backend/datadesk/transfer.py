"""Reading side of moving or copying stamps between two series (T2).

The screen types Fesofi or Edifil codes and needs to know what they mean before
anything is written: which stamps they point at, whether a code is ambiguous, what
is already in the target series, how many collection items would travel and whether
the target year has a picture. This module answers that with constant queries — one
series each, one read of the source's stamps, one aggregate over their collection
items — and never writes.

The write side is T3; this module only builds the preview the screen shows.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable, Optional

from django.db.models import Count
from collection_items_api.models import CollectionItem
from datadesk.images import has_picture
from datadesk.ordering import StampOrder
from datadesk.search import IssueSearch
from datadesk.service import issue_queryset, stamp_queryset
from issues_api.models import Issue
from stamps_api.models import Stamp

MODES: frozenset[str] = frozenset({"move", "copy"})
"""The two operations the preview understands."""

MAX_TOKENS = 200
"""A transfer larger than this is a script, not a screen."""

FOUND = "found"
IGNORED = "ignored"
AMBIGUOUS = "ambiguous"
MISSING = "missing"
"""The four states of one typed code."""

FESOFI = "fesofi"
EDIFIL = "edifil"


class TransferError(Exception):
    """A request that cannot be previewed, with the fields the view reports.

    Kept apart from ``datadesk.write.WriteError`` so this read-side module does
    not import the writer (and the writer can import these dataclasses in T3
    without a cycle).
    """

    def __init__(
        self,
        message: str,
        *,
        status: int = 400,
        errors: Optional[dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status = status
        self.errors = errors or {}
        self.extra: dict[str, Any] = {}


@dataclass(frozen=True)
class TransferSeries:
    """One end of a transfer, as the two selectors and the result describe it."""

    id: int
    name: str
    year: int
    country: str
    stamps: int

    @classmethod
    def of(cls, issue: Issue) -> "TransferSeries":
        """Read a series annotated by ``issue_queryset`` (or count it)."""
        stamps = getattr(issue, "stamp_count", None)
        if stamps is None:
            stamps = issue.stamps.count()
        return cls(
            id=issue.pk,
            name=issue.name,
            year=issue.year.year,
            country=issue.country.name if issue.country else "",
            stamps=stamps,
        )

    def as_dict(self) -> dict[str, Any]:
        """The shape the JSON endpoint and the page share."""
        return {
            "id": self.id,
            "name": self.name,
            "year": self.year,
            "country": self.country,
            "stamps": self.stamps,
        }


@dataclass(frozen=True)
class TransferCandidate:
    """One of the stamps an ambiguous code could mean."""

    id: int
    fesofi: str
    edifil: str
    name: str
    updated_at: Optional[str] = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "fesofi": self.fesofi,
            "edifil": self.edifil,
            "name": self.name,
            "updated_at": self.updated_at,
        }


@dataclass(frozen=True)
class TransferRow:
    """What one typed code means, and what it would drag with it."""

    token: str
    state: str
    id: Optional[int] = None
    fesofi: str = ""
    edifil: str = ""
    name: str = ""
    face_value: str = ""
    colors: list[str] = field(default_factory=list)
    items: int = 0
    collections: int = 0
    picture: bool = False
    target_picture: Optional[bool] = None
    updated_at: Optional[str] = None
    candidates: list[TransferCandidate] = field(default_factory=list)

    @property
    def transferable(self) -> bool:
        """Whether a tick on this row would move or copy it."""
        return self.state == FOUND

    def as_dict(self) -> dict[str, Any]:
        return {
            "token": self.token,
            "state": self.state,
            "id": self.id,
            "fesofi": self.fesofi,
            "edifil": self.edifil,
            "name": self.name,
            "face_value": self.face_value,
            "colors": list(self.colors),
            "items": self.items,
            "collections": self.collections,
            "picture": self.picture,
            "target_picture": self.target_picture,
            "updated_at": self.updated_at,
            "candidates": [candidate.as_dict() for candidate in self.candidates],
        }


@dataclass(frozen=True)
class TransferPreview:
    """The whole answer of the preview: both ends, the rows and the counts."""

    source: TransferSeries
    target: Optional[TransferSeries]
    mode: str
    rows: list[TransferRow]
    summary: dict[str, Any]

    def as_dict(self) -> dict[str, Any]:
        return {
            "source": self.source.as_dict(),
            "target": self.target.as_dict() if self.target else None,
            "mode": self.mode,
            "rows": [row.as_dict() for row in self.rows],
            "summary": dict(self.summary),
        }


@dataclass(frozen=True)
class _Token:
    """One line of the code box, already split into its catalogue and value."""

    raw: str
    value: str
    field: Optional[str] = None


class StampCodes:
    """The catalogue-code comparison shared by the preview and the writer."""

    @staticmethod
    def canonical(value: str) -> str:
        """A code ready to compare: numbers by value, text case-insensitively."""
        text = value.strip()
        return str(int(text)) if text.isdigit() else text.casefold()

    @classmethod
    def same(cls, code: Any, token: str) -> bool:
        """Compare a stored code with a token, numerically when both are digits."""
        text = (code or "").strip()
        if not text:
            return False
        if text.isdigit() and token.isdigit():
            return int(text) == int(token)
        return text.casefold() == token.casefold()

    @classmethod
    def of_series(cls, issue_id: int) -> set[tuple[str, str]]:
        """Every non-empty code a series already carries."""
        codes: set[tuple[str, str]] = set()
        for fesofi, edifil in Stamp.objects.filter(issue_id=issue_id).values_list(
            "fesofi_code", "edifil_code"
        ):
            cls.add(codes, fesofi, edifil)
        return codes

    @classmethod
    def add(
        cls,
        codes: set[tuple[str, str]],
        fesofi: Any,
        edifil: Any,
    ) -> None:
        """Add the non-empty codes of one stamp to a comparison set."""
        for field_name, value in ((FESOFI, fesofi), (EDIFIL, edifil)):
            if value and value.strip():
                codes.add((field_name, cls.canonical(value)))

    @classmethod
    def contains(
        cls,
        codes: set[tuple[str, str]],
        fesofi: Any,
        edifil: Any,
    ) -> bool:
        """Whether either code of a stamp is already in the set."""
        for field_name, value in ((FESOFI, fesofi), (EDIFIL, edifil)):
            if (
                value
                and value.strip()
                and (field_name, cls.canonical(value)) in codes
            ):
                return True
        return False


class SeriesSearch:
    """Finds the series a selector shows, by name, Edifil, Fesofi or stamp."""

    LIMIT = 10

    @classmethod
    def find(cls, query: str, limit: Optional[int] = None) -> list[TransferSeries]:
        """Return up to ``limit`` series matching the typed text.

        The search is the same as the workbench's: name or stamp name, accent
        insensitive on PostgreSQL. A blank query is an empty list, not the whole
        catalogue.
        """
        text = (query or "").strip()
        if not text:
            return []
        rows = issue_queryset().filter(IssueSearch.condition(text))
        return [
            TransferSeries.of(issue)
            for issue in rows[: limit or cls.LIMIT]
        ]


class StampTransfer:
    """Builds the preview of a transfer; the writer is T3."""

    @classmethod
    def preview(
        cls,
        source_id: Any,
        target_id: Any,
        text: Any,
        mode: Any,
    ) -> TransferPreview:
        """Resolve the codes and describe the transfer without writing anything.

        Raises:
            TransferError: a missing row, the same series twice, an empty box or
                an unknown mode.
        """
        source = cls.__series(source_id, "source")
        target = cls.__series(target_id, "target")
        if source.id == target.id:
            raise TransferError(
                "The source and the target must be different.",
                errors={"target": ["Choose another series."]},
            )

        operation = cls.__mode(mode)

        tokens = cls.__tokens(text)
        if not tokens:
            raise TransferError(
                "Write at least one code.",
                errors={"text": ["One Fesofi or Edifil code per line."]},
            )

        stamps = list(stamp_queryset(source.id))
        target_codes = cls.__target_codes(target.id)
        items = cls.__items(stamps)
        rows = cls.__rows(tokens, stamps, source, target, target_codes, items)
        summary = cls.__summary(source, rows, stamps, operation)
        return TransferPreview(
            source=source,
            target=target,
            mode=operation,
            rows=rows,
            summary=summary,
        )

    @classmethod
    def stamps(
        cls,
        source_id: Any,
        target_id: Any = None,
        mode: Any = "move",
    ) -> TransferPreview:
        """List every stamp of the source, ready to be ticked.

        The target is optional: without it the list shows what the source holds,
        and choosing a target again turns the duplicates and the target-year
        pictures on. The page uses this after a source series is selected; the
        code-box preview above remains for the API.
        """
        source = cls.__series(source_id, "source")
        operation = cls.__mode(mode)
        target: Optional[TransferSeries] = None
        if target_id not in (None, ""):
            target = cls.__series(target_id, "target")
            if source.id == target.id:
                raise TransferError(
                    "The source and the target must be different.",
                    errors={"target": ["Choose another series."]},
                )

        stamps = list(stamp_queryset(source.id))
        stamps.sort(key=StampOrder.key)
        target_codes = (
            StampCodes.of_series(target.id) if target is not None else set()
        )
        items = cls.__items(stamps)
        rows = [
            cls.__stamp_row(stamp, source, target, target_codes, items)
            for stamp in stamps
        ]
        return TransferPreview(
            source=source,
            target=target,
            mode=operation,
            rows=rows,
            summary=cls.__summary(source, rows, stamps, operation),
        )

    # ------------------------------------------------------------------
    # Pieces
    # ------------------------------------------------------------------

    @staticmethod
    def __mode(value: Any) -> str:
        """Reads Move or Copy, or refuses it."""
        operation = str(value or "").strip().lower()
        if operation not in MODES:
            raise TransferError(
                "The operation must be Move or Copy.",
                errors={"mode": ["Choose Move or Copy."]},
            )
        return operation

    @classmethod
    def __stamp_row(
        cls,
        stamp: Stamp,
        source: TransferSeries,
        target: Optional[TransferSeries],
        target_codes: set[tuple[str, str]],
        items: dict[int, dict[str, int]],
    ) -> TransferRow:
        """One source stamp as the selector's table shows it."""
        counts = items.get(stamp.pk, {"items": 0, "collections": 0})
        return TransferRow(
            token=stamp.fesofi_code or stamp.edifil_code or "",
            state=(
                IGNORED
                if target is not None
                and StampCodes.contains(
                    target_codes, stamp.fesofi_code, stamp.edifil_code
                )
                else FOUND
            ),
            id=stamp.pk,
            fesofi=stamp.fesofi_code or "",
            edifil=stamp.edifil_code or "",
            name=stamp.name,
            face_value=stamp.face_value or "",
            colors=sorted(color.name for color in stamp.colors.all()),
            items=counts["items"],
            collections=counts["collections"],
            picture=has_picture(source.year, stamp.fesofi_code),
            target_picture=(
                has_picture(target.year, stamp.fesofi_code)
                if target is not None
                else None
            ),
            updated_at=(
                stamp.updated_at.isoformat() if stamp.updated_at else None
            ),
        )

    @staticmethod
    def __series(value: Any, field_name: str) -> TransferSeries:
        """Read one series by id, or refuse the request."""
        try:
            pk = int(value)
        except (TypeError, ValueError) as error:
            raise TransferError(
                "The series is missing.",
                errors={field_name: ["This field is required."]},
            ) from error

        issue = issue_queryset().filter(pk=pk).first()
        if issue is None:
            raise TransferError(
                "The series does not exist.",
                status=404,
                errors={field_name: ["No series with that id."]},
            )
        return TransferSeries.of(issue)

    @classmethod
    def __tokens(cls, text: Any) -> list[_Token]:
        """One token per line; commas stay in the code.

        A line may start with ``F:`` or ``E:`` to force the catalogue. Repeated
        tokens collapse: two ways of writing 0583 must not move the same stamp
        twice.
        """
        if not isinstance(text, str):
            raise TransferError(
                "The codes are missing.",
                errors={"text": ["Expected text, one code per line."]},
            )

        tokens: list[_Token] = []
        seen: set[tuple[Optional[str], str]] = set()
        for line in text.splitlines():
            raw = line.strip()
            if not raw:
                continue
            field_name: Optional[str] = None
            value = raw
            if len(raw) > 2 and raw[1] == ":" and raw[0].casefold() in {"f", "e"}:
                field_name = FESOFI if raw[0].casefold() == "f" else EDIFIL
                value = raw[2:].strip()
            if not value:
                continue
            key = (field_name, cls.__canonical(value))
            if key in seen:
                continue
            seen.add(key)
            tokens.append(_Token(raw=raw, value=value, field=field_name))

        if len(tokens) > MAX_TOKENS:
            raise TransferError(
                f"At most {MAX_TOKENS} codes per preview.",
                errors={"text": [f"At most {MAX_TOKENS} codes."]},
            )
        return tokens

    @classmethod
    def __rows(
        cls,
        tokens: list[_Token],
        stamps: list[Stamp],
        source: TransferSeries,
        target: TransferSeries,
        target_codes: set[tuple[str, str]],
        items: dict[int, dict[str, int]],
    ) -> list[TransferRow]:
        """Resolve every token into found, ignored, ambiguous or missing."""
        rows: list[TransferRow] = []
        used: set[int] = set()

        for token in tokens:
            matches = cls.__matches(token, stamps)
            if not matches:
                rows.append(TransferRow(token=token.raw, state=MISSING))
                continue
            if len(matches) > 1:
                rows.append(
                    TransferRow(
                        token=token.raw,
                        state=AMBIGUOUS,
                        candidates=[
                            TransferCandidate(
                                id=stamp.pk,
                                fesofi=stamp.fesofi_code or "",
                                edifil=stamp.edifil_code or "",
                                name=stamp.name,
                                updated_at=(
                                    stamp.updated_at.isoformat()
                                    if stamp.updated_at
                                    else None
                                ),
                            )
                            for stamp in matches
                        ],
                    )
                )
                continue

            stamp = matches[0]
            if stamp.pk in used:
                # A second spelling of the same code is not a second stamp.
                continue
            used.add(stamp.pk)

            counts = items.get(stamp.pk, {"items": 0, "collections": 0})
            picture = has_picture(source.year, stamp.fesofi_code)
            target_picture = has_picture(target.year, stamp.fesofi_code)
            rows.append(
                TransferRow(
                    token=token.raw,
                    state=(
                        IGNORED
                        if cls.__in_target(stamp, target_codes)
                        else FOUND
                    ),
                    id=stamp.pk,
                    fesofi=stamp.fesofi_code or "",
                    edifil=stamp.edifil_code or "",
                    name=stamp.name,
                    face_value=stamp.face_value or "",
                    colors=sorted(color.name for color in stamp.colors.all()),
                    items=counts["items"],
                    collections=counts["collections"],
                    picture=picture,
                    target_picture=target_picture,
                    updated_at=(
                        stamp.updated_at.isoformat()
                        if stamp.updated_at
                        else None
                    ),
                )
            )
        return rows

    @classmethod
    def __matches(cls, token: _Token, stamps: Iterable[Stamp]) -> list[Stamp]:
        """The stamps one token names, Fesofi before Edifil unless forced."""
        rows = list(stamps)
        if token.field == FESOFI:
            return [
                stamp
                for stamp in rows
                if cls.__same(stamp.fesofi_code, token.value)
            ]
        if token.field == EDIFIL:
            return [
                stamp
                for stamp in rows
                if cls.__same(stamp.edifil_code, token.value)
            ]

        by_fesofi = [
            stamp for stamp in rows if cls.__same(stamp.fesofi_code, token.value)
        ]
        if by_fesofi:
            return by_fesofi
        return [
            stamp for stamp in rows if cls.__same(stamp.edifil_code, token.value)
        ]

    @staticmethod
    def __same(code: Any, token: str) -> bool:
        """Compare a stored code with a token, numerically when both are digits."""
        return StampCodes.same(code, token)

    @staticmethod
    def __canonical(value: str) -> str:
        """The key used to collapse repeated tokens."""
        return StampCodes.canonical(value)

    @staticmethod
    def __target_codes(target_id: int) -> set[tuple[str, str]]:
        """Every non-empty Edifil and Fesofi code the target already carries."""
        return StampCodes.of_series(target_id)

    @staticmethod
    def __in_target(stamp: Stamp, codes: set[tuple[str, str]]) -> bool:
        """Whether either code of the stamp is already in the target."""
        return StampCodes.contains(codes, stamp.fesofi_code, stamp.edifil_code)

    @staticmethod
    def __items(stamps: Iterable[Stamp]) -> dict[int, dict[str, int]]:
        """Collection items and collections per stamp, one aggregate."""
        ids = [stamp.pk for stamp in stamps]
        if not ids:
            return {}
        rows = (
            CollectionItem.objects.filter(stamp_id__in=ids)
            .values("stamp_id")
            .annotate(
                items=Count("pk"),
                collections=Count("collection_id", distinct=True),
            )
        )
        return {
            row["stamp_id"]: {
                "items": row["items"],
                "collections": row["collections"],
            }
            for row in rows
        }

    @classmethod
    def __summary(
        cls,
        source: TransferSeries,
        rows: list[TransferRow],
        stamps: list[Stamp],
        mode: str,
    ) -> dict[str, Any]:
        """Count what the table shows, including what is left in the source."""
        found = [row for row in rows if row.state == FOUND]
        ids = [row.id for row in found if row.id is not None]
        collections = (
            CollectionItem.objects.filter(stamp_id__in=ids)
            .values("collection_id")
            .distinct()
            .count()
            if ids
            else 0
        )
        located = sum(1 for row in rows if row.state != MISSING)
        selected = len(found)
        remaining = source.stamps - selected if mode == "move" else source.stamps
        return {
            "codes": len(rows),
            "located": located,
            "selected": selected,
            "ignored": sum(1 for row in rows if row.state == IGNORED),
            "ambiguous": sum(1 for row in rows if row.state == AMBIGUOUS),
            "missing": sum(1 for row in rows if row.state == MISSING),
            "items": sum(row.items for row in found),
            "collections": collections,
            "pictures": sum(1 for row in found if row.picture),
            "target_pictures": sum(
                1 for row in found if row.target_picture is True
            ),
            "source_stamps": source.stamps,
            "remaining": remaining,
            "source_empty": mode == "move" and remaining <= 0,
        }
