"""Project tests. Run with:  python run.py check  (or VS Code: Run and Debug -> 4. Run the checks)

All cases are fictional. The shipped sample must match tools/generate_demo_data.py.
"""
import base64
import itertools
import shutil
import subprocess
import csv
import json
import random
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import numpy as np  # noqa: E402

import generate_demo_data
import build  # noqa: E402
import evaluate_model  # noqa: E402
import extract_schema as S  # noqa: E402
import split_extract  # noqa: E402
import train_model  # noqa: E402
import validate_extract  # noqa: E402

SYNTHETIC = ROOT / "data/synthetic_readmissions.csv"


def fake_rows(n=400, seed=3, dementia=False):
    """Fictional rows in the template format, with a real signal so models can learn."""
    rng = random.Random(seed)
    rows = []
    for i in range(n):
        r = {
            "Study_ID": f"S{i:04d}", "Age": rng.randint(40, 95), "Length_of_Stay": rng.randint(1, 12),
            "Prior_Admission_12m": rng.random() < .4, "Dual_Eligible": rng.random() < .35,
            "Elixhauser_Score": rng.randint(0, 12), "SVI_Score": round(rng.random(), 3),
            "Discharge_Destination": rng.choice(S.DESTINATIONS), "Follow_Up_Scheduled": rng.random() < .6,
        }
        if dementia:
            r["Dementia"] = rng.random() < .4
        logit = -1.6 + 1.2 * r["Prior_Admission_12m"] + .6 * r["Dual_Eligible"] + .5 * (r["Elixhauser_Score"] > 5) \
            + .6 * (not r["Follow_Up_Scheduled"]) + (.9 * r["Dementia"] if dementia else 0)
        r["Readmitted_30_Days"] = rng.random() < 1 / (1 + np.exp(-logit))
        rows.append({k: (int(v) if isinstance(v, bool) else v) for k, v in r.items()})
    return rows


