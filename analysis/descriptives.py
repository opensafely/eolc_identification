"""
Descriptive statistics for the palliative care identification base cohort.

Input:  output/dataset.csv.gz (from analysis/dataset_definition.py)

Two modes:
    python analysis/descriptives.py
        Disclosure control ON (default). Counts <= 7 redacted, all counts
        rounded to nearest 5, percentages from rounded counts.
        -> output/descriptives/          (for release)

    python analysis/descriptives.py --no-sdc
        Disclosure control OFF. Exact counts, for viewing in the secure
        environment only. NEVER request release of these files.
        -> output/descriptives_raw/

Every table has an `sdc_applied` column and every figure a footnote saying
which mode produced it, so output checkers can see at a glance.

Identification metrics (all recorded on or before death):
    has_palliative_code  Any PALCARE_COD code
    has_gsf              Gold Standards Framework stage code
    has_acp              End of life advance care plan
GSF and ACP codes are both IN PALCARE_COD, so they are subsets of
has_palliative_code. Table 5 breaks the coded group down by them.

Tables
    table1_murtagh_flow.csv               Deaths and % with each metric,
                                          under each Murtagh estimate
    table2_identification_by_group.csv    % with each metric, by characteristic
                                          and Murtagh estimate
    table3_timing_of_identification.csv   Time from first code to death, per metric
    table4_conditions_by_identification.csv
                                          Death-certificate conditions among
                                          people with vs without a palliative code
    table5_code_overlap.csv               PALCARE / GSF / ACP combinations
    table6_latest_gsf_stage.csv           Most recent GSF stage before death
Figures
    fig1_murtagh_flow.png
    fig2_identification_<characteristic>.png   (one per characteristic)
    fig3_timing_of_identification.png
    fig4_conditions_by_identification.png
    fig5_code_overlap.png
    fig6_latest_gsf_stage.png
"""

import argparse
from functools import partial
from pathlib import Path

import matplotlib
import matplotlib.ticker

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from utils.sdc import controlled_proportion  # noqa: E402

parser = argparse.ArgumentParser()
parser.add_argument(
    "--no-sdc",
    dest="apply_sdc",
    action="store_false",
    help="Skip disclosure control (secure environment viewing only; never release)",
)
args = parser.parse_args()
APPLY_SDC = args.apply_sdc

INPUT = Path("output/dataset.csv.gz")
OUTDIR = Path("output/descriptives" if APPLY_SDC else "output/descriptives_raw")
OUTDIR.mkdir(parents=True, exist_ok=True)

# Every proportion in this script goes through here, so the toggle is applied
# in one place.
proportion = partial(controlled_proportion, apply=APPLY_SDC)


def save_table(table, name):
    table = table.copy()
    table["sdc_applied"] = APPLY_SDC
    table.to_csv(OUTDIR / name, index=False)


# ---------------------------------------------------------------------------
# Load and tidy
# ---------------------------------------------------------------------------

df = pd.read_csv(INPUT)

BOOL_COLS = [c for c in df.columns if c.startswith(("murtagh_", "cod_any_"))] + [
    "has_palliative_code",
    "has_acp",
    "has_gsf",
    "registered_1yr_before_death",
    "underlying_cause_missing",
    "care_home",
]
for col in BOOL_COLS:
    df[col] = df[col].map({"T": True, "F": False, True: True, False: False}).fillna(False).astype(bool)

# Murtagh estimates, widest first. "maximal" is the indicator denominator.
ESTIMATES = {
    "murtagh_maximal": "Maximal (non-sudden deaths)",
    "murtagh_intermediate": "Intermediate (underlying or contributory)",
    "murtagh_minimal": "Minimal (underlying cause)",
}

# Identification metrics: flag column -> (label, days-to-death column)
METRICS = {
    "has_palliative_code": ("Any palliative care code", "days_first_palliative_to_death"),
    "has_gsf": ("Gold Standards Framework code", "days_first_gsf_to_death"),
    "has_acp": ("End of life advance care plan", "days_first_acp_to_death"),
}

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

df["rural_urban"] = df["rural_urban"].map(RURAL_URBAN_LABELS)
df["underlying_murtagh_group"] = df["underlying_murtagh_group"].map(CONDITION_LABELS)
df["care_home"] = df["care_home"].map({True: "Care home", False: "Not care home"})

# Stratifiers, with a fixed category order so tables and charts are stable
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
    "rural_urban": ("Rural/urban", list(RURAL_URBAN_LABELS.values())),
    "care_home": ("Care home at death", ["Care home", "Not care home"]),
    "place_of_death": ("Place of death", None),
    "underlying_murtagh_group": ("Underlying cause group", list(CONDITION_LABELS.values())),
}

for col in STRATIFIERS:
    df[col] = df[col].fillna("Missing").astype(str)


def ordered_categories(col, order):
    present = df[col].unique().tolist()
    if order is None:
        return sorted(present)
    return [c for c in order if c in present] + sorted(set(present) - set(order))


# ---------------------------------------------------------------------------
# Table 1: Murtagh flow, with % for each identification metric
# ---------------------------------------------------------------------------

