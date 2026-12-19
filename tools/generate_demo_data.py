"""Generate fictional v2 discharges using invented probabilities. No external records."""
import csv
import io
import math
import random
from pathlib import Path

OUTPUT = Path(__file__).resolve().parents[1] / "data/synthetic_readmissions.csv"


def generate():
    rng = random.Random(202612)
    stream = io.StringIO()
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(["Age", "Length_of_Stay", "Prior_Admission_12m", "Dual_Eligible",
                     "Elixhauser_Score", "SVI_Score", "Discharge_Destination",
                     "Follow_Up_Scheduled", "Readmitted_30_Days"])
    for _ in range(500):
        age = rng.randint(55, 90)
        stay = rng.randint(1, 8)
        prior, dual = int(rng.random() < .4), int(rng.random() < .35)
        conditions = rng.randint(-2, 11)
        social = round(rng.random(), 2)
        destination = rng.choice(["Home", "Home with HHA", "SNF", "Rehab Facility", "Hospice"])
        booked = int(rng.random() < .6)
        log_odds = (-3.4 + 1.35 * prior + .6 * dual + .75 * (conditions > 5)
                    + .65 * (destination == "Home") + .7 * (1 - booked)
                    + .35 * (stay < 2) + .3 * (age > 75) + .55 * (social > .5)
                    + .15 * (destination in ("SNF", "Rehab Facility")))
        outcome = int(rng.random() < 1 / (1 + math.exp(-log_odds)))
        writer.writerow([age, stay, prior, dual, conditions, social, destination, booked, outcome])
    return stream.getvalue()


if __name__ == "__main__":
    OUTPUT.write_text(generate(), encoding="utf-8", newline="\n")
    print("Generated 500 fictional discharges.")

