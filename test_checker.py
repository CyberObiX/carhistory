"""Tests for CarHistory."""

import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from checker import (  # noqa: E402
    check_stolen,
    check_vehicle,
    decode_model_year,
    lookup_vehicle,
    validate_plate,
    validate_vin,
    vin_check_digit,
)

HERE = Path(__file__).parent.parent

CLEAN_PLATE = "KFF-482AB"
CLEAN_VIN = "1HGCM8267JA004352"
STOLEN_PLATE = "ABJ-739CD"
STOLEN_VIN = "2T1BURHE9LC000123"
WRITE_OFF_VIN = "3GNAXKEV5GS000456"
ACCIDENT_VIN = "5NPEB4AC5KH000789"
MISMATCH_VIN = "JM1BL1H70F1002020"


class TestPlateFormat(unittest.TestCase):
    def test_valid_plate(self):
        valid, _detail = validate_plate("ABC-123DE")
        self.assertTrue(valid)

    def test_valid_plate_lowercase_and_no_hyphen(self):
        valid, _detail = validate_plate("kff482ab")
        self.assertTrue(valid)

    def test_valid_plate_with_space(self):
        valid, _detail = validate_plate("ABC 123 DE")
        self.assertTrue(valid)

    def test_invalid_plate_wrong_shape(self):
        for bad in ("AB-123DE", "ABC-12DE", "ABC-1234DE", "ABC-123D",
                    "ABC-123DEF", "123-ABC-DE", "ABC-12A-DE", ""):
            with self.subTest(bad=bad):
                valid, _detail = validate_plate(bad)
                self.assertFalse(valid, bad)

    def test_invalid_plate_detail_explains_shape(self):
        _valid, detail = validate_plate("XYZ")
        self.assertIn("3 letters, 3 digits, 2 letters", detail)


class TestVinFormat(unittest.TestCase):
    def test_valid_vin(self):
        valid, _detail = validate_vin(CLEAN_VIN)
        self.assertTrue(valid)

    def test_valid_vin_lowercase_is_accepted(self):
        valid, _detail = validate_vin(CLEAN_VIN.lower())
        self.assertTrue(valid)

    def test_invalid_vin_wrong_length(self):
        for bad in ("1HGCM8267JA00435", "1HGCM8267JA0043520", "ABC"):
            with self.subTest(bad=bad):
                valid, _detail = validate_vin(bad)
                self.assertFalse(valid, bad)

    def test_invalid_vin_forbidden_characters(self):
        # I, O and Q are never used in a VIN.
        for bad in ("1HGCM8267IA004352", "1HGCM8267OA004352",
                    "1HGCM8267QA004352"):
            with self.subTest(bad=bad):
                valid, detail = validate_vin(bad)
                self.assertFalse(valid, bad)
                self.assertIn("never", detail)

    def test_invalid_vin_bad_check_digit(self):
        bad_vin = CLEAN_VIN[:8] + "0" + CLEAN_VIN[9:]
        valid, detail = validate_vin(bad_vin)
        self.assertFalse(valid)
        self.assertIn("check digit", detail)

    def test_check_digit_computation(self):
        self.assertEqual(vin_check_digit(CLEAN_VIN), "7")
        self.assertEqual(vin_check_digit("WBA8E9G50MNU00101"), "X")

    def test_model_year_decoding(self):
        self.assertEqual(decode_model_year(CLEAN_VIN), 2018)
        self.assertEqual(decode_model_year(STOLEN_VIN), 2020)
        self.assertEqual(decode_model_year(MISMATCH_VIN), 2015)
        self.assertIsNone(decode_model_year("SHORT"))


class TestDemoRegistry(unittest.TestCase):
    def test_demo_registry_hit_by_plate(self):
        entry = lookup_vehicle(plate=CLEAN_PLATE)
        self.assertIsNotNone(entry)
        self.assertEqual(entry.model, "Kestrel 1.8")
        self.assertEqual(entry.year, 2018)

    def test_demo_registry_hit_by_vin(self):
        entry = lookup_vehicle(vin=WRITE_OFF_VIN)
        self.assertIsNotNone(entry)
        self.assertEqual(entry.plate, "LAG-105EF")

    def test_demo_registry_miss(self):
        self.assertIsNone(lookup_vehicle(plate="ZZZ-999ZZ"))
        self.assertIsNone(lookup_vehicle(vin="1HGCM8267JA999999"))


class TestStolenRegister(unittest.TestCase):
    def test_stolen_hit_by_plate(self):
        flagged, _detail = check_stolen(plate=STOLEN_PLATE)
        self.assertTrue(flagged)

    def test_stolen_hit_by_vin_only(self):
        flagged, _detail = check_stolen(vin=STOLEN_VIN)
        self.assertTrue(flagged)

    def test_stolen_miss_for_clean_vehicle(self):
        flagged, _detail = check_stolen(plate=CLEAN_PLATE, vin=CLEAN_VIN)
        self.assertFalse(flagged)

    def test_stolen_hit_drives_very_high_verdict(self):
        report = check_vehicle(plate=STOLEN_PLATE, vin=STOLEN_VIN)
        self.assertTrue(report.stolen)
        self.assertEqual(report.verdict, "VERY HIGH")
        self.assertGreaterEqual(report.score, 60)
        checks = {f.check for f in report.findings}
        self.assertIn("stolen_register_hit", checks)