groups = [("All deaths in cohort", df)] + [(label, df[df[col]]) for col, label in ESTIMATES.items()]
rows = []
for group_label, sub in groups:
    for metric, (metric_label, _) in METRICS.items():
        n, d, pct = proportion([int(sub[metric].sum())], [len(sub)])
        rows.append(
            {
                "group": group_label,
                "metric": metric_label,
                "deaths": d.iloc[0],
                "n_with_code": n.iloc[0],
                "pct_with_code": pct.iloc[0],
            }
        )
table1 = pd.DataFrame(rows)
save_table(table1, "table1_murtagh_flow.csv")

# ---------------------------------------------------------------------------
# Table 2: each metric by characteristic, for each Murtagh estimate
# ---------------------------------------------------------------------------

rows = []
for est_col, est_label in ESTIMATES.items():
    sub = df[df[est_col]]
    for var, (var_label, order) in STRATIFIERS.items():
        cats = ordered_categories(var, order)
        for metric, (metric_label, _) in METRICS.items():
            grouped = sub.groupby(var)[metric].agg(["size", "sum"]).reindex(cats, fill_value=0)
            n, d, pct = proportion(grouped["sum"], grouped["size"])
            for category, n_i, d_i, p_i in zip(grouped.index, n, d, pct):
                rows.append(
                    {
                        "denominator": est_label,
                        "variable": var_label,
                        "category": category,
                        "metric": metric_label,
                        "deaths": d_i,
                        "n_with_code": n_i,
                        "pct_with_code": p_i,
                    }
                )
table2 = pd.DataFrame(rows)
save_table(table2, "table2_identification_by_group.csv")

# ---------------------------------------------------------------------------
# Table 3: timing of first code before death, per metric
# ---------------------------------------------------------------------------

