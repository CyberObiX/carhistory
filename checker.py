"""CarHistory — core checks for a used-car purchase in Nigeria.

Given a number plate and/or a VIN, this module checks:

1.  Plate format — the plate is checked against the documented
    Nigerian plate shape only: 3 letters, 3 digits, 2 letters
    (e.g. ABC-123DE). A matching shape does not mean the plate is
    real or belongs to the car.
2.  VIN format — 17 characters, valid characters only (no I, O or
    Q), and the ISO 3779 check digit at position 9 is recomputed.
    A valid check digit only proves the VIN was written correctly.
3.  A DEMO stolen register — a small built-in list of fictional
    plates and VINs flagged as reported stolen.
4.  DEMO accident / write-off history — fictional history entries
    for a few demo vehicles.
5.  Mismatch flags — a valid plate that is not in the demo registry,
    or a model year derived from the VIN that disagrees with the
    year recorded for that vehicle in the demo registry.

The result is a risk score (0-100) with a verdict band, an
explained finding for every check, and a plain action list. A low
score is not proof the car is clean, and a high score is not proof
the car is stolen or written off. Nothing here accesses any real
vehicle registry, police database or insurance database. The only
real verification is a search at the licensing office (and the
police / insurer) plus a physical inspection of the car.

All demo data in this module is fictional and labelled DEMO.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------


@dataclass
class Finding:
    """One check result (a pass, a warning, or a red flag)."""

    check: str
    points: int
    detail: str


@dataclass
class VehicleEntry:
    """One fictional vehicle in the DEMO registry."""

    plate: str
    vin: str
    make: str  # fictional make / model (DEMO data)
    model: str
    year: int
    stolen: bool = False
    write_off: str = ""  # e.g. "Insurance write-off recorded 2024"
    accidents: list[str] = field(default_factory=list)


@dataclass
class Report:
    """The full result of checking one vehicle."""

    score: int  # 0-100, higher = riskier
    verdict: str  # LOW / MEDIUM / HIGH / VERY HIGH
    plate_valid: bool | None  # None = not supplied
    vin_valid: bool | None  # None = not supplied
    vehicle: VehicleEntry | None
    stolen: bool
    findings: list[Finding] = field(default_factory=list)
    advice: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# 1. Number plate format
# ---------------------------------------------------------------------------
# Documented pattern used here (validated strictly against it):
#   3 LETTERS, 3 DIGITS, 2 LETTERS — e.g. "ABC-123DE".
# This is the shape of the current Nigerian number plate format.
# A hyphen or space between the groups is optional and ignored.
#
# This pattern is a *format* check only: it proves the plate is
# shaped like a Nigerian plate, not that the plate was actually
# issued, or that it belongs to the car in front of you. Plates can
# be cloned or copied onto another car. Confirm a plate at the
# licensing office.
PLATE_PATTERN = re.compile(r"^[A-Z]{3}[0-9]{3}[A-Z]{2}$")

PLATE_FORMAT_HELP = (
    "Expected shape: 3 letters, 3 digits, 2 letters "
    "(e.g. ABC-123DE). A hyphen or space between the groups is "
    "optional. This is a format-only check; it does not confirm the "
    "plate was issued or belongs to this car."
)


def normalise_plate(value: str) -> str:
    """Upper-case and strip spaces and hyphens."""
    return re.sub(r"[\s-]+", "", str(value or "").strip().upper())


def validate_plate(value: str) -> tuple[bool, str]:
    """Return (is_valid, detail) for a Nigerian number plate.

    A valid plate matches the documented shape: 3 letters, 3 digits,
    2 letters (e.g. ABC-123DE).
    """
    cleaned = normalise_plate(value)
    if not cleaned:
        return False, "No number plate supplied."
    if PLATE_PATTERN.match(cleaned):
        return True, (
            f"'{cleaned}' matches the documented Nigerian plate shape "
            "(3 letters, 3 digits, 2 letters, e.g. ABC-123DE). Format "
            "alone does not prove the plate was issued or belongs to "
            "this car."
        )
    return False, (
        f"'{cleaned}' does not match the documented Nigerian plate "
        "shape. " + PLATE_FORMAT_HELP
    )


# ---------------------------------------------------------------------------
# 2. VIN format and check digit (ISO 3779)
# ---------------------------------------------------------------------------
# A VIN is 17 characters. The letters I, O and Q are never used, so
# they cannot be confused with the digits 1 and 0. Position 9 is a
# check digit: every other character is transliterated to a number
# and multiplied by a fixed weight, and the sum mod 11 must equal
# the check digit (10 is written as "X").
#
# A valid check digit only proves the VIN was written down
# correctly — a stolen or written-off car can carry a perfectly
# valid VIN. Confirm a VIN at the licensing office and against the
# plates stamped on the car itself.

VIN_ALLOWED = set("ABCDEFGHJKLMNPRSTUVWXYZ0123456789")
VIN_FORBIDDEN = set("IOQ")

_VIN_TRANSLITERATION = {
    **{c: v for c, v in zip(
        "ABCDEFGHJKLMNPRSTUVWXYZ",
        [1, 2, 3, 4, 5, 6, 7, 8, 1, 2, 3, 4, 5, 7, 9,
         2, 3, 4, 5, 6, 7, 8, 9])},
    **{str(d): d for d in range(10)},
}
_VIN_WEIGHTS = [8, 7, 6, 5, 4, 3, 2, 10, 0, 9, 8, 7, 6, 5, 4, 3, 2]

# Model-year code (position 10). Year codes repeat on a 30-year
# cycle; this table returns the most recent plausible year
# (2001-2030), which is what a used-car buyer is checking.
_YEAR_CODES = {
    **{str(y): 2000 + y for y in range(1, 10)},
    **dict(zip("ABCDEFGHJKLMNPRSTVWXY",
               range(2010, 2030))),
}


def vin_check_digit(vin: str) -> str:
    """Compute the ISO 3779 check digit for a 17-character VIN.

    Position 9 is skipped (weight 0). The result is a digit, or
    "X" when the remainder is 10.
    """
    total = sum(
        _VIN_TRANSLITERATION[ch] * weight
        for ch, weight in zip(vin, _VIN_WEIGHTS)
    )
    remainder = total % 11
    return "X" if remainder == 10 else str(remainder)


def decode_model_year(vin: str) -> int | None:
    """Return the model year encoded at VIN position 10, or None.

    Returns None for a VIN that is too short or whose year code is
    not in the table. Year codes repeat every 30 years, so the year
    returned is the most recent plausible one (2001-2030).
    """
    if len(vin) < 10:
        return None
    code = vin[9]
    if code.isdigit():
        return 2000 + int(code) if code != "0" else None
    return _YEAR_CODES.get(code)


def normalise_vin(value: str) -> str:
    """Upper-case and strip spaces and hyphens."""
    return re.sub(r"[\s-]+", "", str(value or "").strip().upper())


def validate_vin(value: str) -> tuple[bool, str]:
    """Return (is_valid, detail) for a VIN.

    The VIN must be 17 characters, contain only allowed characters
    (no I, O or Q), and its 9th character must equal the ISO 3779
    check digit computed from the rest.
    """
    cleaned = normalise_vin(value)
    if not cleaned:
        return False, "No VIN supplied."
    if len(cleaned) != 17:
        return False, (
            f"'{cleaned}' is {len(cleaned)} characters long; a VIN "
            "must be exactly 17 characters."
        )
    forbidden = sorted(set(cleaned) & VIN_FORBIDDEN)
    if forbidden:
        return False, (
            f"'{cleaned}' contains forbidden character(s) "
            f"{', '.join(repr(c) for c in forbidden)} — a VIN never "
            "uses the letters I, O or Q (they look like 1 and 0)."
        )
    if not set(cleaned) <= VIN_ALLOWED:
        bad = sorted(set(cleaned) - VIN_ALLOWED)
        return False, (
            f"'{cleaned}' contains invalid character(s) "
            f"{', '.join(repr(c) for c in bad)} — a VIN uses capital "
            "letters (except I, O, Q) and digits only."
        )
    expected = vin_check_digit(cleaned)
    actual = cleaned[8]
    if actual != expected:
        return False, (
            f"VIN '{cleaned}' has a bad check digit at position 9 "
            f"(expected {expected}, got {actual}). The VIN was "
            "probably copied down wrong — or deliberately altered. "
            "Check it against the plates stamped on the car."
        )
    year = decode_model_year(cleaned)
    year_note = (
        f" Model year from the VIN: {year}."
        if year is not None
        else " Model year could not be read from the VIN."
    )
    return True, (
        f"VIN '{cleaned}' is 17 characters, uses only valid "
        f"characters, and its check digit is correct.{year_note} "
        "That only proves the VIN was written correctly."
    )


# ---------------------------------------------------------------------------
# 3. DEMO registry and DEMO history (fictional data)
# ---------------------------------------------------------------------------
# *** DEMO DATA — fictional entries for demonstration only. ***
# These vehicles, plates, VINs and histories do not exist. They were
# invented so the lookup, stolen-register and history logic can be
# demonstrated and tested without claiming access to any real
# registry, police database or insurance database.

DEMO_REGISTRY: list[VehicleEntry] = [
    VehicleEntry(
        plate="KFF-482AB",
        vin="1HGCM8267JA004352",
        make="Demo Motors",
        model="Kestrel 1.8",
        year=2018,
    ),
    VehicleEntry(
        plate="ABJ-739CD",
        vin="2T1BURHE9LC000123",
        make="Demo Motors",
        model="Falcon 2.0",
        year=2020,
        stolen=True,
    ),
    VehicleEntry(
        plate="LAG-105EF",
        vin="3GNAXKEV5GS000456",
        make="Demo Motors",
        model="Heron 1.6",
        year=2016,
        write_off="Insurance write-off recorded 2024 (DEMO history).",
        accidents=["Accident recorded 2023 (DEMO history)."],
    ),
    VehicleEntry(
        plate="KAN-260GH",
        vin="5NPEB4AC5KH000789",
        make="Demo Motors",
        model="Kestrel 2.0",
        year=2019,
        accidents=["Accident recorded 2024 (DEMO history)."],
    ),
    VehicleEntry(
        plate="ENU-318JK",
        vin="WBA8E9G5XMNU00101",
        make="Demo Motors",
        model="Falcon 1.5",
        year=2021,
        stolen=True,
    ),
    VehicleEntry(
        plate="PHC-594LM",
        vin="JM1BL1H70F1002020",
        make="Demo Motors",
        model="Heron 2.0",
        year=2021,  # DEMO registry year — disagrees with the VIN (2015)
    ),
]

# *** DEMO DATA — fictional stolen register for demonstration only. ***
# A plate or VIN in this list is flagged as "reported stolen" in the
# demo. These are invented entries, not real police records.
DEMO_STOLEN_PLATES = {
    entry.plate for entry in DEMO_REGISTRY if entry.stolen
}
DEMO_STOLEN_VINS = {
    entry.vin for entry in DEMO_REGISTRY if entry.stolen
}


def lookup_vehicle(
    plate: str | None = None, vin: str | None = None
) -> VehicleEntry | None:
    """Find a DEMO registry entry by plate and/or VIN.

    Returns the first matching entry, or None. A miss means "not in
    this small DEMO registry" — it is not evidence the car is clean,
    because the real vehicle registry is not consulted.
    """
    plate_clean = normalise_plate(plate) if plate else ""
    vin_clean = normalise_vin(vin) if vin else ""
    for entry in DEMO_REGISTRY:
        if plate_clean and normalise_plate(entry.plate) == plate_clean:
            return entry
        if vin_clean and entry.vin == vin_clean:
            return entry
    return None


def check_stolen(
    plate: str | None = None, vin: str | None = None
) -> tuple[bool, str]:
    """Check the DEMO stolen register by plate and/or VIN.

    Returns (is_flagged, detail). The register is fictional demo
    data; a miss proves nothing about the real world.
    """
    plate_clean = normalise_plate(plate) if plate else ""
    vin_clean = normalise_vin(vin) if vin else ""
    hits: list[str] = []
    if plate_clean and plate_clean in {
        normalise_plate(p) for p in DEMO_STOLEN_PLATES
    }:
        hits.append(f"plate {plate_clean}")
    if vin_clean and vin_clean in DEMO_STOLEN_VINS:
        hits.append(f"VIN {vin_clean}")
    if hits:
        return True, (
            "Matches the DEMO stolen register by "
            + " and ".join(hits)
            + " (fictional demo data — confirm with the police "
            "before acting on it)."
        )
    return False, (
        "Not on the DEMO stolen register (fictional list only — "
        "the real police register is not consulted)."
    )


# ---------------------------------------------------------------------------
# Combined check
# ---------------------------------------------------------------------------

INVALID_PLATE_POINTS = 15
INVALID_VIN_POINTS = 20
BAD_VIN_CHECK_DIGIT_POINTS = 15
REGISTRY_MISS_POINTS = 10
STOLEN_POINTS = 60
WRITE_OFF_POINTS = 45
ACCIDENT_POINTS = 20
YEAR_MISMATCH_POINTS = 20


def check_vehicle(
    plate: str | None = None, vin: str | None = None
) -> Report:
    """Run every check on one vehicle and return a scored Report.

    Points: invalid plate format 15, invalid VIN format 20, bad VIN
    check digit 15, not found in the DEMO registry 10
    (informational — the real registry is not checked), stolen
    register hit 60, insurance write-off 45, accident recorded 20,
    model-year mismatch 20.
    """
    findings: list[Finding] = []
    score = 0

    plate_valid: bool | None = None
    if plate:
        plate_valid, detail = validate_plate(plate)
        if plate_valid:
            findings.append(Finding("plate_format", 0, detail))
        else:
            score += INVALID_PLATE_POINTS
            findings.append(Finding("plate_format",
                                    INVALID_PLATE_POINTS, detail))

    vin_valid: bool | None = None
    vin_year: int | None = None
    if vin:
        vin_valid, detail = validate_vin(vin)
        if vin_valid:
            findings.append(Finding("vin_format", 0, detail))
            vin_year = decode_model_year(normalise_vin(vin))
        else:
            # A bad check digit on an otherwise well-formed VIN is
            # more specific (and more suspicious) than a short or
            # garbled VIN, so it gets its own finding and points.
            cleaned = normalise_vin(vin)
            if (
                len(cleaned) == 17
                and not (set(cleaned) & VIN_FORBIDDEN)
                and set(cleaned) <= VIN_ALLOWED
            ):
                score += BAD_VIN_CHECK_DIGIT_POINTS
                findings.append(Finding("vin_check_digit",
                                        BAD_VIN_CHECK_DIGIT_POINTS, detail))
            else:
                score += INVALID_VIN_POINTS
                findings.append(Finding("vin_format",
                                        INVALID_VIN_POINTS, detail))

    if not plate and not vin:
        findings.append(Finding(
            "no_input", 0,
            "No plate or VIN was supplied, so nothing could be "
            "checked. Enter the number plate from the car, and the "
            "VIN from the plates stamped on the car."))
        return Report(
            score=0, verdict="LOW", plate_valid=None, vin_valid=None,
            vehicle=None, stolen=False, findings=findings,
            advice=_advice("LOW", stolen=False),
        )

    entry = None
    if plate_valid or vin_valid:
        entry = lookup_vehicle(plate=plate, vin=vin)
        if entry is not None:
            findings.append(Finding(
                "registry_hit", 0,
                f"Found in the DEMO registry: {entry.make} {entry.model}, "
                f"{entry.year}, plate {entry.plate}, VIN {entry.vin}. "
                "This is a fictional demo entry, not a real registry record."))
        else:
            score += REGISTRY_MISS_POINTS
            findings.append(Finding(
                "registry_miss", REGISTRY_MISS_POINTS,
                "This vehicle is not in the small DEMO registry. That "
                "proves nothing on its own — the real vehicle registry "
                "is not consulted and this demo list holds only six "
                "fictional vehicles."))

    stolen, stolen_detail = check_stolen(plate=plate, vin=vin)
    if stolen:
        score += STOLEN_POINTS
        findings.append(Finding("stolen_register_hit", STOLEN_POINTS,
                                stolen_detail))
    else:
        findings.append(Finding("stolen_register_clear", 0, stolen_detail))

    if entry is not None:
        if entry.write_off:
            score += WRITE_OFF_POINTS
            findings.append(Finding(
                "write_off", WRITE_OFF_POINTS,
                f"DEMO history for this vehicle: {entry.write_off} "
                "An insurance write-off means the car was declared a "
                "total loss. Do not buy it without the insurer's "
                "records and a full inspection."))
        for accident in entry.accidents:
            score += ACCIDENT_POINTS
            findings.append(Finding(
                "accident_recorded", ACCIDENT_POINTS,
                f"DEMO history for this vehicle: {accident} Ask the "
                "seller for the repair records and have a mechanic "
                "inspect the repaired area."))
        if vin_year is not None and vin_year != entry.year:
            score += YEAR_MISMATCH_POINTS
            findings.append(Finding(
                "year_mismatch", YEAR_MISMATCH_POINTS,
                f"The VIN decodes to model year {vin_year}, but the "
                f"DEMO registry records this vehicle as a {entry.year}. "
                "A year that does not match the VIN is a classic sign "
                "of a tampered VIN, a swapped plate, or a car that is "
                "not the one on the papers."))
        elif vin_year is not None:
            findings.append(Finding(
                "year_match", 0,
                f"The VIN decodes to model year {vin_year}, which "
                f"matches the year in the DEMO registry."))

    score = min(100, score)
    verdict = _verdict(score)
    return Report(
        score=score,
        verdict=verdict,
        plate_valid=plate_valid,
        vin_valid=vin_valid,
        vehicle=entry,
        stolen=stolen,
        findings=findings,
        advice=_advice(verdict, stolen=stolen),
    )


def _verdict(score: int) -> str:
    if score >= 60:
        return "VERY HIGH"
    if score >= 40:
        return "HIGH"
    if score >= 20:
        return "MEDIUM"
    return "LOW"


def _advice(verdict: str, stolen: bool = False) -> list[str]:
    if stolen:
        return [
            "DO NOT PAY for this car. A stolen-register match must be "
            "reported to the police — do not confront the seller.",
            "Walk away unless the police clear the vehicle in writing.",
        ]
    base = [
        "A pass here is NOT proof the car is clean — this tool does "
        "not query any real vehicle registry, police or insurance "
        "database, and all history data is fictional DEMO data.",
        "Verify the plate and VIN at the licensing office, and have "
        "a mechanic inspect the car in person before you pay.",
    ]
    if verdict in ("HIGH", "VERY HIGH"):
        return [
            "Do not pay yet. The risks found here must be resolved "
            "first — ask the seller for the documents and records, "
            "and verify them at the licensing office.",
            "Check that the VIN stamped on the car matches the VIN "
            "on the papers, digit for digit.",
        ] + base
    if verdict == "MEDIUM":
        return [
            "Something needs a second look. Ask the seller to explain "
            "the flag, and verify it at the licensing office before "
            "you pay.",
        ] + base
    return [
        "These checks found no red flags, but they are limited — the "
        "registry data is fictional demo data.",
    ] + base
