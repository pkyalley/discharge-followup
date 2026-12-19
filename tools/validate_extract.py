"""Check a readmission extract before training or evaluation.

Reports missing columns, missing or invalid values, likely identifiers and sample-size problems.
The report lists row numbers and counts only. It never prints cell values.

    python tools/validate_extract.py data/my_extract.csv
    python tools/validate_extract.py data/my_extract.csv --report work/validation.md --clean work/clean.csv

Exit code 0 = no errors (warnings allowed). Exit code 1 = fix the errors first.
"""
import argparse
import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import extract_schema as S  # noqa: E402

BLANKS = {"", "na", "n/a", "null", "none", "nan", "."}


class Findings:
    def __init__(self):
        self.errors, self.warnings, self.notes = [], [], []

    def error(self, text):
        self.errors.append(text)

    def warn(self, text):
        self.warnings.append(text)

    def note(self, text):
        self.notes.append(text)


def rows_text(lines, limit=8):
    lines = sorted(lines)
    more = f" (+{len(lines) - limit} more)" if len(lines) > limit else ""
    return f"line{'s' if len(lines) != 1 else ''} {', '.join(str(n) for n in lines[:limit])}{more}"


def normalize_binary(value):
    return S.BINARY_SYNONYMS.get(value.strip().lower())


def normalize_destination(value):
    v = value.strip()
    if v in S.DESTINATIONS:
        return v
    return S.DESTINATION_SYNONYMS.get(" ".join(v.lower().split()))


def validate(path):
    """Returns (findings, clean_rows, summary)."""
    f = Findings()
    path = Path(path)
    try:
        handle = path.open(newline="", encoding="utf-8-sig")
    except OSError as exc:
        f.error(f"Cannot open file: {exc}")
        return f, [], {}
    with handle:
        reader = csv.DictReader(handle)
        header = reader.fieldnames or []
        raw_rows = list(reader)
    if not header:
        f.error("The file is empty or has no header row.")
        return f, [], {}
    stripped = [h.strip() for h in header]
    dupes = [h for h, n in Counter(stripped).items() if n > 1]
    if dupes:
        f.error(f"Duplicate column names: {', '.join(dupes)}.")
    kinds = {h: S.classify_column(h.strip()) for h in header}
    missing_cols = [c for c in S.REQUIRED if c not in stripped]
    if missing_cols:
        f.error(f"Missing required columns: {', '.join(missing_cols)}. See data/template_readmissions.csv.")
    identifiers = [h for h, k in kinds.items() if k == "identifier"]
    if identifiers:
        f.error("Columns that look like direct identifiers: " + ", ".join(identifiers) + ". Remove them before analysis.")
    id_like = [h for h, k in kinds.items() if k == "id-like"]
    if id_like:
        f.warn("ID columns found: " + ", ".join(id_like) + ". Confirm these are study IDs, not MRNs or account "
               "numbers. Rename to Study_ID or drop them.")
    extras = [h for h, k in kinds.items() if k == "extra"]
    if extras:
        f.note("Columns not used by the model (dropped by --clean): " + ", ".join(extras) + ".")
    if "Dementia" in stripped:
        f.note("Dementia column found: training will add dementia as a 10th factor.")
    if not raw_rows:
        f.error("The file has a header but no data rows.")
        return f, [], {}
    phi_hits = defaultdict(lambda: defaultdict(list))
    for i, row in enumerate(raw_rows, start=2):
        for col, value in row.items():
            if col is None or not value:
                continue
            for label, pattern in S.PHI_PATTERNS.items():
                if pattern.search(str(value)):
                    phi_hits[col][label].append(i)
    for col, labels in phi_hits.items():
        for label, lines in labels.items():
            if col.strip() == "Discharge_Period" and label == "full date":
                f.warn(f"Discharge_Period contains full dates ({len(lines)} rows). Use year or quarter unless your "
                       "privacy office approved dates.")
            else:
                f.error(f"Column '{col}' contains values that look like a {label} ({len(lines)} rows, {rows_text(lines)}). Remove them.")
    if missing_cols:
        return f, [], {"rows": len(raw_rows)}
    col = {name: next(h for h in header if h.strip() == name) for name in S.REQUIRED + S.OPTIONAL if name in stripped}
    blank, invalid, normalized, out_of_range, not_whole = (defaultdict(list) for _ in range(5))
    under_age, over_safe_harbor, clean_rows, bad_lines = [], [], [], set()
    binary_cols = S.BINARY + [c for c in S.OPTIONAL_BINARY if c in col]
    for i, row in enumerate(raw_rows, start=2):
        clean = {}
        for name in S.REQUIRED + [c for c in S.OPTIONAL_BINARY if c in col]:
            value = (row.get(col[name]) or "").strip()
            if value.lower() in BLANKS:
                blank[name].append(i); bad_lines.add(i); continue
            if name in binary_cols:
                norm = normalize_binary(value)
                if norm is None:
                    invalid[name].append(i); bad_lines.add(i); continue
                if norm != value:
                    normalized[name].append(i)
                clean[name] = norm
            elif name == "Discharge_Destination":
                norm = normalize_destination(value)
                if norm is None:
                    invalid[name].append(i); bad_lines.add(i); continue
                if norm != value:
                    normalized[name].append(i)
                clean[name] = norm
            else:
                lo, hi, whole = S.NUMERIC[name]
                try:
                    number = float(value)
                except ValueError:
                    invalid[name].append(i); bad_lines.add(i); continue
                if number != number or not lo <= number <= hi:
                    out_of_range[name].append(i); bad_lines.add(i); continue
                if whole and number != int(number):
                    not_whole[name].append(i); bad_lines.add(i); continue
                if name == "Age":
                    if number < S.MIN_MODEL_AGE:
                        under_age.append(i)
                    if number > S.SAFE_HARBOR_MAX_AGE:
                        over_safe_harbor.append(i)
                clean[name] = f"{number:g}"
        for name in ("Study_ID", "Discharge_Period"):
            if name in col:
                clean[name] = (row.get(col[name]) or "").strip()
        if i not in bad_lines:
            clean_rows.append(clean)
    for name, lines in blank.items():
        f.error(f"{name}: {len(lines)} missing values ({rows_text(lines)}).")
    for name, lines in invalid.items():
        allowed = "0 or 1" if name in binary_cols else ", ".join(S.DESTINATIONS) if name == "Discharge_Destination" else "a number"
        f.error(f"{name}: {len(lines)} unrecognized values ({rows_text(lines)}). Allowed: {allowed}.")
    for name, lines in out_of_range.items():
        lo, hi, _ = S.NUMERIC[name]
        f.error(f"{name}: {len(lines)} values outside {lo:g}–{hi:g} ({rows_text(lines)}).")
    for name, lines in not_whole.items():
        f.error(f"{name}: {len(lines)} values are not whole numbers ({rows_text(lines)}).")
    for name, lines in normalized.items():
        f.warn(f"{name}: {len(lines)} values were recognized and standardized (e.g. 'Yes' to 1, "
               f"'Skilled nursing facility' to SNF). Check that the mapping is right.")
    if under_age:
        f.warn(f"{len(under_age)} patients are under {S.MIN_MODEL_AGE}; training excludes them.")
    if over_safe_harbor:
        f.warn(f"{len(over_safe_harbor)} ages are above {S.SAFE_HARBOR_MAX_AGE}. Under HIPAA Safe Harbor, top-code them to 90 "
               "unless your privacy office approved otherwise. The model only uses 'over 75', so scores don't change.")
    if "Study_ID" in col:
        ids = Counter((row.get(col["Study_ID"]) or "").strip() for row in raw_rows)
        repeats = sum(n for k, n in ids.items() if k and n > 1)
        if repeats:
            f.warn(f"Study_ID repeats on {repeats} rows. Split by patient so one person isn't in both training and test data.")
    usable = [r for r in clean_rows if float(r["Age"]) >= S.MIN_MODEL_AGE]
    events = sum(r[S.OUTCOME] == "1" for r in usable)
    summary = {
        "rows": len(raw_rows), "usable_rows": len(usable), "readmissions": events,
        "readmission_rate": round(events / len(usable), 4) if usable else None,
        "destinations": dict(Counter(r["Discharge_Destination"] for r in usable)),
    }
    if usable:
        if events == 0 or events == len(usable):
            f.error("The outcome has only one value. Both readmitted and not-readmitted patients are needed.")
        elif events < S.MIN_EVENTS:
            f.warn(f"Only {events} readmissions in usable rows. With fewer than {S.MIN_EVENTS}, accuracy estimates will be "
                   "wide and the model may overfit. Consider a longer time window.")
        rate = events / len(usable)
        if not 0.03 <= rate <= 0.5:
            f.warn(f"Readmission rate is {rate:.1%}. Check that the outcome is coded correctly (1 = readmitted).")
        hospice = summary["destinations"].get("Hospice", 0)
        if hospice:
            f.note(f"{hospice} hospice discharges are included. Decide with the clinical team whether to exclude them.")
    return f, clean_rows, summary


