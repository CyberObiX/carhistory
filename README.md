# CarHistory

A small tool that checks a used car's number plate and VIN for the
warning signs of a stolen or written-off car — before you pay for it.

## The problem

A used car can look perfect and still be a trap: stolen, written
off by an insurer after a crash, or carrying a plate and papers
that do not belong to it. Buyers usually discover the problem only
after the money is gone — when the police impound the car, or a
mechanic finds the crash damage hidden under fresh paint.

The first line of defence is the paperwork itself: is the plate
shaped like a real Nigerian plate? Is the VIN 17 characters, with
no forbidden letters, and does its check digit add up? Is the
plate or VIN on a stolen register? Does the history show an
accident or a write-off? Does the model year in the VIN match the
year on the papers? This tool runs those checks and explains each
one it finds.

## What it checks

| Check | Why it matters |
| --- | --- |
| Plate format | Must match the documented Nigerian shape (3 letters, 3 digits, 2 letters, e.g. `ABC-123DE`) |
| VIN format | Must be exactly 17 characters, using only valid characters (no I, O or Q) |
| VIN check digit | Recomputes the ISO 3779 check digit at position 9 |
| Model year from VIN | Reads the year code at position 10 and compares it with the registry year |
| DEMO stolen register | Flags plates/VINs on the built-in fictional stolen list |
| DEMO accident / write-off history | Flags fictional history entries (accident recorded, insurance write-off) |
| Registry mismatch | A valid plate not found in the small DEMO registry, or a year that disagrees with the VIN |

Scores run 0–100: **LOW** (0–19), **MEDIUM** (20–39), **HIGH** (40–59),
**VERY HIGH** (60+). A high score means "do not pay yet — verify
everything at the licensing office and have a mechanic inspect the
car". It is not proof the car is stolen or written off, and a low
score is not proof the car is clean.

## Install

No dependencies — Python 3.10+ standard library only.

```bash
git clone https://github.com/CyberObiX/carhistory.git
cd carhistory
```

## Run

**Command line — the built-in DEMO examples (one clean, one flagged):**

```bash
python cli.py --example
```

**Command line — your own car:**

```bash
python cli.py --plate KFF-482AB --vin 1HGCM8267JA004352
```

**Command line — plate only, or VIN only:**

```bash
python cli.py --plate ABJ-739CD
python cli.py --vin 3GNAXKEV5GS000456
```

**Command line — interactive (prompts for plate and VIN):**

```bash
python cli.py
```

**Command line — JSON output:**

```bash
python cli.py --example --json
```

**Web UI:**

```bash
python app.py
# open http://127.0.0.1:8009
```

## Example

