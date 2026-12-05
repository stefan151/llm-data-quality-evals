"""Fetch two pinned public UCI CSVs and build requirement-based evals."""

import argparse
import csv
from collections import Counter
from hashlib import sha256
from io import BytesIO, StringIO
from math import isfinite
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from zipfile import BadZipFile, ZipFile

from llm_data_quality_evals.batch import build_alert_case, write_report
from llm_data_quality_evals.knowledge import requirements_for


SOURCES = {
    "bike_hourly": {
        "url": "https://archive.ics.uci.edu/static/public/275/bike+sharing+dataset.zip",
        "archive": "bike-sharing.zip",
        "member": "hour.csv",
        "sha256": "e03de4ee4ef4dc376ac6e04bf829673c6269e8eba5c60fa121640fa2f829504f",
        "source": "https://doi.org/10.24432/C5W894",
        "columns": ("dteday", "hr", "casual", "registered", "cnt"),
    },
    "beijing_pm25": {
        "url": "https://archive.ics.uci.edu/static/public/381/beijing+pm2+5+data.zip",
        "archive": "beijing-pm25.zip",
        "member": "PRSA_data_2010.1.1-2014.12.31.csv",
        "sha256": "4127f868775e31b3956522adc0ec75af8937dde6a3896e8beed3a376c6d27f1c",
        "source": "https://doi.org/10.24432/C5JS49",
        "columns": ("year", "month", "day", "hour", "pm2.5"),
    },
}


def dataset_path(data_dir: Path, dataset: str) -> Path:
    if dataset not in SOURCES:
        raise ValueError(f"Unknown dataset {dataset!r}. Choose from {', '.join(SOURCES)}.")
    root = data_dir.resolve()
    path = (root / f"{dataset}.csv").resolve()
    if path.parent != root:
        raise ValueError("Dataset path must be inside the configured data directory.")
    return path


def fetch_dataset(data_dir: Path, dataset: str) -> Path:
    path = dataset_path(data_dir, dataset)
    source = SOURCES[dataset]
    if path.is_file() and sha256(path.read_bytes()).hexdigest() == source["sha256"]:
        return path

    archive_path = data_dir / source["archive"]
    if archive_path.is_file():
        archive_bytes = archive_path.read_bytes()
    else:
        with urlopen(source["url"], timeout=45) as response:
            archive_bytes = response.read()
    with ZipFile(BytesIO(archive_bytes)) as archive:
        contents = archive.read(source["member"])
    if sha256(contents).hexdigest() != source["sha256"]:
        raise ValueError(f"Source checksum changed for {dataset!r}.")

    data_dir.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=data_dir) as temporary:
        staging = Path(temporary) / path.name
        staging.write_bytes(contents)
        staging.replace(path)
    return path


def _number(value: str, conversion):
    if value.strip().upper() in {"", "NA"}:
        return None
    number = conversion(value)
    if not isfinite(number):
        raise ValueError(f"Expected a finite number, got {value!r}.")
    return number


def _normalize(dataset: str, raw: dict, index: int) -> dict:
    record_id = f"r{index:06d}"
    if dataset == "bike_hourly":
        return {
            "record_id": record_id,
            "timestamp": f"{raw['dteday']}T{int(raw['hr']):02d}:00",
            "casual": _number(raw["casual"], int),
            "registered": _number(raw["registered"], int),
            "rentals": _number(raw["cnt"], int),
        }
    year, month, day, hour = (int(raw[key]) for key in ("year", "month", "day", "hour"))
    return {
        "record_id": record_id,
        "timestamp": f"{year:04d}-{month:02d}-{day:02d}T{hour:02d}:00",
        "pm25": _number(raw["pm2.5"], float),
    }


def _read_rows(path: Path, dataset: str) -> tuple[list[dict], str]:
    rows = []
    contents = path.read_bytes()
    reader = csv.DictReader(StringIO(contents.decode("utf-8-sig"), newline=""), strict=True)
    headers = reader.fieldnames or []
    if not set(SOURCES[dataset]["columns"]).issubset(headers) or len(headers) != len(set(headers)):
        raise ValueError(f"{path.name} is missing required columns or contains repeated headers.")
    for index, raw in enumerate(reader, start=1):
        if None in raw or any(value is None for value in raw.values()):
            raise ValueError(f"{path.name} line {reader.line_num} has the wrong number of fields.")
        try:
            rows.append(_normalize(dataset, raw, index))
        except ValueError as error:
            raise ValueError(f"{path.name} line {reader.line_num}: {error}") from error
    if not rows:
        raise ValueError(f"{path.name} has no observations.")
    return rows, sha256(contents).hexdigest()


def _find_issues(rows: list[dict], requirement: dict) -> list[dict]:
    field = requirement["field"]
    check = requirement["check"]
    if check == "duplicate":
        counts = Counter(row[field] for row in rows if row[field] is not None)
        return [row for row in rows if counts[row[field]] > 1]
    if check == "missing":
        return [row for row in rows if row[field] is None]
    if check == "range":
        return [row for row in rows if row[field] is not None and row[field] < requirement["min"]]
    if check == "consistency":
        components = requirement["components"]
        return [
            row for row in rows
            if row[field] is not None
            and all(row[key] is not None for key in components)
            and row[field] != sum(row[key] for key in components)
        ]
    raise ValueError(f"Unknown check {check!r} in requirement {requirement['id']}.")


def scan_dataset(data_dir: Path, dataset: str) -> dict:
    path = dataset_path(data_dir, dataset)
    rows, digest = _read_rows(path, dataset)
    findings = {}
    cases = []
    for requirement in requirements_for(dataset):
        affected = _find_issues(rows, requirement)
        requirement_id = requirement["id"]
        findings[requirement_id] = {
            "affected_rows": len(affected),
            "record_ids": [row["record_id"] for row in affected],
        }
        case = build_alert_case(requirement["check"], rows, affected, field=requirement["field"])
        case["id"] = requirement_id
        case["alert"]["dataset"] = dataset
        case["expected"]["requirement_id"] = requirement_id
        cases.append(case)
    return {
        "dataset": dataset,
        "source": SOURCES[dataset]["source"],
        "sha256": digest,
        "rows_scanned": len(rows),
        "findings": findings,
        "cases": cases,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path("reports/public"))
    args = parser.parse_args()
    scans = []
    cases = []
    try:
        for dataset in SOURCES:
            path = fetch_dataset(args.data_dir, dataset)
            scan = scan_dataset(args.data_dir, dataset)
            cases.extend(scan.pop("cases"))
            scans.append(scan)
            print(f"{path.name}: {scan['rows_scanned']:,} rows")
            for requirement_id, finding in scan["findings"].items():
                print(f"  {requirement_id}: {finding['affected_rows']:,} affected rows")
        target = args.data_dir / "rag-cases.json"
        write_report(target, {"scans": scans, "cases": cases})
    except (OSError, ValueError, csv.Error, BadZipFile, KeyError) as error:
        parser.error(str(error))
    print(f"Wrote {len(cases)} eval cases to {target}.")


if __name__ == "__main__":
    main()