def render(path, f, summary):
    status = "FAIL – fix errors before training" if f.errors else "PASS"
    lines = [f"# Extract check: {Path(path).name}", "", f"**Result:** {status}", ""]
    if summary:
        lines += ["| | |", "|---|---|", f"| Rows in file | {summary.get('rows', '—')} |"]
        if "usable_rows" in summary:
            rate = summary["readmission_rate"]
            lines += [f"| Usable rows (valid, age {S.MIN_MODEL_AGE}+) | {summary['usable_rows']} |",
                      f"| Readmissions | {summary['readmissions']} |",
                      f"| Readmission rate | {'—' if rate is None else f'{rate:.1%}'} |"]
        lines.append("")
    for title, items in (("Errors", f.errors), ("Warnings", f.warnings), ("Notes", f.notes)):
        if items:
            lines += [f"## {title} ({len(items)})", ""] + [f"- {item}" for item in items] + [""]
    lines.append("_This report lists counts and line numbers only, never cell values._")
    return "\n".join(lines)


def write_clean(rows, out):
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    present = [c for c in S.TEMPLATE_COLUMNS if c in S.REQUIRED or any(c in r for r in rows)]
    with out.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=present, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("extract")
    parser.add_argument("--report")
    parser.add_argument("--clean")
    args = parser.parse_args(argv)
    findings, clean_rows, summary = validate(args.extract)
    text = render(args.extract, findings, summary)
    print(text)
    if args.report:
        Path(args.report).parent.mkdir(parents=True, exist_ok=True)
        Path(args.report).write_text(text + "\n", encoding="utf-8")
    if args.clean:
        if findings.errors:
            print("\nNo clean file written because there are errors.", file=sys.stderr)
        else:
            write_clean(clean_rows, args.clean)
            print(f"\nClean file written: {args.clean} ({len(clean_rows)} rows, model columns only).")
    return 1 if findings.errors else 0


if __name__ == "__main__":
    sys.exit(main())
