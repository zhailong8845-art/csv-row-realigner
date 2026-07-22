#!/usr/bin/env python3
"""Environment-only GitHub Action adapter for CSV Row Realigner."""

from __future__ import annotations

import json
import os
from pathlib import Path

from csv_row_realigner import RepairError, repair_file


def required(name: str, env: dict[str, str]) -> str:
    value = env.get(name, '').strip()
    if not value:
        raise RepairError(f'missing action input: {name}')
    return value


def parse_bool(value: str) -> bool:
    normalized = value.strip().lower()
    if normalized in {'true', '1', 'yes'}:
        return True
    if normalized in {'false', '0', 'no', ''}:
        return False
    raise RepairError(f'invalid boolean input: {value!r}')


def workspace_path(value: str, workspace: Path) -> Path:
    path = Path(value)
    return path if path.is_absolute() else workspace / path


def append_output(path: Path, name: str, value: object) -> None:
    with path.open('a', encoding='utf-8') as handle:
        handle.write(f'{name}={value}\n')


def run_action(env: dict[str, str] | None = None) -> dict[str, object]:
    env = dict(os.environ if env is None else env)
    workspace = Path(env.get('GITHUB_WORKSPACE', '.')).resolve()
    output_path = workspace_path(required('CSV_REALIGNER_OUTPUT', env), workspace)
    report_path = workspace_path(
        env.get('CSV_REALIGNER_REPORT', 'csv-row-realigner-audit.json'), workspace
    )
    force = parse_bool(env.get('CSV_REALIGNER_FORCE', 'false'))
    if report_path.exists() and not force:
        raise RepairError(f'report already exists: {report_path}')

    date_columns = [
        item.strip()
        for item in env.get('CSV_REALIGNER_DATE_COLUMNS', '').split(',')
        if item.strip()
    ]
    report = repair_file(
        workspace_path(required('CSV_REALIGNER_INPUT', env), workspace),
        output_path,
        id_column=required('CSV_REALIGNER_ID_COLUMN', env),
        text_column=required('CSV_REALIGNER_TEXT_COLUMN', env),
        date_columns=date_columns,
        delimiter=env.get('CSV_REALIGNER_DELIMITER', ','),
        force=force,
    )
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

    github_output = env.get('GITHUB_OUTPUT')
    if github_output:
        outputs = Path(github_output)
        append_output(outputs, 'output', output_path.resolve())
        append_output(outputs, 'report', report_path.resolve())
        append_output(outputs, 'realigned-rows', report['realigned_rows'])
        append_output(outputs, 'normalized-dates', report['normalized_dates'])
    return report


if __name__ == '__main__':
    try:
        result = run_action()
    except (OSError, RepairError) as exc:
        raise SystemExit(f'CSV Row Realigner action failed: {exc}') from exc
    print(json.dumps(result, ensure_ascii=False, indent=2))
