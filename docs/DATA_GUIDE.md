# Evaluation tools

The reviewer demo uses only the included generated sample. No outside records are needed to run it. The optional command-line tools are separate from the browser demo. The checks cannot guarantee privacy or clinical validity.

Use a separate, approved environment for any future evaluation. Keep all external records, fitted models and reports out of this project and its public builds.

## Before any real data
- [ ] Manager agrees to the project and its scope.
- [ ] The organization’s privacy team approves the data request (de-identified or limited data set).
- [ ] Quality-improvement or IRB determination, as the organization requires.
- [ ] An approved place to store and analyse the extract — not a personal computer, personal OneDrive, email, chat tool, or public website.

## Columns (see `data\template_readmissions.csv`)

| Column | Format | Meaning |
|---|---|---|
| Study_ID (optional) | Text | Random study ID, not the MRN |
| Discharge_Period (optional) | e.g. `2025-Q3` | For a time-based test. Avoid exact dates. |
| Age | Number | Age at discharge; top-code over 89 to 90 |
| Length_of_Stay | Days | Admission to discharge |
| Prior_Admission_12m | 0/1 | Inpatient stay in the 12 months before this admission |
| Dual_Eligible | 0/1 | Medicare and Medicaid at discharge |
| Elixhauser_Score | Whole number | From ICD-10 codes, van Walraven weights |
| **Dementia (optional)** | 0/1 | Dementia diagnosis on the problem list or in ICD-10 codes. **If included, training adds it as a 10th factor and the app's score uses it.** |
| SVI_Score | 0–1 | CDC/ATSDR SVI for the home census tract |
| Discharge_Destination | Home, Home with HHA, SNF, Rehab Facility, Hospice | Where the patient went |
| Follow_Up_Scheduled | 0/1 | Appointment booked **before** the patient left |
| Readmitted_30_Days | 0/1 | Outcome; agree the exact definition first |

Every input must be known at discharge. Aim for at least 100 readmissions, ideally several hundred.

## Commands for a separate evaluation copy in an approved environment

Use consistent years or quarters with no missing periods. When a study ID is supplied, the time split rejects records that repeat an ID on both sides. Without IDs the tool cannot detect repeated individuals. The model training script uses row-level cross-validation, so repeated cases also require separate attention inside training folds.

```powershell
python tools\validate_extract.py ..\approved-input\extract.csv --report work\validation.md --clean work\clean.csv
python tools\split_extract.py work\clean.csv --period-column Discharge_Period --cutoff 2025-Q3
python tools\evaluate_model.py --data work\test.csv --model data\model.json --out work\report_current
python train_model.py --data work\train.csv --out work\model_real.json --fit-all
python tools\evaluate_model.py --data work\test.csv --model work\model_real.json --out work\report_real
```

The checker prints counts and line numbers only, never values. The evaluation report hides counts of 1–10 by default and adds a Dementia row to the fairness check when the column is present.
The calibration chart is withheld when the default suppression rule hides a calibration group. Keep reports in the approved environment even with these checks. Never copy an evaluation model or extract into the reviewer demo.
