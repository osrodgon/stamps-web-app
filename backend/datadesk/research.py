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

from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Sequence, Set

from django.utils.translation import gettext_lazy as _
from datadesk.ordering import StampOrder
from datadesk.texts import date_text

from datadesk.write import create_lookup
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
    """

    def __init__(self, answer: Dict[str, Any], allow_name: bool = True) -> None:
        self.answer = answer
        self.allow_name = allow_name

    def codes(self) -> List[str]:
        """The Fesofi codes the answer carries, in order and without repeats."""
        codes: List[str] = []
        for stamp in self.answer.get("stamps") or []:
            code = offered(stamp.get("fesofi_code"))
            if code and code not in codes:
                codes.append(code)
        return codes

    def candidates(self) -> List[Issue]:
        """The series it could be: by code first, by year and name only as a fallback.

        The code is what a stamp carries and a name is not: so when a code matches
        something, the name is not consulted at all and the answer cannot be
        dragged into a different series that happens to share the title. A code
        that matches nothing is a series the database does not have yet, not the
        one its name happens to hit.
        """
        by_code = self.__by_code()
        if by_code:
            return by_code
        return self.__by_name() if self.allow_name else []

    def issue(self) -> Optional[Issue]:
        """The series, when there is exactly one; two candidates are not a match."""
        candidates = self.candidates()
        return candidates[0] if len(candidates) == 1 else None

    def reason(self) -> str:
        """`code`, `name` or empty — what decided the match, for the panel."""
        if self.__by_code():
            return "code"
        if self.allow_name and self.__by_name():
            return "name"
        return ""

    def __by_code(self) -> List[Issue]:
        codes = self.codes()
        if not codes:
            return []
        return list(
            Issue.objects.filter(stamps__fesofi_code__in=codes)
            .distinct()
            .order_by("pk")[:5]
        )

    def __by_name(self) -> List[Issue]:
        name = offered(self.answer.get("issue_name"))
        if name is None:
            return []

        found = Issue.objects.filter(name__iexact=name)
        year = (offered(self.answer.get("issue_date")) or "")[:4]
        if year.isdigit():
            found = found.filter(year__year=int(year))
        return list(found.order_by("pk")[:5])


class Creation:
    """A series the answer describes and the database does not have yet (R3).

    The panel is the proposal with nothing to compare: every value the sources
    bring is offered ticked, because there is no current value to respect, and an
    untick is still the editor's.

    Args:
        answer: The research response.
        resolve: Callable `(lookup_key, name) -> pk`, same as `Proposal`.
    """

    def __init__(
        self,
        answer: Dict[str, Any],
        resolve: Optional[Callable[[str, str], int]] = None,
    ) -> None:
        self.answer = answer
        self.resolve = resolve

    @property
    def name(self) -> str:
        """The name the series would take, or empty when the answer has none."""
        return offered(self.answer.get("issue_name")) or ""

    @property
    def year(self) -> Optional[int]:
        """The year of the answer: a series is created with one, always."""
        date = offered(self.answer.get("issue_date")) or ""
        return int(date[:4]) if date[:4].isdigit() else None

    def facts(self) -> List[Fact]:
        """The fields of the new series: all offered, ticked, with no current value."""
        rows = []
        for key, label, lookup in FACT_FIELDS:
            incoming = self.__incoming(key)
            if incoming is None:
                continue
            if key == "name" and not incoming:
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
                    "name": self.name,
                    "description": offered(stamp.get("description")),
                    "face_value": offered(stamp.get("face_value")) or "",
                    "color": offered(stamp.get("color")),
                    "mnh": stamp.get("market_value_mnh"),
                    "used": stamp.get("market_value_used"),
                    "ticked": True,
                }
            )
        return sorted(
            rows,
            key=lambda row: StampOrder.key_for(row["edifil"], row["fesofi"]),
        )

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
        date = offered(self.answer.get("issue_date"))
        if date:
            return found.filter(date=date).first()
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

        The stamps take the series' name: the answer carries long descriptions and
        no short name, and a series' `mode=new` prefills them the same way. The
        editor renames them in the workspace if they want.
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
                "name": self.name,
                "face_value": row["face_value"],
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
                stamp["colors"] = [self.resolve("color", row["color"])]
            rows.append(stamp)

        return {"issue": issue, "stamps": rows}

    # ------------------------------------------------------------------

    def __incoming(self, key: str) -> Optional[str]:
        """The value the sources bring for one field, already as text."""
        return AnswerFields.incoming(self.answer, key)

    def __value(self, fact: Fact) -> Any:
        """The value as the writer takes it: an id for a lookup, the value otherwise."""
        if fact.lookup and fact.incoming and self.resolve:
            return self.resolve(fact.lookup, fact.incoming)
        if fact.key == "total_printed":
            try:
                return int(float(fact.incoming or 0))
            except (TypeError, ValueError):
                return None
        if fact.key == "name":
            return fact.incoming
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

    # ------------------------------------------------------------------
    # What the panel shows
    # ------------------------------------------------------------------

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
                    # The rows of the catalogue are what a person reads here; the
                    # description the sources bring goes underneath (and can be a
                    # paragraph, which the panel clamps).
                    "name": (match.name if match else offered(stamp.get("description")) or ""),
                    # The model tends to repeat the series' text in every stamp; it
                    # is one description and showing it five times is noise.
                    "description": self.__stamp_description(stamp),
                    "face_value": offered(stamp.get("face_value")),
                    "color": offered(stamp.get("color")),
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
                stamp_patch["colors"] = [self.resolve("color", row["color"])]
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

    def __new_stamp(self, row: Dict[str, Any]) -> Dict[str, Any]:
        """The row of a stamp the series does not have, as `create` takes it.

        It follows the creation of a whole series: the stamp takes the series'
        name (the answer carries long descriptions and no short name) and keeps
        its own face value, codes, description, colour and prices.
        """
        patch: Dict[str, Any] = {
            "issue": self.issue.pk,
            "name": self.issue.name,
            "face_value": row["face_value"] or "",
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
            patch["colors"] = [self.resolve("color", row["color"])]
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
