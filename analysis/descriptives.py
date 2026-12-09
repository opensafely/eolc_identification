"""
Descriptive statistics on the cohort: who is in it and how it was built.
The palliative care identification metrics and their breakdowns are in
analysis/breakdowns.py.
 
Input:  output/dataset.csv.gz (from analysis/dataset_definition.py)
 
    python analysis/descriptives.py            -> output/descriptives/      (for release)
    python analysis/descriptives.py --no-sdc   -> output/descriptives_raw/  (never release)
See analysis/utils/output.py for the disclosure control modes.
 
Tables
    table0_attrition.csv                  Deaths remaining after each inclusion step
    table1_murtagh_denominators.csv       Deaths in the cohort under each Murtagh estimate
    table1b_cohort_characteristics.csv    Deaths by each characteristic, in the whole
                                          cohort and the main denominator (Murtagh minimal)
Figures
    fig1_murtagh_flow.png
"""
 
import matplotlib.pyplot as plt
import matplotlib.ticker
import pandas as pd
 
from utils.cohort import (
    ATTRITION_STEPS,
    ESTIMATES,
    MAIN_ESTIMATE,
    MAIN_LABEL,
    STRATIFIERS,
    analysis_cohort,
    load_dataset,
    ordered_categories,
)
from utils.output import Output, single_hbar
 
out = Output("descriptives")
dataset = load_dataset()
df = analysis_cohort(dataset)
 
# ---------------------------------------------------------------------------
# Table 0: attrition. The dataset holds every ONS death in the window; each
# step is applied cumulatively.
# ---------------------------------------------------------------------------
 
rows = []
keep = pd.Series(True, index=dataset.index)
for step, (label, col) in enumerate(ATTRITION_STEPS):
    if col is not None:
        keep &= dataset[col]
    rows.append({"step": step, "description": label, "remaining": int(keep.sum())})
table0 = pd.DataFrame(rows)
table0["remaining"] = out.count(table0["remaining"])
# Derived from the (controlled) remaining counts so the two columns agree
table0["excluded"] = (table0["remaining"].shift(1) - table0["remaining"]).astype("Int64")
out.save_table(table0, "table0_attrition.csv")
 
# ---------------------------------------------------------------------------
# Table 1: deaths in the cohort under each Murtagh estimate
# ---------------------------------------------------------------------------
 
groups = [("All deaths in cohort", df)] + [(label, df[df[col]]) for col, label in ESTIMATES.items()]
deaths = out.count(pd.Series([len(sub) for _, sub in groups]))
# % of the cohort, from the (controlled) counts
pct = (deaths.astype("float") / float(deaths.iloc[0]) * 100).round(1)
table1 = pd.DataFrame({"group": [g for g, _ in groups], "deaths": deaths, "pct_of_cohort": pct})
out.save_table(table1, "table1_murtagh_denominators.csv")
 
# ---------------------------------------------------------------------------
# Table 1b: cohort characteristics (n and column %)
# ---------------------------------------------------------------------------
 
# Whole cohort and the main denominator only, to keep the output minimal
rows = []
for group_label, sub in [groups[0], (MAIN_LABEL, df[df[MAIN_ESTIMATE]])]:
    for var, (var_label, order) in STRATIFIERS.items():
        cats = ordered_categories(df, var, order)
        counts = sub[var].value_counts().reindex(cats, fill_value=0)
        n, d, pct = out.proportion(counts.values, [len(sub)] * len(counts))
        for category, n_i, d_i, p_i in zip(cats, n, d, pct):
            rows.append(
                {
                    "group": group_label,
                    "variable": var_label,
                    "category": category,
                    "deaths_in_group": d_i,
                    "n": n_i,
                    "pct": p_i,
                }
            )
table1b = pd.DataFrame(rows)
out.save_table(table1b, "table1b_cohort_characteristics.csv")
 
# ---------------------------------------------------------------------------
# Figure 1: deaths under each Murtagh estimate (from table 1)
# ---------------------------------------------------------------------------
 
fig, ax = plt.subplots(figsize=(8, 3))
single_hbar(ax, table1["group"].tolist(), table1["deaths"].tolist(), lambda v: f"{int(v):,}")
ax.set_xlabel("Number of deaths")
ax.xaxis.set_major_formatter(matplotlib.ticker.StrMethodFormatter("{x:,.0f}"))
out.finish(fig, ax, "Deaths under each Murtagh estimate", "fig1_murtagh_flow.png")
 
out.summary()
 