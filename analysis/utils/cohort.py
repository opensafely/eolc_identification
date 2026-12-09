"""
Load the cohort dataset and prepare the analysis cohort.
 
Shared by analysis/descriptives.py (stats on the cohort) and
analysis/breakdowns.py (identification metrics and their breakdowns), so that
both use the same inclusion criteria, labels and category orders.
 
    df = load_dataset()                    every ONS death in the window
    cohort = analysis_cohort(df)           filtered and labelled for analysis
 
The analysis cohort is deaths registered at a TPP practice on the date of death
who died in England (registered_at_death & died_in_england). ATTRITION_STEPS
lists those criteria, then the indicator denominator and the 12-month
registration sensitivity cohort, for the attrition table.
"""
 
from pathlib import Path
 
import pandas as pd
 
INPUT = Path("output/dataset.csv.gz")
 
BOOL_COLS = [
    "has_palliative_code",
    "has_acp",
    "has_gsf",
    "registered_at_death",
    "died_in_england",
    "registered_1yr_before_death",
    "underlying_cause_missing",
    "care_home",
]
 
# (label, flag column); applied cumulatively. The first COHORT_STEPS define the
# analysis cohort.
ATTRITION_STEPS = [
    ("All ONS deaths in study window", None),
    ("Registered at a TPP practice on date of death", "registered_at_death"),
    ("Died in England", "died_in_england"),
    ("Underlying cause is a Murtagh condition (Murtagh minimal, main denominator)", "murtagh_minimal"),
    ("Registered for 12 months before death (sensitivity)", "registered_1yr_before_death"),
]
COHORT_STEPS = 3
 
# Murtagh estimates, widest first.
ESTIMATES = {
    "murtagh_maximal": "Maximal (non-sudden deaths)",
    "murtagh_intermediate": "Intermediate (underlying or contributory)",
    "murtagh_minimal": "Minimal (underlying cause)",
}
 
# Main denominator for the analysis: breakdowns use this estimate only, and
# the other two get overall rows. Change it here to switch everywhere.
MAIN_ESTIMATE = "murtagh_minimal"
MAIN_LABEL = ESTIMATES[MAIN_ESTIMATE]
# Short description of the denominator for chart labels
MAIN_SHORT = "deaths from a Murtagh condition"
 
CONDITION_LABELS = {
    "cancer": "Cancer",
    "heart_disease": "Heart disease",
    "renal_disease": "Renal disease",
    "liver_disease": "Liver disease",
    "respiratory_disease": "Respiratory disease",
    "neurodegenerative_disease": "Neurodegenerative disease",
    "dementia": "Dementia",
    "stroke": "Stroke",
    "hiv": "HIV",
    "other": "Other / not Murtagh",
}
 
RURAL_URBAN_LABELS = {
    1: "Urban major conurbation",
    2: "Urban minor conurbation",
    3: "Urban city and town",
    4: "Urban city and town in a sparse setting",
    5: "Rural town and fringe",
    6: "Rural town and fringe in a sparse setting",
    7: "Rural village and dispersed",
    8: "Rural village and dispersed in a sparse setting",
}
 
GSF_STAGE_ORDER = [
    "Supportive care 1: advancing disease",
    "Supportive care 2: increasing decline",
    "Supportive care 3C: weeks prognosis",
    "Supportive care 3D: days prognosis",
    "Prognostic indicator A (blue): year plus",
    "Prognostic indicator B (green): months",
    "Prognostic indicator C (yellow): weeks",
    "Prognostic indicator D (red): days",
]
 
# Stratifiers, with a fixed category order so tables and charts are stable.
# None means sorted order (chronological for the time labels).
STRATIFIERS = {
    "age_band": ("Age band", ["0", "1-17", "18-39", "40-59", "60-69", "70-79", "80-89", "90+", "missing"]),
    "sex": ("Sex", ["female", "male", "intersex", "unknown"]),
    "ethnicity": (
        "Ethnicity",
        [
            "White",
            "Mixed",
            "Asian or Asian British",
            "Black or Black British",
            "Chinese or Other Ethnic Groups",
            "Unknown",
        ],
    ),
    "imd_quintile": (
        "IMD quintile",
        ["1 (most deprived)", "2", "3", "4", "5 (least deprived)", "unknown"],
    ),
    "region": ("Region", None),
    "stp": ("ICB", None),
    "rural_urban": ("Rural/urban", list(RURAL_URBAN_LABELS.values())),
    "care_home": ("Care home at death", ["Care home", "Not care home"]),
    "place_of_death": ("Place of death", None),
    "underlying_murtagh_group": ("Underlying cause group", list(CONDITION_LABELS.values())),
    "financial_year_of_death": ("Financial year of death", None),
    "financial_quarter_of_death": ("Financial quarter of death", None),
}
 
 
# Columns the analysis needs that were added to dataset_definition.py after
# the first version; listed so an out-of-date dataset fails with a clear message.
REQUIRED_COLUMNS = BOOL_COLS + ["financial_year_of_death", "quarter_of_death", "stp"]
 
 
def load_dataset(path=INPUT):
    """Every row of the dataset (all ONS deaths in the window), with booleans parsed."""
    df = pd.read_csv(path)
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise SystemExit(
            f"{path} is missing columns: {', '.join(missing)}.\n"
            "It was probably made by an older analysis/dataset_definition.py. "
            "Update that file, then rerun generate_dataset."
        )
    bool_cols = [c for c in df.columns if c.startswith(("murtagh_", "cod_any_"))] + BOOL_COLS
    for col in bool_cols:
        df[col] = df[col].map({"T": True, "F": False, True: True, False: False}).fillna(False).astype(bool)
    return df
 
 
def cohort_mask(df):
    """True for rows meeting the analysis cohort criteria."""
    mask = pd.Series(True, index=df.index)
    for _, col in ATTRITION_STEPS[1:COHORT_STEPS]:
        mask &= df[col]
    return mask
 
 
def analysis_cohort(df):
    """The analysis cohort, with display labels and Missing categories filled."""
    df = df[cohort_mask(df)].copy()
    df["rural_urban"] = df["rural_urban"].map(RURAL_URBAN_LABELS)
    df["underlying_murtagh_group"] = df["underlying_murtagh_group"].map(CONDITION_LABELS)
    df["care_home"] = df["care_home"].map({True: "Care home", False: "Not care home"})
    # Financial quarter as one label, e.g. "2023/24 Q1". Sorting these strings
    # is chronological because Q4 (Jan-Mar) is the last quarter of its year.
    df["financial_quarter_of_death"] = df["financial_year_of_death"] + " " + df["quarter_of_death"].str[:2]
    for col in STRATIFIERS:
        df[col] = df[col].fillna("Missing").astype(str)
    return df
 
 
def ordered_categories(df, col, order=None):
    """Categories of col present in df: those in order first, then the rest sorted."""
    present = df[col].unique().tolist()
    if order is None:
        return sorted(present)
    return [c for c in order if c in present] + sorted(set(present) - set(order))
 