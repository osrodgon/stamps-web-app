"""What a research answer would change in the catalogue.

The screen in `views/research.py` asks the AI API's service for a series; this
module turns that answer into two things: **which series it is** (`SeriesMatch`)
and **what would be written** (`Proposal`), field by field, with the current value
beside it.

Two rules live here and nowhere else:

* a series is matched **by the Fesofi code of its stamps**, and only then by year
  and name, because a shop's series title repeats every year and two series of one
  year can share a name;
* nothing is written that is not ticked, and a value the sources leave empty or
  `n/a` is not offered at all — an empty box is not a value.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from typing import Any, Callable, Dict, List, Optional, Sequence, Set

from django.db.models import Q
from django.utils.dateparse import parse_date
from django.utils.translation import gettext_lazy as _
from datadesk.ordering import StampOrder
from datadesk.texts import date_text

from datadesk.write import create_lookup, create_series
from colors_api.services import ColorNames
from issues_api.models import Issue
from stamps_api.models import Stamp

#: What a source means by "nothing". Never offered, never written.
EMPTY_VALUES = frozenset({"", "n/a", "na", "none", "null", "-", "—"})

#: The catalogue is Spanish: a series with no country from the sources is Spain's.
DEFAULT_COUNTRY = "España"


def offered(value: Any) -> Optional[str]:
    """The value as text, or None when the sources have nothing to say."""
    if value is None:
        return None
    text = str(value).strip()
    return None if text.lower() in EMPTY_VALUES else text


class AnswerFields:
    """Reads one field of a research answer, under the names the pipeline uses.

    The answer calls the date `issue_date` and the notes `notes`, while the series
    fields are `date` and `note`; the mapping lives here once so the proposal and
    the creation cannot disagree (2026-12-14).
    """

    @staticmethod
    def incoming(answer: Dict[str, Any], key: str) -> Optional[str]:
        """The value the sources bring for one field of the series."""
        if key == "name":
            # The answer calls the series' name `issue_name`; without this
            # mapping the panel never offered the name a research had found
            # (2026-12-15).
            return offered(answer.get("issue_name"))
        if key == "description":
            return offered(answer.get("description"))
        if key == "note":
            return offered(answer.get("notes"))
        if key == "date":
            return offered(answer.get("issue_date"))
        if key == "country":
            # The sources are Spanish; a series with no country is Spain's.
            return offered(answer.get("country")) or DEFAULT_COUNTRY
        return offered(answer.get(key))


class StampName:
    """The name a research gives a stamp: the motive the catalogue carries.

    The sources call it `Motivo Sello` and the answer carries it as `motive`; the
    stamp's name is that, not the series' title, which would repeat on every row
    (2026-12-15). When the answer has no motive, the series' name is the fallback.
    """

    @staticmethod
    def of(stamp: Dict[str, Any], series_name: str = "") -> str:
        """The stamp's name: its motive, or `series_name` when it has none."""
        return offered(stamp.get("motive")) or series_name


@dataclass(frozen=True)
class Fact:
    """One field of the series, as the panel shows it.

    Attributes:
        key: The field of `Issue` the value goes to.
        label: Its name on screen.
        incoming: What the sources say, or None when they say nothing.
        current: What the series has today, empty when it has nothing.
        lookup: Registry key when the value is a foreign key (printer, artist...).
        ticked: Whether it is offered ticked; true when the field is empty.
    """

    key: str
    label: Any
    incoming: Optional[str]
    current: str
    lookup: Optional[str] = None
    ticked: bool = False


#: The series fields a research can fill, in the order the panel shows them.
FACT_FIELDS: Sequence[tuple[str, Any, Optional[str]]] = (
    ("name", _("Name"), None),
    ("date", _("Date"), None),
    ("country", _("Country"), "country"),
    ("stamp_type", _("Stamp type"), "stamp_type"),
    ("printer", _("Printer"), "printer"),
    ("print_type", _("Print type"), "print_type"),
    ("paper_type", _("Paper"), "paper_type"),
    ("artist", _("Artist"), "artist"),
    ("perforation", _("Perforation"), None),
    ("total_printed", _("Printed"), None),
    ("description", _("Description"), None),
    ("note", _("Notes"), None),
)


class CodeRange:
    """A range of Fesofi codes, walked code by code (R6).

    Codes are numbers written with a width (`0001`, `4604`), so the range keeps the
    width of its first end: `0001-0100` walks `0001`, `0002`… and a range that
    mixes widths is refused instead of renumbered, because renumbering writes to
    codes nobody asked for.

    Args:
        start: The first code, as typed.
        end: The last code, as typed.
    """

    #: The widest range accepted. A typo (`1` to `99999999`) would otherwise spend
    #: an hour of model calls before anyone notices.
    MAX_CODES = 500

    def __init__(self, start: Any, end: Any) -> None:
        self.start = str(start or "").strip()
        self.end = str(end or "").strip()

    def error(self) -> Optional[str]:
        """What stops the walk, when something does."""
        if not self.start or not self.end:
            return _("Write the two ends of the range.")
        if not (self.start.isdigit() and self.end.isdigit()):
            return _("A Fesofi code is a number: %(start)s-%(end)s is not a range.") % {
                "start": self.start,
                "end": self.end,
            }
        if len(self.start) != len(self.end):
            return _("The two ends must have the same width: %(start)s-%(end)s mixes them.") % {
                "start": self.start,
                "end": self.end,
            }
        if int(self.start) > int(self.end):
            return _("The range ends before it starts.")
        if self.count() > self.MAX_CODES:
            return _("A range of %(count)s codes is too wide: at most %(max)s.") % {
                "count": self.count(),
                "max": self.MAX_CODES,
            }
        return None

    def count(self) -> int:
        """How many codes the range holds."""
        if not (self.start.isdigit() and self.end.isdigit()):
            return 0
        return max(int(self.end) - int(self.start) + 1, 0)

    def values(self) -> List[str]:
        """The codes, written with the width of the first end."""
        if self.error() is not None:
            return []
        width = len(self.start)
        return [str(number).zfill(width) for number in range(int(self.start), int(self.end) + 1)]

