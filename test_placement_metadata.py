import unittest

from checks.join_zsync import metadata


class ControlFormat(unittest.TestCase):
    def test_block_and_hash_lengths_are_read_from_the_control(self):
        header = [b"Blocksize: 1024", b"URL: sample", b"Hash-Lengths: 2,2,4"]
        self.assertEqual(metadata(header, "sample", 1024),
                         {"block": 1024, "hash_lengths": "2,2,4"})
        for changed in (header[:-1], header + header[:1], header + header[2:],
                        header[:2] + [b"Hash-Lengths: 2,4"], header[:1] + header[2:]):
            with self.assertRaises(ValueError):
                metadata(changed, "sample", 1024)
        with self.assertRaises(ValueError):
            metadata(header, "sample", 4096)
        with self.assertRaises(ValueError):
            metadata(header, "other", 1024)
