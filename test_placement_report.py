"""Synthetic placement receipts. No CLI, network or measured zsync outcomes."""
import unittest

from checks import placement_report as report


def fixture():
    cases = {}
    for n in (1, 5, 6):
        for key, (donors, cli) in report.reconstruct(n).items():
            comparisons = {}
            for block in (1024, 4096):
                comparisons[str(block)] = dict(
                    donors=donors.copy(), after=donors.copy(), output_sha256=cli[-1],
                    control=200 + (report.SIZE // block) * 6, payload=0, requests=0,
                    block=block, hash_lengths="2,2,4")
            cases[key] = dict(donors=donors.copy(), cli=cli.copy(), zsync=comparisons)
    return dict(schema=1, build="d" * 64, zsync="0.6.2-5", cases=cases)


class PlacementTest(unittest.TestCase):
    def test_repeated_control(self):
        # The prefix, run and donor order match the earlier target 1 trial.
        self.assertEqual(report.reconstruct(1)["1-run-ab"], (
            ["6f3175a81e134a55c50d1e9f64e7befdd61709fafe709fca707604c63f66bf54",
             "a60392352b4670623730841b581f9e75b60d18a74e8d738a4cfc0d49eddbe7c6"],
            [0, 4177920, 16384, 2936, None,
             "218319f1b4fe22096afce335ab6036003268c796a9bcf4b789eb533e59a24fbb"]))

    def test_measured_body_decides_comparison(self):
        data = fixture()
        result = report.verify(data)
        self.assertEqual(result["cases"], 18)
        for sizes in result["by_pattern"].values():
            for info in sizes.values():
                self.assertEqual(info["ties"], 6)
        data["cases"]["6-single-ba"]["zsync"]["1024"].update(payload=3072, requests=2)
        groups = report.verify(data)["by_pattern"]
        self.assertEqual(groups["single"]["1024"], dict(
            cli_wins=1, ties=5, zsync_wins=0, cli_bytes=0, http_bytes=3072,
            map_bytes=2 * (2936 + 4468 + 2688), control_bytes=6 * (200 + 4096 * 6), requests=2))
        self.assertEqual(groups["single"]["4096"]["ties"], 6)
        self.assertEqual(groups["pairs"]["1024"]["http_bytes"], 0)

    def test_case_coverage_order_and_cli(self):
        for mutation in ("missing", "extra", "order", "credit", "map", "bool", "build", "version"):
            data = fixture()
            cases = data["cases"]
            row = cases["5-pairs-ba"]
            with self.subTest(mutation=mutation):
                if mutation == "missing":
                    del cases["6-single-ab"]
                elif mutation == "extra":
                    cases["6-single-aa"] = row
                elif mutation == "order":
                    row["donors"].reverse()
                elif mutation == "credit":
                    row["cli"][1] += 1
                    row["cli"][2] -= 1
                elif mutation == "map":
                    row["cli"][3] += 32
                elif mutation == "bool":
                    row["cli"][0] = False
                elif mutation == "build":
                    data["build"] = "invalid"
                else:
                    data["zsync"] = ""
                with self.assertRaises(ValueError):
                    report.verify(data)

    def test_zsync_fields(self):
        for change in (dict(block=1024), dict(block=4096.0), dict(payload=4096),
                       dict(payload=4095, requests=1), dict(payload=4096, requests=2),
                       dict(requests=1), dict(requests=False), dict(control=6144),
                       dict(hash_lengths="2,0,4"), dict(hash_lengths="2,2,16"),
                       dict(donors=["a", "b"]), dict(after=[]), dict(output_sha256="0" * 64),
                       dict(extra=True)):
            data = fixture()
            data["cases"]["1-pairs-ab"]["zsync"]["4096"].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                report.verify(data)
        data = fixture()
        del data["cases"]["5-run-ba"]["zsync"]["1024"]
        with self.assertRaises(ValueError):
            report.verify(data)


if __name__ == "__main__":
    unittest.main()
