"""Prices from `filatelia.online` (plan step A7).

A Spanish shop on the same store software as Fesofi, and the only structured price
source left after Colnect: its products carry `Nº Edifil`, `Estado` (condition) and
`Año`, so a code resolves to the asking prices of the stamps it has in stock.

What it gives is an **asking price**, never a sale, and only for the stock it has
that day. That is why an observation says `kind: "ask"` and why the valuation needs
three of them before answering.
"""

from __future__ import annotations

import html
import re
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional, Sequence

from bs4 import BeautifulSoup

from ai_api.sources.base import Observation
from ai_api.sources.store import StoreCatalogue
from ai_api.text import condition_of, strip_html
from ai_api.validation import IssueDates


# The shop's attributes, by id (they are fixed once the store is installed).
EDIFIL_ATTRIBUTE = 45
CONDITION_ATTRIBUTE = 12
YEAR_ATTRIBUTE = 2
EDIFIL_TAXONOMY = "pa_sello-numeracion"
YEAR_TAXONOMY = "pa_sello-ano"

#: The shop's category holding its official proofs.
PROOFS_CATEGORY = 114

#: The two proof types the catalogue names.
PROOF_ARTIST = "Prueba de artista"
PROOF_LUXURY = "Prueba de lujo"

#: The printer name the catalogue uses for the shop's "F.N.M.T.".
FNMT_PRINTER = "Fábrica Nacional de Moneda y Timbre"


