"""Split a validated extract into training and test files.

By time (preferred for real data):
    python tools/split_extract.py work/clean.csv --period-column Discharge_Period --cutoff 2025-Q3
At random (stratified on the outcome, grouped by Study_ID when present):
    python tools/split_extract.py work/clean.csv --test-share 0.25
"""
import argparse
import csv
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import extract_schema as S  # noqa: E402


def read(path):
    with Path(path).open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        return reader.fieldnames, list(reader)


def write(path, header, rows):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with Path(path).open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=header)
        writer.writeheader()
        writer.writerows(rows)


def split_by_period(rows, column, cutoff):
    pattern = r"[0-9]{4}(-Q[1-4])?"
    if not re.fullmatch(pattern, cutoff) or any(
        not re.fullmatch(pattern, (r.get(column) or "").strip()) or len(r[column].strip()) != len(cutoff)
        for r in rows
    ):
        raise ValueError("Use a consistent YYYY or YYYY-Q1 through YYYY-Q4 format with no missing periods.")
    train = [r for r in rows if r[column].strip() < cutoff]
    test = [r for r in rows if r[column].strip() >= cutoff]
    def ids(part):
        return {(r.get("Study_ID") or "").strip() for r in part} - {""}
    if ids(train) & ids(test):
        raise ValueError("Study_ID overlap across periods. Resolve repeat cases before splitting.")
    return train, test


def split_random(rows, share, seed):
    groups = {}
    for index, row in enumerate(rows):
        key = (row.get("Study_ID") or "").strip() or f"row-{index}"
        groups.setdefault(key, []).append(row)
    rng = random.Random(seed)
    train, test = [], []
    for outcome in ("1", "0"):
        keys = sorted(k for k, g in groups.items() if max(r[S.OUTCOME] for r in g) == outcome)
        rng.shuffle(keys)
        cut = round(len(keys) * share)
        for k in keys[:cut]:
            test.extend(groups[k])
        for k in keys[cut:]:
            train.extend(groups[k])
    return train, test


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("extract")
    parser.add_argument("--out-dir", default="work")
    parser.add_argument("--period-column")
    parser.add_argument("--cutoff")
    parser.add_argument("--test-share", type=float, default=0.25)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args(argv)
    header, rows = read(args.extract)
    if args.period_column or args.cutoff:
        if not (args.period_column and args.cutoff):
            parser.error("--period-column and --cutoff must be used together")
        if args.period_column not in header:
            parser.error(f"column {args.period_column} not found")
        try:
            train, test = split_by_period(rows, args.period_column, args.cutoff)
        except ValueError as error:
            parser.error(str(error))
        how = f"by {args.period_column}: before {args.cutoff} -> train, {args.cutoff} and later -> test"
    else:
        train, test = split_random(rows, args.test_share, args.seed)
        how = f"random, stratified, {args.test_share:.0%} test, seed {args.seed}"
    if not train or not test:
        parser.error("One side is empty. Choose a different cutoff or test share.")
    out = Path(args.out_dir)
    write(out / "train.csv", header, train)
    write(out / "test.csv", header, test)
    for name, part in (("train", train), ("test", test)):
        print(f"{name}: {len(part)} rows, {sum(r[S.OUTCOME].strip() == '1' for r in part)} readmissions")
    print(f"Split {how}. Files in {out}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
