import json
import tempfile
import unittest
from pathlib import Path

from action_entrypoint import run_action
from csv_row_realigner import RepairError


class ActionEntrypointTests(unittest.TestCase):
    def environment(self, base: Path) -> dict[str, str]:
        return {
            'GITHUB_WORKSPACE': str(base),
            'GITHUB_OUTPUT': str(base / 'github-output.txt'),
            'CSV_REALIGNER_INPUT': 'input.csv',
            'CSV_REALIGNER_OUTPUT': 'dist/fixed.csv',
            'CSV_REALIGNER_ID_COLUMN': 'order_id',
            'CSV_REALIGNER_TEXT_COLUMN': 'description',
            'CSV_REALIGNER_DATE_COLUMNS': 'order_date',
            'CSV_REALIGNER_DELIMITER': ',',
            'CSV_REALIGNER_REPORT': 'dist/audit.json',
            'CSV_REALIGNER_FORCE': 'false',
        }

    def test_runs_from_workspace_and_writes_action_outputs(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            (base / 'input.csv').write_text(
                'order_id,description,order_date\n1,red,large,07/18/2026\n',
                encoding='utf-8',
            )
            report = run_action(self.environment(base))

            self.assertEqual(report['realigned_rows'], 1)
            self.assertEqual(report['normalized_dates'], 1)
            self.assertTrue((base / 'dist/fixed.csv').exists())
            self.assertEqual(json.loads((base / 'dist/audit.json').read_text())['failed_rows'], 0)
            outputs = (base / 'github-output.txt').read_text()
            self.assertIn(f'output={(base / "dist/fixed.csv").resolve()}', outputs)
            self.assertIn('realigned-rows=1', outputs)

    def test_refuses_to_replace_existing_report_without_force(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            (base / 'input.csv').write_text(
                'order_id,description,order_date\n1,plain,2026-07-18\n',
                encoding='utf-8',
            )
            (base / 'dist').mkdir()
            (base / 'dist/audit.json').write_text('keep', encoding='utf-8')
            with self.assertRaises(RepairError):
                run_action(self.environment(base))
            self.assertFalse((base / 'dist/fixed.csv').exists())
            self.assertEqual((base / 'dist/audit.json').read_text(), 'keep')


if __name__ == '__main__':
    unittest.main()
