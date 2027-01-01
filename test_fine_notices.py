"""Exercise the release license collector without a module download."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from checks import fine_notices as fn


class FineNotices(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "archive test 数据"
        self.vendor = self.root / "src/vendor"
        self.sqlite = self.root / "cache"
        self.fast = self.root / "local-fast"
        self.crypto = self.vendor / "golang.org/x/crypto"
        for folder in (self.root, self.sqlite, self.fast, self.crypto):
            folder.mkdir(parents=True)
            (folder / "LICENSE").write_bytes(b"terms\r\n")
        (self.vendor / "modules.txt").write_bytes(b"# golang.org/x/crypto v1.2.3\n")
        (self.sqlite / "COPYRIGHT").write_bytes(b"copyright")
        (self.fast / "NOTICE.txt").write_bytes(b"notice")
        self.rows = [f"github.com/mattn/go-sqlite3|v1.14.55||{self.sqlite}",
                     f"{fn.FASTCDC}|v0.2.0|local|{self.fast}",
                     "std|vendor/golang.org/x/crypto/example", "", "std|sync"]
        self.env = [str(self.root), "go1.27.5", "1"]

    def collect(self):
        with patch.object(fn, "VENDORED", self.fast), patch.object(
                fn, "_go", side_effect=[self.env, self.rows]):
            return fn.notices()

    def test_native_selection(self):
        files = self.collect()
        self.assertEqual(files["licenses/go/LICENSE"], b"terms\r\n")
        self.assertEqual(files["licenses/go/src/vendor/golang.org/x/crypto/LICENSE"], b"terms\r\n")
        self.assertEqual(files["licenses/github.com/mattn/go-sqlite3/COPYRIGHT"], b"copyright")
        self.assertEqual(files["licenses/github.com/jotfs/fastcdc-go/NOTICE.txt"], b"notice")
        self.assertIn(b"lanmend_cut.go", files["licenses/MODULES.txt"])
        for name, data in files.items():
            self.assertTrue(name.isascii() and name.startswith("licenses/"))
            self.assertNotIn("\\", name)
            self.assertNotIn(b"archive test", data)
        self.rows += self.rows
        self.assertEqual(files, self.collect())

    def test_copyright_alone_does_not_replace_license(self):
        (self.sqlite / "LICENSE").unlink()
        with self.assertRaisesRegex(ValueError, "missing license"):
            self.collect()

    def test_empty_vendored_license(self):
        (self.crypto / "LICENSE").write_bytes(b"\n")
        with self.assertRaisesRegex(ValueError, "empty notice"):
            self.collect()

    def test_invalid_module_path(self):
        self.rows.append(f"../out|v1.0.0||{self.root}")
        with self.assertRaisesRegex(ValueError, "invalid license path"):
            self.collect()

    def test_vendor_index_missing_package(self):
        self.rows.append("std|vendor/golang.org/x/net/idna")
        with self.assertRaisesRegex(ValueError, "unknown vendored Go package"):
            self.collect()

    def test_local_replacement_changed(self):
        self.rows[1] = f"{fn.FASTCDC}|v0.2.0|local|{self.sqlite}"
        with self.assertRaisesRegex(ValueError, "pinned local"):
            self.collect()

    def test_cgo_required(self):
        self.env[2] = "0"
        with self.assertRaisesRegex(ValueError, "cgo"):
            self.collect()