class ProofDetails:
    """Reads a proof's narrative and technical data from the shop's HTML.

    The store puts both in the product `description`: paragraphs about the proof
    and a "Datos técnicos" list with the print procedure, printer, print run,
    format and perforation. Keeping the reading here lets the proof row and the
    series it creates carry the same values.
    """

    TECHNICAL_HEADING = re.compile(r"datos\s+t[eé]cnicos", re.I)
    IDENTIFICATION = re.compile(r"^prueba\s+oficial\b.*\bedifil\b", re.I)
    DATE = re.compile(
        r"^fecha\s+de\s+(?:puesta\s+en\s+circulaci[oó]n|emisi[oó]n)[^:]*:\s*(.+)$",
        re.I,
    )
    PRINT_TYPE = re.compile(
        r"^procedimiento\s+de\s+impresi[oó]n\s*:\s*(.+)$", re.I
    )
    PRINTER = re.compile(r"^impresas?\s+en\s+(?:la\s+)?(.+)$", re.I)
    PERFORATION = re.compile(r"^dentado\s*:\s*(.+)$", re.I)
    FORMAT = re.compile(r"^formato\s*:\s*(.+)$", re.I)
    FORMAT_ANY = re.compile(r"^formato\b[^:]*:\s*(.+)$", re.I)
    PRINT_RUN = re.compile(r"^tirada\s*:\s*(.+)$", re.I)
    PRINT_JOIN = re.compile(r"\s+(?:y|e)\s+", re.I)
    CONTROL = re.compile(
        r"^(n[º°o]?\s*)?(n[uú]mero\s+de\s+)?control\b", re.I
    )

    @classmethod
    def of(cls, product: Dict[str, Any]) -> Dict[str, Any]:
        """The description and technical fields of one proof product."""
        soup = BeautifulSoup(str(product.get("description") or ""), "html.parser")
        for br in soup.find_all("br"):
            br.replace_with(" ")
        blocks = cls.__blocks(soup)
        fields = cls.__technical(blocks)
        fields["description"] = cls.__description(blocks)
        return fields

    @classmethod
    def __blocks(cls, soup: BeautifulSoup) -> List[tuple[str, str]]:
        """The readable blocks of the description, in document order."""
        blocks: List[tuple[str, str]] = []
        for tag in soup.find_all(["h2", "h3", "p", "li"]):
            text = " ".join(tag.get_text("", strip=False).split())
            if text:
                blocks.append((str(tag.name), text))
        return blocks

    @classmethod
    def __technical(cls, blocks: List[tuple[str, str]]) -> Dict[str, Any]:
        """The values of the technical list (and of any matching paragraph)."""
        fields: Dict[str, Any] = {
            "print_type": "",
            "printer": "",
            "total_printed": None,
            "perforation": "",
            "format": "",
        }
        fallback_format = ""
        for _tag, text in blocks:
            match = cls.PRINT_TYPE.match(text)
            if match and not fields["print_type"]:
                fields["print_type"] = cls.__print_type(match.group(1))
                continue
            match = cls.PRINTER.match(text)
            if match and not fields["printer"]:
                fields["printer"] = cls.__printer(match.group(1))
                continue
            match = cls.PERFORATION.match(text)
            if match and not fields["perforation"]:
                fields["perforation"] = cls.__capitalise(
                    cls.__clean(match.group(1))
                )
                continue
            match = cls.FORMAT.match(text)
            if match and not fields["format"]:
                fields["format"] = cls.__clean(match.group(1))
                continue
            match = cls.FORMAT_ANY.match(text)
            if match and not fallback_format:
                fallback_format = cls.__clean(match.group(1))
                continue
            match = cls.PRINT_RUN.match(text)
            if match and fields["total_printed"] is None:
                fields["total_printed"] = cls.__number(match.group(1))
        if not fields["format"]:
            fields["format"] = fallback_format
        return fields

    @classmethod
    def __description(cls, blocks: List[tuple[str, str]]) -> str:
        """The narrative text, without the technical list or identification."""
        paragraphs: List[str] = []
        for tag, text in blocks:
            if tag in ("h2", "h3"):
                if cls.TECHNICAL_HEADING.search(text):
                    break
                continue
            if cls.IDENTIFICATION.match(text):
                continue
            if cls.__is_technical(text):
                continue
            paragraphs.append(text)
        return " ".join(paragraphs).strip()

    @classmethod
    def __is_technical(cls, text: str) -> bool:
        """Whether a block is one of the technical list lines."""
        return bool(
            cls.DATE.match(text)
            or cls.PRINT_TYPE.match(text)
            or cls.PRINTER.match(text)
            or cls.PERFORATION.match(text)
            or cls.FORMAT_ANY.match(text)
            or cls.PRINT_RUN.match(text)
            or cls.CONTROL.match(text)
        )

    @staticmethod
    def __clean(text: str) -> str:
        """Trimmed text with its inner spacing collapsed."""
        cleaned = " ".join(str(text or "").split()).rstrip(".").strip()
        cleaned = re.sub(r"\(\s+", "(", cleaned)
        return re.sub(r"\s+\)", ")", cleaned)

    @classmethod
    def __print_type(cls, text: str) -> str:
        """The print technique, with `+` between combined techniques."""
        cleaned = cls.PRINT_JOIN.sub(" + ", cls.__clean(text))
        return " ".join(cleaned.split())

    @staticmethod
    def __printer(text: str) -> str:
        """The printer name, with the shop's abbreviation spelled out."""
        cleaned = ProofDetails.__clean(text)
        compact = re.sub(r"[^a-z]", "", cleaned.lower())
        if compact == "fnmt":
            return FNMT_PRINTER
        return cleaned

    @staticmethod
    def __capitalise(text: str) -> str:
        """Capitalises the first letter of a lowercase value."""
        return text[:1].upper() + text[1:] if text else text

    @staticmethod
    def __number(text: str) -> Optional[int]:
        """The print run as an integer ("55.000" -> 55000)."""
        digits = re.sub(r"[^\d]", "", text or "")
        return int(digits) if digits else None


