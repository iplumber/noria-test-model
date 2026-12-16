"""Regression tests for invalid meter deliveries, independent of the hydraulic libraries."""
import unittest
from pathlib import Path

from ledger import END, MID, index, parse, replay

HERE = Path(__file__).resolve().parent


class LedgerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.points = index(parse((HERE/"points.csv").read_text()), "point")
        cls.meters = index(parse((HERE/"meters.csv").read_text()), "meter")
        cls.events = parse((HERE/"readings-high.csv").read_text())

    def test_final_readings(self):
        daily, totals, swaps, revisions = replay(self.points, self.meters, self.events)
        self.assertEqual([sum(t.values()) for t in totals], [13200000, 13260000])
        self.assertEqual(dict(totals[1]-totals[0]), {"J2032644252": 60000})
        self.assertEqual(daily[0]["C0051"], 44650)
        self.assertEqual(daily[1]["P02300"], 286)
        self.assertEqual(len(swaps), 12)
        self.assertEqual(len(revisions), 36)
        self.assertTrue(all(row[-2] == -row[-1] != 0 for row in revisions))

    def test_duplicate(self):
        with self.assertRaisesRegex(ValueError, "Duplicate reading"):
            replay(self.points, self.meters, [self.events[0], *self.events])

    def test_no_correction(self):
        stream = (r for r in self.events if r["quality"] != "CORRECTION")
        with self.assertRaisesRegex(ValueError, "Unresolved reading"):
            replay(self.points, self.meters, stream)

    def test_missing_exchange_reading(self):
        stream = (r for r in self.events if r["meter"] != "XP02300" or r["sample_time"] == END)
        with self.assertRaisesRegex(ValueError, "Missing reading XP02300"):
            replay(self.points, self.meters, stream)

    def test_overlap(self):
        devices = {**self.meters, "XP02300": dict(self.meters["XP02300"], from_time=MID)}
        with self.assertRaisesRegex(ValueError, "Meter gap/overlap P02300"):
            replay(self.points, devices, self.events)

    def test_master_mismatch(self):
        stream = (dict(r, register_L=str(int(r["register_L"])+1))
                  if r["meter"] == "MC0051" and r["sample_time"] == END else r for r in self.events)
        with self.assertRaisesRegex(ValueError, "Master mismatch C0051"):
            replay(self.points, self.meters, stream)


if __name__ == "__main__":
    unittest.main()