class LookupResolver:
    """Turns a name from the sources into the id of a reference row.

    The row is created when it is new, through the same writer the rest of
    DataDesk uses, so the audit trail knows about it.

    Args:
        user: Who is doing it, for the audit trail.
    """

    def __init__(self, user: Any) -> None:
        self.user = user

    def __call__(self, key: str, name: str) -> int:
        """The id of the row `name` of the lookup `key`."""
        return create_lookup(key, name, self.user).row.pk


class SeriesCode:
    """The first catalogue code of a series, Fesofi first and Edifil after.

    A code identifies a series where a name does not: it is what a research can be
    asked by and what tells two series of one title apart (2026-12-14).
    """

    @staticmethod
    def of(issue: Issue) -> str:
        """The series' first Fesofi code, or its Edifil code when it has none."""
        for field in ("fesofi_code", "edifil_code"):
            code = (
                issue.stamps.exclude(**{f"{field}__isnull": True})
                .exclude(**{field: ""})
                .order_by("id")
                .values_list(field, flat=True)
                .first()
            )
            if code:
                return str(code)
        return ""


class SeriesMatch:
    """Which series of the database a research answer belongs to.

    Args:
        answer: The research response, as `SeriesResearch.research()` returns it.
        allow_name: `False` when the research was asked by a code. A code that no
            series carries is not "the series of that name": falling back to the
            name would land the answer on a different series of the same title
            (2026-12-14).
        code: The code the research was asked by, when it was. It identifies the
            series exactly, so the other codes of a title shared by two series do
            not choose for us (2026-12-14).
    """

    def __init__(
        self,
        answer: Dict[str, Any],
        allow_name: bool = True,
        code: str = "",
    ) -> None:
        self.answer = answer
        self.allow_name = allow_name
        self.requested = str(code or "").strip()
        self._resolved: Optional[tuple] = None

    def codes(self) -> List[str]:
        """The Fesofi codes the answer carries, in order and without repeats."""
        codes: List[str] = []
        for stamp in self.answer.get("stamps") or []:
            code = offered(stamp.get("fesofi_code"))
            if code and code not in codes:
                codes.append(code)
        return codes

    def __resolved_match(self) -> tuple:
        """The candidates and the reason, computed once."""
        if self._resolved is None:
            if self.requested:
                rows = self.__requested()
                why = "code" if rows else ""
            else:
                rows = self.__by_code()
                why = "code" if rows else ""
                if not rows and self.allow_name:
                    rows = self.__by_name()
                    why = "name" if rows else ""
            self._resolved = (rows, why)
        return self._resolved

    def candidates(self) -> List[Issue]:
        """The series it could be: the asked code, a code, or a year and name.

        The code is what a stamp carries and a name is not: so when a code matches
        something, the name is not consulted at all and the answer cannot be
        dragged into a different series that happens to share the title. A code
        that matches nothing is a series the database does not have yet, not the
        one its name happens to hit.
        """
        return list(self.__resolved_match()[0])

    def issue(self) -> Optional[Issue]:
        """The series, when there is exactly one; two candidates are not a match."""
        candidates = self.candidates()
        return candidates[0] if len(candidates) == 1 else None

    def reason(self) -> str:
        """`code`, `name` or empty — what decided the match, for the panel."""
        return self.__resolved_match()[1]

    def __by_code(self) -> List[Issue]:
        """The series that carries one of the answer's codes, in the answer's year.

        A Fesofi code repeats across the catalogue: the 1988 stamp 2975 carries
        Fesofi code 3000 and a 2019 series has a stamp with the same 3000
        (2026-12-15). The year the answer carries tells them apart; without one,
        every series carrying the code is offered.
        """
        fesofi = self.codes()
        edifil = [
            code
            for code in (
                offered(stamp.get("edifil_code"))
                for stamp in self.answer.get("stamps") or []
            )
            if code
        ]
        if not fesofi and not edifil:
            return []
        found = Issue.objects.filter(
            Q(stamps__fesofi_code__in=fesofi)
            | Q(stamps__edifil_code__in=edifil)
        )
        year = self.__year()
        if year is not None:
            found = found.filter(year__year=year)
        return list(found.distinct().order_by("pk")[:5])

    def __requested(self) -> List[Issue]:
        """The series the asked code names, in the answer's year when it has one.

        The code typed or sent by an emission button is a **Fesofi** code (the
        store's sku), and a Fesofi code can equal another stamp's Edifil code:
        3020 is the March 1989 stamp's Fesofi code and the Edifil code of two
        June series (2026-12-15). Fesofi is asked first; Edifil is only the
        fallback when the answer does not say that the asked code is a Fesofi
        code. Otherwise a Fesofi code no series carries yet would land on the
        series carrying it as Edifil: 3222 is the 21 April 1992 stamp's Fesofi
        code and Exfilna 92's (9 October) Edifil code (2026-12-18).
        """
        year = self.__year()
        fields = ["fesofi_code"]
        if self.requested not in self.codes():
            fields.append("edifil_code")
        for field in fields:
            found = Issue.objects.filter(**{f"stamps__{field}": self.requested})
            if year is not None:
                found = found.filter(year__year=year)
            rows = list(found.distinct().order_by("pk")[:5])
            if rows:
                return rows
        return []

    def __year(self) -> Optional[int]:
        """The year of the answer's date, when it carries one."""
        year = (offered(self.answer.get("issue_date")) or "")[:4]
        return int(year) if year.isdigit() else None

    def __by_name(self) -> List[Issue]:
        name = offered(self.answer.get("issue_name"))
        if name is None:
            return []

        found = Issue.objects.filter(name__iexact=name)
        year = self.__year()
        if year is not None:
            found = found.filter(year__year=year)
        return list(found.order_by("pk")[:5])


#: The stamp type a cover's own series carries (a lookup row).
COVER_STAMP_TYPE = "Sobre primer día de circulación"

