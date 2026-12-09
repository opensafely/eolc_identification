"""
Base cohort: deaths in the study window, with Murtagh (2014) palliative care
need classification.
 
One row per patient who has a registered death in ONS data between
STUDY_START and STUDY_END. Two inclusion criteria are kept as columns, not
population filters, so the analysis can report attrition at each step:
    - registered_at_death: registered at a TPP practice on date of death
    - died_in_england: address at death maps to an English MSOA (ONS deaths
      cover England and Wales; the analysis plan restricts to England)
Analyses filter to registered_at_death & died_in_england.
 
Murtagh estimates (Murtagh et al., Palliative Medicine 2014):
    murtagh_minimal       Underlying cause of death is a Murtagh condition
    murtagh_intermediate  A Murtagh condition is the underlying OR any
                          contributory cause on the death certificate
    murtagh_maximal       All deaths except pregnancy/childbirth, perinatal,
                          injury/poisoning and external causes. This is the
                          denominator for the identification indicator.
 
Run locally against dummy data with:
    opensafely exec ehrql:v1 generate-dataset analysis/dataset_definition.py \
        --output output/dataset.csv.gz
"""
 
# ---------------------------------------------------------------------------
# OUTPUT: one row per patient. Columns in output order:
#
# column                            type     description
# --------------------------------  -------  ---------------------------------------------
# patient_id                        int      OpenSAFELY pseudonymised patient ID
#
# -- Death (ONS) --
# date_of_death                     date     ONS registered date of death
# underlying_cause_of_death         ICD-10   Underlying cause, e.g. "C349"
# place_of_death                    str      ONS place of death
# financial_year_of_death           str      April-March financial year, e.g. "2023/24"
# quarter_of_death                  str      Financial quarter: Q1 (Apr-Jun) | Q2 (Jul-Sep) |
#                                            Q3 (Oct-Dec) | Q4 (Jan-Mar)
#
# -- Registration --
# registered_at_death               bool     Registered at a TPP practice on date of death
#                                            (main analysis cohort; filter on this)
# registered_1yr_before_death       bool     Continuously registered for 1 year before death
# region                            str      Practice NUTS1 region
# stp                               str      Practice STP/ICB code
#                                            (registration columns blank if not registered)
# died_in_england                   bool     Address at death maps to an English MSOA
#                                            (analysis cohort; filter on this)
#
# -- Murtagh classification --
# murtagh_minimal                   bool     Underlying cause is a Murtagh condition
# murtagh_intermediate              bool     Murtagh condition as underlying OR contributory cause
# murtagh_maximal                   bool     Not obstetric/perinatal/injury/external (denominator)
# underlying_cause_missing          bool     No underlying cause recorded
# underlying_murtagh_group          str      cancer | heart_disease | renal_disease |
#                                            liver_disease | respiratory_disease |
#                                            neurodegenerative_disease | dementia |
#                                            stroke | hiv | other
#
# -- Condition mentioned anywhere on death certificate --
# cod_any_<group>                   bool     One column per Murtagh group above (not other)
#
# -- Palliative care identification (GP record, PALCARE_COD) --
# has_palliative_code               bool     Any PALCARE_COD code on/before death
# first_palliative_date             date     Earliest palliative care code (blank if none)
# last_palliative_date              date     Most recent palliative care code (blank if none)
# first_palliative_code             SNOMED   Code of earliest palliative care event
# days_first_palliative_to_death    int      Days from first code to death (blank if none)
#
# -- End of life advance care plan (1095151000000107; subset of PALCARE_COD) --
# has_acp                           bool     ACP code on/before death
# first_acp_date                    date     Earliest ACP code (blank if none)
# days_first_acp_to_death           int      Days from first ACP code to death (blank if none)
#
# -- Gold Standards Framework (8 stage codes; subset of PALCARE_COD) --
# has_gsf                           bool     Any GSF stage code on/before death
# first_gsf_date                    date     Earliest GSF code (blank if none)
# days_first_gsf_to_death           int      Days from first GSF code to death (blank if none)
# latest_gsf_stage                  str      Most recent GSF stage before death (blank if none)
#
# -- Demographics (at date of death) --
# age_at_death                      int      Age in years
# age_band                          str      0 | 1-17 | 18-39 | 40-59 | 60-69 | 70-79 |
#                                            80-89 | 90+ | missing
# sex                               str      female | male | intersex | unknown
# ethnicity                         str      White | Mixed | Asian or Asian British |
#                                            Black or Black British |
#                                            Chinese or Other Ethnic Groups | Unknown
# imd_quintile                      str      1 (most deprived) ... 5 (least deprived) | unknown
# rural_urban                       int      Rural-urban classification (1-8)
# care_home                         bool     Address possibly matched to a care home
#
# In the CSV, booleans are T/F and nulls are blank.
# ---------------------------------------------------------------------------
 
