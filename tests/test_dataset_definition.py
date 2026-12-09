"""
ehrQL assurance tests for the base cohort.
 
Run with:
    opensafely exec ehrql:v1 assure tests/test_dataset_definition.py
"""
 
from datetime import date
 
import sys
from pathlib import Path
 
# Make analysis/ importable when this file lives in tests/
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "analysis"))
 
from analysis.dataset_definition import dataset  # noqa: E402
 
REG = {"start_date": date(2000, 1, 1), "end_date": None, "practice_pseudo_id": 1}
# English address (E02 MSOA), added to every patient that doesn't give its own
ENGLISH_ADDRESS = {"start_date": date(2000, 1, 1), "end_date": None, "msoa_code": "E02000001"}
 
_raw_test_data = {
    # Cancer underlying cause, palliative code 100 days before death
    1: {
        "patients": [{"date_of_birth": date(1940, 1, 1), "sex": "female"}],
        "practice_registrations": [REG],
        "ons_deaths": [{"date": date(2024, 6, 1), "underlying_cause_of_death": "C349"}],
        "clinical_events": [{"date": date(2024, 2, 22), "snomedct_code": "306237005"}],
        "expected_in_population": True,
        "expected_columns": {
            "registered_at_death": True,
            "murtagh_minimal": True,
            "murtagh_intermediate": True,
            "murtagh_maximal": True,
            "underlying_murtagh_group": "cancer",
            "cod_any_cancer": True,
            "has_palliative_code": True,
            "days_first_palliative_to_death": 100,
            "age_band": "80-89",
            "financial_year_of_death": "2024/25",
            "quarter_of_death": "Q1 (Apr-Jun)",
            "died_in_england": True,
            "has_acp": False,
            "first_acp_date": None,
            "has_gsf": False,
            "latest_gsf_stage": None,
        },
    },
    # Pneumonia underlying, dementia contributory: intermediate only
    2: {
        "patients": [{"date_of_birth": date(1930, 1, 1), "sex": "male"}],
        "practice_registrations": [REG],
        "ons_deaths": [
            {
                "date": date(2025, 1, 10),
                "underlying_cause_of_death": "J189",
                "cause_of_death_01": "F03",
            }
        ],
        "expected_in_population": True,
        "expected_columns": {
            "murtagh_minimal": False,
            "murtagh_intermediate": True,
            "murtagh_maximal": True,
            "underlying_murtagh_group": "other",
            "cod_any_dementia": True,
            "has_palliative_code": False,
            "days_first_palliative_to_death": None,
            "age_band": "90+",
            "financial_year_of_death": "2024/25",
            "quarter_of_death": "Q4 (Jan-Mar)",
        },
    },
    # Injury death: excluded from maximal denominator
    3: {
        "patients": [{"date_of_birth": date(1990, 1, 1), "sex": "male"}],
        "practice_registrations": [REG],
        "ons_deaths": [{"date": date(2024, 1, 1), "underlying_cause_of_death": "X700"}],
        "expected_in_population": True,
        "expected_columns": {
            "murtagh_minimal": False,
            "murtagh_intermediate": False,
            "murtagh_maximal": False,
        },
    },
    # Hypertensive renal disease (I12) is renal, not heart disease
    4: {
        "patients": [{"date_of_birth": date(1950, 1, 1), "sex": "female"}],
        "practice_registrations": [REG],
        "ons_deaths": [{"date": date(2024, 1, 1), "underlying_cause_of_death": "I120"}],
        "expected_in_population": True,
        "expected_columns": {
            "underlying_murtagh_group": "renal_disease",
            "cod_any_heart_disease": False,
            "cod_any_renal_disease": True,
        },
    },
    # Died before the study window: not in population
    5: {
        "patients": [{"date_of_birth": date(1950, 1, 1), "sex": "female"}],
        "practice_registrations": [REG],
        "ons_deaths": [{"date": date(2023, 3, 31), "underlying_cause_of_death": "C349"}],
        "expected_in_population": False,
    },
    # Not registered at a TPP practice on date of death: in population (for
    # the attrition table) but flagged, and dropped from the analysis cohort
    6: {
        "patients": [{"date_of_birth": date(1950, 1, 1), "sex": "female"}],
        "practice_registrations": [
            {"start_date": date(2000, 1, 1), "end_date": date(2020, 1, 1)}
        ],
        "ons_deaths": [{"date": date(2024, 1, 1), "underlying_cause_of_death": "C349"}],
        "expected_in_population": True,
        "expected_columns": {
            "registered_at_death": False,
            "registered_1yr_before_death": False,
            "region": None,
            "stp": None,
        },
    },
    # Missing underlying cause: kept in maximal, flagged as missing
    7: {
        "patients": [{"date_of_birth": date(1950, 1, 1), "sex": "male"}],
        "practice_registrations": [REG],
        "ons_deaths": [{"date": date(2025, 5, 1)}],
        "expected_in_population": True,
        "expected_columns": {
            "murtagh_minimal": False,
            "murtagh_intermediate": False,
            "murtagh_maximal": True,
            "underlying_cause_missing": True,
            "underlying_murtagh_group": "other",
        },
    },
    # GSF stage 1 then prognostic indicator D, plus an ACP; a GSF code
    # recorded AFTER death must be ignored
    8: {
        "patients": [{"date_of_birth": date(1945, 1, 1), "sex": "female"}],
        "practice_registrations": [REG],
        "ons_deaths": [{"date": date(2025, 3, 1), "underlying_cause_of_death": "J449"}],
        "clinical_events": [
            {"date": date(2024, 9, 1), "snomedct_code": "518901000000101"},
            {"date": date(2025, 2, 20), "snomedct_code": "845771000000107"},
            {"date": date(2025, 3, 5), "snomedct_code": "518941000000103"},
            {"date": date(2024, 11, 1), "snomedct_code": "1095151000000107"},
        ],
        "expected_in_population": True,
        "expected_columns": {
            "has_acp": True,
            "first_acp_date": date(2024, 11, 1),
            "days_first_acp_to_death": 120,
            "has_gsf": True,
            "first_gsf_date": date(2024, 9, 1),
            "days_first_gsf_to_death": 181,
            "latest_gsf_stage": "Prognostic indicator D (red): days",
        },
    },
    # First day of the study window: FY 2023/24, Q1
    9: {
        "patients": [{"date_of_birth": date(1950, 1, 1), "sex": "female"}],
        "practice_registrations": [REG],
        "ons_deaths": [{"date": date(2023, 4, 1), "underlying_cause_of_death": "C349"}],
        "expected_in_population": True,
        "expected_columns": {
            "financial_year_of_death": "2023/24",
            "quarter_of_death": "Q1 (Apr-Jun)",
        },
    },
    # Last day of the study window: FY 2025/26, Q4
    10: {
        "patients": [{"date_of_birth": date(1950, 1, 1), "sex": "male"}],
        "practice_registrations": [REG],
        "ons_deaths": [{"date": date(2026, 3, 31), "underlying_cause_of_death": "C349"}],
        "expected_in_population": True,
        "expected_columns": {
            "financial_year_of_death": "2025/26",
            "quarter_of_death": "Q4 (Jan-Mar)",
        },
    },
    # Autumn death: Q3
    11: {
        "patients": [{"date_of_birth": date(1950, 1, 1), "sex": "male"}],
        "practice_registrations": [REG],
        "ons_deaths": [{"date": date(2023, 10, 15), "underlying_cause_of_death": "C349"}],
        "expected_in_population": True,
        "expected_columns": {
            "financial_year_of_death": "2023/24",
            "quarter_of_death": "Q3 (Oct-Dec)",
        },
    },
    # Address at death has no English MSOA (e.g. lives in Wales but registered
    # at an English practice): in population (for the attrition table) but
    # flagged, and dropped from the analysis cohort
    12: {
        "patients": [{"date_of_birth": date(1950, 1, 1), "sex": "female"}],
        "practice_registrations": [REG],
        "addresses": [
            {"start_date": date(2010, 1, 1), "end_date": None, "msoa_code": None, "has_postcode": True}
        ],
        "ons_deaths": [{"date": date(2024, 8, 1), "underlying_cause_of_death": "C349"}],
        "expected_in_population": True,
        "expected_columns": {"died_in_england": False, "registered_at_death": True},
    },
    # English address ended before death, Welsh-style (no MSOA) address at
    # death: in population but flagged, and dropped from the analysis cohort
    13: {
        "patients": [{"date_of_birth": date(1950, 1, 1), "sex": "female"}],
        "practice_registrations": [REG],
        "addresses": [
            {"start_date": date(2000, 1, 1), "end_date": date(2020, 1, 1), "msoa_code": "E02000001"},
            {"start_date": date(2020, 1, 1), "end_date": None, "msoa_code": None},
        ],
        "ons_deaths": [{"date": date(2024, 8, 1), "underlying_cause_of_death": "C349"}],
        "expected_in_population": True,
        "expected_columns": {"died_in_england": False},
    },
}
 
 
# Every table the dataset uses must be present for every patient
_TABLES = ["patients", "practice_registrations", "ons_deaths", "clinical_events", "addresses"]
test_data = {
    pid: {**{t: [] for t in _TABLES}, "addresses": [ENGLISH_ADDRESS], **record}
    for pid, record in _raw_test_data.items()
}
 