#: What the catalogue writes when a regular stamp has no face value (128 rows say it).
NO_FACE_VALUE = "Falta valor facial"

#: What a cover or proof writes: it genuinely has no face value.
NO_FACE_VALUE_OFFER = "Sin valor facial"


class RelatedSeriesOffers:
    """Shared behaviour of offers that become a series of their own.

    First-day covers and official proofs are not stamps of the series they
    refer to: each becomes a series of its own with one stamp per offered row,
    taking the covered series' name, date and year. The subclasses say which
    answer key they read, which fields a row carries and which stamp type the
    created series gets.
    """

    #: Key in the research answer holding the rows.
    answer_key: str = ""

    def __init__(
        self,
        answer: Dict[str, Any],
        ticked: bool = False,
        year: Optional[int] = None,
        resolve: Optional[Callable[[str, str], int]] = None,
        series_name: str = "",
        date: Any = None,
    ) -> None:
        self.answer = answer
        self.ticked = ticked
        self.year = year
        self.resolve = resolve
        self.series_name = series_name
        self.date = date
        self._rows: Optional[List[dict]] = None

    def rows(self) -> List[dict]:
        """One row per offer, with whether it exists already."""
        if self._rows is not None:
            return self._rows
        rows = []
        for item in self.answer.get(self.answer_key) or []:
            if not isinstance(item, dict):
                continue
            code = str(item.get("code") or "").strip()
            if not code:
                continue
            # The code is what says whether the catalogue already has it: the
            # series' name is the covered series' and would match the parent.
            exists = Issue.objects.filter(stamps__fesofi_code=code).exists()
            row: Dict[str, Any] = {
                "code": code,
                "series_name": self.series_name,
                "exists": exists,
                "ticked": self.ticked and not exists,
            }
            row.update(self.row_fields(item, code))
            rows.append(row)
        self._rows = rows
        return rows

    def row_fields(self, item: Dict[str, Any], code: str) -> Dict[str, Any]:
        """The fields a subclass adds to one row."""
        return {}

    def stamp_type(self, rows: List[dict]) -> str:
        """The lookup name the created series takes."""
        raise NotImplementedError

    def issue_fields(self, rows: List[dict]) -> Dict[str, Any]:
        """Extra series fields the created issue takes, beyond its identity."""
        return {}

    def stamp_fields(self, row: dict) -> Dict[str, Any]:
        """Extra fields one created stamp takes, beyond its name and code."""
        return {}

    def payload(self, codes: Sequence[str]) -> Optional[Dict[str, Any]]:
        """The body of `create_series` for the ticked rows, or None when none.

        All the ticked rows of a series become **one** series named after the
        series they cover, with the same date, and one stamp per row. The code
        stays each stamp's Fesofi code — the picture's file name — because
        neither a cover nor a proof has a stamp catalogue code of its own.
        """
        if isinstance(codes, str):
            codes = [codes]
        wanted = {str(code) for code in codes}
        rows = [
            row
            for row in self.rows()
            if row["code"] in wanted and not row["exists"]
        ]
        if not rows or self.year is None:
            return None
        first = rows[0]
        issue: Dict[str, Any] = {
            "year": self.year,
            "name": self.series_name or first.get("stamp_name") or first["code"],
        }
        if self.date:
            issue["date"] = self.date
        issue.update(self.issue_fields(rows))
        if self.resolve:
            issue["stamp_type"] = self.resolve("stamp_type", self.stamp_type(rows))
            issue["country"] = self.resolve("country", DEFAULT_COUNTRY)
        return {
            "issue": issue,
            "stamps": [
                {
                    "name": row.get("stamp_name") or row["code"],
                    "fesofi_code": row["code"],
                    "face_value": NO_FACE_VALUE_OFFER,
                    **self.stamp_fields(row),
                }
                for row in rows
            ],
        }


class CoverOffers(RelatedSeriesOffers):
    """The first-day covers a research proposes to create as their own series.

    A cover is not a stamp of the series it covers: it becomes a series of its own
    with one stamp, so the panel shows it in its own table and the apply creates it
    with `create_series` (2026-12-14). The series carries the covered series' name
    and date, and its one stamp carries the name of the stamp it refers to — the
    `SPDxxxx` code is what identifies the cover row and its picture, never the
    name.

    Args:
        answer: The research response.
        ticked: Whether the boxes start ticked — never by default: covers are
            only created when the user ticks them.
        year: The year the cover's series takes: the covered series' own.
        resolve: Callable `(lookup_key, name) -> pk`, as `Proposal` and
            `Creation` take; only `payload()` needs it.
        series_name: The covered series' name, which the cover series takes.
        date: The covered series' date, which the cover series takes.
        names: The name of each stamp of the covered series, by Edifil code; the
            cover's own stamp takes the one it refers to.
    """

    answer_key = "covers"

    def __init__(
        self,
        answer: Dict[str, Any],
        ticked: bool = False,
        year: Optional[int] = None,
        resolve: Optional[Callable[[str, str], int]] = None,
        series_name: str = "",
        date: Any = None,
        names: Optional[Dict[str, str]] = None,
    ) -> None:
        super().__init__(answer, ticked, year, resolve, series_name, date)
        self.names = names or {}

    def row_fields(self, item: Dict[str, Any], code: str) -> Dict[str, Any]:
        """The cover's codes, format and the name of the stamp it covers."""
        codes = [str(part) for part in item.get("codes") or []]
        return {
            "codes": codes,
            "format": str(item.get("format") or ""),
            "stamp_name": self.__stamp_name(codes),
        }

    def stamp_type(self, rows: List[dict]) -> str:
        """Every cover of a series takes the first-day cover type."""
        return COVER_STAMP_TYPE

    def __stamp_name(self, codes: List[str]) -> str:
        """The name of the first stamp the cover refers to."""
        for code in codes:
            name = self.names.get(str(code))
            if name:
                return name
        return self.series_name


