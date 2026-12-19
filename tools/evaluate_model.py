"""Evaluate a model.json on data the model was NOT trained on.

    python tools/evaluate_model.py --data work/test.csv --model work/model_real.json --out work/report

Writes evaluation_report.html (with calibration chart) and evaluation_metrics.json.
No patient-level data is written. Counts of 1-10 are suppressed unless --no-suppress is given.
"""
import argparse
import base64
import html
import io
import json
import math
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import extract_schema as S  # noqa: E402
from train_model import MIN_AGE, features  # noqa: E402
from validate_extract import validate  # noqa: E402

BANDS = (("Low", 0, 35), ("Moderate", 35, 60), ("High", 60, 101))


def score(model, rows):
    """Same arithmetic as src/workflow.js."""
    names = model["features"]
    if "dementia" in names and rows and "Dementia" not in rows[0]:
        sys.exit("This model uses dementia, but the data has no Dementia column.")
    X = np.array([features(r, names) for r in rows], dtype=float)
    z = (X - np.array(model["means"])) / np.array(model["scales"])
    return 1 / (1 + np.exp(-(model["intercept"] + z @ np.array(model["weights"]))))


def bootstrap_auc(y, p, n=1000, seed=7):
    rng = np.random.default_rng(seed)
    values = []
    for _ in range(n):
        idx = rng.integers(0, len(y), len(y))
        if 0 < y[idx].sum() < len(idx):
            values.append(roc_auc_score(y[idx], p[idx]))
    return float(np.percentile(values, 2.5)), float(np.percentile(values, 97.5))


def logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def calibration_fit(y, p):
    """Calibration slope, and intercept with slope fixed at 1."""
    lp = logit(p)
    a, b = 0.0, 1.0
    X = np.column_stack([np.ones_like(lp), lp])
    for _ in range(50):
        mu = 1 / (1 + np.exp(-(a + b * lp)))
        step = np.linalg.solve(X.T @ (X * (mu * (1 - mu))[:, None]) + 1e-9 * np.eye(2), X.T @ (y - mu))
        a, b = a + step[0], b + step[1]
        if np.max(np.abs(step)) < 1e-10:
            break
    c = 0.0
    for _ in range(50):
        mu = 1 / (1 + np.exp(-(c + lp)))
        step = (y - mu).sum() / max((mu * (1 - mu)).sum(), 1e-12)
        c += step
        if abs(step) < 1e-12:
            break
    return float(b), float(c)


def calibration_bins(y, p, n_bins):
    order = np.argsort(p, kind="stable")
    return [{"n": int(len(c)), "events": int(y[c].sum()), "mean_predicted": float(p[c].mean()), "observed": float(y[c].mean())}
            for c in np.array_split(order, n_bins) if len(c)]


def band_table(y, p):
    out = []
    for name, lo, hi in BANDS:
        m = (p * 100 >= lo) & (p * 100 < hi)
        n = int(m.sum())
        out.append({"band": name, "n": n, "events": int(y[m].sum()), "share": n / len(y),
                    "observed": float(y[m].mean()) if n else None, "mean_predicted": float(p[m].mean()) if n else None})
    return out


def threshold_table(y, p):
    total = int(y.sum())
    rows = []
    for label, cut in (("High only (60%+)", 60), ("Moderate or High (35%+)", 35)):
        flagged = p * 100 >= cut
        tp, n = int((flagged & (y == 1)).sum()), int(flagged.sum())
        rows.append({"rule": label, "flagged": n, "flagged_share": n / len(y), "sensitivity": tp / total if total else None,
                     "ppv": tp / n if n else None, "true_positives": tp})
    return rows


def age_group(age):
    age = float(age)
    return "Under 65" if age < 65 else "65–74" if age < 75 else "75–84" if age < 85 else "85+"


