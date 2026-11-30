"""Draw Borg coverage curves and the occupancy seen immediately before a burst begins."""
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
    groups = [r for r in read("burst_sensitivity.csv") if int(r["max_adjacent_gap_us"]) > 0]
    exact = next(r for r in read("sampling_rules.csv")
                 if r["split"] == "holdout" and r["cap_minutes"] == "60")
    fig, (tail, burst) = plt.subplots(1, 2, figsize=(8.2, 3.45), layout="constrained")
    capacities = np.array([int(r["capacity"]) for r in curve])
    clocks = [("wall_p99", "fraction_time_above", "Elapsed time", "#14665d", "o"),
              ("post_event_p99", "fraction_events_above", "After each removal", "#a14929", "s")]
    for field, tail_field, label, color, marker in clocks:
        share = np.array([100 * float(r[tail_field]) for r in curve])
        keep = share > 0
        tail.step(capacities[keep], share[keep], where="post", color=color, label=label)
        cut = int(exact[field])
        tail.plot(cut, share[cut], marker, color=color, markersize=5)
    tail.axhline(1, color="#536471", linestyle=":", linewidth=1)
    tail.set(yscale="log", xlabel="Reserve capacity (machines)", ylabel="Share above capacity (%)",
             title="A   One record per removal or per unit time", xlim=(0,168), ylim=(.05,105))
    tail.set_yticks([.1,1,10,100], labels=["0.1","1","10","100"])
    tail.legend(frameon=False, fontsize=8)
    gap_labels = {1:"1 µs", 1000:"1 ms", 1000000:"1 s", 10000000:"10 s",
                  60000000:"1 min", 300000000:"5 min"}
    levels = [int(r["pre_p99_at_heads"]) for r in groups]
    xs = np.arange(len(groups))
    burst.scatter(xs, levels, marker="s", color="#a14929", label="Just before burst starts", zorder=4)
    wall_p99 = int(exact["wall_p99"])
    burst.axhline(wall_p99, color="#14665d", ls="--", label=f"Elapsed time ({wall_p99})", lw=1.5)
    for x, y in zip(xs, levels):
        offset = -12 if 0 < wall_p99 - y <= 10 else 7
        burst.annotate(str(y), (x, y), xytext=(0, offset), textcoords="offset points",
                       ha="center", fontsize=8, color="#72341d")
    burst.set_xticks(xs, [gap_labels[int(r["max_adjacent_gap_us"])] for r in groups])
    burst.set(xlabel="Maximum gap between consecutive departures", ylabel="99th percentile (machines)",
              title="B   One reading per burst", ylim=(0,145), xlim=(-.45,5.45))
    burst.legend(loc="center left", frameon=False, fontsize=8)
    for axis in (tail, burst):
        axis.spines[["right","top"]].set_visible(False)
        axis.grid(axis="y", color="#d6dbdd", linewidth=.55)
        axis.set_axisbelow(True)
        axis.title.set_fontsize(10)
    fig.savefig(ROOT / "figure.png", dpi=220, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    main()