class ProofOffers(RelatedSeriesOffers):
    """The official proofs a research proposes to create as their own series.

    The shop lists proofs without stamp codes: each row carries its `PO<number>`
    code and its own type (Prueba de artista or Prueba de lujo). Ticked proofs
    become one series named after the covered series, with one stamp per proof.
    Its description and technical data come from the filatelia product.
    """

    answer_key = "proofs"

    def __init__(
        self,
        answer: Dict[str, Any],
        ticked: bool = False,
        year: Optional[int] = None,
        resolve: Optional[Callable[[str, str], int]] = None,
        series_name: str = "",
        date: Any = None,
        description: str = "",
    ) -> None:
        super().__init__(answer, ticked, year, resolve, series_name, date)
        self.description = description

    def row_fields(self, item: Dict[str, Any], code: str) -> Dict[str, Any]:
        """The proof's number, title, type, date, sku and filatelia details."""
        title = str(item.get("title") or "").strip()
        return {
            "number": str(item.get("number") or ""),
            "title": title,
            "type": str(item.get("type") or ""),
            "date": str(item.get("date") or ""),
            "sku": str(item.get("sku") or ""),
            "stamp_name": title or self.series_name,
            "description": str(item.get("description") or "").strip(),
            "print_type": str(item.get("print_type") or "").strip(),
            "printer": str(item.get("printer") or "").strip(),
            "total_printed": item.get("total_printed"),
            "perforation": str(item.get("perforation") or "").strip(),
            "format": str(item.get("format") or "").strip(),
        }

    def stamp_type(self, rows: List[dict]) -> str:
        """The proof type of the first ticked proof."""
        return next((row["type"] for row in rows if row.get("type")), "")

    def issue_fields(self, rows: List[dict]) -> Dict[str, Any]:
        """The proof series takes its description and technical data from filatelia."""
        fields: Dict[str, Any] = {}
        description = self.description or self.__first(rows, "description") or ""
        if description:
            fields["description"] = description
        print_type = self.__first(rows, "print_type")
        if print_type and self.resolve:
            fields["print_type"] = self.resolve("print_type", print_type)
        printer = self.__first(rows, "printer")
        if printer and self.resolve:
            fields["printer"] = self.resolve("printer", printer)
        total_printed = self.__first(rows, "total_printed")
        if total_printed is not None:
            fields["total_printed"] = total_printed
        perforation = self.__first(rows, "perforation")
        if perforation:
            fields["perforation"] = perforation
        format_ = self.__first(rows, "format")
        if format_:
            fields["note"] = f"Formato: {format_}"
        return fields

    def stamp_fields(self, row: dict) -> Dict[str, Any]:
        """The proof's own description goes on its stamp."""
        description = str(row.get("description") or "").strip()
        return {"description": description} if description else {}

    @staticmethod
    def __first(rows: List[dict], key: str) -> Any:
        """The first non-empty value of a field across the ticked proofs."""
        for row in rows:
            value = row.get(key)
            if value not in (None, ""):
                return value
        return None


class OfferCommit:
    """Creates the ticked covers or proofs as one audited series of their own."""

    @staticmethod
    def create(
        offers: RelatedSeriesOffers,
        codes: Sequence[str],
        user: Any,
    ) -> List[Issue]:
        """The created series, or an empty list when no ticked code is valid."""
        payload = offers.payload(codes)
        if payload is None:
            return []
        return [create_series(payload, user).issue]


class SeriesEmissions:
    """The emissions of one title, told apart by the series they belong to.

    A series' stamps can go out on different days (Navidad 1986: 2867 on 19
    November, 2868 on 16), so a date is not what makes two series: when every
    group's codes belong to the same series of the database, one research per
    group would repeat it, and they are one (2026-12-14).
    """

    @staticmethod
    def collapse(rows: List[dict]) -> List[dict]:
        """Merges the date groups that the database knows as one series."""
        merged: List[dict] = []
        seen: Dict[int, int] = {}
        for row in rows:
            codes = [
                str(code) for code in row.get("codes") or [row.get("code")] if code
            ]
            issue = SeriesEmissions.__owner(codes)
            if issue is not None and issue.pk in seen:
                target = merged[seen[issue.pk]]
                target["stamps"] = (target.get("stamps") or 0) + (
                    row.get("stamps") or 0
                )
                target["codes"] = list(target.get("codes") or []) + codes
                continue
            if issue is not None:
                seen[issue.pk] = len(merged)
            merged.append(dict(row))
        return merged

    @staticmethod
    def __owner(codes: List[str]) -> Optional[Issue]:
        """The one series that carries those codes, when exactly one does."""
        if not codes:
            return None
        found = list(
            Issue.objects.filter(
                Q(stamps__edifil_code__in=codes) | Q(stamps__fesofi_code__in=codes)
            ).distinct()
        )
        return found[0] if len(found) == 1 else None


