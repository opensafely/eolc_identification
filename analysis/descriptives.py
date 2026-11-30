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

Tables
    table1_murtagh_flow.csv               Deaths under each Murtagh estimate
    table2_identification_by_group.csv    % with palliative care code, by
                                          characteristic and Murtagh estimate
    table3_timing_of_identification.csv   Time from first code to death
    table4_conditions_by_identification.csv
                                          Death-certificate conditions among
                                          people with vs without a code
Figures
    fig1_murtagh_flow.png
    fig2_identification_<characteristic>.png   (one per characteristic)
    fig3_timing_of_identification.png
    fig4_conditions_by_identification.png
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
    "registered_1yr_before_death",
    "underlying_cause_missing",
    "care_home",
]
for col in BOOL_COLS:
    df[col] = df[col].map({"T": True, "F": False, True: True, False: False}).fillna(False)

# Murtagh estimates, widest first. "maximal" is the indicator denominator.
ESTIMATES = {
    "murtagh_maximal": "Maximal (non-sudden deaths)",
    "murtagh_intermediate": "Intermediate (underlying or contributory)",
    "murtagh_minimal": "Minimal (underlying cause)",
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
# Table 1: Murtagh flow
# ---------------------------------------------------------------------------

flow_rows = [("All deaths in cohort", len(df), int(df["has_palliative_code"].sum()))]
for col, label in ESTIMATES.items():
    sub = df[df[col]]
    flow_rows.append((label, len(sub), int(sub["has_palliative_code"].sum())))

flow = pd.DataFrame(flow_rows, columns=["group", "deaths_raw", "identified_raw"])
n, d, pct = proportion(flow["identified_raw"], flow["deaths_raw"])
table1 = pd.DataFrame(
    {
        "group": flow["group"],
        "deaths": d.values,
        "with_palliative_code": n.values,
        "pct_with_palliative_code": pct.values,
    }
)
save_table(table1, "table1_murtagh_flow.csv")

# ---------------------------------------------------------------------------
# Table 2: identification by characteristic, for each Murtagh estimate
# ---------------------------------------------------------------------------

rows = []
for est_col, est_label in ESTIMATES.items():
    sub = df[df[est_col]]
    for var, (var_label, order) in STRATIFIERS.items():
        grouped = sub.groupby(var)["has_palliative_code"].agg(["size", "sum"])
        grouped = grouped.reindex(ordered_categories(var, order), fill_value=0)
        n, d, pct = proportion(grouped["sum"], grouped["size"])
        for category, n_i, d_i, p_i in zip(grouped.index, n, d, pct):
            rows.append(
                {
                    "denominator": est_label,
                    "variable": var_label,
                    "category": category,
                    "deaths": d_i,
                    "with_palliative_code": n_i,
                    "pct_with_palliative_code": p_i,
                }
            )

table2 = pd.DataFrame(rows)
save_table(table2, "table2_identification_by_group.csv")

# ---------------------------------------------------------------------------
# Table 3: timing of first palliative care code before death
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


def timing_bin(days):
    if pd.isna(days):
        return "Never coded"
    for label, lo, hi in TIMING_BINS[1:]:
        if days >= lo and (hi is None or days <= hi):
            return label
    return "Never coded"


df["timing"] = df["days_first_palliative_to_death"].apply(timing_bin)
timing_order = [b[0] for b in TIMING_BINS]

rows = []
for est_col, est_label in ESTIMATES.items():
    sub = df[df[est_col]]
    counts = sub["timing"].value_counts().reindex(timing_order, fill_value=0)
    n, d, pct = proportion(counts.values, [len(sub)] * len(counts))
    for label, n_i, d_i, p_i in zip(timing_order, n, d, pct):
        rows.append(
            {
                "denominator": est_label,
                "time_from_first_code_to_death": label,
                "deaths": d_i,
                "n": n_i,
                "pct": p_i,
            }
        )
table3 = pd.DataFrame(rows)
save_table(table3, "table3_timing_of_identification.csv")

# ---------------------------------------------------------------------------
# Table 4: death-certificate conditions, identified vs not (maximal cohort)
# ---------------------------------------------------------------------------

maximal = df[df["murtagh_maximal"]]
rows = []
for status, label in [(True, "With palliative code"), (False, "Without palliative code")]:
    sub = maximal[maximal["has_palliative_code"] == status]
    for cond, cond_label in CONDITION_LABELS.items():
        if cond == "other":
            continue
        raw = int(sub[f"cod_any_{cond}"].sum())
        n, d, pct = proportion([raw], [len(sub)])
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
# Figures: drawn ONLY from the controlled tables above
# ---------------------------------------------------------------------------

BLUE = "#257de0"  # series 1
ORANGE = "#f47230"  # series 2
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


def hbar_percent(ax, labels, pcts, denominators, color=BLUE):
    """Horizontal % bars, top-to-bottom in given order, with redaction shown."""
    y = list(range(len(labels)))[::-1]
    values = [0 if pd.isna(p) else p for p in pcts]
    ax.barh(y, values, height=0.6, color=color)
    for yi, p, d in zip(y, pcts, denominators):
        if pd.isna(p):
            ax.text(1, yi, "redacted", va="center", fontsize=8, color=TEXT_2)
        else:
            ax.text(p + 1, yi, f"{p:.0f}%  (N={int(d):,})", va="center", fontsize=8, color=TEXT)
    ax.set_yticks(y, labels)
    ax.set_xlim(0, 115)
    ax.set_xticks([0, 25, 50, 75, 100])
    ax.set_xlabel("% with a palliative care code before death")


# Figure 1: Murtagh flow (deaths under each definition)
fig, ax = plt.subplots(figsize=(8, 3))
labels = table1["group"].tolist()
deaths = table1["deaths"].astype("float").tolist()
y = list(range(len(labels)))[::-1]
ax.barh(y, [0 if pd.isna(v) else v for v in deaths], height=0.6, color=BLUE)
xmax = max([v for v in deaths if not pd.isna(v)] or [1])
for yi, v in zip(y, deaths):
    ax.text(
        (0 if pd.isna(v) else v) + xmax * 0.01,
        yi,
        "redacted" if pd.isna(v) else f"{int(v):,}",
        va="center",
        fontsize=8,
        color=TEXT,
    )
ax.set_yticks(y, labels)
ax.set_xlim(0, xmax * 1.15)
ax.set_xlabel("Number of deaths")
ax.xaxis.set_major_formatter(matplotlib.ticker.StrMethodFormatter("{x:,.0f}"))
finish(fig, ax, "Deaths under each Murtagh estimate", OUTDIR / "fig1_murtagh_flow.png")

# Figure 2: identification by each characteristic (maximal denominator)
t2_max = table2[table2["denominator"] == ESTIMATES["murtagh_maximal"]]
for var, (var_label, _) in STRATIFIERS.items():
    sub = t2_max[t2_max["variable"] == var_label]
    fig, ax = plt.subplots(figsize=(8, 0.45 * len(sub) + 1.4))
    hbar_percent(ax, sub["category"].tolist(), sub["pct_with_palliative_code"].tolist(), sub["deaths"].tolist())
    finish(
        fig,
        ax,
        f"Palliative care identification by {var_label.lower()} (non-sudden deaths)",
        OUTDIR / f"fig2_identification_{var}.png",
    )

# Figure 3: timing of identification (maximal denominator)
t3_max = table3[table3["denominator"] == ESTIMATES["murtagh_maximal"]]
fig, ax = plt.subplots(figsize=(8, 3.6))
y = list(range(len(t3_max)))[::-1]
pcts = t3_max["pct"].tolist()
ax.barh(y, [0 if pd.isna(p) else p for p in pcts], height=0.6, color=BLUE)
for yi, p in zip(y, pcts):
    ax.text(
        (0 if pd.isna(p) else p) + 0.5,
        yi,
        "redacted" if pd.isna(p) else f"{p:.0f}%",
        va="center",
        fontsize=8,
        color=TEXT,
    )
ax.set_yticks(y, t3_max["time_from_first_code_to_death"].tolist())
ax.set_xlim(0, max([p for p in pcts if not pd.isna(p)] or [10]) * 1.15)
ax.set_xlabel("% of non-sudden deaths")
finish(fig, ax, "Time from first palliative care code to death", OUTDIR / "fig3_timing_of_identification.png")

# Figure 4: conditions on death certificate, with vs without code (grouped bars)
conds = [c for c in CONDITION_LABELS.values() if c != "Other / not Murtagh"]
with_code = table4[table4["group"] == "With palliative code"].set_index("condition_on_death_certificate")
without_code = table4[table4["group"] == "Without palliative code"].set_index("condition_on_death_certificate")
fig, ax = plt.subplots(figsize=(8, 5))
y = list(range(len(conds)))[::-1]
h = 0.36
gap = 0.02  # surface gap between paired bars
for offset, data, color, name in [
    (h / 2 + gap, with_code, BLUE, "With palliative code"),
    (-(h / 2 + gap), without_code, ORANGE, "Without palliative code"),
]:
    vals = data.reindex(conds)["pct_with_condition"].tolist()
    ax.barh([yi + offset for yi in y], [0 if pd.isna(v) else v for v in vals], height=h, color=color, label=name)
    for yi, v in zip(y, vals):
        if pd.isna(v):
            ax.text(0.5, yi + offset, "redacted", va="center", fontsize=7, color=TEXT_2)
ax.set_yticks(y, conds)
ax.set_xlabel("% mentioned anywhere on death certificate")
ax.legend(frameon=False, loc="lower right", fontsize=8)
finish(
    fig,
    ax,
    "Conditions on the death certificate, by palliative care identification",
    OUTDIR / "fig4_conditions_by_identification.png",
)

mode = "WITH disclosure control" if APPLY_SDC else "WITHOUT disclosure control (do not release)"
print(f"{mode}: wrote {len(list(OUTDIR.glob('*.csv')))} tables and {len(list(OUTDIR.glob('*.png')))} figures to {OUTDIR}")
