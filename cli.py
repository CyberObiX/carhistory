"""Command-line interface for CarHistory.

Usage:
    python cli.py --example
    python cli.py --plate KFF-482AB --vin 1HGCM8267JA004352
    python cli.py --plate ABJ-739CD
    python cli.py --vin 3GNAXKEV5GS000456
    python cli.py --interactive
    python cli.py --example --json

Run without arguments to be prompted interactively.

The plate is checked against the documented Nigerian shape only
(3 letters, 3 digits, 2 letters, e.g. ABC-123DE), and the VIN is
checked for 17 characters, valid characters and its ISO 3779 check
digit. The registry, stolen register and history data are fictional
DEMO data. This tool does not query any real vehicle registry,
police or insurance database, and a pass here is not proof a car
is clean.
"""

from __future__ import annotations

import argparse
import json
import sys

from checker import (
    Report,
    check_vehicle,
    lookup_vehicle,
)


def _print_report(report: Report) -> None:
    print(f"\nRisk score: {report.score}/100 — {report.verdict} risk")
    print("=" * 52)
    if report.vehicle is not None:
        entry = report.vehicle
        print("DEMO registry match (fictional data):")
        print(f"  {entry.make} {entry.model}, {entry.year}")
        print(f"  Plate: {entry.plate} | VIN: {entry.vin}")
        if entry.stolen:
            print("  DEMO STOLEN REGISTER: reported stolen (fictional)")
        if entry.write_off:
            print(f"  DEMO HISTORY: {entry.write_off}")
        for accident in entry.accidents:
            print(f"  DEMO HISTORY: {accident}")
    if report.stolen:
        print("DEMO STOLEN REGISTER HIT — do not pay for this car.")
    for finding in report.findings:
        print(f"[{finding.points:>2} pts] {finding.check}")
        print(f"         {finding.detail}")
    print("\nWhat to do:")
    for tip in report.advice:
        print(f"  - {tip}")


def _report_json(report: Report) -> dict:
    return {
        "score": report.score,
        "verdict": report.verdict,
        "plate_valid": report.plate_valid,
        "vin_valid": report.vin_valid,
        "stolen": report.stolen,
        "vehicle": (
            {
                "plate": report.vehicle.plate,
                "vin": report.vehicle.vin,
                "make": report.vehicle.make,
                "model": report.vehicle.model,
                "year": report.vehicle.year,
                "stolen": report.vehicle.stolen,
                "write_off": report.vehicle.write_off,
                "accidents": report.vehicle.accidents,
                "demo": True,
            }
            if report.vehicle is not None
            else None
        ),
        "findings": [
            {"check": f.check, "points": f.points, "detail": f.detail}
            for f in report.findings
        ],
        "advice": report.advice,
    }


def _ask(prompt: str) -> str:
    return input(prompt).strip()


def _interactive() -> Report:
    print("Enter the details from the car. Leave a field blank "
          "if you do not have it.\n")
    plate = _ask("Number plate (e.g. ABC-123DE): ")
    vin = _ask("VIN — 17 characters, from the plates stamped on the car: ")
    return check_vehicle(plate=plate or None, vin=vin or None)


def _example() -> tuple[Report, Report]:
    """One clean DEMO vehicle and one flagged DEMO vehicle."""
    clean = lookup_vehicle(plate="KFF-482AB")
    flagged = lookup_vehicle(plate="ABJ-739CD")
    assert clean is not None  # the DEMO registry always holds KFF-482AB
    assert flagged is not None  # the DEMO registry always holds ABJ-739CD
    return (
        check_vehicle(plate=clean.plate, vin=clean.vin),
        check_vehicle(plate=flagged.plate, vin=flagged.vin),
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Check a used car's plate and VIN against format "
                    "rules and a DEMO history register."
    )
    parser.add_argument("--plate",
                        help="Number plate, e.g. ABC-123DE")
    parser.add_argument("--vin", help="Vehicle Identification Number "
                                      "(17 characters)")
    parser.add_argument("--example", action="store_true",
                        help="Check one clean and one flagged DEMO vehicle")
    parser.add_argument("--interactive", action="store_true",
                        help="Enter the plate and VIN interactively")
    parser.add_argument("--json", action="store_true",
                        help="Print the report as JSON")
    args = parser.parse_args(argv)

    if args.example:
        clean, flagged = _example()
        if args.json:
            print(json.dumps(
                {"clean_example": _report_json(clean),
                 "flagged_example": _report_json(flagged)},
                indent=2))
        else:
            print("=== CLEAN DEMO VEHICLE ===")
            _print_report(clean)
            print("\n=== FLAGGED DEMO VEHICLE ===")
            _print_report(flagged)
    elif args.interactive or len(sys.argv) == 1:
        report = _interactive()
        if args.json:
            print(json.dumps(_report_json(report), indent=2))
        else:
            _print_report(report)
    else:
        report = check_vehicle(plate=args.plate, vin=args.vin)
        if args.json:
            print(json.dumps(_report_json(report), indent=2))
        else:
            _print_report(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