def write_rows(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.csv = self.dir / "fake.csv"
        write_rows(self.csv, fake_rows())

    def tearDown(self):
        self.tmp.cleanup()


class AppTests(Base):
    def test_build_embeds_model_code_and_new_options(self):
        html = build.build(self.dir / "demo.html").read_text(encoding="utf-8")
        model = json.loads((ROOT / "data/model.json").read_text())
        self.assertIn('id="model-data"', html)
        self.assertIn(str(model["intercept"])[:10], html)
        self.assertIn("const Workflow", html)
        for text in ("Other condition not listed", "Simulated time", "Dementia or memory problems"):
            self.assertIn(text, html)

    def test_feedback_pdf_is_embedded_and_builds_match(self):
        pdf = (ROOT / "Reviewer_Feedback_Form.pdf").read_bytes()
        self.assertTrue(pdf.startswith(b"%PDF"))
        html = build.build(self.dir / "preview.html").read_text(encoding="utf-8")
        self.assertIn("data:application/pdf;base64," + base64.b64encode(pdf).decode(), html)
        for filename in ("index.html","Open_Demo.html"):
            self.assertTrue(html == (ROOT / filename).read_text(encoding="utf-8"), "Rebuild " + filename)

    @unittest.skipUnless(shutil.which("node"), "Node.js required for parity")
    def test_browser_python_parity(self):
        inputs, rows = [], []
        for dest in S.DESTINATIONS:
            for age, stay, prior, dual, score, svi, booked in itertools.product(
                    [75,76], [1,2], [0,1], [0,1], [5,6], [.5,.51], [0,1]):
                inputs.append(dict(destination=dest, age=age, stay=stay, prior="yes" if prior else "no",
                                   coverage="dual" if dual else "medicare", comorbidity=score, svi=svi,
                                   followup="yes" if booked else "no"))
                rows.append(dict(Age=age, Length_of_Stay=stay, Prior_Admission_12m=prior, Dual_Eligible=dual,
                                 Elixhauser_Score=score, SVI_Score=svi, Discharge_Destination=dest,
                                 Follow_Up_Scheduled=booked))
        program = """const W=require('./src/workflow.js'), model=require('./data/model.json');
        const rows=JSON.parse(require('fs').readFileSync(0,'utf8'));
        console.log(JSON.stringify(rows.map(i=>W.assessment(model,i).score)));"""
        actual = json.loads(subprocess.check_output(["node","-e",program], cwd=ROOT, input=json.dumps(inputs).encode()))
        expected = 100 * evaluate_model.score(json.loads((ROOT / "data/model.json").read_text()), rows)
        self.assertEqual(len(actual),640)
        np.testing.assert_allclose(actual,expected,rtol=0,atol=1e-10)

    def test_shipped_model_matches_python_scoring(self):
        model = json.loads((ROOT / "data/model.json").read_text())
        row = {"Age": "78", "Length_of_Stay": "1", "Prior_Admission_12m": "1", "Dual_Eligible": "1", "Elixhauser_Score": "12",
               "SVI_Score": "0.7", "Discharge_Destination": "Home", "Follow_Up_Scheduled": "0", "Readmitted_30_Days": "1"}
        self.assertGreater(evaluate_model.score(model, [row])[0], 0.6)  # the app's "High risk" example

    def test_shipped_model_has_nine_factors(self):
        model = json.loads((ROOT / "data/model.json").read_text())
        self.assertEqual(model["features"], train_model.BASE_FEATURES)


class DataToolTests(Base):
    def test_small_groups_are_hidden_in_chart(self):
        self.assertIsNone(evaluate_model.chart({"calibration_bins":[{"n":42,"events":4}]}))

    def test_period_split(self):
        rows = [{"Study_ID":"a","period":"2025-Q1"},{"Study_ID":"b","period":"2025-Q2"}]
        self.assertEqual(split_extract.split_by_period(rows,"period","2025-Q2"), (rows[:1],rows[1:]))
        for bad in ["","2025-Q7","2025","bad"]:
            with self.assertRaises(ValueError):
                split_extract.split_by_period([{"period":bad}],"period","2025-Q2")
        rows[1]["Study_ID"]="a"
        with self.assertRaises(ValueError):
            split_extract.split_by_period(rows,"period","2025-Q2")

    def test_template_columns(self):
        with open(ROOT / "data/template_readmissions.csv", newline="") as handle:
            self.assertEqual(next(csv.reader(handle)), S.TEMPLATE_COLUMNS)

    def test_valid_file_passes(self):
        findings, clean, _ = validate_extract.validate(self.csv)
        self.assertEqual(findings.errors, [])
        self.assertEqual(len(clean), 400)

    def test_problems_caught_without_printing_values(self):
        rows = fake_rows(150)
        for r in rows:
            r["MRN"], r["Notes"] = "", ""
        rows[0]["MRN"] = "A99887766"
        rows[1]["Notes"] = "SSN 123-45-6789"
        rows[2]["Length_of_Stay"] = ""
        rows[3]["Discharge_Destination"] = "Mars base"
        rows[4]["Readmitted_30_Days"] = "2"
        rows[5]["SVI_Score"] = "1.7"
        rows[6]["Elixhauser_Score"] = "4.5"
        rows[7]["Discharge_Destination"] = "skilled nursing facility"
        path = self.dir / "bad.csv"
        write_rows(path, rows)
        findings, clean, _ = validate_extract.validate(path)
        text = validate_extract.render(path, findings, {})
        errors = " ".join(findings.errors)
        for expected in ("MRN", "SSN-like", "Length_of_Stay: 1 missing", "Discharge_Destination: 1 unrecognized",
                         "Readmitted_30_Days: 1 unrecognized", "SVI_Score: 1 values outside", "Elixhauser_Score: 1 values are not whole"):
            self.assertIn(expected, errors)
        for secret in ("123-45-6789", "A99887766", "Mars"):
            self.assertNotIn(secret, text)
        self.assertEqual(len(clean), 150 - 5)

    def test_dementia_column_checked(self):
        rows = fake_rows(150, dementia=True)
        rows[0]["Dementia"] = "maybe"
        rows[1]["Dementia"] = ""
        path = self.dir / "dem.csv"
        write_rows(path, rows)
        findings, clean, _ = validate_extract.validate(path)
        errors = " ".join(findings.errors)
        self.assertIn("Dementia: 1 unrecognized", errors)
        self.assertIn("Dementia: 1 missing", errors)
        self.assertEqual(len(clean), 148)

    def test_split_keeps_patients_together(self):
        rows = [{"Study_ID": f"S{i // 2}", S.OUTCOME: "1" if i % 5 == 0 else "0"} for i in range(400)]
        train, test = split_extract.split_random(rows, 0.25, 42)
        self.assertFalse({r["Study_ID"] for r in train} & {r["Study_ID"] for r in test})

    def test_train_and_evaluate_end_to_end(self):
        out = self.dir / "clean.csv"
        self.assertEqual(validate_extract.main([str(self.csv), "--clean", str(out)]), 0)
        self.assertEqual(split_extract.main([str(out), "--out-dir", str(self.dir)]), 0)
        model_path = self.dir / "model.json"
        train_model.main(["--data", str(self.dir / "train.csv"), "--out", str(model_path), "--fit-all"])
        self.assertEqual(json.loads(model_path.read_text())["features"], train_model.BASE_FEATURES)
        self.assertEqual(evaluate_model.main(["--data", str(self.dir / "test.csv"), "--model", str(model_path),
                                              "--out", str(self.dir / "report")]), 0)
        report = (self.dir / "report/evaluation_report.html").read_text(encoding="utf-8")
        self.assertIn("Model evaluation", report)
        self.assertNotIn("S0001", report)  # no patient-level data

    def test_dementia_becomes_a_factor_when_data_has_it(self):
        path = self.dir / "dem.csv"
        write_rows(path, fake_rows(600, dementia=True))
        clean = self.dir / "clean.csv"
        self.assertEqual(validate_extract.main([str(path), "--clean", str(clean)]), 0)
        self.assertEqual(split_extract.main([str(clean), "--out-dir", str(self.dir)]), 0)
        model_path = self.dir / "model.json"
        train_model.main(["--data", str(self.dir / "train.csv"), "--out", str(model_path), "--fit-all"])
        model = json.loads(model_path.read_text())
        self.assertEqual(model["features"][-1], "dementia")
        self.assertGreater(model["weights"][-1], 0)  # dementia raised risk in this fictional data
        self.assertEqual(evaluate_model.main(["--data", str(self.dir / "test.csv"), "--model", str(model_path),
                                              "--out", str(self.dir / "report")]), 0)
        self.assertIn("<h3>Dementia</h3>", (self.dir / "report/evaluation_report.html").read_text(encoding="utf-8"))

    def test_calibration_of_a_perfect_model(self):
        rng = np.random.default_rng(1)
        p = rng.uniform(0.05, 0.6, 20000)
        y = (rng.uniform(size=p.size) < p).astype(int)
        slope, intercept = evaluate_model.calibration_fit(y, p)
        self.assertAlmostEqual(slope, 1, delta=0.08)
        self.assertAlmostEqual(intercept, 0, delta=0.05)


class SyntheticDataTests(unittest.TestCase):
    def test_default_training_reproduces_shipped_model(self):
        shipped = json.loads((ROOT / "data/model.json").read_text())
        self.assertEqual(SYNTHETIC.read_text(encoding="utf-8"), generate_demo_data.generate())
        fresh = train_model.train()
        self.assertEqual(fresh["features"], shipped["features"])
        for key in ("means", "scales", "weights", "intercept"):
            np.testing.assert_allclose(fresh[key], shipped[key], atol=1e-9)
        self.assertEqual(fresh["metrics"]["roc_auc"], shipped["metrics"]["roc_auc"])


if __name__ == "__main__":
    unittest.main()
