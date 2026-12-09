"""
Palliative care identification metrics, and their breakdowns for the analysis.
Who is in the cohort, and how it was built, is in analysis/descriptives.py.
 
Input:  output/dataset.csv.gz (from analysis/dataset_definition.py)
 
    python analysis/breakdowns.py            -> output/breakdowns/      (for release)
    python analysis/breakdowns.py --no-sdc   -> output/breakdowns_raw/  (never release)
See analysis/utils/output.py for the disclosure control modes.
 
Identification metrics (all recorded on or before death):
    has_palliative_code  Any PALCARE_COD code
    has_gsf              Gold Standards Framework stage code
    has_acp              End of life advance care plan
GSF and ACP codes are both IN PALCARE_COD, so they are subsets of
has_palliative_code. Table 5 breaks the coded group down by them.
Early identification: first palliative care code at least
EARLY_THRESHOLD_DAYS (180, about 6 months) before death.
 
Outputs are kept minimal for release (OpenSAFELY: long format, one statistic
per column, under 5,000 rows, underlying data for every figure). Breakdowns
use the main denominator, Murtagh minimal (underlying cause of death is a
Murtagh condition; MAIN_ESTIMATE in utils/cohort.py); the other two Murtagh
estimates get overall rows only in table 2. See
docs/output_descriptions.md for what each output contains.
 
Tables
    table2_identification_by_group.csv    % with each metric: overall for each
                                          Murtagh estimate, and by characteristic
                                          (main denominator)
    table3_timing_of_identification.csv   Time from first code to death, per metric
    table4_conditions_by_identification.csv
                                          Death-certificate conditions among
                                          people with vs without a palliative code
    table5_code_overlap.csv               PALCARE / GSF / ACP combinations
    table6_latest_gsf_stage.csv           Most recent GSF stage before death
    table8_inequalities_within_strata.csv % identified and % identified early,
                                          by sex, ethnicity and IMD, within age
                                          band and within underlying cause group
    table9_sensitivity.csv                % identified and % identified early,
                                          overall and by age, sex, ethnicity
                                          and IMD, for people registered 12
                                          months before death and for deaths
                                          with a recorded underlying cause
    table10_hospice_plausibility.csv      % with each metric among hospice deaths
Figures
    fig2_identification_<characteristic>.png   (one per characteristic, not ICB)
    fig3_timing_of_identification.png
    fig4_conditions_by_identification.png
    fig5_code_overlap.png
    fig6_latest_gsf_stage.png
    fig7_identification_by_quarter.png    % with each metric by financial
                                          quarter of death (from table 2)
 
Time breakdowns (financial year April-March, and financial quarter) are rows
of table 2 like the other characteristics. Quarterly counts are small, so
expect more redaction there under disclosure control.
"""
 
import matplotlib.pyplot as plt
import pandas as pd
 
from utils.cohort import (
    CONDITION_LABELS,
    ESTIMATES,
    GSF_STAGE_ORDER,
    MAIN_ESTIMATE,
    MAIN_LABEL,
    MAIN_SHORT,
    STRATIFIERS,
    analysis_cohort,
    load_dataset,
    ordered_categories,
)
from utils.output import (
    BLUE,
    GRID,
    METRIC_COLORS,
    ORANGE,
    TEXT,
    Output,
    grouped_hbar,
    single_hbar,
)
 
out = Output("breakdowns")
df = analysis_cohort(load_dataset())
proportion = out.proportion
 
# ---------------------------------------------------------------------------
# Metrics
# ---------------------------------------------------------------------------
 
# Identification metrics: flag column -> (label, days-to-death column)
METRICS = {
    "has_palliative_code": ("Any palliative care code", "days_first_palliative_to_death"),
    "has_gsf": ("Gold Standards Framework code", "days_first_gsf_to_death"),
    "has_acp": ("End of life advance care plan", "days_first_acp_to_death"),
}
 
