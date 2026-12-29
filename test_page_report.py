"""Detect receipt changes even if the donor and output sizes still add up."""
from copy import deepcopy
import unittest

from checks import page_report as trial


class PageReceipts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = trial.ref.read(trial.HERE / "pages-win.json")

    def test_fixed(self):
        totals = trial.verify(self.data, "windows")
        self.assertEqual((totals["damaged_chunk"], totals["damaged_page"]), (301300, 4096))
        self.assertEqual(totals["extra_map_per_scan"], 74 * 32)
        self.assertEqual(totals["saved_payload"], 297204)
        self.assertEqual(totals["fine"], 100732929)

    def test_unchanged_total_does_not_prove_payload(self):
        row = deepcopy(self.data)
        fine = row["cases"]["fixed"]["fine"]
        for k in ("actual", "plan"):
            fine[k]["Received"] -= 1
            fine[k]["Reused"] += 1
        fine["plan"]["Copies"][0] += 1
        fine["short_cap"] -= 1
        with self.assertRaises(ValueError):
            trial.verify(row, "windows")

    def test_refusals_donors_controls_and_maps(self):
        for which in ("fixed", "swapped", "zero"):
            for mode in ("ordinary", "fine"):
                for field in ("MapBytes", "refused", "short_cap", "output_sha256", "after_sha256"):
                    row = deepcopy(self.data)
                    case = row["cases"][which]
                    arm = case[mode]
                    if field == "MapBytes":
                        arm["plan"][field] -= 32
                    elif field == "after_sha256":
                        case[field] = "0"*64
                    else:
                        arm[field] = 1
                    with self.subTest(which=which, mode=mode, field=field):
                        with self.assertRaises(ValueError):
                            trial.verify(row, "windows")

    def test_mixed_runs(self):
        with self.assertRaises(ValueError):
            trial.verify(self.data, "linux")
        with self.assertRaises(ValueError):
            trial.verify(dict(self.data, binary_sha256="missing"), "windows")
        row = deepcopy(self.data)
        row["cases"]["swapped"] = row["cases"]["fixed"]
        with self.assertRaises(ValueError):
            trial.verify(row, "windows")


if __name__ == "__main__":
    unittest.main()
