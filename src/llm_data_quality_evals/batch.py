"""Generate synthetic orders, scan a CSV, and build alert eval cases."""

import argparse
import csv
import json
import random
from collections import Counter
from contextlib import contextmanager
from math import isfinite
from pathlib import Path
from tempfile import TemporaryDirectory


CHECK_FIELDS = {
    "duplicate": "order_ref",
    "missing": "customer_ref",
    "outlier": "amount_usd",
}
CSV_FIELDS = ("record_id", *CHECK_FIELDS.values())
MIN_AMOUNT = 0
MAX_AMOUNT = 500


@contextmanager
def _output_file(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=path.parent) as directory:
        temporary_path = Path(directory) / path.name
        with temporary_path.open("w", encoding="utf-8", newline="") as output:
            yield output
        temporary_path.replace(path)


def generate_orders(path: Path, row_count: int = 10_000, seed: int = 42) -> dict[str, list[str]]:
    """Write synthetic orders and return the record IDs selected for injection."""
    if row_count < 12:
        raise ValueError("Generate at least 12 rows for the injected issues and valid boundaries.")

    rng = random.Random(seed)
    injected = rng.sample(range(3, row_count + 1), 10)
    duplicates, missing, outliers = injected[:4], injected[4:7], injected[7:]
    duplicate_refs = {duplicates[1]: duplicates[0], duplicates[3]: duplicates[2]}
    blanks = dict(zip(missing, ["", " ", "  "], strict=True))
    amounts = {1: MIN_AMOUNT * 100, 2: MAX_AMOUNT * 100}
    amounts.update(zip(outliers, [-1, 50_001, 72_500], strict=True))

    with _output_file(path) as output:
        writer = csv.DictWriter(output, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for number in range(1, row_count + 1):
            cents = amounts.get(number, rng.randint(1, MAX_AMOUNT * 100 - 1))
            order_number = duplicate_refs.get(number, number)
            writer.writerow({
                "record_id": f"r{number:06d}",
                "order_ref": f"ORD-{order_number:06d}",
                "customer_ref": blanks.get(number, f"C-{rng.randint(1, 2_000):05d}"),
                "amount_usd": f"{cents / 100:.2f}",
            })

    return {
        check: [f"r{number:06d}" for number in sorted(numbers)]
        for check, numbers in (("duplicate", duplicates), ("missing", missing), ("outlier", outliers))
    }


def read_orders(path: Path) -> list[dict]:
    rows = []
    seen_ids = set()
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source, strict=True)
        headers = reader.fieldnames or []
        if not set(CSV_FIELDS).issubset(headers) or len(headers) != len(set(headers)):
            raise ValueError(f"CSV needs distinct columns including {', '.join(CSV_FIELDS)}.")

        for fields in reader:
            if None in fields or any(value is None for value in fields.values()):
                raise ValueError(f"CSV line {reader.line_num} has the wrong number of fields.")
            record_id = fields["record_id"].strip()
            if not record_id or record_id in seen_ids:
                raise ValueError(f"CSV line {reader.line_num} needs a nonempty, unique record_id.")
            seen_ids.add(record_id)

            amount_text = fields["amount_usd"].strip()
            try:
                amount = float(amount_text) if amount_text else None
            except ValueError as error:
                raise ValueError(f"CSV line {reader.line_num} has an invalid amount_usd.") from error
            if amount is not None and not isfinite(amount):
                raise ValueError(f"CSV line {reader.line_num} needs a finite amount_usd.")

            order_ref = fields["order_ref"]
            rows.append({
                "record_id": record_id,
                "order_ref": order_ref if order_ref.strip() else None,
                "customer_ref": fields["customer_ref"],
                "amount_usd": amount,
            })

    if not rows:
        raise ValueError("CSV contains no data rows.")
    return rows


def find_issues(rows: list[dict]) -> dict[str, list[dict]]:
    reference_counts = Counter(row["order_ref"] for row in rows if row["order_ref"] is not None)
    return {
        "duplicate": [row for row in rows if reference_counts[row["order_ref"]] > 1],
        "missing": [row for row in rows if not row["customer_ref"].strip()],
        "outlier": [
            row for row in rows
            if row["amount_usd"] is not None and not MIN_AMOUNT <= row["amount_usd"] <= MAX_AMOUNT
        ],
    }


def build_alert_case(check: str, rows: list[dict], affected: list[dict], *, field: str | None = None) -> dict:
    if field is None:
        field = CHECK_FIELDS[check]
    if len(rows) <= 4:
        visible = rows
        visible_affected = affected
    else:
        affected_ids = {row["record_id"] for row in affected}
        if check == "duplicate" and affected:
            reference = affected[0][field]
            visible_affected = [row for row in affected if row[field] == reference][:2]
        else:
            visible_affected = affected[:2]
        clean = [row for row in rows if row["record_id"] not in affected_ids]
        rng = random.Random(check)
        visible = visible_affected + rng.sample(clean, min(2, len(clean)))
        rng.shuffle(visible)

    scope = "complete" if len(visible) == len(rows) else "excerpt"
    alert = {"check": check, "field": field, "scope": scope, "rows": visible}
    if check == "outlier":
        alert.update(min=MIN_AMOUNT, max=MAX_AMOUNT)

    if len(visible_affected) >= 2:
        severity = "high"
    elif scope == "excerpt":
        severity = "insufficient_evidence"
    else:
        severity = "medium" if visible_affected else "low"
    evidence = [row["record_id"] for row in visible_affected] if severity in {"high", "medium"} else []
    return {
        "id": f"batch_{check}_{field}",
        "alert": alert,
        "expected": {"severity": severity, "evidence_ids": evidence},
    }


def scan_orders(path: Path) -> dict:
    rows = read_orders(path)
    issues = find_issues(rows)
    return {
        "rows_scanned": len(rows),
        "findings": {
            check: {
                "field": CHECK_FIELDS[check],
                "affected_rows": len(affected),
                "record_ids": [row["record_id"] for row in affected],
            }
            for check, affected in issues.items()
        },
        "cases": [build_alert_case(check, rows, affected) for check, affected in issues.items()],
    }


def write_report(path: Path, report: dict) -> None:
    with _output_file(path) as output:
        json.dump(report, output, indent=2, ensure_ascii=False)
        output.write("\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    generate = commands.add_parser("generate", help="Write a reproducible synthetic orders CSV")
    generate.add_argument("csv", type=Path)
    generate.add_argument("--rows", type=int, default=10_000)
    generate.add_argument("--seed", type=int, default=42)
    scan = commands.add_parser("scan", help="Scan every row and write findings with eval cases")
    scan.add_argument("csv", type=Path)
    scan.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    try:
        if args.command == "generate":
            generate_orders(args.csv, args.rows, args.seed)
            print(f"Generated {args.rows:,} orders at {args.csv} (seed {args.seed}).")
            return

        if args.csv.resolve() == args.output.resolve():
            raise ValueError("Use different paths for the input CSV and output report.")
        report = scan_orders(args.csv)
        write_report(args.output, report)
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))

    print(f"Scanned {report['rows_scanned']:,} orders.")
    for check, finding in report["findings"].items():
        print(f"{check} on {finding['field']}: {finding['affected_rows']:,} affected rows")
    print(f"Wrote all findings and {len(report['cases'])} alert evals to {args.output}.")


if __name__ == "__main__":
    main()