```bash
$ python cli.py --example

=== CLEAN DEMO VEHICLE ===

Risk score: 0/100 — LOW risk
====================================================
DEMO registry match (fictional data):
  Demo Motors Kestrel 1.8, 2018
  Plate: KFF-482AB | VIN: 1HGCM8267JA004352
[ 0 pts] plate_format
         'KFF482AB' matches the documented Nigerian plate shape
         (3 letters, 3 digits, 2 letters, e.g. ABC-123DE). Format
         alone does not prove the plate was issued or belongs to
         this car.
[ 0 pts] vin_format
         VIN '1HGCM8267JA004352' is 17 characters, uses only valid
         characters, and its check digit is correct. Model year
         from the VIN: 2018. That only proves the VIN was written
         correctly.
[ 0 pts] registry_hit
         Found in the DEMO registry: Demo Motors Kestrel 1.8, 2018,
         plate KFF-482AB, VIN 1HGCM8267JA004352. This is a
         fictional demo entry, not a real registry record.
[ 0 pts] stolen_register_clear
         Not on the DEMO stolen register (fictional list only — the
         real police register is not consulted).
[ 0 pts] year_match
         The VIN decodes to model year 2018, which matches the year
         in the DEMO registry.

What to do:
  - These checks found no red flags, but they are limited — the
    registry data is fictional demo data.
  - A pass here is NOT proof the car is clean — this tool does not
    query any real vehicle registry, police or insurance database,
    and all history data is fictional DEMO data.
  - Verify the plate and VIN at the licensing office, and have a
    mechanic inspect the car in person before you pay.

=== FLAGGED DEMO VEHICLE ===

Risk score: 60/100 — VERY HIGH risk
====================================================
DEMO registry match (fictional data):
  Demo Motors Falcon 2.0, 2020
  Plate: ABJ-739CD | VIN: 2T1BURHE9LC000123
  DEMO STOLEN REGISTER: reported stolen (fictional)
DEMO STOLEN REGISTER HIT — do not pay for this car.
[ 0 pts] plate_format
         'ABJ739CD' matches the documented Nigerian plate shape ...
[ 0 pts] vin_format
         VIN '2T1BURHE9LC000123' is 17 characters, uses only valid
         characters, and its check digit is correct. Model year
         from the VIN: 2020. ...
[ 0 pts] registry_hit
         Found in the DEMO registry: Demo Motors Falcon 2.0, 2020,
         plate ABJ-739CD, VIN 2T1BURHE9LC000123. This is a
         fictional demo entry, not a real registry record.
[60 pts] stolen_register_hit
         Matches the DEMO stolen register by plate ABJ739CD and VIN
         2T1BURHE9LC000123 (fictional demo data — confirm with the
         police before acting on it).
[ 0 pts] year_match
         The VIN decodes to model year 2020, which matches the year
         in the DEMO registry.

What to do:
  - DO NOT PAY for this car. A stolen-register match must be
    reported to the police — do not confront the seller.
  - Walk away unless the police clear the vehicle in writing.
```

All plates, VINs, makes, models and histories in the examples are
fictional DEMO data. No real vehicle, person, dealer or
organisation is named.

## Project structure

```
carhistory/
├── checker.py             # checks engine (all logic lives here)
├── cli.py                 # command-line interface
├── app.py                 # web UI (stdlib http.server, port 8009)
├── tests/
│   └── test_checker.py
├── requirements.txt       # empty — standard library only
├── LICENSE
└── README.md
```

## Tests

```bash
python -m unittest discover -s tests -v
```

## What this cannot do

- **It does not access any real vehicle registry, police database
  or insurance database.** There is no public API for checking a
  Nigerian plate or VIN against those records, so this tool cannot
  confirm that a car is stolen, written off, or clean. It only
  checks formats and looks up a small fictional demo list.
- **The registry, stolen register and history data are fictional
  demo data.** The six vehicles, their plates, VINs, accidents and
  write-offs were invented for this project so the lookup logic can
  be demonstrated and tested. A car not being in this list proves
  nothing — the list holds only six fictional entries.
- **A "pass" here is not proof a car is clean.** A valid plate
  shape and a valid VIN check digit only prove the numbers were
  written correctly. Stolen cars carry real-looking plates, and
  cloned plates exist.
- **It cannot inspect the car.** Only a physical inspection by a
  mechanic — checking the VIN plates stamped on the car against
  the papers, and looking for crash repair — can catch what the
  paperwork hides.
- Real verification means a search at the licensing office, a
  check with the police and the insurer, and a physical
  inspection — before you pay anything.

## Notes and limits

- The plate shape validated here is the documented Nigerian format
  (3 letters, 3 digits, 2 letters, e.g. `ABC-123DE`). Plate formats
  have varied over the years, so a plate that fails this pattern is
  "unrecognised format — check it at the licensing office", not
  "definitely fake".
- The VIN check digit follows ISO 3779. A valid check digit proves
  the VIN was written correctly, nothing more.
- Model-year codes repeat every 30 years, so the year read from a
  VIN is the most recent plausible one (2001–2030).
- Everything runs locally. Nothing you enter is sent anywhere.

## License

MIT — see [LICENSE](LICENSE).