TIMING_BINS = [
    ("Never coded", None, None),
    ("Under 2 weeks", 0, 13),
    ("2 weeks to 1 month", 14, 30),
    ("1 to 3 months", 31, 91),
    ("3 to 6 months", 92, 182),
    ("6 to 12 months", 183, 365),
    ("Over 12 months", 366, None),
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
for est_col, est_label in ESTIMATES.items():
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
save_table(table3, "table3_timing_of_identification.csv")

# ---------------------------------------------------------------------------
# Table 4: death-certificate conditions, with vs without code (maximal cohort)
# ---------------------------------------------------------------------------

maximal = df[df["murtagh_maximal"]]
rows = []
for status, label in [(True, "With palliative code"), (False, "Without palliative code")]:
    sub = maximal[maximal["has_palliative_code"] == status]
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
save_table(table4, "table4_conditions_by_identification.csv")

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
for est_col, est_label in ESTIMATES.items():
    sub = df[df[est_col]]
    counts = sub["code_overlap"].value_counts().reindex(OVERLAP_ORDER, fill_value=0)
    n, d, pct = proportion(counts.values, [len(sub)] * len(counts))
    for label, n_i, d_i, p_i in zip(OVERLAP_ORDER, n, d, pct):
        rows.append({"denominator": est_label, "code_group": label, "deaths": d_i, "n": n_i, "pct": p_i})
table5 = pd.DataFrame(rows)
save_table(table5, "table5_code_overlap.csv")

# ---------------------------------------------------------------------------
# Table 6: most recent GSF stage before death, among those with a GSF code
# ---------------------------------------------------------------------------

rows = []
for est_col, est_label in ESTIMATES.items():
    sub = df[df[est_col] & df["has_gsf"]]
    counts = sub["latest_gsf_stage"].value_counts().reindex(GSF_STAGE_ORDER, fill_value=0)
    n, d, pct = proportion(counts.values, [len(sub)] * len(counts))
    for label, n_i, d_i, p_i in zip(GSF_STAGE_ORDER, n, d, pct):
        rows.append(
            {"denominator": est_label, "latest_gsf_stage": label, "deaths_with_gsf": d_i, "n": n_i, "pct": p_i}
        )
table6 = pd.DataFrame(rows)
save_table(table6, "table6_latest_gsf_stage.csv")

# ---------------------------------------------------------------------------
# Figures: drawn ONLY from the tables above (controlled when APPLY_SDC)
# ---------------------------------------------------------------------------

# Categorical slots 1-3, in fixed order: one colour per metric everywhere
METRIC_COLORS = {
    "Any palliative care code": "#257de0",
    "Gold Standards Framework code": "#f47230",
    "End of life advance care plan": "#00b894",
}
BLUE, ORANGE = "#257de0", "#f47230"
TEXT = "#191919"
TEXT_2 = "#666666"
GRID = "#e5e5e5"

plt.rcParams.update(
    {
        "font.size": 10,
        "axes.edgecolor": GRID,
        "axes.labelcolor": TEXT_2,
        "xtick.color": TEXT_2,
        "ytick.color": TEXT,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.spines.left": False,
        "figure.dpi": 150,
    }
)

if APPLY_SDC:
    FOOTNOTE = "Counts ≤7 redacted and all counts rounded to nearest 5; percentages from rounded counts."
    FOOTNOTE_COLOR = TEXT_2
else:
    FOOTNOTE = "NOT DISCLOSURE CONTROLLED: exact counts for secure environment viewing only. Do not release."
    FOOTNOTE_COLOR = "#c62828"


def finish(fig, ax, title, path):
    ax.set_title(title, loc="left", fontsize=12, color=TEXT, pad=12)
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(axis="y", length=0)
    fig.text(0.01, 0.01, FOOTNOTE, fontsize=7.5, color=FOOTNOTE_COLOR)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(path)
    plt.close(fig)


def nan0(values):
    return [0 if pd.isna(v) else float(v) for v in values]


def single_hbar(ax, labels, values, fmt, color=BLUE):
    """One series of horizontal bars, top-to-bottom, with redaction shown."""
    y = list(range(len(labels)))[::-1]
    ax.barh(y, nan0(values), height=0.6, color=color)
    xmax = max(nan0(values) + [1])
    for yi, v in zip(y, values):
        text = "redacted" if pd.isna(v) else fmt(v)
        ax.text((0 if pd.isna(v) else v) + xmax * 0.01, yi, text, va="center", fontsize=8, color=TEXT)
    ax.set_yticks(y, labels)
    ax.set_xlim(0, xmax * 1.18)


def grouped_hbar(ax, labels, series):
    """
    Grouped horizontal bars. series = [(name, values, color), ...].
    Redacted values are marked with a small 'r' at the baseline.
    """
    k = len(series)
    slot = 0.8 / k
    y = list(range(len(labels)))[::-1]
    for i, (name, values, color) in enumerate(series):
        offset = 0.4 - slot * (i + 0.5)
        ys = [yi + offset for yi in y]
        ax.barh(ys, nan0(values), height=slot * 0.9, color=color, label=name)
        for yi, v in zip(ys, values):
            if pd.isna(v):
                ax.text(0.5, yi, "r", va="center", fontsize=6, color=TEXT_2)
    ax.set_yticks(y, labels)
    ax.legend(frameon=False, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=k)


# Figure 1: Murtagh flow (deaths under each definition)
t1 = table1[table1["metric"] == METRICS["has_palliative_code"][0]]
fig, ax = plt.subplots(figsize=(8, 3))
single_hbar(ax, t1["group"].tolist(), t1["deaths"].tolist(), lambda v: f"{int(v):,}")
ax.set_xlabel("Number of deaths")
ax.xaxis.set_major_formatter(matplotlib.ticker.StrMethodFormatter("{x:,.0f}"))
finish(fig, ax, "Deaths under each Murtagh estimate", OUTDIR / "fig1_murtagh_flow.png")

# Figure 2: each metric by characteristic (maximal denominator)
t2_max = table2[table2["denominator"] == ESTIMATES["murtagh_maximal"]]
for var, (var_label, _) in STRATIFIERS.items():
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
    ax.set_xlabel("% of non-sudden deaths with code before death")
    finish(
        fig,
        ax,
        f"Palliative care codes by {var_label.lower()} (non-sudden deaths)",
        OUTDIR / f"fig2_identification_{var}.png",
    )

# Figure 3: timing of first code, per metric (maximal denominator)
t3_max = table3[table3["denominator"] == ESTIMATES["murtagh_maximal"]]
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
ax.set_xlabel("% of non-sudden deaths")
finish(fig, ax, "Time from first code to death", OUTDIR / "fig3_timing_of_identification.png")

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
finish(
    fig,
    ax,
    "Conditions on the death certificate, by palliative care identification",
    OUTDIR / "fig4_conditions_by_identification.png",
)

# Figure 5: PALCARE / GSF / ACP overlap (maximal denominator)
t5 = table5[table5["denominator"] == ESTIMATES["murtagh_maximal"]]
fig, ax = plt.subplots(figsize=(8, 3.2))
single_hbar(ax, t5["code_group"].tolist(), t5["pct"].tolist(), lambda v: f"{v:.0f}%")
ax.set_xlabel("% of non-sudden deaths")
finish(fig, ax, "Which palliative care codes were recorded before death", OUTDIR / "fig5_code_overlap.png")

# Figure 6: latest GSF stage before death (maximal, among those with GSF)
t6 = table6[table6["denominator"] == ESTIMATES["murtagh_maximal"]]
fig, ax = plt.subplots(figsize=(8, 4))
single_hbar(ax, t6["latest_gsf_stage"].tolist(), t6["pct"].tolist(), lambda v: f"{v:.0f}%", color=ORANGE)
ax.set_xlabel("% of non-sudden deaths with a GSF code")
finish(fig, ax, "Most recent Gold Standards Framework stage before death", OUTDIR / "fig6_latest_gsf_stage.png")

mode = "WITH disclosure control" if APPLY_SDC else "WITHOUT disclosure control (do not release)"
print(f"{mode}: wrote {len(list(OUTDIR.glob('*.csv')))} tables and {len(list(OUTDIR.glob('*.png')))} figures to {OUTDIR}")
