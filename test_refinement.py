"""Cross-check the stored hosted matrix and separate a byte model from observations."""
from copy import deepcopy
import unittest
from checks import refinement as study


class PairedControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = study.ref.read(study.HERE / "refinement-hosted.json")

    def test_paired_literals(self):
        result = study.verify(self.data)
        self.assertEqual(result["hosts"], ["darwin", "linux", "windows"])
        for name, default in [("fixed", 100747585), ("swapped", 100782337)]:
            row = result["rsync"][name]
            self.assertEqual([row[key]["measured"] for key in ("default", "4096", "1024")],
                             [default, 100732929, 100729857])
            self.assertEqual([r["residual"] for r in row.values()], [0]*3)
        self.assertEqual(result["model"]["4096"], 8832)
        self.assertEqual(min(result["model"].values()), 8832)

    def test_explanatory_model_can_be_wrong(self):
        data = deepcopy(self.data)
        row = data["rsync"]["cases"]["swapped"]["runs"]["4096"]
        row["literal"] += 1
        row["matched"] -= 1
        self.assertEqual(study.verify(data)["rsync"]["swapped"]["4096"]["residual"], 1)

    def test_provenance_and_file_checks(self):
        for field in ("binary", "artifact", "missing", "length", "copy", "swapped", "digest"):
            data = deepcopy(self.data)
            r = data["rsync"]["cases"]["fixed"]["runs"]["1024"]
            if field == "binary":
                data["pages"]["darwin"]["binary_sha256"] = "0"*64
            elif field == "artifact":
                data["archives"]["windows"]["id"] = data["archives"]["linux"]["id"]
            elif field == "missing":
                del data["fixed"]["linux"]
            elif field == "length":
                r["matched"] += 1
            elif field == "copy":
                r["after_sha256"] = "0"*64
            elif field == "swapped":
                data["rsync"]["cases"]["swapped"] = data["rsync"]["cases"]["fixed"]
            else:
                data["pages"]["windows"]["cases"]["zero"]["fine"]["output_sha256"] = "0"*64
            with self.subTest(field=field), self.assertRaises(ValueError):
                study.verify(data)

    def test_charge_matches_brute_force_pages(self):
        for n in range(1, 18):
            for page in range(1, 21):
                chunks = [set(range(j, min(j+page, n))) for j in range(0, n, page)]
                for a in range(n):
                    for b in range(n):
                        actual = 64*len(chunks) + sum(len(c) for c in chunks if c & {a,b})
                        self.assertEqual(study.charge(n, page, 2, [a,b]), actual)
        self.assertEqual(study.charge(301300, 4096, 2, [301299]), 2292 + 4736)
        for position in (-1, 100):
            with self.assertRaises(ValueError):
                study.charge(100, 4, 1, [position])


if __name__ == "__main__":
    unittest.main()
