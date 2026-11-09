import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from timezones import to_utc, shanghai


class TimezoneTests(unittest.TestCase):
    def test_aoe_cross_day(self):
        self.assertEqual(shanghai(to_utc("2026-11-16 23:59:59", "AoE")), "2026-11-17T19:59:59+08:00")

    def test_aoe_cross_year(self):
        self.assertEqual(shanghai(to_utc("2026-12-31 23:59:59", "UTC-12")), "2027-01-01T19:59:59+08:00")

    def test_pacific_summer(self):
        self.assertEqual(shanghai(to_utc("2026-07-01 23:59:00", "PT")), "2026-07-02T14:59:00+08:00")

    def test_pacific_winter(self):
        self.assertEqual(shanghai(to_utc("2026-12-01 23:59:00", "PT")), "2026-12-02T15:59:00+08:00")

    def test_fixed_pst_is_not_pt(self):
        self.assertEqual(shanghai(to_utc("2026-07-01 23:59:00", "PST")), "2026-07-02T15:59:00+08:00")

    def test_half_hour_offset(self):
        self.assertEqual(shanghai(to_utc("2026-11-06 10:00:00", "UTC+5:30")), "2026-11-06T12:30:00+08:00")

    def test_explicit_iso_offset(self):
        self.assertEqual(shanghai(to_utc("2026-11-06T10:00:00-07:00", "")), "2026-11-07T01:00:00+08:00")

    def test_tbd(self):
        self.assertIsNone(to_utc("TBD", "AoE"))

    def test_date_only_is_not_guessed(self):
        with self.assertRaises(ValueError): to_utc("2026-11-06", "AoE")

    def test_ambiguous_abbreviation(self):
        with self.assertRaises(ValueError): to_utc("2026-11-06 10:00:00", "CST")

    def test_dst_gap(self):
        with self.assertRaisesRegex(ValueError, "Nonexistent"): to_utc("2026-03-08 02:30:00", "PT")

    def test_dst_fold(self):
        with self.assertRaisesRegex(ValueError, "Ambiguous"): to_utc("2026-11-01 01:30:00", "PT")

    def test_device_zone_does_not_affect_conversion(self):
        self.assertEqual(to_utc("2026-11-06 10:00:00", "Asia/Shanghai"), "2026-11-06T02:00:00Z")


if __name__ == "__main__": unittest.main()
