"""Gazetteer + regex location extractor for campus complaints (English/Hinglish/Hindi)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_GAZETTEER_PATH = ROOT / "data" / "gazetteer.json"

_gazetteer_cache: list[tuple[str, str]] | None = None

# Primary buildings take precedence over facility/sub-area aliases (e.g.
# "Hostel D night mess" -> "Hostel D", not "Mess").
_PRIMARY_BUILDINGS = {
    "Hostel A",
    "Hostel B",
    "Hostel C",
    "Hostel D",
    "Academic Block",
    "Admin Block",
}

# Leading digit of a 3-digit room number (e.g. "214" -> "2", "B-305" -> "3").
_INFERRED_FLOOR_FROM_ROOM_RE = re.compile(r"^[A-Za-z]?-?([1-9])\d{2}$")

# Ordered word/ordinal patterns mapped to normalized floor strings.
_FLOOR_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"(?:\bground\s*floor\b|\bgf\b|ग्राउंड\s*फ्लोर|भूतल)", re.IGNORECASE), "Ground"),
    (
        re.compile(
            r"(?:\b(?:1st|first)\s*floor\b|\bfloor\s*(?:1|one)\b|(?:पहले|फर्स्ट)\s*फ्लोर|\b1\s*floor\b)",
            re.IGNORECASE,
        ),
        "1",
    ),
    (
        re.compile(
            r"(?:\b(?:2nd|second)\s*floor\b|\bfloor\s*(?:2|two)\b|(?:दूसरे|सेकंड)\s*फ्लोर|\b2\s*floor\b)",
            re.IGNORECASE,
        ),
        "2",
    ),
    (
        re.compile(
            r"(?:\b(?:3rd|third)\s*floor\b|\bfloor\s*(?:3|three)\b|(?:तीसरे|थर्ड)\s*फ्लोर|\b3\s*floor\b)",
            re.IGNORECASE,
        ),
        "3",
    ),
    (
        re.compile(
            r"(?:\b(?:4th|fourth)\s*floor\b|\bfloor\s*(?:4|four)\b|(?:चौथे|फोर्थ)\s*फ्लोर|\b4\s*floor\b)",
            re.IGNORECASE,
        ),
        "4",
    ),
    (
        re.compile(
            r"(?:\b(?:5th|fifth)\s*floor\b|\bfloor\s*(?:5|five)\b|(?:पांचवें|पाँचवें|फिफ्थ)\s*फ्लोर|\b5\s*floor\b)",
            re.IGNORECASE,
        ),
        "5",
    ),
]

# Explicit room expressions: "room 214", "room no. 214", "rm 214", "room B-305", "रूम 214", "hall 101".
_ROOM_REGEX = re.compile(
    r"(?:room|rm|hall|class\s*room|रूम)\s*(?:no\.?|number|#)?\s*([a-zA-Z]?-?\d{2,4})\b",
    re.IGNORECASE,
)

# Shorthand like "Academic Block 302 ka AC" or "Hostel A 407 me" (3-digit room directly after building).
_BUILDING_ROOM_SHORTHAND = re.compile(
    r"(?:academic\s+block|hostel\s+[a-d]|block\s+[a-d])\s+(\d{3})\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Location:
    building: str | None = None
    floor: str | None = None
    room: str | None = None

    def as_dict(self) -> dict[str, str | None]:
        return {"building": self.building, "floor": self.floor, "room": self.room}


def load_gazetteer(path: Path = DEFAULT_GAZETTEER_PATH) -> list[tuple[str, str]]:
    """Load (alias, canonical_building) pairs sorted longest-alias-first."""
    raw: dict[str, list[str]] = json.loads(path.read_text(encoding="utf-8"))
    pairs: list[tuple[str, str]] = []
    for canonical, aliases in raw.items():
        for alias in aliases:
            pairs.append((alias.strip().lower(), canonical))
    # Sort longest first so e.g. "hostel b" beats "hostel" and "parking shed" beats "parking".
    pairs.sort(key=lambda item: len(item[0]), reverse=True)
    return pairs


def _get_gazetteer() -> list[tuple[str, str]]:
    global _gazetteer_cache
    if _gazetteer_cache is None:
        _gazetteer_cache = load_gazetteer()
    return _gazetteer_cache


def extract_building(text: str, gazetteer: list[tuple[str, str]] | None = None) -> str | None:
    """Detect canonical building name using word-boundary alias matching.

    When both a primary building (e.g. Hostel D) and a facility alias (e.g.
    "night mess" -> Mess) match, the primary building wins.
    """
    lowered = text.lower()
    entries = gazetteer if gazetteer is not None else _get_gazetteer()
    matches: list[str] = []
    for alias, canonical in entries:
        # Use non-letter/non-digit boundary so Latin and Devanagari aliases both work cleanly.
        pattern = re.compile(
            r"(?<![a-z0-9\u0900-\u097f])" + re.escape(alias) + r"(?![a-z0-9\u0900-\u097f])",
            re.IGNORECASE,
        )
        if pattern.search(lowered) and canonical not in matches:
            matches.append(canonical)
    if not matches:
        return None
    for canonical in matches:
        if canonical in _PRIMARY_BUILDINGS:
            return canonical
    return matches[0]


def extract_floor(text: str) -> str | None:
    """Extract normalized floor label ('Ground', '1'..'5') or None."""
    for pattern, label in _FLOOR_PATTERNS:
        if pattern.search(text):
            return label
    return None


def extract_room(text: str) -> str | None:
    """Extract room identifier (e.g., '214', 'B-305') or None."""
    match = _ROOM_REGEX.search(text)
    if match:
        return match.group(1).upper()
    shorthand = _BUILDING_ROOM_SHORTHAND.search(text)
    if shorthand:
        return shorthand.group(1)
    return None


def infer_floor_from_room(room: str | None) -> str | None:
    """INFERRED (not explicitly stated): derive floor from a 3-digit room number.

    Example: "214" -> "2", "B-305" -> "3". Returns None for non-3-digit rooms.
    """
    if not room:
        return None
    match = _INFERRED_FLOOR_FROM_ROOM_RE.match(room.strip())
    return match.group(1) if match else None


def extract_location(text: str, gazetteer: list[tuple[str, str]] | None = None) -> Location:
    """Extract building, floor, and room from a complaint string.

    If no explicit floor phrase is present but a 3-digit room number is found,
    floor is *inferred* from the room's leading digit (e.g. room 214 -> floor 2).
    """
    if not text or not text.strip():
        return Location()
    room = extract_room(text)
    floor = extract_floor(text)
    if floor is None:
        # Inferred floor fallback: use leading digit of a 3-digit room number.
        floor = infer_floor_from_room(room)
    return Location(
        building=extract_building(text, gazetteer=gazetteer),
        floor=floor,
        room=room,
    )
