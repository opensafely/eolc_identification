"""
Command-line mode, output folder, disclosure control and charts, shared by
analysis/descriptives.py and analysis/breakdowns.py.
 
Each script runs in one of two modes:
    python analysis/<script>.py
        Disclosure control ON (default). Counts <= 7 redacted, all counts
        rounded to nearest 5, percentages from rounded counts.
        -> output/<script>/          (for release)
    python analysis/<script>.py --no-sdc
        Disclosure control OFF. Exact counts, for viewing in the secure
        environment only. NEVER request release of these files.
        -> output/<script>_raw/
 
Every table has an `sdc_applied` column and every figure a footnote saying
which mode produced it, so output checkers can see at a glance.
"""
 
import argparse
from functools import partial
from pathlib import Path
 
import matplotlib
 
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
 
from utils.sdc import controlled_proportion, redact_and_round  # noqa: E402
 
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
 
 
class Output:
    """Mode, output folder and disclosure-controlled helpers for one script."""
 
    def __init__(self, name):
        parser = argparse.ArgumentParser()
        parser.add_argument(
            "--no-sdc",
            dest="apply_sdc",
            action="store_false",
            help="Skip disclosure control (secure environment viewing only; never release)",
        )
        self.apply_sdc = parser.parse_args().apply_sdc
        self.dir = Path(f"output/{name}" if self.apply_sdc else f"output/{name}_raw")
        self.dir.mkdir(parents=True, exist_ok=True)
        # Every proportion goes through here, so the toggle is applied in one place
        self.proportion = partial(controlled_proportion, apply=self.apply_sdc)
        if self.apply_sdc:
            self.footnote = "Counts ≤7 redacted and all counts rounded to nearest 5; percentages from rounded counts."
            self.footnote_color = TEXT_2
        else:
            self.footnote = "NOT DISCLOSURE CONTROLLED: exact counts for secure environment viewing only. Do not release."
            self.footnote_color = "#c62828"
 
    def count(self, counts):
        """Disclosure-controlled counts (unchanged with --no-sdc)."""
        return redact_and_round(counts) if self.apply_sdc else counts
 
    def save_table(self, table, name):
        table = table.copy()
        table["sdc_applied"] = self.apply_sdc
        table.to_csv(self.dir / name, index=False)
 
    def save_figure(self, fig, name):
        fig.text(0.01, 0.01, self.footnote, fontsize=7.5, color=self.footnote_color)
        fig.tight_layout(rect=(0, 0.04, 1, 1))
        fig.savefig(self.dir / name)
        plt.close(fig)
 
    def finish(self, fig, ax, title, name):
        """Standard styling for horizontal bar charts, then save."""
        ax.set_title(title, loc="left", fontsize=12, color=TEXT, pad=12)
        ax.grid(axis="x", color=GRID, linewidth=0.8)
        ax.set_axisbelow(True)
        ax.tick_params(axis="y", length=0)
        self.save_figure(fig, name)
 
    def summary(self):
        mode = "WITH disclosure control" if self.apply_sdc else "WITHOUT disclosure control (do not release)"
        n_tables = len(list(self.dir.glob("*.csv")))
        n_figures = len(list(self.dir.glob("*.png")))
        print(f"{mode}: wrote {n_tables} tables and {n_figures} figures to {self.dir}")
 
 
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
 