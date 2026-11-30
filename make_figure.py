"""Draw the 2011 Borg holdout's sampling distributions and thinning sensitivity."""
import csv
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np


ROOT = Path(__file__).resolve().parent


def read(name):
    with (ROOT / name).open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def main():
    curve = read("sampling_curve.csv")
    sensitivity = [r for r in read("request_sensitivity.csv") if r["cap_minutes"] == "60"]
    exact = next(r for r in read("sampling_rules.csv")
                 if r["split"] == "holdout" and r["cap_minutes"] == "60")
    fig, (tail, fraction) = plt.subplots(1, 2, figsize=(8.2, 3.45), layout="constrained")
    capacities = np.array([int(r["capacity"]) for r in curve])
    clocks = [("wall_p99", "fraction_time_above", "Elapsed time", "#14665d", "o"),
              ("post_event_p99", "fraction_events_above", "After each removal", "#a14929", "s")]
    for field, tail_field, label, color, marker in clocks:
        share = np.array([100 * float(r[tail_field]) for r in curve])
        keep = share > 0
        tail.step(capacities[keep], share[keep], where="post", color=color, label=label)
        cut = int(exact[field])
        tail.plot(cut, share[cut], marker, color=color, markersize=5)
        probs = sorted({float(r["request_probability"]) for r in sensitivity})
        bands = []
        for prob in probs:
            values = [int(r[field]) for r in sensitivity if float(r["request_probability"]) == prob]
            bands.append(np.quantile(values, [.025, .5, .975], method="nearest"))
        bands = np.vstack([bands, [cut, cut, cut]])
        x = 100 * np.array(probs + [1.0])
        fraction.fill_between(x, bands[:, 0], bands[:, 2], color=color, alpha=.15)
        fraction.plot(x, bands[:, 1], marker=marker, color=color, markersize=4)
    tail.axhline(1, color="#536471", linestyle=":", linewidth=1)
    tail.set(yscale="log", xlabel="Reserve capacity (machines)", ylabel="Share above capacity (%)",
             title="A   One record per removal or per unit time", xlim=(0,168), ylim=(.05,105))
    tail.set_yticks([.1,1,10,100], labels=["0.1","1","10","100"])
    tail.legend(frameon=False, fontsize=8)
    fraction.set(xlabel="Probability a removal requests a spare (%)", ylabel="99th percentile (machines)",
                 title="B   Selective reserve requests", xticks=[10,25,50,75,100], ylim=(0,132))
    for axis in (tail, fraction):
        axis.spines[["right","top"]].set_visible(False)
        axis.grid(axis="y", color="#d6dbdd", linewidth=.55)
        axis.set_axisbelow(True)
        axis.title.set_fontsize(10)
    fig.savefig(ROOT / "figure.png", dpi=220, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    main()