# Early identification (the plan's second measure): first palliative care
# code at least this many days before death. 180 days, about 6 months, as
# proposed in the analysis plan.
EARLY_THRESHOLD_DAYS = 180
df["early_palliative_code"] = df["days_first_palliative_to_death"] >= EARLY_THRESHOLD_DAYS
EARLY_LABEL = f"Palliative care code {EARLY_THRESHOLD_DAYS}+ days before death"
 
# Metrics reported as proportions of deaths in tables 2 and 10
ALL_METRICS = {
    **{metric: label for metric, (label, _) in METRICS.items()},
    "early_palliative_code": EARLY_LABEL,
}
# The plan's two headline measures, used for the larger tables 8 and 9
PRIMARY_METRICS = {
    "has_palliative_code": METRICS["has_palliative_code"][0],
    "early_palliative_code": EARLY_LABEL,
}
 
# Breakdowns use the indicator denominator only
MAIN = {MAIN_ESTIMATE: MAIN_LABEL}
 
 
def metric_rows(sub, var, cats, metrics=None, **labels):
    """One row per category x metric: deaths, n with metric, %."""
    rows = []
    for metric, metric_label in (metrics or ALL_METRICS).items():
        grouped = sub.groupby(var)[metric].agg(["size", "sum"]).reindex(cats, fill_value=0)
        n, d, pct = proportion(grouped["sum"], grouped["size"])
        for category, n_i, d_i, p_i in zip(grouped.index, n, d, pct):
            rows.append(
                {
                    **labels,
                    "category": category,
                    "metric": metric_label,
                    "deaths": d_i,
                    "n_with_code": n_i,
                    "pct_with_code": p_i,
                }
            )
    return rows
 
 
# ---------------------------------------------------------------------------
# Table 2: each metric overall and by characteristic, per Murtagh estimate
# ---------------------------------------------------------------------------
 
 
def identification_by_group(data, stratifiers=STRATIFIERS, metrics=None):
    """Overall rows for every Murtagh estimate, then breakdowns (main denominator only)."""
    data = data.assign(overall="All")
    rows = []
    for est_col, est_label in ESTIMATES.items():
        rows += metric_rows(data[data[est_col]], "overall", ["All"], metrics, denominator=est_label, variable="Overall")
    for est_col, est_label in MAIN.items():
        sub = data[data[est_col]]
        for var in stratifiers:
            var_label, order = STRATIFIERS[var]
            rows += metric_rows(
                sub, var, ordered_categories(sub, var, order), metrics, denominator=est_label, variable=var_label
            )
    return pd.DataFrame(rows)
 
 
table2 = identification_by_group(df)
out.save_table(table2, "table2_identification_by_group.csv")
 
# ---------------------------------------------------------------------------
# Table 3: timing of first code before death, per metric
# ---------------------------------------------------------------------------
 
# Bands from the analysis plan (days from first code to death)
TIMING_BINS = [
    ("Never coded", None, None),
    ("Under 7 days", 0, 6),
    ("7 to 29 days", 7, 29),
    ("30 to 89 days", 30, 89),
    ("90 to 179 days", 90, 179),
    ("180 to 364 days", 180, 364),
    ("365 days or more", 365, None),
]
TIMING_ORDER = [b[0] for b in TIMING_BINS]
 
 
def timing_bin(days):
    if pd.isna(days):
        return "Never coded"
    for label, lo, hi in TIMING_BINS[1:]:
        if days >= lo and (hi is None or days <= hi):
            return label
    return "Never coded"
 
 
rows = []
for est_col, est_label in MAIN.items():
    sub = df[df[est_col]]
    for metric, (metric_label, days_col) in METRICS.items():
        counts = sub[days_col].apply(timing_bin).value_counts().reindex(TIMING_ORDER, fill_value=0)
        n, d, pct = proportion(counts.values, [len(sub)] * len(counts))
        for label, n_i, d_i, p_i in zip(TIMING_ORDER, n, d, pct):
            rows.append(
                {
                    "denominator": est_label,
                    "metric": metric_label,
                    "time_from_first_code_to_death": label,
                    "deaths": d_i,
                    "n": n_i,
                    "pct": p_i,
                }
            )
