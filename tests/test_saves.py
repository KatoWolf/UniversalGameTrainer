import tempfile
import unittest
from pathlib import Path

from saves import backup_file, read_text_save, write_text_save


class SaveManagerTests(unittest.TestCase):
    def test_text_save_round_trip_and_backup(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "profile.json"
            path.write_text('{"coins": 10}', encoding="utf-8")
            self.assertEqual(read_text_save(path), '{"coins": 10}')
            backup = write_text_save(path, '{"coins": 25}')
            self.assertTrue(backup.is_file())
            self.assertEqual(backup.read_text(encoding="utf-8"), '{"coins": 10}')
            self.assertEqual(read_text_save(path), '{"coins": 25}')

    def test_binary_save_can_be_backed_up(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "slot.sav"
            path.write_bytes(b"\x00\x01save")
            backup = backup_file(path)
            self.assertEqual(backup.read_bytes(), b"\x00\x01save")

    def test_binary_save_is_not_opened_as_text(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "slot.dat"
            path.write_bytes(b"\x00\x01")
            with self.assertRaises(ValueError):
                read_text_save(path)


if __name__ == "__main__":
    unittest.main()