class Creation:
    """A series the answer describes and the database does not have yet (R3).

    The panel is the proposal with nothing to compare: every value the sources
    bring is offered ticked, because there is no current value to respect, and an
    untick is still the editor's. The values can be edited in the panel before
    the series is written; the typed values are the overrides.

    Args:
        answer: The research response.
        resolve: Callable `(lookup_key, name) -> pk`, same as `Proposal`.
        overrides: Typed series values, by field key (``fact_<key>`` in the post).
        stamp_overrides: Typed stamp values by answer index (``stamp_<n>_<field>``).
    """

    STAMP_FIELDS: tuple[str, ...] = (
        "name",
        "description",
        "face_value",
        "color",
        "mnh",
        "used",
    )
    STAMP_FIELD_PATTERN = re.compile(
        r"^stamp_(?P<index>\d+)_"
        r"(?P<field>name|description|face_value|color|mnh|used)$"
    )

    def __init__(
        self,
        answer: Dict[str, Any],
        resolve: Optional[Callable[[str, str], int]] = None,
        overrides: Optional[Dict[str, Any]] = None,
        stamp_overrides: Optional[Dict[Any, Dict[str, Any]]] = None,
    ) -> None:
        self.answer = answer
        self.resolve = resolve
        self.overrides = {
            str(key): str(value if value is not None else "").strip()
            for key, value in (overrides or {}).items()
        }
        self.stamp_overrides: Dict[int, Dict[str, str]] = {
            int(index): {
                str(field): str(value if value is not None else "").strip()
                for field, value in values.items()
            }
            for index, values in (stamp_overrides or {}).items()
        }

    @classmethod
    def from_post(
        cls,
        answer: Dict[str, Any],
        post: Any,
        resolve: Optional[Callable[[str, str], int]] = None,
    ) -> "Creation":
        """Builds a creation carrying the values typed in the creation form."""
        overrides: Dict[str, Any] = {}
        for key, _label, _lookup in FACT_FIELDS:
            field = f"fact_{key}"
            if field in post:
                overrides[key] = post.get(field, "")
        stamp_overrides: Dict[int, Dict[str, Any]] = {}
        for field in post.keys():
            match = cls.STAMP_FIELD_PATTERN.match(field)
            if match is None:
                continue
            index = int(match.group("index"))
            stamp_overrides.setdefault(index, {})[
                match.group("field")
            ] = post.get(field, "")
        return cls(answer, resolve, overrides, stamp_overrides)

    @property
    def name(self) -> str:
        """The name the series would take, edited when typed in the panel."""
        if "name" in self.overrides:
            return self.overrides["name"]
        return offered(self.answer.get("issue_name")) or ""

    def date_text(self) -> str:
        """The series' date as the panel shows it, overridden when edited."""
        if "date" in self.overrides:
            return self.overrides["date"]
        return offered(self.answer.get("issue_date")) or ""

    @property
    def year(self) -> Optional[int]:
        """The year of the series' date: a series is created with one, always."""
        text = self.date_text()
        parsed = parse_date(text)
        if parsed is not None:
            return parsed.year
        return int(text[:4]) if text[:4].isdigit() else None

    def errors(self) -> List[Any]:
        """The typed values that cannot be understood, before writing anything."""
        errors: List[Any] = []
        if "date" in self.overrides and self.overrides["date"]:
            if parse_date(self.overrides["date"]) is None:
                errors.append(_("The date must be YYYY-MM-DD."))
        for index, values in self.stamp_overrides.items():
            for field in ("mnh", "used"):
                if field not in values or values[field] == "":
                    continue
                ok, _number = self.number(values[field])
                if not ok:
                    errors.append(
                        _(
                            "Stamp %(row)s has a value that is not a number."
                        )
                        % {"row": index + 1}
                    )
        return errors

    @staticmethod
    def number(value: Any) -> tuple[bool, Optional[float]]:
        """Reads a typed price: ``(True, None)`` for blank, ``(False, None)`` bad."""
        raw = str(value if value is not None else "").strip().replace(",", ".")
        if raw == "":
            return True, None
        try:
            return True, float(raw)
        except ValueError:
            return False, None

    def facts(self) -> List[Fact]:
        """The fields of the new series: all offered, ticked, with typed values."""
        rows = []
        for key, label, lookup in FACT_FIELDS:
            source = self.__incoming(key)
            if key in self.overrides:
                incoming: Optional[str] = self.overrides[key]
            elif source is not None:
                incoming = source
            else:
                continue
            if key == "name" and not incoming and key not in self.overrides:
                continue
            rows.append(
                Fact(
                    key=key,
                    label=label,
                    incoming=incoming,
                    current="",
                    lookup=lookup,
                    ticked=True,
                )
            )
        return rows

    def stamps(self) -> List[Dict[str, Any]]:
        """The stamps that would be created, in the order of the answer."""
        rows = []
        for index, stamp in enumerate(self.answer.get("stamps") or []):
            rows.append(
                {
                    "index": index,
                    "edifil": offered(stamp.get("edifil_code")) or "",
                    "fesofi": offered(stamp.get("fesofi_code")) or "",
                    "name": self.__stamp_value(
                        index, "name", StampName.of(stamp, self.name)
                    ),
                    "description": self.__stamp_value(
                        index,
                        "description",
                        offered(stamp.get("description")),
                    ),
                    "face_value": self.__stamp_value(
                        index,
                        "face_value",
                        offered(stamp.get("face_value")) or "",
                    ),
                    "color": self.__stamp_value(
                        index,
                        "color",
                        offered(ColorNames.text(stamp.get("color"))),
                    ),
                    "mnh": self.__stamp_value(
                        index, "mnh", stamp.get("market_value_mnh")
                    ),
                    "used": self.__stamp_value(
                        index, "used", stamp.get("market_value_used")
                    ),
                    "ticked": True,
                }
            )
        return sorted(
            rows,
            key=lambda row: StampOrder.key_for(row["edifil"], row["fesofi"]),
        )

    def cover_offers(self) -> CoverOffers:
        """The covers of the would-be series, as one series of their own."""
        names = {
            str(stamp.get("edifil_code")): StampName.of(stamp)
            for stamp in self.answer.get("stamps") or []
            if stamp.get("edifil_code")
        }
        return CoverOffers(
            self.answer,
            ticked=False,
            year=self.year,
            resolve=self.resolve,
            series_name=self.name,
            date=self.date_text() or None,
            names=names,
        )

    def covers(self) -> List[dict]:
        """The first-day covers a creation offers, always unticked."""
        return self.cover_offers().rows()

    def proof_offers(self) -> ProofOffers:
        """The official proofs of the would-be series, as a series of their own."""
        description = (
            self.overrides["description"]
            if "description" in self.overrides
            else offered(self.answer.get("description")) or ""
        )
        return ProofOffers(
            self.answer,
            ticked=False,
            year=self.year,
            resolve=self.resolve,
            series_name=self.name,
            date=self.date_text() or None,
            description=description,
        )

    def proofs(self) -> List[dict]:
        """The proofs a creation offers, always unticked."""
        return self.proof_offers().rows()

    def duplicate(self) -> Optional[Issue]:
        """The series that already has that name and date, if any.
        Two series of one year can share a name when they are two emissions of one
        title ("Uniformes militares" 1975, January and July): the **day** is what
        tells them apart, so the check uses the answer's date and only falls back
        to the year when there is none (2026-12-14).
        """
        if not self.name:
            return None
        found = Issue.objects.filter(name__iexact=self.name)
        date_text = self.date_text()
        parsed = parse_date(date_text) if date_text else None
        if parsed is not None:
            return found.filter(date=parsed).first()
        if self.year is None:
            return None
        return found.filter(year__year=self.year).first()

    def missing(self) -> Optional[str]:
        """What stops a creation, when something does: a name and a year."""
        if not self.name:
            return _("The answer carries no series name.")
        if self.year is None:
            return _("The answer carries no date, so the series has no year.")
        return None

    def payload(self, facts: Set[str], stamps: Set[int]) -> Dict[str, Any]:
        """The body of `create_series`, built from the ticks.

        Each stamp takes its own motive as its name (the series' name when the
        answer carries none), so the rows of a series can be told apart in the
        catalogue and the workspace (2026-12-15).
        """
        issue: Dict[str, Any] = {"year": self.year, "name": self.name}
        for fact in self.facts():
            if fact.key not in facts:
                continue
            value = self.__value(fact)
            if value is not None:
                issue[fact.key] = value

        rows = []
        for row in self.stamps():
            if row["index"] not in stamps:
                continue
            stamp: Dict[str, Any] = {
                "name": row["name"] or self.name,
                "face_value": row["face_value"] or NO_FACE_VALUE,
            }
            if row["edifil"]:
                stamp["edifil_code"] = row["edifil"]
            if row["fesofi"]:
                stamp["fesofi_code"] = row["fesofi"]
            if row["description"]:
                stamp["description"] = row["description"]
            if row["mnh"] is not None:
                stamp["market_value_mnh"] = f"{float(row['mnh']):.2f}"
            if row["used"] is not None:
                stamp["market_value_used"] = f"{float(row['used']):.2f}"
            if row["color"] and self.resolve:
                stamp["colors"] = ColorNames.ids(row["color"], self.resolve)
            rows.append(stamp)

        return {"issue": issue, "stamps": rows}

    # ------------------------------------------------------------------

    def __incoming(self, key: str) -> Optional[str]:
        """The value the sources bring for one field, already as text."""
        return AnswerFields.incoming(self.answer, key)

    def __stamp_value(self, index: int, field: str, original: Any) -> Any:
        """One stamp value from the answer, or the value typed for it."""
        values = self.stamp_overrides.get(index)
        if not values or field not in values:
            return original
        raw = values[field]
        if field in ("mnh", "used"):
            ok, number = self.number(raw)
            return number if ok else None
        if raw == "":
            return None if field in ("description", "color") else ""
        return raw

    def __value(self, fact: Fact) -> Any:
        """The value as the writer takes it: an id for a lookup, the value otherwise."""
        if not fact.incoming:
            return None
        if fact.lookup and self.resolve:
            return self.resolve(fact.lookup, fact.incoming)
        if fact.key == "total_printed":
            try:
                return int(float(fact.incoming))
            except (TypeError, ValueError):
                return None
        if fact.key == "date":
            parsed = parse_date(fact.incoming)
            return parsed.isoformat() if parsed else fact.incoming
        return fact.incoming