table3 = pd.DataFrame(rows)
out.save_table(table3, "table3_timing_of_identification.csv")
 
# ---------------------------------------------------------------------------
# Table 4: death-certificate conditions, with vs without code (main denominator)
# ---------------------------------------------------------------------------
 
main = df[df[MAIN_ESTIMATE]]
rows = []
for status, label in [(True, "With palliative code"), (False, "Without palliative code")]:
    sub = main[main["has_palliative_code"] == status]
    for cond, cond_label in CONDITION_LABELS.items():
        if cond == "other":
            continue
        n, d, pct = proportion([int(sub[f"cod_any_{cond}"].sum())], [len(sub)])
        rows.append(
            {
                "group": label,
                "condition_on_death_certificate": cond_label,
                "deaths_in_group": d.iloc[0],
                "n_with_condition": n.iloc[0],
                "pct_with_condition": pct.iloc[0],
            }
        )
table4 = pd.DataFrame(rows)
out.save_table(table4, "table4_conditions_by_identification.csv")
 
# ---------------------------------------------------------------------------
# Table 5: overlap of PALCARE / GSF / ACP, for each Murtagh estimate
# GSF and ACP are within PALCARE_COD, so these five groups are exhaustive and
# mutually exclusive.
# ---------------------------------------------------------------------------
 
OVERLAP_ORDER = [
    "GSF and ACP",
    "GSF, no ACP",
    "ACP, no GSF",
    "Other palliative care code only",
    "No palliative care code",
]
 
 
def overlap_group(row):
    if row["has_gsf"] and row["has_acp"]:
        return "GSF and ACP"
    if row["has_gsf"]:
        return "GSF, no ACP"
    if row["has_acp"]:
        return "ACP, no GSF"
    if row["has_palliative_code"]:
        return "Other palliative care code only"
    return "No palliative care code"
 
 
df["code_overlap"] = df.apply(overlap_group, axis=1)
 
rows = []
for est_col, est_label in MAIN.items():
    sub = df[df[est_col]]
    counts = sub["code_overlap"].value_counts().reindex(OVERLAP_ORDER, fill_value=0)
    n, d, pct = proportion(counts.values, [len(sub)] * len(counts))
    for label, n_i, d_i, p_i in zip(OVERLAP_ORDER, n, d, pct):
        rows.append({"denominator": est_label, "code_group": label, "deaths": d_i, "n": n_i, "pct": p_i})
table5 = pd.DataFrame(rows)
out.save_table(table5, "table5_code_overlap.csv")
 
# ---------------------------------------------------------------------------
# Table 6: most recent GSF stage before death, among those with a GSF code
# ---------------------------------------------------------------------------
 
rows = []
for est_col, est_label in MAIN.items():
    sub = df[df[est_col] & df["has_gsf"]]
    counts = sub["latest_gsf_stage"].value_counts().reindex(GSF_STAGE_ORDER, fill_value=0)
    n, d, pct = proportion(counts.values, [len(sub)] * len(counts))
    for label, n_i, d_i, p_i in zip(GSF_STAGE_ORDER, n, d, pct):
        rows.append(
            {"denominator": est_label, "latest_gsf_stage": label, "deaths_with_gsf": d_i, "n": n_i, "pct": p_i}
        )
table6 = pd.DataFrame(rows)
out.save_table(table6, "table6_latest_gsf_stage.csv")
 
# ---------------------------------------------------------------------------
# Table 8: inequalities within strata (main denominator). Age and cause of
# death both differ between population groups, so sex, ethnicity and IMD are
# shown within each age band and within each underlying cause group.
# ---------------------------------------------------------------------------
 
