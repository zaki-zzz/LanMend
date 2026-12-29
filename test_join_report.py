import copy
from pathlib import Path
import threading
import unittest
from urllib.request import urlopen, Request

from checks import join_report as report
from checks import join_zsync as zs


class TestJoinReport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = report.read(Path(__file__).with_name("checks") / "join-win.json")

    def test_counts(self):
        result = report.verify(self.raw)
        self.assertEqual(1180, result["maps"])
        for name, expected in [("complementary",0), ("shared",4096), ("identical",16384)]:
            for order in ("_ab","_ba"):
                self.assertEqual([16384,expected], result["bytes_by_case"][name+order])

    def test_drift(self):
        def changed(path, val):
            data = copy.deepcopy(self.raw)
            row = data["new"]["cases"]["complementary_ab"]
            for key in path[:-1]:
                row = row[key]
            row[path[-1]] = val
            with self.assertRaises(ValueError):
                report.verify(data)

        changed(["plan","Copies"], [report.SIZE,0])
        changed(["plan","MapBytes"], 0)
        changed(["actual","Received"], False)
        changed(["after",1], "0"*64)
        changed(["limit"], 1)
        changed(["refused_cap"], -1)
        data = copy.deepcopy(self.raw)
        data["new"]["binary_sha256"] = data["old"]["binary_sha256"]
        with self.assertRaises(ValueError):
            report.verify(data)

    def test_single_range_only(self):
        for header in ["bytes=0-1,4-5","items=0-","bytes=5-3","bytes=4194304-"]:
            with self.assertRaises(ValueError):
                zs.requested(header)
        self.assertEqual(zs.requested("bytes=4096-"), (4096,zs.SIZE))
        self.assertEqual(zs.requested("bytes=4096-9999999"), (4096,zs.SIZE))

    def test_meter(self):
        with zs.HTTPServer(("127.0.0.1",0),zs.Target) as server:
            server.data = bytes(range(256)) * (zs.SIZE//256)
            server.payload, server.requests, server.failed = 0,0,False
            thread = threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True)
            thread.start()
            try:
                req = Request(f"http://127.0.0.1:{server.server_port}/fixture",
                              headers={"Range":"bytes=37-4132"})
                with urlopen(req,timeout=10) as response:
                    self.assertEqual(response.status,206)
                    self.assertEqual(response.read(),server.data[37:4133])
            finally:
                server.shutdown()
                thread.join()
            self.assertEqual((server.payload,server.requests,server.failed),(4096,1,False))


if __name__ == "__main__":
    unittest.main()
