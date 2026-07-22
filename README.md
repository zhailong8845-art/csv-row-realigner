# CSV Row Realigner

Repair CSV rows shifted into the wrong columns by an unquoted delimiter inside
one known text field. The tool also normalizes date columns, verifies unique
IDs, preserves quoted line breaks, and writes UTF-8 BOM output for Excel.

## Specific use case

An export has the header `id,description,date`, but a row contains
`1,red,large,07/18/2026`. With `description` configured as the absorbent text
column, the repaired record becomes `1,"red,large",2026-07-18`.

Unlike a generic CSV formatter, this tool fails closed when a row is too short,
a date is ambiguous, an ID is missing/duplicated, or an output file already
exists. No partial output is left behind.

## Run

```bash
python csv_row_realigner.py examples/misaligned.csv fixed.csv \
  --id-column order_id \
  --text-column description \
  --date-column order_date \
  --report audit.json
```

Expected audit evidence:

```json
{
  "input_records": 3,
  "output_records": 3,
  "unique_ids": 3,
  "realigned_rows": 1,
  "normalized_dates": 2,
  "skipped_blank_rows": 1,
  "failed_rows": 0
}
```

## Install

Requires Python 3.10 or later and has no runtime dependencies.

```bash
python -m pip install csv_row_realigner-1.0.0-py3-none-any.whl
csv-row-realigner --help
```

## GitHub Action

Repair an export inside CI and retain both the cleaned CSV and a machine-readable
audit as workflow artifacts:

```yaml
- uses: zhailong8845-art/csv-row-realigner@v1
  id: repair
  with:
    input: exports/orders.csv
    output: repaired/orders.csv
    id-column: order_id
    text-column: description
    date-columns: order_date,paid_at
    report: repaired/audit.json

- uses: actions/upload-artifact@v4
  with:
    name: repaired-orders
    path: repaired/
```

The action fails without leaving partial output if a row is too short, an ID is
missing or duplicated, a date is unsupported, or an output already exists.
Set `force: true` only when replacement is intentional. Outputs include
`output`, `report`, `realigned-rows`, and `normalized-dates`.

For a one-off confidential repair with human verification, use the fixed-price
[USD 5 CSV repair service](https://zhailong8845-art.github.io/china-ecom-csv-cleaner-product/csv-repair-service.html).

## Tests

```bash
python -m unittest -v
python -m py_compile csv_row_realigner.py
```

## Product listing

- Title: CSV Row Realigner — Fix Shifted Columns Without Losing Records
- Suggested price: USD 5 / RMB 39
- Buyer: analysts and operators whose CSV imports break after free-text fields
  introduce extra delimiters
- Delivery: source, installable wheel, examples, tests, README, audit output and
  terminal demonstration

## Safety

Work on a copy of sensitive data. The program is offline and does not upload
files. Input and output paths must differ, existing outputs require `--force`,
and validation failures produce no output file.

MIT licensed.