from datetime import date
 
from ehrql import case, create_dataset, when, years
from ehrql.tables.tpp import (
    addresses,
    clinical_events,
    ons_deaths,
    patients,
    practice_registrations,
)
 
from codelists.codelists import (
    advance_care_plan_codes,
    ethnicity_codes,
    external_or_sudden_exclusions,
    gsf_codes,
    gsf_stages,
    murtagh_all,
    murtagh_categories,
    murtagh_groups,
    palliative_care_codes,
)
 
# ---------------------------------------------------------------------------
# Study parameters
# ---------------------------------------------------------------------------
 
STUDY_START = "2023-04-01"
STUDY_END = "2026-03-31"
 
dataset = create_dataset()
dataset.configure_dummy_data(population_size=2000)
 
# ---------------------------------------------------------------------------
# Death
# ---------------------------------------------------------------------------
 
date_of_death = ons_deaths.date
underlying_cause = ons_deaths.underlying_cause_of_death
 
died_in_window = date_of_death.is_on_or_between(STUDY_START, STUDY_END)
 
dataset.date_of_death = date_of_death
dataset.underlying_cause_of_death = underlying_cause
dataset.place_of_death = ons_deaths.place
 
# Financial year (1 April to 31 March) and financial quarter of death.
# The year labels are generated from the study window, so extending STUDY_END
# into 2026/27 adds the new year automatically.
death_month = date_of_death.month
fy_start_year = case(
    when(death_month >= 4).then(date_of_death.year),
    otherwise=date_of_death.year - 1,
)
 
 
def _fy_start(d):
    d = date.fromisoformat(d)
    return d.year if d.month >= 4 else d.year - 1
 
 
dataset.financial_year_of_death = case(
    *[
        when(fy_start_year == y).then(f"{y}/{str(y + 1)[-2:]}")
        for y in range(_fy_start(STUDY_START), _fy_start(STUDY_END) + 1)
    ]
)
dataset.quarter_of_death = case(
    when(death_month <= 3).then("Q4 (Jan-Mar)"),
    when(death_month <= 6).then("Q1 (Apr-Jun)"),
    when(death_month <= 9).then("Q2 (Jul-Sep)"),
    when(death_month <= 12).then("Q3 (Oct-Dec)"),
)
 
# ---------------------------------------------------------------------------
# Registration
# ---------------------------------------------------------------------------
 
registration_at_death = practice_registrations.for_patient_on(date_of_death)
registered_at_death = practice_registrations.exists_for_patient_on(date_of_death)
dataset.registered_at_death = registered_at_death
 
# Continuously registered for the year before death: useful as a sensitivity
# analysis, since people new to a practice have less chance of being coded.
dataset.registered_1yr_before_death = practice_registrations.spanning(
    date_of_death - years(1), date_of_death
).exists_for_patient()
 
dataset.region = registration_at_death.practice_nuts1_region_name
dataset.stp = registration_at_death.practice_stp
 
# ---------------------------------------------------------------------------
# England only
# ONS deaths cover England and Wales. OpenSAFELY-TPP practices are all in
# England, but people living in Wales can be registered with an English
# practice near the border. In the TPP addresses table msoa_code only ever
# holds English MSOAs (E02...), so it is null for an address outside England
# AND for a missing or unmappable address; the two cannot be told apart.
# We count a death as in England only when the address at death has an MSOA.
# ---------------------------------------------------------------------------
 
address_at_death = addresses.for_patient_on(date_of_death)
died_in_england = address_at_death.msoa_code.is_not_null()
dataset.died_in_england = died_in_england
 
# ---------------------------------------------------------------------------
# Population
# ---------------------------------------------------------------------------
 
# All deaths in the window. Registration at death and England are kept as
# columns so the attrition table can show how many deaths each removes; the
# analysis cohort is registered_at_death & died_in_england.
dataset.define_population(died_in_window)
 
# ---------------------------------------------------------------------------
# Murtagh classification
# ---------------------------------------------------------------------------
 
# Minimal: underlying cause is a Murtagh condition
dataset.murtagh_minimal = underlying_cause.is_in(murtagh_all).when_null_then(False)
 
# Intermediate: Murtagh condition in underlying or any of the 15 contributory
# cause fields (cause_of_death_is_in checks all 16 fields).
# Empty cause fields make the result null rather than False, hence
# .when_null_then(False) here and in the flags below.
dataset.murtagh_intermediate = ons_deaths.cause_of_death_is_in(
    murtagh_all
).when_null_then(False)
 