class FilateliaCatalogue(StoreCatalogue):
    """Read the asking prices one shop has for a catalogue code."""

    name = "filatelia"
    root = "https://filatelia.online/wp-json/wc/store/v1"

    def prices(
        self, edifil: str, year: str = "", timeout: Optional[float] = None
    ) -> List[Observation]:
        """Return the prices the shop asks for one Edifil code.

        Args:
            edifil: the catalogue code, e.g. "2867". Empty or unknown is no answer.
            year: the emission year, used as a filter when the code was reused.
            timeout: seconds this call may take, when the caller has a budget.

        Returns:
            One observation per product with a price. An empty list means the shop
            does not stock it, which is a gap, not an error.
        """
        code = (edifil or "").strip()
        if not code:
            return []

        term_id = self._term_id(EDIFIL_ATTRIBUTE, code, timeout)
        if term_id is None:
            self.log.debug(f"{self.name}: no term for edifil {code}")
            return []

        filters = []
        if year:
            year_term = self._term_id(YEAR_ATTRIBUTE, year, timeout)
            if year_term is not None:
                filters.append((YEAR_TAXONOMY, year_term))

        term = {
            "id": term_id,
            "name": code,
            "taxonomy": EDIFIL_TAXONOMY,
            "attribute": EDIFIL_ATTRIBUTE,
        }
        products = self._products(term, filters or None, timeout)

        observations = []
        for product in products:
            price = self._price(product)
            if price is None:
                # A product without a price is not a price of zero.
                continue
            observations.append(self._observation(product, code, price))

        self.log.debug(f"{self.name}: {len(observations)} price(s) for {code}")
        return observations

    def proofs(
        self,
        name: str = "",
        date: str = "",
        motives: Sequence[str] = (),
        timeout: Optional[float] = None,
    ) -> List[dict]:
        """Official artist/luxury proofs that belong to one series.

        The shop keeps all its proofs in one category (`pruebas-oficiales`), not
        linked to the stamp codes. The year is the filter the store supports; the
        rest is matched here by the proof's issue date, or by the series' and
        stamps' words when the proof carries no date.

        Args:
            name: The series title, as research knows it.
            date: The series' issue date, ISO or as the source writes it.
            motives: The stamps' motives, to help when the date is missing.
            timeout: Seconds this lookup may take.

        Returns:
            `[{"code", "number", "title", "type", "date", "sku"}, ...]`, ordered
            by code, with only luxury and artist proofs.
        """
        year = self._year_of(f"{date} {name}")
        if not year:
            return []
        year_term = self._term_id(YEAR_ATTRIBUTE, year, timeout)
        if year_term is None:
            return []

        products = self._list(
            f"{self.root}/products",
            {
                "category": str(PROOFS_CATEGORY),
                "attributes[0][attribute]": YEAR_TAXONOMY,
                "attributes[0][term_id]": str(year_term),
                "per_page": "100",
            },
            timeout,
        )

        found: List[dict] = []
        for product in products:
            proof = self.__proof(product)
            if proof is None:
                continue
            if not self.__proof_matches(proof, name, date, motives):
                continue
            found.append(proof)
        found.sort(key=lambda row: row["code"])
        return found

    def __proof(self, product: Dict[str, Any]) -> Optional[dict]:
        """One product as a proof row, or None when it is not lujo/artista."""
        attributes = self._attributes(product)
        raw = str(attributes.get(self._normalise("Nº Edifil")) or "").strip()
        numbers = re.findall(r"\d+", raw)
        if not numbers:
            return None
        proof_type = self.__proof_type(product)
        if proof_type is None:
            return None
        number = (
            numbers[0]
            if len(numbers) == 1
            else f"{numbers[0]}/{numbers[-1]}"
        )
        proof = {
            "code": f"PO{number}",
            "number": number,
            "title": self.__proof_title(product),
            "type": proof_type,
            "date": self.__proof_date(product),
            "sku": str(product.get("sku") or ""),
        }
        proof.update(ProofDetails.of(product))
        return proof

    def __proof_type(self, product: Dict[str, Any]) -> Optional[str]:
        """Artist or luxury proof, from the shop's own wording."""
        short = self._normalise(
            strip_html(product.get("short_description") or "")
        )
        description = self._normalise(
            strip_html(product.get("description") or "")
        )
        name = self._normalise(
            strip_html(html.unescape(str(product.get("name") or "")))
        )
        for text in (short, description):
            if "lujo" in text:
                return PROOF_LUXURY
            if "artista" in text:
                return PROOF_ARTIST
        skip = (
            "prueba de color",
            "prueba oficial de color",
            "prueba de abonados",
            "prueba especial",
            "prueba oficial calcográfica",
            "prueba calcográfica",
        )
        if any(phrase in short for phrase in skip):
            return None
        if name.startswith("prueba oficial"):
            return PROOF_ARTIST
        return None

    @staticmethod
    def __proof_title(product: Dict[str, Any]) -> str:
        """The proof's title without the official-proof wrapper."""
        raw = html.unescape(str(product.get("name") or "")).strip()
        parts = re.split(r"\s+[–—]\s+", raw)
        if len(parts) > 1:
            useful = [
                part
                for part in parts[1:]
                if not re.match(r"^a[nñ]o\s+\d{4}$", part, re.I)
            ]
            if useful:
                return " – ".join(useful).strip()
        return raw

    @staticmethod
    def __proof_date(product: Dict[str, Any]) -> str:
        """The proof's circulation date as ISO, or empty when it says none."""
        description = strip_html(product.get("description") or "")
        match = re.search(
            r"Fecha de (?:puesta en circulaci[oó]n|emisi[oó]n)[^:]*:\s*([^\n]+)",
            description,
            re.I,
        )
        if match is None:
            return ""
        text = match.group(1)
        date_match = re.search(
            r"(\d{1,2}\s+de\s+[a-záéíóú]+(?:\s+de)?\s+\d{4}"
            r"|\d{1,2}\s+[a-záéíóú]+\s+\d{4}"
            r"|\d{4}-\d{2}-\d{2}"
            r"|\d{1,2}[-/]\d{1,2}[-/]\d{2,4})",
            text,
            re.I,
        )
        if date_match is None:
            return ""
        phrase = re.sub(r"\bde\b", " ", date_match.group(1), flags=re.I)
        return IssueDates.iso(phrase) or ""

    def __proof_matches(
        self,
        proof: Dict[str, Any],
        name: str,
        date: str,
        motives: Sequence[str],
    ) -> bool:
        """Whether a proof belongs to the series being researched."""
        proof_date = proof.get("date") or ""
        series_date = IssueDates.iso(str(date or "")) or ""
        if proof_date and series_date:
            if proof_date == series_date:
                return True
            return len(self.__shared_words(proof, name, motives)) >= 2
        return bool(self.__shared_words(proof, name, motives))

    def __shared_words(
        self,
        proof: Dict[str, Any],
        name: str,
        motives: Sequence[str],
    ) -> set:
        """Significant words shared by the proof title and the series."""
        query = self.__words(" ".join([name, *motives]))
        title = self.__words(proof.get("title") or "")
        return query & title

    @classmethod
    def __words(cls, text: str) -> set:
        """Comparable words: no accents, no years, no tiny tokens."""
        normalised = cls._normalise(strip_html(text))
        words = set()
        for token in re.findall(r"[a-z0-9]+", normalised):
            if len(token) < 3 or token in cls.__stopwords():
                continue
            if token.isdigit():
                continue
            if token.endswith("s") and len(token) > 4:
                token = token[:-1]
            words.add(token)
        return words

    @staticmethod
    def __stopwords() -> set:
        """Words that do not identify a series."""
        return {
            "del", "las", "los", "una", "unos", "unas", "con", "por",
            "para", "serie", "sello", "sellos", "hoja", "hojas", "bloque",
            "emision", "prueba", "oficial", "oficiales", "artista", "lujo",
            "copia", "color", "ano",
        }

    def _observation(self, product: dict, code: str, price: float) -> Observation:
        """Turn one product into an observation, condition included."""
        attributes = self._attributes(product)
        return Observation(
            source=self.name,
            price=Decimal(str(price)).quantize(Decimal("0.01")),
            kind="ask",
            currency=self._currency(product),
            condition=self.condition_of(attributes.get(self._normalise("Estado"))),
            url=product.get("permalink") or "",
            external_id=str(product.get("id") or ""),
            subject_code=code,
            observed_at=datetime.now(timezone.utc),
            raw={
                "name": product.get("name"),
                "estado": attributes.get(self._normalise("Estado")),
                "year": attributes.get(self._normalise("Año")),
            },
        )

    @staticmethod
    def condition_of(text: Optional[str]) -> str:
        """Map the shop's wording to the conditions the API speaks."""
        return condition_of(text)
