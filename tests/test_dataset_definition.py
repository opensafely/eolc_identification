"""
ehrQL assurance tests for the base cohort.

Run with:
    opensafely exec ehrql:v1 assure tests/test_dataset_definition.py
"""

from datetime import date

import sys
from pathlib import Path

from analysis.dataset_definition import dataset

REG = {"start_date": date(2000, 1, 1), "end_date": None, "practice_pseudo_id": 1}

_raw_test_data = {
    # Cancer underlying cause, palliative code 100 days before death
    1: {
        "patients": [{"date_of_birth": date(1940, 1, 1), "sex": "female"}],
        "practice_registrations": [REG],
        "ons_deaths": [{"date": date(2024, 6, 1), "underlying_cause_of_death": "C349"}],
        "clinical_events": [{"date": date(2024, 2, 22), "snomedct_code": "306237005"}],
        "expected_in_population": True,
        "expected_columns": {
            "murtagh_minimal": True,
            "murtagh_intermediate": True,
            "murtagh_maximal": True,
            "underlying_murtagh_group": "cancer",
            "cod_any_cancer": True,
            "has_palliative_code": True,
            "days_first_palliative_to_death": 100,
            "age_band": "80-89",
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
    # Not registered at a TPP practice on date of death: not in population
    6: {
        "patients": [{"date_of_birth": date(1950, 1, 1), "sex": "female"}],
        "practice_registrations": [
            {"start_date": date(2000, 1, 1), "end_date": date(2020, 1, 1)}
        ],
        "ons_deaths": [{"date": date(2024, 1, 1), "underlying_cause_of_death": "C349"}],
        "expected_in_population": False,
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
}


# Every table the dataset uses must be present for every patient
_TABLES = ["patients", "practice_registrations", "ons_deaths", "clinical_events", "addresses"]
test_data = {
    pid: {**{t: [] for t in _TABLES}, **record}
    for pid, record in _raw_test_data.items()
}