def subgroups(rows, y, p):
    yes_no = lambda v: "Yes" if int(float(v)) else "No"
    groups = {
        "Discharge destination": [r["Discharge_Destination"].strip() for r in rows],
        "Dual eligible": [yes_no(r["Dual_Eligible"]) for r in rows],
        "Age group": [age_group(r["Age"]) for r in rows],
    }
    if rows and "Dementia" in rows[0]:
        groups["Dementia"] = [yes_no(r["Dementia"]) for r in rows]
    order = S.DESTINATIONS + ["No", "Yes", "Under 65", "65–74", "75–84", "85+"]
    out = {}
    for title, labels in groups.items():
        labels = np.array(labels)
        table = []
        for value in sorted(set(labels), key=lambda v: (order.index(v) if v in order else 99, v)):
            m = labels == value
            n, events, expected = int(m.sum()), int(y[m].sum()), float(p[m].sum())
            table.append({"group": value, "n": n, "events": events, "observed": events / n,
                          "mean_predicted": float(p[m].mean()), "o_e": events / expected if expected else None})
        out[title] = table
    return out


def evaluate(rows, model):
    y = np.array([int(float(r[S.OUTCOME])) for r in rows])
    p = score(model, rows)
    n, events = len(y), int(y.sum())
    lo, hi = bootstrap_auc(y, p)
    slope, intercept = calibration_fit(y, p)
    base = brier_score_loss(y, np.full(n, y.mean()))
    brier = brier_score_loss(y, p)
    return {
        "rows": n, "readmissions": events, "readmission_rate": events / n,
        "roc_auc": roc_auc_score(y, p), "roc_auc_ci95": [lo, hi], "average_precision": average_precision_score(y, p),
        "brier": brier, "brier_baseline": base, "brier_skill": 1 - brier / base if base else None,
        "mean_predicted": float(p.mean()), "observed_to_expected": events / float(p.sum()),
        "calibration_slope": slope, "calibration_intercept": intercept,
        "calibration_bins": calibration_bins(y, p, int(max(3, min(10, events // 10, n // 20)))),
        "bands": band_table(y, p), "thresholds": threshold_table(y, p), "subgroups": subgroups(rows, y, p),
    }


class Fmt:
    def __init__(self, suppress):
        self.suppress = suppress

    def hidden(self, count):
        return self.suppress and 0 < count < S.SMALL_CELL

    def count(self, count):
        return f"&lt;{S.SMALL_CELL}" if self.hidden(count) else f"{count:,}"

    def rate(self, value, *counts):
        if value is None:
            return "—"
        if any(self.hidden(c) for c in counts):
            return "suppressed"
        return f"{value:.1%}"


def interpret(m):
    auc = m["roc_auc"]
    level = "weak" if auc < 0.65 else "modest" if auc < 0.7 else "fair" if auc < 0.75 else "reasonable" if auc < 0.8 else "strong"
    notes = [f"<b>Ranking:</b> AUC {auc:.2f} is {level} separation between patients who were and were not readmitted. "
             "Published readmission models often fall around 0.65–0.75."]
    lo, hi = m["roc_auc_ci95"]
    if hi - lo > 0.15:
        notes.append(f"<b>Uncertainty:</b> the 95% interval ({lo:.2f}–{hi:.2f}) is wide. More readmissions are needed for a firm estimate.")
    oe = m["observed_to_expected"]
    if oe > 1.1:
        notes.append(f"<b>Overall level:</b> {oe:.2f}× as many readmissions happened as predicted. The model underestimates risk here.")
    elif oe < 0.9:
        notes.append(f"<b>Overall level:</b> only {oe:.2f}× the predicted readmissions happened. The model overestimates risk here.")
    else:
        notes.append(f"<b>Overall level:</b> predicted and observed readmissions are close (ratio {oe:.2f}).")
    s = m["calibration_slope"]
    if s < 0.8:
        notes.append(f"<b>Spread:</b> calibration slope {s:.2f} (ideal 1). Predictions are too extreme, a typical sign of overfitting.")
    elif s > 1.2:
        notes.append(f"<b>Spread:</b> calibration slope {s:.2f} (ideal 1). Predictions are too cautious.")
    else:
        notes.append(f"<b>Spread:</b> calibration slope {s:.2f} is close to the ideal of 1.")
    if m["brier_skill"] is not None and m["brier_skill"] <= 0:
        notes.append("<b>Overall accuracy:</b> no better than giving everyone the average rate (Brier skill ≤ 0).")
    return notes


def chart(m, suppress=True):
    if suppress and any(Fmt(True).hidden(b[k]) for b in m["calibration_bins"] for k in ("n", "events")):
        return None
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib.ticker import PercentFormatter
    except ImportError:
        return None
    bins = m["calibration_bins"]
    fig, ax = plt.subplots(figsize=(5.2, 4.4), dpi=130)
    top = max(0.6, max(max(b["mean_predicted"], b["observed"]) for b in bins) * 1.1)
    ax.plot([0, top], [0, top], ls="--", color="#98a2b3", lw=1, label="Perfect calibration")
    ax.plot([b["mean_predicted"] for b in bins], [b["observed"] for b in bins], "o-", color="#2f5bea", lw=2, label="Model")
    ax.set(xlim=(0, top), ylim=(0, top), xlabel="Predicted readmission risk", ylabel="Observed readmission rate")
    ax.xaxis.set_major_formatter(PercentFormatter(1.0))
    ax.yaxis.set_major_formatter(PercentFormatter(1.0))
    ax.grid(alpha=0.25)
    ax.legend(frameon=False, loc="upper left")
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    fig.tight_layout()
    buffer = io.BytesIO()
    fig.savefig(buffer, format="png")
    plt.close(fig)
    return base64.b64encode(buffer.getvalue()).decode()


def table(headers, rows):
    head = "".join(f"<th>{h}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def render_html(m, model, data_name, fmt, warnings, img):
    lo, hi = m["roc_auc_ci95"]
    kpis = [("Patients", fmt.count(m["rows"])), ("Readmissions", fmt.count(m["readmissions"])),
            ("AUC (95% CI)", f"{m['roc_auc']:.2f}<small>{lo:.2f}–{hi:.2f}</small>"),
            ("Observed ÷ predicted", f"{m['observed_to_expected']:.2f}<small>ideal 1.00</small>"),
            ("Calibration slope", f"{m['calibration_slope']:.2f}<small>ideal 1.00</small>"),
            ("Brier skill", f"{m['brier_skill']:.1%}<small>vs. average rate</small>")]
    kpi_html = "".join(f'<div class="kpi"><span>{k}</span><strong>{v}</strong></div>' for k, v in kpis)
    bins = table(["Group (by predicted risk)", "Patients", "Readmitted", "Mean predicted", "Observed"],
                 [[f"{i + 1}", fmt.count(b["n"]), fmt.count(b["events"]), fmt.rate(b["mean_predicted"], b["n"], b["events"]),
                   fmt.rate(b["observed"], b["n"], b["events"])] for i, b in enumerate(m["calibration_bins"])])
    bands = table(["Risk level", "Patients", "Share", "Mean predicted", "Actually readmitted"],
                  [[b["band"], fmt.count(b["n"]), fmt.rate(b["share"], b["n"]), fmt.rate(b["mean_predicted"], b["n"]),
                    fmt.rate(b["observed"], b["n"], b["events"])] for b in m["bands"]])
    thr = table(["If staff prioritize…", "Patients flagged", "Readmissions caught", "Flagged who were readmitted"],
                [[t["rule"], f"{fmt.count(t['flagged'])} ({fmt.rate(t['flagged_share'], t['flagged'])})",
                  fmt.rate(t["sensitivity"], t["true_positives"]), fmt.rate(t["ppv"], t["flagged"], t["true_positives"])]
                 for t in m["thresholds"]])
    sub = "".join(f"<h3>{html.escape(title)}</h3>" + table(
        ["Group", "Patients", "Observed", "Mean predicted", "Observed ÷ predicted"],
        [[html.escape(g["group"]), fmt.count(g["n"]), fmt.rate(g["observed"], g["n"], g["events"]), fmt.rate(g["mean_predicted"], g["n"]),
          "suppressed" if fmt.hidden(g["events"]) or fmt.hidden(g["n"]) else f"{g['o_e']:.2f}" if g["o_e"] else "—"] for g in rows])
        for title, rows in m["subgroups"].items())
    warn = "".join(f"<li>{html.escape(w)}</li>" for w in warnings)
    notes = "".join(f"<li>{n}</li>" for n in interpret(m))
    img_html = f'<img alt="Calibration chart" src="data:image/png;base64,{img}">' if img else "<p>(Install matplotlib for the chart.)</p>"
    if fmt.suppress and any(fmt.hidden(b[k]) for b in m["calibration_bins"] for k in ("n", "events")):
        img_html = "<p>Chart withheld because a calibration group contains a small count.</p>"
    suppress_note = (f"Counts from 1 to {S.SMALL_CELL - 1} and rates based on them are suppressed." if fmt.suppress
                     else "Small-cell suppression is OFF. Do not share this report outside the approved environment.")
    factors = html.escape(", ".join(model.get("features", [])))
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Model evaluation – {html.escape(data_name)}</title><style>
body{{margin:0;background:#f3f5f9;color:#101828;font:14.5px/1.5 "Segoe UI",system-ui,sans-serif}}
main{{max-width:1040px;margin:auto;padding:32px 24px 48px}}h1{{margin:0;font-size:1.6rem}}h2{{margin:0 0 12px;font-size:1.05rem}}
h3{{margin:18px 0 8px;font-size:.9rem;color:#344054}}.sub{{color:#667085;margin:4px 0 22px}}
.card{{background:#fff;border:1px solid #e4e7ec;border-radius:16px;padding:22px;margin-bottom:18px}}
.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin-bottom:18px}}
.kpi{{background:#fff;border:1px solid #e4e7ec;border-radius:14px;padding:14px 16px}}.kpi span{{display:block;color:#667085;font-size:.8rem}}
.kpi strong{{font-size:1.45rem}}.kpi small{{display:block;color:#98a2b3;font-size:.74rem;font-weight:500}}
.grid{{display:grid;grid-template-columns:1fr 1fr;gap:18px}}img{{max-width:100%}}
table{{width:100%;border-collapse:collapse;font-size:.88rem}}th,td{{text-align:left;padding:8px 10px;border-bottom:1px solid #f0f2f5}}
th{{color:#667085;font-weight:600;font-size:.78rem}}ul{{margin:0;padding-left:20px}}li{{margin:6px 0}}
.warn{{border-color:#fedf89;background:#fffaeb}}.foot{{color:#98a2b3;font-size:.78rem}}@media(max-width:760px){{.grid{{grid-template-columns:1fr}}}}</style></head><body><main>
<h1>Model evaluation</h1><p class="sub">Model <b>{html.escape(model.get('model_id', '?'))}</b> (trained on {html.escape(model.get('source', 'unknown'))}) ·
tested on <b>{html.escape(data_name)}</b> · {datetime.now():%b %d, %Y}<br>Factors: {factors}</p>
{f'<div class="card warn"><h2>Read first</h2><ul>{warn}</ul></div>' if warn else ''}
<div class="kpis">{kpi_html}</div><div class="card"><h2>What this means</h2><ul>{notes}</ul></div>
<div class="grid"><div class="card"><h2>Calibration</h2><p class="sub" style="margin-top:-6px">Points on the dashed line mean predicted risk matched what happened.</p>{img_html}</div>
<div class="card"><h2>Calibration groups</h2>{bins}</div></div>
<div class="card"><h2>App risk levels</h2>{bands}<h3>Prioritizing outreach</h3>{thr}</div>
<div class="card"><h2>Fairness check</h2><p class="sub" style="margin-top:-6px">Observed ÷ predicted far from 1 means the model under- or over-estimates risk for that group.</p>{sub}</div>
<p class="foot">{suppress_note} No patient-level data is included. Risk-level cut-offs (35% and 60%) are demo values.</p></main></body></html>"""


COUNT_KEYS = {"n", "events", "flagged", "true_positives"}
RATE_KEYS = {"observed", "share", "mean_predicted", "sensitivity", "ppv", "flagged_share", "o_e"}


def suppress_metrics(metrics):
    def clean(row):
        if any(isinstance(row.get(k), int) and 0 < row[k] < S.SMALL_CELL for k in COUNT_KEYS):
            return {k: (f"<{S.SMALL_CELL}" if k in COUNT_KEYS else None if k in RATE_KEYS else v) for k, v in row.items()}
        return row
    out = dict(metrics)
    if any(0 < metrics[k] < S.SMALL_CELL for k in ("rows", "readmissions")):
        out["readmission_rate"] = None
        for key in ("rows", "readmissions"):
            if 0 < metrics[key] < S.SMALL_CELL:
                out[key] = f"<{S.SMALL_CELL}"
    for key in ("calibration_bins", "bands", "thresholds"):
        out[key] = [clean(r) for r in metrics[key]]
    out["subgroups"] = {t: [clean(r) for r in rows] for t, rows in metrics["subgroups"].items()}
    return out


def jsonable(value):
    if isinstance(value, dict):
        return {k: jsonable(v) for k, v in value.items()}
    if isinstance(value, list):
        return [jsonable(v) for v in value]
    if isinstance(value, float):
        return None if math.isnan(value) else round(value, 4)
    return value


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data", required=True)
    parser.add_argument("--model", default=str(HERE.parent / "data/model.json"))
    parser.add_argument("--out", default="work/report")
    parser.add_argument("--no-suppress", action="store_true")
    args = parser.parse_args(argv)
    findings, clean_rows, _ = validate(args.data)
    if findings.errors:
        print("The data did not pass validation. Run tools/validate_extract.py for details.", file=sys.stderr)
        for e in findings.errors:
            print(" -", e, file=sys.stderr)
        return 1
    rows = [r for r in clean_rows if float(r["Age"]) >= MIN_AGE]
    if len({r[S.OUTCOME] for r in rows}) < 2:
        print("Both readmitted and not-readmitted patients are needed.", file=sys.stderr)
        return 1
    model = json.loads(Path(args.model).read_text(encoding="utf-8"))
    model.setdefault("source", "synthetic_readmissions.csv" if model.get("model_id") == "synthetic-logistic-v1" else "unknown")
    metrics = evaluate(rows, model)
    warnings = []
    if Path(args.data).name == model.get("source"):
        warnings.append("This file has the same name as the training data. If these rows were used for training, "
                        "the results are optimistic. Evaluate on a separate test file.")
    if metrics["readmissions"] < S.MIN_EVENTS:
        warnings.append(f"Only {metrics['readmissions']} readmissions. Treat these results as preliminary.")
    warnings += [w for w in findings.warnings if "standardized" in w]
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "evaluation_report.html").write_text(
        render_html(metrics, model, Path(args.data).name, Fmt(not args.no_suppress), warnings, chart(metrics, not args.no_suppress)), encoding="utf-8")
    (out / "evaluation_metrics.json").write_text(json.dumps(jsonable({
        "data": Path(args.data).name, "model_id": model.get("model_id"), "features": model.get("features"),
        "suppressed": not args.no_suppress, **(metrics if args.no_suppress else suppress_metrics(metrics))}), indent=2), encoding="utf-8")
    lo, hi = metrics["roc_auc_ci95"]
    print(f"Patients {metrics['rows']}, readmissions {metrics['readmissions']}")
    print(f"AUC {metrics['roc_auc']:.3f} (95% CI {lo:.3f}–{hi:.3f}) · O/E {metrics['observed_to_expected']:.2f} · "
          f"slope {metrics['calibration_slope']:.2f}")
    print(f"Report: {out / 'evaluation_report.html'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
