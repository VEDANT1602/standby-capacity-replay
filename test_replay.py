"""Independent data walk and small exact controls for the standby replay."""
import csv
import gzip
from collections import Counter, defaultdict
from pathlib import Path
import unittest

import numpy as np
import run


ROOT = Path(__file__).resolve().parent


def archived(file):
    with (ROOT / file).open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def direct_hour_cap():
    """Pair each machine's events locally; use a dictionary difference sweep in Python."""
    history = defaultdict(list)
    with gzip.open(ROOT / "machine_events.csv.gz", "rt", newline="") as stream:
        for stamp, unit, kind, *_ in csv.reader(stream):
            if kind != "2":
                history[unit].append((int(stamp), kind))
    delta = Counter()
    delta[run.SPLIT] = delta[run.END] = 0
    for series in history.values():
        for index, (stamp, kind) in enumerate(series):
            if kind != "1":
                continue
            following = series[index + 1] if index + 1 < len(series) else (run.END, "0")
            assert following[1] == "0"
            a = max(stamp, run.SPLIT)
            b = min(following[0], stamp + 60 * run.MINUTE, run.END)
            if a < b:
                delta[a] += 1
                delta[b] -= 1
    old = run.SPLIT
    active = 0
    times = Counter()
    for t, step in sorted(delta.items()):
        times[active] += t - old
        active += step
        old = t
    assert active == 0
    return times


class StandbyTests(unittest.TestCase):
    def test_touching_intervals_do_not_double_count(self):
        h, t, state = run.sweep(np.array([0, 2, 4]), np.array([2, 5, 5]), 6)
        self.assertEqual(h.tolist(), [1, 4, 1])
        self.assertEqual(t.tolist(), [0, 2, 4, 5, 6])
        self.assertEqual(state.tolist(), [1, 1, 2, 0, 0])

    def test_common_rotation_preserves_entire_distribution(self):
        a, b = np.array([0, 1, 6, 8]), np.array([1, 7, 10, 9])
        expected = run.sweep(a, b, 10)[0].tolist()
        for shift in range(10):
            c, d = run.circular_shift(a, b, np.full(len(a), shift), 10)
            self.assertEqual(expected, run.sweep(c, d, 10)[0].tolist())

    def test_holdout_includes_carry_in_and_excludes_future_starts(self):
        d = np.array([[5, 13, 9], [12, 21, 10], [20, 35, 11]])
        a, b, _, arrivals = run.bounded_intervals(d, 15, 10, 20)
        self.assertEqual(a.tolist(), [0, 2])
        self.assertEqual(b.tolist(), [3, 10])
        self.assertEqual(arrivals.tolist(), [2])

    def test_empirical_percentile_boundary(self):
        h = np.array([99, 1])
        self.assertEqual(run.quantile(h, 990), 0)
        self.assertEqual(run.quantile(h, 999), 1)

    def test_independent_raw_data_reconstruction(self):
        times = direct_hour_cap()
        self.assertEqual(sum(times.values()), 15 * run.DAY)
        load = next(k for k in sorted(times) if sum(v for n, v in times.items() if n <= k) >= .99 * 15 * run.DAY)
        self.assertEqual(load, 28)
        self.assertEqual(max(times), 167)
        hours = sum(max(0, n-12)*t for n,t in times.items()) / (60*run.MINUTE)
        actual = next(r for r in archived("capacity_rules.csv") if r["cap_minutes"] == "60" and r["rule"] == "wall99")
        self.assertAlmostEqual(hours, 277.94617325, places=7)
        self.assertAlmostEqual(hours, float(actual["shortage_node_hours"]), places=6)

    def test_paired_control_counts_and_archived_values(self):
        records = archived("phase_controls.csv")
        self.assertEqual(len(records), 2 * 3 * 2 * run.REPLICATES)
        for mode, median in [("day_preserved", 17), ("free_phase", 12)]:
            r = [int(x["wall_p99"]) for x in records if x["split"] == "holdout" and
                 x["cap_minutes"] == "60" and x["control"] == mode]
            self.assertEqual(len(r), 199)
            self.assertEqual(sorted(r)[99], median)

    def test_summed_daily_shortage_matches_full_sweep(self):
        fixed = archived("capacity_rules.csv")
        day = archived("daily_coverage.csv")
        for config in fixed:
            subset = [q for q in day if q["cap_minutes"] == config["cap_minutes"] and q["rule"] == config["rule"]]
            self.assertEqual(len(subset), 15)
            self.assertAlmostEqual(sum(float(q["shortage_node_hours"]) for q in subset),
                                   float(config["shortage_node_hours"]), delta=.000016)

    def test_dedicated_platform_count_and_shortage(self):
        rows = archived("platform_pools.csv")
        self.assertEqual(len(rows), 3)
        for r in rows:
            seats = tuple(int(r[k]) for k in ("class_cpu_025_slots", "class_cpu_05_slots", "class_cpu_1_slots"))
            self.assertEqual(sum(seats), int(r["standbys"]))
            self.assertGreaterEqual(float(r["dedicated_shortage_hours"]), float(r["pooled_shortage_hours"]))
            if r["cap_minutes"] == "60":
                self.assertEqual(seats, (1, 9, 2))
                self.assertAlmostEqual(float(r["dedicated_shortage_hours"]), 336.978771, places=6)


if __name__ == "__main__":
    unittest.main()
