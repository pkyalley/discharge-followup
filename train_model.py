"""Train the readmission model and save it to data/model.json.

Default: the 500-row synthetic sample with a stratified 80/20 split.
    python train_model.py

On another file in the same format (e.g. an approved, validated extract):
    python train_model.py --data work/train.csv --out work/model_real.json --fit-all

If the file has a Dementia column (0/1), dementia becomes a 10th factor in the model and in the app's score.
--fit-all fits on every row and reports 5-fold out-of-fold metrics instead of a single holdout.
"""
import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict, cross_val_score, train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parent
DEFAULT_DATA = ROOT / "data/synthetic_readmissions.csv"
DEFAULT_OUT = ROOT / "data/model.json"
MIN_AGE = 18


def flag(value):
    return int(float(value))


def _destination(row):
    return row["Discharge_Destination"].strip()


# Each factor is a yes/no indicator. Names must match featureMap in src/workflow.js.
FEATURE_FUNCS = {
    "prior_admission": lambda r: flag(r["Prior_Admission_12m"]),
    "dual_eligible": lambda r: flag(r["Dual_Eligible"]),
    "high_comorbidity": lambda r: int(float(r["Elixhauser_Score"]) > 5),
    "home_without_hha": lambda r: int(_destination(r) == "Home"),
    "no_followup": lambda r: int(flag(r["Follow_Up_Scheduled"]) == 0),
    "short_stay": lambda r: int(float(r["Length_of_Stay"]) < 2),
    "age_over_75": lambda r: int(float(r["Age"]) > 75),
    "high_svi": lambda r: int(float(r["SVI_Score"]) > 0.5),
    "snf_or_rehab": lambda r: int(_destination(r) in {"SNF", "Rehab Facility"}),
    "dementia": lambda r: flag(r["Dementia"]),
}
BASE_FEATURES = [
    "prior_admission", "dual_eligible", "high_comorbidity", "home_without_hha",
    "no_followup", "short_stay", "age_over_75", "high_svi", "snf_or_rehab",
]
FEATURES = BASE_FEATURES  # kept for older imports


def feature_names(header):
    """The nine base factors, plus dementia when the data has a Dementia column."""
    return BASE_FEATURES + (["dementia"] if "Dementia" in (header or []) else [])


def features(row, names=BASE_FEATURES):
    return [FEATURE_FUNCS[name](row) for name in names]


def load(path):
    path = Path(path)
    if not path.exists():
        sys.exit(f"Data file not found: {path}\n"
                 "Run python tools/generate_demo_data.py to restore the demo sample.")
    with path.open(newline="", encoding="utf-8-sig") as source:
        reader = csv.DictReader(source)
        names = feature_names(reader.fieldnames)
        rows = [row for row in reader if float(row["Age"]) >= MIN_AGE]
    try:
        X = [features(row, names) for row in rows]
    except (ValueError, KeyError) as exc:
        sys.exit(f"Could not read a value ({exc}). Run tools/validate_extract.py on the file first.")
    return X, [flag(row["Readmitted_30_Days"]) for row in rows], names


def pipeline():
    return make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000, random_state=42))


def score_metrics(y_true, scores, base_rate):
    return {
        "roc_auc": round(roc_auc_score(y_true, scores), 4),
        "average_precision": round(average_precision_score(y_true, scores), 4),
        "brier": round(brier_score_loss(y_true, scores), 4),
        "baseline_brier": round(brier_score_loss(y_true, [base_rate] * len(y_true)), 4),
    }


def train(data=DEFAULT_DATA, fit_all=False):
    X, y, names = load(data)
    if len(set(y)) < 2:
        sys.exit("The outcome needs both readmitted (1) and not readmitted (0) patients.")
    folds = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    cv_scores = cross_val_score(pipeline(), X, y, scoring="roc_auc", cv=folds)
    if fit_all:
        model = pipeline().fit(X, y)
        oof = cross_val_predict(pipeline(), X, y, cv=folds, method="predict_proba")[:, 1]
        metrics = {
            "evaluation": "5-fold out-of-fold predictions on all rows",
            "training_rows": len(y), "holdout_rows": len(y), "holdout_events": int(sum(y)),
            **score_metrics(y, oof, sum(y) / len(y)),
        }
    else:
        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)
        model = pipeline().fit(X_train, y_train)
        metrics = {
            "training_rows": len(y_train), "holdout_rows": len(y_test), "holdout_events": int(sum(y_test)),
            **score_metrics(y_test, model.predict_proba(X_test)[:, 1], sum(y_train) / len(y_train)),
        }
    metrics["cv_roc_auc_mean"] = round(float(np.mean(cv_scores)), 4)
    metrics["cv_roc_auc_sd"] = round(float(np.std(cv_scores)), 4)
    scaler, regression = model.steps[0][1], model.steps[1][1]
    synthetic = Path(data).resolve() == DEFAULT_DATA.resolve()
    if synthetic:
        from tools.generate_demo_data import generate
        if Path(data).read_text(encoding="utf-8") != generate():
            sys.exit("Demo CSV differs from the generator. Restore it or use a separate --data and --out.")
    return {
        "model_id": "synthetic-logistic-v2" if synthetic else "extract-logistic-v1",
        "source": Path(data).name,
        "features": names,
        "means": scaler.mean_.tolist(),
        "scales": scaler.scale_.tolist(),
        "weights": regression.coef_[0].tolist(),
        "intercept": float(regression.intercept_[0]),
        "metrics": metrics,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data", default=str(DEFAULT_DATA), help="CSV in the template format")
    parser.add_argument("--out", default=str(DEFAULT_OUT), help="Where to write model.json")
    parser.add_argument("--fit-all", action="store_true", help="Fit on all rows; report 5-fold out-of-fold metrics")
    args = parser.parse_args(argv)
    model = train(args.data, args.fit_all)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(model, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps(model["metrics"], indent=2))
    print(f"Factors: {', '.join(model['features'])}")
    print(f"Model written to {out}")


if __name__ == "__main__":
    main()