class TestHistoryFlags(unittest.TestCase):
    def test_write_off_flagged(self):
        report = check_vehicle(vin=WRITE_OFF_VIN)
        checks = {f.check: f.points for f in report.findings}
        self.assertIn("write_off", checks)
        self.assertEqual(checks["write_off"], 45)
        self.assertIn("accident_recorded", checks)
        self.assertEqual(report.verdict, "VERY HIGH")

    def test_accident_only_flagged(self):
        report = check_vehicle(vin=ACCIDENT_VIN)
        checks = {f.check: f.points for f in report.findings}
        self.assertIn("accident_recorded", checks)
        self.assertNotIn("write_off", checks)
        # registry hit (0) + accident (20) = 20 -> MEDIUM
        self.assertEqual(report.score, 20)
        self.assertEqual(report.verdict, "MEDIUM")

    def test_year_mismatch_flagged(self):
        report = check_vehicle(plate="PHC-594LM", vin=MISMATCH_VIN)
        checks = {f.check for f in report.findings}
        self.assertIn("year_mismatch", checks)
        self.assertIn("year_match", {f.check for f in
                                     check_vehicle(plate=CLEAN_PLATE,
                                                   vin=CLEAN_VIN).findings})

    def test_plate_not_in_registry_is_informational(self):
        report = check_vehicle(plate="XYZ-999ZZ")
        checks = {f.check: f.points for f in report.findings}
        self.assertIn("registry_miss", checks)
        self.assertEqual(checks["registry_miss"], 10)
        self.assertEqual(report.verdict, "LOW")


class TestScoringBands(unittest.TestCase):
    def test_clean_demo_vehicle_scores_zero(self):
        report = check_vehicle(plate=CLEAN_PLATE, vin=CLEAN_VIN)
        self.assertEqual(report.score, 0)
        self.assertEqual(report.verdict, "LOW")
        self.assertIsNotNone(report.vehicle)
        self.assertFalse(report.stolen)

    def test_bad_plate_format_scores(self):
        report = check_vehicle(plate="XYZ")
        self.assertFalse(report.plate_valid)
        self.assertEqual(report.score, 15)
        self.assertEqual(report.verdict, "LOW")

    def test_bad_vin_and_bad_plate_stack(self):
        report = check_vehicle(plate="XYZ", vin="SHORT")
        self.assertGreaterEqual(report.score, 35)
        self.assertEqual(report.verdict, "MEDIUM")

    def test_score_is_capped_at_100(self):
        report = check_vehicle(plate=STOLEN_PLATE, vin=WRITE_OFF_VIN)
        self.assertLessEqual(report.score, 100)


class TestEdgeCases(unittest.TestCase):
    def test_empty_input(self):
        report = check_vehicle()
        self.assertEqual(report.score, 0)
        self.assertEqual(report.verdict, "LOW")
        self.assertIsNone(report.vehicle)
        checks = {f.check for f in report.findings}
        self.assertIn("no_input", checks)

    def test_plate_only(self):
        report = check_vehicle(plate=CLEAN_PLATE)
        self.assertTrue(report.plate_valid)
        self.assertIsNone(report.vin_valid)
        self.assertEqual(report.score, 0)
        self.assertIsNotNone(report.vehicle)

    def test_vin_only(self):
        report = check_vehicle(vin=CLEAN_VIN)
        self.assertTrue(report.vin_valid)
        self.assertIsNone(report.plate_valid)
        self.assertEqual(report.score, 0)
        self.assertIsNotNone(report.vehicle)

    def test_stolen_flag_by_vin_only_no_plate(self):
        report = check_vehicle(vin=STOLEN_VIN)
        self.assertTrue(report.stolen)
        self.assertEqual(report.verdict, "VERY HIGH")

    def test_every_finding_has_points_and_detail(self):
        report = check_vehicle(plate=STOLEN_PLATE, vin=WRITE_OFF_VIN)
        for finding in report.findings:
            self.assertIsInstance(finding.check, str)
            self.assertTrue(finding.check)
            self.assertIsInstance(finding.points, int)
            self.assertGreaterEqual(finding.points, 0)
            self.assertTrue(finding.detail)
        self.assertTrue(report.advice)


class TestCliSmoke(unittest.TestCase):
    def test_cli_example_runs(self):
        result = subprocess.run(
            [sys.executable, str(HERE / "cli.py"), "--example"],
            capture_output=True, text=True, cwd=HERE,
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("Risk score: 0/100", result.stdout)
        self.assertIn("Kestrel 1.8", result.stdout)
        self.assertIn("VERY HIGH", result.stdout)
        self.assertIn("stolen_register_hit", result.stdout)

    def test_cli_example_json_runs(self):
        result = subprocess.run(
            [sys.executable, str(HERE / "cli.py"), "--example", "--json"],
            capture_output=True, text=True, cwd=HERE,
        )
        self.assertEqual(result.returncode, 0)
        data = json.loads(result.stdout)
        self.assertEqual(data["clean_example"]["verdict"], "LOW")
        self.assertEqual(data["flagged_example"]["verdict"], "VERY HIGH")
        self.assertTrue(data["clean_example"]["vehicle"]["demo"])
        self.assertTrue(data["flagged_example"]["stolen"])

    def test_cli_stolen_plate_runs(self):
        result = subprocess.run(
            [sys.executable, str(HERE / "cli.py"), "--plate", STOLEN_PLATE],
            capture_output=True, text=True, cwd=HERE,
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("VERY HIGH", result.stdout)
        self.assertIn("STOLEN REGISTER", result.stdout)


if __name__ == "__main__":
    unittest.main()
