# Discharge Follow-up

**Reviewer demo v0.6.0** by Prince-Peter Yalley

A care coordinator has reached a patient after discharge. Has the receiving team confirmed the referral? This prototype lets reviewers follow both tasks from discharge through the 30-day outcome. It is designed for feedback from clinicians, care coordinators, and teams supporting older adults with complex needs, including PACE-style programs.

> **For demonstration only.** Use fictional cases throughout. Never enter patient information. The risk estimates, deadlines and suggested actions are illustrative and have no clinical validation.

## Try it in a browser

[**Launch the interactive demo**](https://pkyalley.github.io/discharge-followup/)

Open [Open_Demo.html](Open_Demo.html) from the downloaded folder in a modern browser. A single copy of the HTML file works offline and contains the blank PDF. You do not need an account, Python, or a server.

[Walkthrough for reviewers](TESTER_GUIDE.md) · [Fillable feedback form](Reviewer_Feedback_Form.pdf)

Allow about five minutes to try the workflow and another five minutes for feedback.

1. Choose **Quick guide → Load high-risk example**. On a small screen, tap **View** beside the risk level. Read the main reasons and suggested actions.
2. Leave **Start a referral checklist** checked. Choose **Add to follow-up list** and note the new case ID. The first case you add after reset is **CT-104**.
3. Press **+1 day**. The contact target says **Due now**. Assign a coordinator and log **Not reached**. Press **+1 day** again to see the overdue status, then log **Reached**.
4. Check the same case ID. The call is complete, but the referral is still open. Review the destination, referral owner and due date. Mark the six simulated steps in order, ending with receipt and closure.
5. Press **+30 days**. Find **30-day outcome** for the same ID and choose a fictional result. Open **Model & results** to compare first attempts with successful contact.

For a shorter review, open **Follow-up list → Open referrals → CT-103**. This example has already been reached and its referral is awaiting confirmation. The team can close the referral after confirming receipt and arranging follow-up.

## Give feedback

Choose **Feedback form (PDF)** at the top of the demo. Download the file before typing, select N/A for features you did not assess and describe any missing steps or confusing results. Your comments can be critical. A specific example helps me decide what to change.

Save a copy and reopen it to check your answers. Return it privately to the person who invited you. You can type your name, use the optional certificate field in a compatible PDF reader, or print and sign. The form asks separately for your organization and specialty. Quotation is optional. Leaving the permission choice blank keeps the comments for product improvement only.

The app does not submit forms, send messages, place referrals or upload documents. Keep completed reviews and session exports private.

## What the workflow records

| Feature | How it works |
| --- | --- |
| Discharge assessment | Eight questions produce nine binary model inputs. The destination supplies two indicators. A coded comorbidity or vulnerability score can replace the corresponding plain-language answer. |
| Outreach | Each attempt records the coordinator, method, time and optional fictional note. A failed attempt leaves the case open. Successful contact keeps the same case in view. |
| Referrals | Each case can have one referral. Its owner, receiving service, deadline and checklist are separate from outreach. The owner initially follows the first coordinator assignment if still blank. |
| Referral history | Each check records who completed it and when. To correct a step, undo later checks in reverse order. The destination and deadline can be changed before the first check. |
| Outcomes | Recording a 30-day outcome becomes available 30 simulated days after discharge. The session summary uses only recorded outcomes for comparisons. |
| Simulated clock | Time advances in whole days. A target is due at the exact deadline. An unreached case becomes overdue after the deadline, including cases with failed attempts. |
| Session files | Refreshing or closing the tab loses changes. Export saves a local JSON file containing cases, notes and referral steps. Import replaces the current session and recalculates risk using the current model. |

**First attempt on time** counts cases with any outreach by the deadline. **Reached on time** counts only successful contact by then. Both use all cases whose target time has arrived. An empty denominator displays a dash. **Open referrals** counts unfinished referrals regardless of contact status.

## Model and limitations

The supplied [generator](tools/generate_demo_data.py) produces 500 fictional discharges from a fixed random seed and invented outcome probabilities. Version 0.6.0 uses this new sample and a newly fitted model. Comparing its metrics with earlier versions cannot tell you whether performance improved.

The logistic regression uses prior admission, dual eligibility, comorbidity score above 5, home discharge without home health, no follow-up appointment, stay under two days, age over 75, vulnerability score above 0.5, and discharge to skilled nursing or rehabilitation. A plain-language social concerns answer is an unvalidated substitute for the vulnerability score. The dementia flag adds prompts about caregiver availability and permission. It has no effect on this version's score.

| Demo band | Model output | Suggested outreach |
| --- | --- | --- |
| Low | Below 35% | 72 hours |
| Moderate | 35% to below 60% | 48 hours |
| High | 60% or above | 24 hours |

You can override the outreach target before adding the case. The separate referral deadline defaults to two days from referral creation. These are simulation settings.

The [model file](data/model.json) records 400 training and 100 holdout rows, including 24 holdout events. Holdout ROC AUC was **0.8089**. Five-fold cross-validation across the sample yielded **0.7597 ± 0.0387** (mean and standard deviation). These figures describe the generated sample only. Real-world accuracy, calibration, fairness and impact on readmissions remain unknown. Displayed reasons are model associations. Simulated outcomes reflect reviewer choices.

## Build and test

The two HTML files are identical standalone builds. Edit the files in `src/`, the model or the blank PDF, then rebuild. For development use Python 3.12 and Node.js 20 or newer. The supplied weights were fitted with scikit-learn 1.6.1.

```powershell
python -m pip install -r requirements.txt
python build.py
python run.py check
```

The combined check runs Python tests followed by JavaScript tests. It verifies the embedded PDF, score agreement across 640 combinations, exact deadline handling, referral transitions and model reproducibility. [VS Code instructions](VSCODE_GUIDE.md) are available separately.

To recreate the sample and model locally, run these commands in order. They replace the demonstration CSV, model and HTML builds.

```powershell
python tools/generate_demo_data.py
python train_model.py
python build.py
python run.py check
```

Use `python run.py` to rebuild and open the app, or `python run.py serve` for a local browser preview. The [change log](UPDATE_GUIDE.md) describes the reviewer release. The [data guide](docs/DATA_GUIDE.md) covers optional evaluation tools and their limits. Keep any separate evaluation work outside the reviewer package.
