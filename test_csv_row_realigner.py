import csv
import tempfile
import unittest
from pathlib import Path

from csv_row_realigner import RepairError, normalize_date, repair_file, repair_row


class CSVRowRealignerTests(unittest.TestCase):
    def test_repairs_overflow_into_text_column(self):
        row, changed = repair_row(["1", "red", "large", "2026-07-01"], 3, 1, ",")
        self.assertEqual(row, ["1", "red,large", "2026-07-01"])
        self.assertTrue(changed)

    def test_preserves_correct_width(self):
        row, changed = repair_row(["1", "plain", "2026-07-01"], 3, 1, ",")
        self.assertEqual(row, ["1", "plain", "2026-07-01"])
        self.assertFalse(changed)

    def test_rejects_short_row(self):
        with self.assertRaises(RepairError):
            repair_row(["1", "plain"], 3, 1, ",")

    def test_normalizes_supported_dates(self):
        self.assertEqual(normalize_date("07/18/2026"), "2026-07-18")
        self.assertEqual(normalize_date("20-07-2026"), "2026-07-20")

    def test_rejects_duplicate_ids_without_output(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            source, output = base / "in.csv", base / "out.csv"
            source.write_text("id,description,date\n1,a,2026-07-01\n1,b,2026-07-02\n")
            with self.assertRaises(RepairError):
                repair_file(source, output, id_column="id", text_column="description", date_columns=["date"])
            self.assertFalse(output.exists())

    def test_end_to_end_audit_and_utf8_bom(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            source, output = base / "in.csv", base / "out.csv"
            source.write_text("id,description,date\n1,red,large,07/18/2026\n2,plain,2026-07-19\n")
            report = repair_file(source, output, id_column="id", text_column="description", date_columns=["date"])
            self.assertEqual(report["realigned_rows"], 1)
            self.assertEqual(report["normalized_dates"], 1)
            self.assertEqual(report["unique_ids"], 2)
            self.assertTrue(output.read_bytes().startswith(b"\xef\xbb\xbf"))
            with output.open(encoding="utf-8-sig", newline="") as handle:
                self.assertEqual(list(csv.reader(handle))[1], ["1", "red,large", "2026-07-18"])

    def test_skips_fully_blank_physical_rows(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            source, output = base / "in.csv", base / "out.csv"
            source.write_text("id,description,date\n1,a,2026-07-01\n\n")
            report = repair_file(source, output, id_column="id", text_column="description", date_columns=["date"])
            self.assertEqual(report["input_records"], 1)
            self.assertEqual(report["output_records"], 1)
            self.assertEqual(report["skipped_blank_rows"], 1)

    def test_refuses_existing_output_without_force(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            source, output = base / "in.csv", base / "out.csv"
            source.write_text("id,description,date\n1,a,2026-07-01\n")
            output.write_text("keep")
            with self.assertRaises(RepairError):
                repair_file(source, output, id_column="id", text_column="description", date_columns=["date"])
            self.assertEqual(output.read_text(), "keep")


if __name__ == "__main__":
    unittest.main()