class Proposal:
    """What the answer would change in one series, and the change set it produces.

    Args:
        answer: The research response.
        issue: The series it would be written to.
        resolve: Callable `(lookup_key, name) -> pk` that turns a name from the
            sources into the id of a reference row, creating it when it is new.
            Only `changes()` needs it: showing a proposal never creates anything.
    """

    def __init__(
        self,
        answer: Dict[str, Any],
        issue: Issue,
        resolve: Optional[Callable[[str, str], int]] = None,
    ) -> None:
        self.answer = answer
        self.issue = issue
        self.resolve = resolve

    @property
    def name(self) -> str:
        """The name research brings, else the series' own.

        The sources come first: when the catalogue has the series misnamed,
        the panel leads with what research found and shows the catalogue's name
        beside it (2026-12-15).
        """
        return offered(self.answer.get("issue_name")) or self.issue.name

    @property
    def date(self) -> Optional[date]:
        """The date research brings, else the series' own."""
        parsed = parse_date(offered(self.answer.get("issue_date")) or "")
        return parsed or self.issue.date

    # ------------------------------------------------------------------
    # What the panel shows
    # -------------------------------------------------------------------

    def facts(self) -> List[Fact]:
        """The series fields, each with its value, its current value and its box."""
        rows = []
        for key, label, lookup in FACT_FIELDS:
            incoming = self.__incoming(key)
            current = self.__current(key)
            rows.append(
                Fact(
                    key=key,
                    label=label,
                    incoming=incoming,
                    current=current,
                    lookup=lookup,
                    ticked=incoming is not None and not current,
                )
            )
        return rows

    def stamps(self) -> List[Dict[str, Any]]:
        """The stamps of the answer, matched to the series' rows by their codes.

        A stamp the series does not have yet is shown with a box of its own and
        **not ticked**: applying it creates the row with the answer's data, while
        the batch keeps its rule of never creating (it only reads `ticks()`).
        """
        rows = []
        for index, stamp in enumerate(self.answer.get("stamps") or []):
            codes = [
                offered(stamp.get("edifil_code")),
                offered(stamp.get("fesofi_code")),
            ]
            match = self.__stamp(codes)
            rows.append(
                {
                    "index": index,
                    "row": match,
                    "edifil": codes[0] or "",
                    "fesofi": codes[1] or "",
                    # The rows of the catalogue are what a person reads here; a
                    # stamp the series lacks takes its motive as its name, and the
                    # description the sources bring goes underneath (and can be a
                    # paragraph, which the panel clamps).
                    "name": (
                        match.name
                        if match
                        else StampName.of(stamp)
                        or offered(stamp.get("description"))
                        or ""
                    ),
                    # The model tends to repeat the series' text in every stamp; it
                    # is one description and showing it five times is noise.
                    "description": self.__stamp_description(stamp),
                    "face_value": offered(stamp.get("face_value")),
                    "color": offered(ColorNames.text(stamp.get("color"))),
                    "mnh": stamp.get("market_value_mnh"),
                    "used": stamp.get("market_value_used"),
                    "current_mnh": match.market_value_mnh if match else None,
                    "current_used": match.market_value_used if match else None,
                    "ticked": match is not None,
                }
            )
        return sorted(
            rows,
            key=lambda row: StampOrder.key_for(row["edifil"], row["fesofi"]),
        )

    def gaps(self) -> List[Dict[str, Any]]:
        """What no source backs, as the API reported it."""
        return [
            gap
            for gap in self.answer.get("gaps") or []
            if isinstance(gap, dict) and gap.get("reason")
        ]

    def cover_offers(self) -> CoverOffers:
        """The covers of the series, as a series of their own each.

        Research comes first: the covered series' name and date and the covered
        stamps' motives are those the answer brought; the catalogue's values are
        only the fallback when the answer has none (2026-12-15).
        """
        names = {
            str(stamp.edifil_code): stamp.name
            for stamp in self.issue.stamps.all()
            if stamp.edifil_code and stamp.name
        }
        for stamp in self.answer.get("stamps") or []:
            code = offered(stamp.get("edifil_code"))
            motive = StampName.of(stamp)
            if code and motive:
                names[code] = motive
        research_date = parse_date(offered(self.answer.get("issue_date")) or "")
        return CoverOffers(
            self.answer,
            ticked=False,
            year=research_date.year if research_date else self.issue.year.year,
            resolve=self.resolve,
            series_name=offered(self.answer.get("issue_name")) or self.issue.name,
            date=research_date or self.issue.date,
            names=names,
        )

    def covers(self) -> List[dict]:
        """The first-day covers offered as series of their own."""
        return self.cover_offers().rows()

    def proof_offers(self) -> ProofOffers:
        """The proofs of the series, as a series of their own each."""
        research_date = parse_date(offered(self.answer.get("issue_date")) or "")
        description = (
            offered(self.issue.description)
            or offered(self.answer.get("description"))
            or ""
        )
        return ProofOffers(
            self.answer,
            ticked=False,
            year=research_date.year if research_date else self.issue.year.year,
            resolve=self.resolve,
            series_name=offered(self.answer.get("issue_name")) or self.issue.name,
            date=research_date or self.issue.date,
            description=description,
        )

    def proofs(self) -> List[dict]:
        """The proofs offered as series of their own."""
        return self.proof_offers().rows()

    def sources(self) -> List[Dict[str, Any]]:
        """What each source answered, in the order the API lists them."""
        return [row for row in self.answer.get("sources") or [] if isinstance(row, dict)]

    def ticks(self) -> tuple[Set[str], Set[int]]:
        """The rows the panel ticks on its own, and the batch takes as its rule.

        A field is ticked when the series has nothing there; a stamp, when it is
        already in the series. That is the whole of "the defaults": nothing that
        overwrites and nothing that creates, so a batch of them is a decision a
        person can describe in one sentence.
        """
        facts = {fact.key for fact in self.facts() if fact.ticked}
        stamps = {
            row["row"].pk for row in self.stamps() if row["row"] is not None and row["ticked"]
        }
        return facts, stamps

    def count(self, facts: Set[str], stamps: Set[int]) -> int:
        """How many rows a set of ticks would write."""
        return len(facts) + len(stamps)

    # ------------------------------------------------------------------
    # What gets written
    # ------------------------------------------------------------------

    def changes(
        self,
        facts: Set[str],
        stamps: Set[int],
        new_stamps: Optional[Set[int]] = None,
    ) -> List[Dict[str, Any]]:
        """The change set for `/apply`, one entry per ticked row.

        Args:
            facts: The series fields whose box was ticked.
            stamps: The ids of the series' stamps whose box was ticked.
            new_stamps: The positions in the answer of the stamps the series does
                not have and whose box was ticked; each one is created.

        Returns:
            The rows of the change set; empty when nothing was ticked, which is a
            request that should not reach the writer at all.
        """
        new_stamps = set(new_stamps or ())
        patch: Dict[str, Any] = {}
        for fact in self.facts():
            if fact.key not in facts or fact.incoming is None:
                continue
            value = self.__patch_value(fact)
            if value is not None:
                patch[fact.key] = value

        changes: List[Dict[str, Any]] = []
        if patch:
            changes.append(
                {
                    "model": "issue",
                    "op": "update",
                    "object_id": self.issue.pk,
                    "patch": patch,
                    "expected_updated_at": (
                        self.issue.updated_at.isoformat()
                        if self.issue.updated_at
                        else None
                    ),
                }
            )

        for row in self.stamps():
            stamp = row["row"]
            if stamp is None:
                if row["index"] in new_stamps:
                    changes.append(
                        {
                            "model": "stamp",
                            "op": "create",
                            "patch": self.__new_stamp(row),
                        }
                    )
                continue
            if stamp.pk not in stamps:
                continue
            stamp_patch = {}
            if row["mnh"] is not None:
                stamp_patch["market_value_mnh"] = f"{float(row['mnh']):.2f}"
            if row["used"] is not None:
                stamp_patch["market_value_used"] = f"{float(row['used']):.2f}"
            if row["description"]:
                stamp_patch["description"] = row["description"]
            if row["face_value"] and not stamp.face_value:
                stamp_patch["face_value"] = row["face_value"]
            if row["color"] and not stamp.colors.exists() and self.resolve:
                stamp_patch["colors"] = ColorNames.ids(row["color"], self.resolve)
            if stamp_patch:
                changes.append(
                    {
                        "model": "stamp",
                        "op": "update",
                        "object_id": stamp.pk,
                        "patch": stamp_patch,
                        "expected_updated_at": (
                            stamp.updated_at.isoformat() if stamp.updated_at else None
                        ),
                    }
                )
        return changes

    def preview(self, stamps: Set[int]) -> Dict[str, Any]:
        """What the research brings, as label/current/incoming rows.

        The batch screen shows the series fields as well as the stamps before
        applying so the editor can choose what to write. Series fields with a
        current value are offered unticked (the defaults only fill empties).
        It reads the same rows `changes()` writes, without resolving lookups
        or creating anything.
        """
        fact_rows = []
        for fact in self.facts():
            if fact.incoming is None:
                continue
            fact_rows.append(
                {
                    "key": fact.key,
                    "label": str(fact.label),
                    "current": fact.current,
                    "incoming": fact.incoming,
                    "ticked": fact.ticked,
                }
            )
        stamp_rows = []
        for row in self.stamps():
            stamp = row["row"]
            if stamp is None or stamp.pk not in stamps:
                continue
            fields = self.__stamp_preview(row, stamp)
            if fields:
                stamp_rows.append(
                    {
                        "id": stamp.pk,
                        "name": stamp.name,
                        "code": stamp.edifil_code or stamp.fesofi_code or "",
                        "fields": fields,
                    }
                )
        covers = [
            {
                "code": row["code"],
                "series_name": row.get("series_name") or "",
                "stamp_name": row.get("stamp_name") or "",
                "codes": row.get("codes") or [],
                "format": row.get("format") or "",
            }
            for row in self.covers()
            if not row["exists"]
        ]
        proofs = [
            {
                "code": row["code"],
                "series_name": row.get("series_name") or "",
                "stamp_name": row.get("stamp_name") or "",
                "title": row.get("title") or "",
                "type": row.get("type") or "",
            }
            for row in self.proofs()
            if not row["exists"]
        ]
        return {
            "facts": fact_rows,
            "stamps": stamp_rows,
            "covers": covers,
            "proofs": proofs,
        }

    def __stamp_preview(
        self, row: Dict[str, Any], stamp: Stamp
    ) -> List[Dict[str, str]]:
        """The fields one existing stamp would get, as the batch preview."""
        fields: List[Dict[str, str]] = []
        if row["mnh"] is not None:
            fields.append(
                {
                    "label": str(_("New")),
                    "current": self.__price_text(row["current_mnh"]),
                    "incoming": self.__price_text(row["mnh"]),
                }
            )
        if row["used"] is not None:
            fields.append(
                {
                    "label": str(_("Used")),
                    "current": self.__price_text(row["current_used"]),
                    "incoming": self.__price_text(row["used"]),
                }
            )
        if row["description"]:
            fields.append(
                {
                    "label": str(_("Description")),
                    "current": str(stamp.description or ""),
                    "incoming": str(row["description"]),
                }
            )
        if row["face_value"] and not stamp.face_value:
            fields.append(
                {
                    "label": str(_("Face value")),
                    "current": str(stamp.face_value or ""),
                    "incoming": str(row["face_value"]),
                }
            )
        if row["color"] and not stamp.colors.exists() and self.resolve:
            fields.append(
                {
                    "label": str(_("Colour")),
                    "current": "",
                    "incoming": str(row["color"]),
                }
            )
        return fields

    @staticmethod
    def __price_text(value: Any) -> str:
        """A price as the preview shows it, or empty when there is none."""
        if value is None:
            return ""
        try:
            return f"{float(value):.2f}"
        except (TypeError, ValueError):
            return str(value)

    def __new_stamp(self, row: Dict[str, Any]) -> Dict[str, Any]:
        """The row of a stamp the series does not have, as `create` takes it.

        The stamp takes the name the row shows (its motive, or the series' name
        when the answer has none) and keeps its own face value, codes,
        description, colour and prices.
        """
        patch: Dict[str, Any] = {
            "issue": self.issue.pk,
            "name": row["name"] or self.issue.name,
            "face_value": row["face_value"] or NO_FACE_VALUE,
        }
        if row["edifil"]:
            patch["edifil_code"] = row["edifil"]
        if row["fesofi"]:
            patch["fesofi_code"] = row["fesofi"]
        if row["description"]:
            patch["description"] = row["description"]
        if row["mnh"] is not None:
            patch["market_value_mnh"] = f"{float(row['mnh']):.2f}"
        if row["used"] is not None:
            patch["market_value_used"] = f"{float(row['used']):.2f}"
        if row["color"] and self.resolve:
            patch["colors"] = ColorNames.ids(row["color"], self.resolve)
        return patch

    # ------------------------------------------------------------------
    # Pieces
    # ------------------------------------------------------------------

    def __incoming(self, key: str) -> Optional[str]:
        """The value the sources bring for one field, already as text."""
        return AnswerFields.incoming(self.answer, key)

    def __current(self, key: str) -> str:
        """What the series has today, as the panel shows it."""
        value = getattr(self.issue, key, None)
        if value is None:
            return ""
        if key == "date":
            # The house format (`1 dic 1853`), and never a crash on a value that is
            # not a date yet.
            return date_text(value) if hasattr(value, "month") else str(value)
        if key in ("country", "stamp_type", "printer", "print_type", "paper_type", "artist"):
            return getattr(value, "name", "") or ""
        return str(value)

    def __patch_value(self, fact: Fact) -> Any:
        """The value as the writer takes it: the id of a row, or the value itself."""
        if fact.lookup and fact.incoming and self.resolve is not None:
            return self.resolve(fact.lookup, fact.incoming)
        if fact.key == "total_printed":
            try:
                return int(float(fact.incoming or 0))
            except (TypeError, ValueError):
                return None
        return fact.incoming

    def __stamp_description(self, stamp: Dict[str, Any]) -> Optional[str]:
        """The stamp's own description, unless it is the series' copied again."""
        text = offered(stamp.get("description"))
        if text is None or text == offered(self.answer.get("description")):
            return None
        return text

    def __stamp(self, codes: List[Optional[str]]) -> Optional[Stamp]:
        """The row of this series whose Edifil or Fesofi code is the one asked."""
        for code in codes:
            if not code:
                continue
            found = (
                self.issue.stamps.filter(edifil_code=code).first()
                or self.issue.stamps.filter(fesofi_code=code).first()
            )
            if found is not None:
                return found
        return None