# Maximal: exclude obstetric, perinatal, injury/poisoning and external causes.
# Deaths with a missing underlying cause are kept in and flagged separately so
# they can be dropped in a sensitivity analysis.
dataset.murtagh_maximal = (
    ~underlying_cause.is_in(external_or_sudden_exclusions)
).when_null_then(True)
dataset.underlying_cause_missing = underlying_cause.is_null()
 
# Murtagh condition group of the underlying cause ("other" if not Murtagh)
dataset.underlying_murtagh_group = underlying_cause.to_category(
    murtagh_categories, default="other"
)
 
# One flag per Murtagh group: mentioned anywhere on the death certificate.
# Lets you describe conditions (and multimorbidity) in people without a code.
for group, codes in murtagh_groups.items():
    setattr(
        dataset,
        f"cod_any_{group}",
        ons_deaths.cause_of_death_is_in(codes).when_null_then(False),
    )
 
# ---------------------------------------------------------------------------
# Palliative care identification in the GP record (numerator)
# ---------------------------------------------------------------------------
 
palliative_events = clinical_events.where(
    clinical_events.snomedct_code.is_in(palliative_care_codes)
).where(clinical_events.date.is_on_or_before(date_of_death))
 
first_palliative = palliative_events.sort_by(clinical_events.date).first_for_patient()
last_palliative = palliative_events.sort_by(clinical_events.date).last_for_patient()
 
dataset.has_palliative_code = palliative_events.exists_for_patient()
dataset.first_palliative_date = first_palliative.date
dataset.last_palliative_date = last_palliative.date
dataset.first_palliative_code = first_palliative.snomedct_code
 
# Days between first palliative care code and death (null if never coded).
# Bin this at analysis stage once the "early identification" cut-off is agreed.
dataset.days_first_palliative_to_death = (date_of_death - first_palliative.date).days
 
# ---------------------------------------------------------------------------
# End of life advance care plan (ACP) and Gold Standards Framework (GSF)
# Both are subsets of PALCARE_COD, so has_palliative_code is True for anyone
# with either. ehrQL columns hold one type, so "date or False" is stored as
# a boolean flag plus a date that is blank (null) when there is no code.
# ---------------------------------------------------------------------------
 
acp_events = clinical_events.where(
    clinical_events.snomedct_code.is_in(advance_care_plan_codes)
).where(clinical_events.date.is_on_or_before(date_of_death))
first_acp = acp_events.sort_by(clinical_events.date).first_for_patient()
 
dataset.has_acp = acp_events.exists_for_patient()
dataset.first_acp_date = first_acp.date
dataset.days_first_acp_to_death = (date_of_death - first_acp.date).days
 
gsf_events = clinical_events.where(
    clinical_events.snomedct_code.is_in(gsf_codes)
).where(clinical_events.date.is_on_or_before(date_of_death))
first_gsf = gsf_events.sort_by(clinical_events.date).first_for_patient()
last_gsf = gsf_events.sort_by(clinical_events.date).last_for_patient()
 
dataset.has_gsf = gsf_events.exists_for_patient()
dataset.first_gsf_date = first_gsf.date
dataset.days_first_gsf_to_death = (date_of_death - first_gsf.date).days
# Most recent GSF stage recorded before death
dataset.latest_gsf_stage = last_gsf.snomedct_code.to_category(gsf_stages)
 
# ---------------------------------------------------------------------------
# Demographics (at date of death)
# ---------------------------------------------------------------------------
 
age = patients.age_on(date_of_death)
dataset.age_at_death = age
dataset.age_band = case(
    when(age < 1).then("0"),
    when(age < 18).then("1-17"),
    when(age < 40).then("18-39"),
    when(age < 60).then("40-59"),
    when(age < 70).then("60-69"),
    when(age < 80).then("70-79"),
    when(age < 90).then("80-89"),
    when(age >= 90).then("90+"),
    otherwise="missing",
)
 
dataset.sex = patients.sex
 
# Ethnicity: most recent coded ethnicity on or before death
ethnicity_group = (
    clinical_events.where(clinical_events.snomedct_code.is_in(ethnicity_codes))
    .where(clinical_events.date.is_on_or_before(date_of_death))
    .sort_by(clinical_events.date)
    .last_for_patient()
    .snomedct_code.to_category(ethnicity_codes)
)
dataset.ethnicity = case(
    when(ethnicity_group == "1").then("White"),
    when(ethnicity_group == "2").then("Mixed"),
    when(ethnicity_group == "3").then("Asian or Asian British"),
    when(ethnicity_group == "4").then("Black or Black British"),
    when(ethnicity_group == "5").then("Chinese or Other Ethnic Groups"),
    otherwise="Unknown",
)
 
# Address-based measures at date of death (address_at_death defined above)
dataset.imd_quintile = address_at_death.imd_quintile
dataset.rural_urban = address_at_death.rural_urban_classification
dataset.care_home = address_at_death.care_home_is_potential_match
 