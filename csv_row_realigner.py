#!/usr/bin/env python3
"""Repair CSV rows shifted by unquoted delimiters in one configured text column."""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path

VERSION = "1.0.0"
DATE_FORMATS = ("%Y-%m-%d", "%m/%d/%Y", "%d/%m/%Y", "%Y/%m/%d", "%d-%m-%Y")


class RepairError(ValueError):
    pass


def normalize_date(value: str) -> str:
    value = value.strip()
    if not value:
        return value
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(value, fmt).date().isoformat()
        except ValueError:
            pass
    raise RepairError(f"unsupported date: {value!r}")


def repair_row(row: list[str], expected: int, text_index: int, delimiter: str) -> tuple[list[str], bool]:
    if len(row) < expected:
        raise RepairError(f"row has {len(row)} fields; expected {expected}")
    if len(row) == expected:
        return row, False
    overflow = len(row) - expected
    end = text_index + overflow + 1
    if end > len(row):
        raise RepairError("configured text column cannot absorb overflow")
    repaired = row[:text_index] + [delimiter.join(row[text_index:end])] + row[end:]
    if len(repaired) != expected:
        raise RepairError("row realignment did not restore the expected width")
    return repaired, True


def repair_file(
    input_path: Path,
    output_path: Path,
    *,
    id_column: str,
    text_column: str,
    date_columns: list[str],
    delimiter: str = ",",
    force: bool = False,
) -> dict[str, object]:
    input_path = input_path.resolve()
    output_path = output_path.resolve()
    if input_path == output_path:
        raise RepairError("input and output paths must differ")
    if output_path.exists() and not force:
        raise RepairError(f"output already exists: {output_path}")
    if len(delimiter) != 1:
        raise RepairError("delimiter must be exactly one character")

    with input_path.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.reader(handle, delimiter=delimiter))
    if not rows:
        raise RepairError("input CSV is empty")
    header = rows[0]
    if len(header) != len(set(header)):
        raise RepairError("header contains duplicate column names")
    required = [id_column, text_column, *date_columns]
    missing = [name for name in required if name not in header]
    if missing:
        raise RepairError(f"missing columns: {', '.join(missing)}")

    id_index = header.index(id_column)
    text_index = header.index(text_column)
    date_indexes = {header.index(name): name for name in date_columns}
    seen: set[str] = set()
    cleaned = [header]
    realigned = 0
    normalized_dates = 0
    skipped_blank_rows = 0
    issues: list[dict[str, object]] = []

    for line_number, source_row in enumerate(rows[1:], start=2):
        if not source_row or not any(cell.strip() for cell in source_row):
            skipped_blank_rows += 1
            continue
        try:
            row, changed = repair_row(source_row, len(header), text_index, delimiter)
            record_id = row[id_index].strip()
            if not record_id:
                raise RepairError(f"empty unique ID in {id_column}")
            if record_id in seen:
                raise RepairError(f"duplicate unique ID: {record_id}")
            seen.add(record_id)
            for index, name in date_indexes.items():
                original = row[index]
                row[index] = normalize_date(original)
                if row[index] != original.strip():
                    normalized_dates += 1
            cleaned.append(row)
            if changed:
                realigned += 1
        except RepairError as exc:
            issues.append({"line": line_number, "error": str(exc)})

    report: dict[str, object] = {
        "version": VERSION,
        "input": str(input_path),
        "output": str(output_path),
        "input_records": sum(1 for row in rows[1:] if row and any(cell.strip() for cell in row)),
        "output_records": len(cleaned) - 1,
        "unique_ids": len(seen),
        "realigned_rows": realigned,
        "normalized_dates": normalized_dates,
        "skipped_blank_rows": skipped_blank_rows,
        "failed_rows": len(issues),
        "issues": issues,
    }
    if issues:
        raise RepairError(json.dumps(report, ensure_ascii=False))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{output_path.name}.", dir=output_path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8-sig", newline="") as handle:
            csv.writer(handle, delimiter=delimiter, lineterminator="\n").writerows(cleaned)
        os.replace(temp_name, output_path)
    except Exception:
        if os.path.exists(temp_name):
            os.unlink(temp_name)
        raise
    return report


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--id-column", required=True)
    p.add_argument("--text-column", required=True)
    p.add_argument("--date-column", action="append", default=[])
    p.add_argument("--delimiter", default=",")
    p.add_argument("--report", type=Path)
    p.add_argument("--force", action="store_true")
    p.add_argument("--version", action="version", version=VERSION)
    return p


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        report = repair_file(
            args.input,
            args.output,
            id_column=args.id_column,
            text_column=args.text_column,
            date_columns=args.date_column,
            delimiter=args.delimiter,
            force=args.force,
        )
    except (OSError, RepairError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    payload = json.dumps(report, ensure_ascii=False, indent=2)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(payload + "\n", encoding="utf-8")
    print(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
