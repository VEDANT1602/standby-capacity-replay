"""Draw occupancy tails and held-out reserve performance from the archived tables."""
import csv
from pathlib import Path

import matplotlib.pyplot as plt


ROOT = Path(__file__).resolve().parent


def read(file):
    with (ROOT / file).open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def main():
    observations = [r for r in read("results.csv") if r["split"] == "holdout"]
    shifts = [r for r in read("phase_controls.csv") if r["split"] == "holdout"]
    fig, axes = plt.subplots(1, 2, figsize=(8.7, 3.05), constrained_layout=True,
                            gridspec_kw={"width_ratios": [1, 1.15]})
    indices = range(3)
    axes[0].plot(indices, [int(r["wall_p99"]) for r in observations], "o-", color="#1a635d", label="Observed")
    for kind, title, marker, color in [("day_preserved", "Whole-day shifts", "s", "#bc6538"),
                                        ("free_phase", "Free shifts", "^", "#53677c")]:
        medians = []
        for row in observations:
            values = sorted(int(q["wall_p99"]) for q in shifts if q["cap_minutes"] == row["cap_minutes"] and q["control"] == kind)
            medians.append(values[len(values)//2])
        axes[0].plot(indices, medians, marker+"--", label=title, color=color)
    axes[0].set(xticks=list(indices), xticklabels=["15", "60", "240"], xlabel="Replenishment cap (min)",
                ylabel="99th percentile of busy units", title="A   Held-out occupancy", ylim=(0,57))
    axes[0].legend(frameon=False, fontsize=8)
    daily = [r for r in read("daily_coverage.csv") if r["cap_minutes"] == "60" and r["rule"] == "wall99"]
    axes[1].bar([int(r["holdout_day"]) for r in daily], [float(r["shortage_node_hours"]) for r in daily],
                color="#1a635d", width=.72)
    axes[1].set(xticks=[1, 4, 8, 12, 15], xlabel="Held-out day", ylabel="Uncovered node-hours",
                title="B   Shortage with 12 reserves", ylim=(0,175))
    for ax in axes:
        ax.spines[["right", "top"]].set_visible(False)
        ax.grid(axis="y", color="#ced7d6", linewidth=.5)
        ax.set_axisbelow(True)
        ax.title.set_fontsize(11)
    fig.savefig(ROOT / "figure.png", dpi=220, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    main()