INEQUALITY_VARS = ["sex", "ethnicity", "imd_quintile"]
WITHIN_VARS = ["age_band", "underlying_murtagh_group"]
 
rows = []
for within in WITHIN_VARS:
    within_label, within_order = STRATIFIERS[within]
    for stratum in ordered_categories(main, within, within_order):
        sub = main[main[within] == stratum]
        for var in INEQUALITY_VARS:
            var_label, order = STRATIFIERS[var]
            rows += metric_rows(
                sub,
                var,
                ordered_categories(sub, var, order),
                PRIMARY_METRICS,
                denominator=MAIN_LABEL,
                within_variable=within_label,
                within_category=stratum,
                variable=var_label,
            )
table8 = pd.DataFrame(rows)
out.save_table(table8, "table8_inequalities_within_strata.csv")
 
# ---------------------------------------------------------------------------
# Table 9: sensitivity analyses on restricted cohorts. Headline measures only,
# overall and by the plan's person characteristics.
# ---------------------------------------------------------------------------
 
SENSITIVITY_COHORTS = {
    "Registered for 12 months before death": df["registered_1yr_before_death"],
    "Underlying cause of death recorded": ~df["underlying_cause_missing"],
}
SENSITIVITY_STRATIFIERS = ["age_band", "sex", "ethnicity", "imd_quintile"]
 
parts = []
for label, mask in SENSITIVITY_COHORTS.items():
    part = identification_by_group(df[mask], SENSITIVITY_STRATIFIERS, PRIMARY_METRICS)
    part.insert(0, "sensitivity", label)
    parts.append(part)
out.save_table(pd.concat(parts, ignore_index=True), "table9_sensitivity.csv")
 
# ---------------------------------------------------------------------------
# Table 10: hospice plausibility check. Most people who die in a hospice would
# be expected to have a palliative care code, so a low % here points to a
# coding or linkage problem rather than under-identification.
# ---------------------------------------------------------------------------
 
df["hospice_death"] = df["place_of_death"].str.contains("hospice", case=False).map(
    {True: "Hospice", False: "Not hospice"}
)
rows = []
for est_col, est_label in MAIN.items():
    sub = df[df[est_col]]
    rows += metric_rows(sub, "hospice_death", ["Hospice", "Not hospice"], denominator=est_label)
table10 = pd.DataFrame(rows).rename(columns={"category": "place_of_death"})
out.save_table(table10, "table10_hospice_plausibility.csv")
 
# ---------------------------------------------------------------------------
# Figures: drawn ONLY from the tables above (controlled unless --no-sdc)
# ---------------------------------------------------------------------------
 
# Figure 2: each metric by characteristic (main denominator)
t2_max = table2[table2["denominator"] == MAIN_LABEL]
# ICB has too many categories for a readable chart: table only
FIGURE_SKIP = {"stp"}
for var, (var_label, _) in STRATIFIERS.items():
    if var in FIGURE_SKIP:
        continue
    sub = t2_max[t2_max["variable"] == var_label]
    cats = list(dict.fromkeys(sub["category"]))
    first = sub[sub["metric"] == METRICS["has_palliative_code"][0]].set_index("category")
    labels = [
        f"{c} (N={'redacted' if pd.isna(first.loc[c, 'deaths']) else format(int(first.loc[c, 'deaths']), ',')})"
        for c in cats
    ]
    series = [
        (m_label, sub[sub["metric"] == m_label].set_index("category").reindex(cats)["pct_with_code"].tolist(), color)
        for m_label, color in METRIC_COLORS.items()
    ]
    fig, ax = plt.subplots(figsize=(8.5, 0.75 * len(cats) + 1.9))
    grouped_hbar(ax, labels, series)
    ax.set_xlim(0, 100)
    ax.set_xlabel(f"% of {MAIN_SHORT} with code before death")
    out.finish(
        fig,
        ax,
        f"Palliative care codes by {var_label.lower()} ({MAIN_SHORT})",
        f"fig2_identification_{var}.png",
    )
 
