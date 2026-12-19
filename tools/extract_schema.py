"""Column rules for a readmission extract. Shared by the validate, split and evaluate tools."""
import re

OUTCOME = "Readmitted_30_Days"
REQUIRED = [
    "Age", "Length_of_Stay", "Prior_Admission_12m", "Dual_Eligible", "Elixhauser_Score",
    "SVI_Score", "Discharge_Destination", "Follow_Up_Scheduled", OUTCOME,
]
# Optional. If Dementia is present it must be 0/1 on every row, and training adds it as a factor.
OPTIONAL = ["Study_ID", "Discharge_Period", "Dementia"]
OPTIONAL_BINARY = ["Dementia"]
TEMPLATE_COLUMNS = [
    "Study_ID", "Discharge_Period", "Age", "Length_of_Stay", "Prior_Admission_12m", "Dual_Eligible",
    "Elixhauser_Score", "Dementia", "SVI_Score", "Discharge_Destination", "Follow_Up_Scheduled", OUTCOME,
]
BINARY = ["Prior_Admission_12m", "Dual_Eligible", "Follow_Up_Scheduled", OUTCOME]
NUMERIC = {  # column: (minimum, maximum, must_be_whole_number)
    "Age": (0, 120, False),
    "Length_of_Stay": (0, 365, False),
    "Elixhauser_Score": (-19, 89, True),
    "SVI_Score": (0, 1, False),
}
DESTINATIONS = ["Home", "Home with HHA", "SNF", "Rehab Facility", "Hospice"]
DESTINATION_SYNONYMS = {
    "home": "Home", "home/self care": "Home", "home self care": "Home",
    "home with hha": "Home with HHA", "home health": "Home with HHA", "home with home health": "Home with HHA", "hha": "Home with HHA",
    "snf": "SNF", "skilled nursing": "SNF", "skilled nursing facility": "SNF",
    "rehab": "Rehab Facility", "rehab facility": "Rehab Facility", "inpatient rehab": "Rehab Facility", "irf": "Rehab Facility",
    "hospice": "Hospice", "home hospice": "Hospice",
}
BINARY_SYNONYMS = {"1": "1", "0": "0", "1.0": "1", "0.0": "0", "yes": "1", "no": "0", "y": "1", "n": "0", "true": "1", "false": "0"}
MIN_MODEL_AGE = 18
SAFE_HARBOR_MAX_AGE = 89
SMALL_CELL = 11
MIN_EVENTS = 100
IDENTIFIER_TOKENS = {
    "name", "firstname", "lastname", "fname", "lname", "mrn", "medicalrecord", "ssn", "social", "dob",
    "birth", "birthdate", "dateofbirth", "address", "street", "zip", "zipcode", "postal", "phone", "email",
    "fax", "account", "acct", "member", "memberid", "subscriber", "medicaidid", "medicareid", "mbi", "hicn",
    "license", "ip", "url", "photo", "device", "serial", "vin",
}
ID_LIKE_TOKENS = {"id", "patientid", "patient", "encounter", "encounterid", "visit", "visitid", "csn", "fin"}
PHI_PATTERNS = {
    "SSN-like number": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    "email address": re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"),
    "phone number": re.compile(r"(?<!\d)\(?\d{3}\)?[-. ]\d{3}[-. ]\d{4}(?!\d)"),
    "full date": re.compile(r"\b(\d{1,2}/\d{1,2}/\d{2,4}|\d{4}-\d{2}-\d{2})\b"),
}


def name_tokens(column):
    parts = [p for p in re.split(r"[^a-z0-9]+", column.strip().lower()) if p]
    return set(parts) | {"".join(parts)}


def classify_column(column):
    """Return 'required', 'optional', 'identifier', 'id-like' or 'extra'."""
    if column in REQUIRED:
        return "required"
    if column in OPTIONAL:
        return "optional"
    tokens = name_tokens(column)
    if tokens & IDENTIFIER_TOKENS:
        return "identifier"
    if tokens & ID_LIKE_TOKENS:
        return "id-like"
    return "extra"
