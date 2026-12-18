import unittest

from scanner import FORMATS, MemoryScanner


class ScannerTests(unittest.TestCase):
    def test_supported_numeric_widths(self):
        self.assertEqual(set(FORMATS), {
            "Int8", "UInt8", "Int16", "UInt16", "Int32", "UInt32",
            "Int64", "UInt64", "Float32", "Float64"
        })
        for kind, (_, width) in FORMATS.items():
            self.assertEqual(len(MemoryScanner.pack(1, kind)), width)

    def test_pack_rejects_out_of_range_values(self):
        with self.assertRaises(ValueError):
            MemoryScanner.pack(300, "UInt8")
        with self.assertRaises(ValueError):
            MemoryScanner.pack(1, "NotAType")

    def test_float_pack(self):
        self.assertEqual(len(MemoryScanner.pack(12.5, "Float32")), 4)
        self.assertEqual(len(MemoryScanner.pack(12.5, "Float64")), 8)


if __name__ == "__main__":
    unittest.main()