# Figure 3: timing of first code, per metric (main denominator)
t3_max = table3[table3["denominator"] == MAIN_LABEL]
series = [
    (
        m_label,
        t3_max[t3_max["metric"] == m_label].set_index("time_from_first_code_to_death").reindex(TIMING_ORDER)["pct"].tolist(),
        color,
    )
    for m_label, color in METRIC_COLORS.items()
]
fig, ax = plt.subplots(figsize=(8.5, 6))
grouped_hbar(ax, TIMING_ORDER, series)
ax.set_xlabel(f"% of {MAIN_SHORT}")
out.finish(fig, ax, "Time from first code to death", "fig3_timing_of_identification.png")
 
# Figure 4: conditions on death certificate, with vs without palliative code
conds = [c for c in CONDITION_LABELS.values() if c != "Other / not Murtagh"]
series = [
    (
        label,
        table4[table4["group"] == label].set_index("condition_on_death_certificate").reindex(conds)["pct_with_condition"].tolist(),
        color,
    )
    for label, color in [("With palliative code", BLUE), ("Without palliative code", ORANGE)]
]
fig, ax = plt.subplots(figsize=(8.5, 6))
grouped_hbar(ax, conds, series)
ax.set_xlabel("% mentioned anywhere on death certificate")
out.finish(
    fig,
    ax,
    "Conditions on the death certificate, by palliative care identification",
    "fig4_conditions_by_identification.png",
)
 
# Figure 5: PALCARE / GSF / ACP overlap (main denominator)
t5 = table5[table5["denominator"] == MAIN_LABEL]
fig, ax = plt.subplots(figsize=(8, 3.2))
single_hbar(ax, t5["code_group"].tolist(), t5["pct"].tolist(), lambda v: f"{v:.0f}%")
ax.set_xlabel(f"% of {MAIN_SHORT}")
out.finish(fig, ax, "Which palliative care codes were recorded before death", "fig5_code_overlap.png")
 
# Figure 6: latest GSF stage before death (main denominator, among those with GSF)
t6 = table6[table6["denominator"] == MAIN_LABEL]
fig, ax = plt.subplots(figsize=(8, 4))
single_hbar(ax, t6["latest_gsf_stage"].tolist(), t6["pct"].tolist(), lambda v: f"{v:.0f}%", color=ORANGE)
ax.set_xlabel(f"% of {MAIN_SHORT} with a GSF code")
out.finish(fig, ax, "Most recent Gold Standards Framework stage before death", "fig6_latest_gsf_stage.png")
 
# Figure 7: each metric by financial quarter of death (main denominator).
# Redacted quarters show as gaps in the line.
t7 = t2_max[t2_max["variable"] == STRATIFIERS["financial_quarter_of_death"][0]]
quarters = sorted(c for c in t7["category"].unique() if c != "Missing")
fig, ax = plt.subplots(figsize=(9, 4.5))
for m_label, color in METRIC_COLORS.items():
    vals = t7[t7["metric"] == m_label].set_index("category").reindex(quarters)["pct_with_code"]
    ax.plot(range(len(quarters)), vals.astype(float).tolist(), marker="o", color=color, label=m_label)
ax.set_xticks(range(len(quarters)), quarters, rotation=45, ha="right")
ax.set_ylim(0, 100)
ax.set_ylabel(f"% of {MAIN_SHORT} with code before death")
ax.legend(frameon=False, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.3), ncol=3)
ax.set_title(
    f"Palliative care codes by financial quarter of death ({MAIN_SHORT})", loc="left", fontsize=12, color=TEXT, pad=12
)
ax.grid(axis="y", color=GRID, linewidth=0.8)
ax.set_axisbelow(True)
out.save_figure(fig, "fig7_identification_by_quarter.png")
 
out.summary()
 