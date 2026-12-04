"""
Codelists for the palliative care identification study.

ICD-10 codelists for the Murtagh et al. (2014) method are built here in Python
rather than downloaded from OpenCodelists, because they are defined as code
*ranges* in the paper. ehrQL matches ICD-10 codes exactly (no prefix matching
on ons_deaths), so each 3-character category is expanded to:
    - the 3-character code itself            e.g. C61
    - the X-padded form used by NHS sources  e.g. C61X
    - all possible 4-character subcodes      e.g. C340 ... C349
Non-existent subcodes are harmless: they simply never match.

Reference: Murtagh FEM, Bausewein C, Verne J, et al. How many people need
palliative care? A study developing and comparing methods for population-based
estimates. Palliative Medicine 2014;28(1):49-58. doi:10.1177/0269216313489367
ICD-10 groupings as tabulated in Marie Curie (2023) "How many people need
palliative care?" Table 2.

SNOMED CT codelists (palliative care, ethnicity) are loaded from CSVs in
codelists/, which are fetched by `opensafely codelists update` from the entries
in codelists/codelists.txt.
"""

from ehrql import codelist_from_csv


# ---------------------------------------------------------------------------
# Helpers for building ICD-10 codelists from ranges
# ---------------------------------------------------------------------------


def _expand_category(cat3):
    """Expand a 3-character ICD-10 category to itself, X-padded, and .0-.9."""
    return [cat3, f"{cat3}X"] + [f"{cat3}{d}" for d in range(10)]


def icd10_range(start, end):
    """
    All codes in an inclusive 3-character range with the same letter,
    e.g. icd10_range("C00", "C97").
    """
    assert start[0] == end[0], "Ranges must not cross letters"
    letter = start[0]
    codes = []
    for n in range(int(start[1:]), int(end[1:]) + 1):
        codes.extend(_expand_category(f"{letter}{n:02d}"))
    return codes


def icd10_letters(*letters):
    """All codes beginning with the given chapter letters (e.g. "O", "P")."""
    return [code for letter in letters for code in icd10_range(f"{letter}00", f"{letter}99")]


def icd10_exact(*codes):
    """Specific 4-character codes, given with or without the dot (G12.2 -> G122)."""
    return [c.replace(".", "") for c in codes]


# ---------------------------------------------------------------------------
# Murtagh condition groups (minimal / intermediate estimates)
# ---------------------------------------------------------------------------

murtagh_groups = {
    "cancer": icd10_range("C00", "C97"),
    # Heart disease I00-I52 excluding the hypertensive renal codes I12 and I13
    "heart_disease": [
        c
        for c in icd10_range("I00", "I52")
        if not (c.startswith("I12") or c.startswith("I13"))
    ],
    "renal_disease": (
        icd10_range("I12", "I13")
        + icd10_range("N17", "N18")
        + icd10_range("N28", "N28")
    ),
    "liver_disease": icd10_range("K70", "K77"),
    "respiratory_disease": icd10_range("J40", "J47") + icd10_range("J96", "J96"),
    "neurodegenerative_disease": (
        icd10_range("G10", "G10")  # Huntington's disease
        + icd10_exact("G12.2")  # Motor neurone disease
        + icd10_range("G20", "G20")  # Parkinson's disease
        + icd10_exact("G23.1")  # Progressive supranuclear palsy
        + icd10_range("G35", "G35")  # Multiple sclerosis
        + icd10_exact("G90.3")  # Multiple system atrophy
    ),
    "dementia": (
        icd10_range("F01", "F01")
        + icd10_range("F03", "F03")
        + icd10_range("G30", "G30")
        + icd10_range("R54", "R54")  # Senility
    ),
    "stroke": icd10_range("I60", "I69"),  # cerebrovascular disease
    "hiv": icd10_range("B20", "B24"),
}

# Flat list of every Murtagh code
murtagh_all = sorted({code for codes in murtagh_groups.values() for code in codes})

# Code -> condition group, for use with .to_category()
murtagh_categories = {
    code: group for group, codes in murtagh_groups.items() for code in codes
}

# ---------------------------------------------------------------------------
# Exclusions for the Murtagh maximal estimate ("non-sudden" deaths)
#   O00-O99  pregnancy, childbirth and the puerperium
#   P00-P96  conditions originating in the perinatal period
#   S00-T98  injury, poisoning and certain other consequences of external causes
#   V01-Y98  external causes of morbidity and mortality
#   U50.9    ONS code for deaths from terrorism (external cause)
# ---------------------------------------------------------------------------

external_or_sudden_exclusions = sorted(
    set(
        icd10_letters("O", "P", "S", "T", "V", "W", "X", "Y")
        + icd10_exact("U50.9")
    )
)

# ---------------------------------------------------------------------------
# SNOMED CT codelists (from OpenCodelists, see codelists/codelists.txt)
# ---------------------------------------------------------------------------

# NHSD PALCARE_COD refset (QOF palliative care register codes)
palliative_care_codes = codelist_from_csv(
    "codelists/nhsd-primary-care-domain-refsets-palcare_cod.csv",
    column="code",
)

# Ethnicity, 6-group (1 White, 2 Mixed, 3 Asian, 4 Black, 5 Other)
ethnicity_codes = codelist_from_csv(
    "codelists/opensafely-ethnicity-snomed-0removed.csv",
    column="snomedcode",
    category_column="Grouping_6",
)

# ---------------------------------------------------------------------------
# Specific palliative care codes, defined locally (single codes / short lists)
# NB: all of these are ALSO in PALCARE_COD, so they are subsets of
# has_palliative_code in the dataset.
# ---------------------------------------------------------------------------

# Has end of life advance care plan
advance_care_plan_codes = ["1095151000000107"]

# Gold Standards Framework (GSF) supportive care stages and prognostic
# indicator stages: code -> short stage label (used with .to_category())
gsf_stages = {
    "518901000000101": "Supportive care 1: advancing disease",
    "518941000000103": "Supportive care 2: increasing decline",
    "519041000000106": "Supportive care 3C: weeks prognosis",
    "519061000000107": "Supportive care 3D: days prognosis",
    "845701000000104": "Prognostic indicator A (blue): year plus",
    "845721000000108": "Prognostic indicator B (green): months",
    "845751000000103": "Prognostic indicator C (yellow): weeks",
    "845771000000107": "Prognostic indicator D (red): days",
}
gsf_codes = list(gsf_stages)
