"""Independent data walk and small exact controls for the standby replay."""
import csv
import gzip
import json
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path
import unittest

import numpy as np
import run
import sampling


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
    arrivals = Counter()
    delta[run.SPLIT] = delta[run.END] = 0
    for series in history.values():
        for index, (stamp, kind) in enumerate(series):
            if kind != "1":
                continue
            if run.SPLIT <= stamp < run.END:
                arrivals[stamp] += 1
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
    prior, following = Counter(), Counter()
    for t, step in sorted(delta.items()):
        times[active] += t - old
        prior[active] += arrivals[t]
        active += step
        following[active] += arrivals[t]
        old = t
    assert active == 0
    return times, prior, following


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
        times, prior, following = direct_hour_cap()
        self.assertEqual(sum(times.values()), 15 * run.DAY)
        load = next(k for k in sorted(times) if sum(v for n, v in times.items() if n <= k) >= .99 * 15 * run.DAY)
        self.assertEqual(load, 28)
        self.assertEqual(max(times), 167)
        hours = sum(max(0, n-12)*t for n,t in times.items()) / (60*run.MINUTE)
        actual = next(r for r in archived("capacity_rules.csv") if r["cap_minutes"] == "60" and r["rule"] == "wall99")
        self.assertAlmostEqual(hours, 277.94617325, places=7)
        self.assertAlmostEqual(hours, float(actual["shortage_node_hours"]), places=6)
        for counts, expected in [(prior, 119), (following, 120)]:
            self.assertEqual(sum(counts.values()), 5134)
            percentile = next(k for k in sorted(counts)
                              if sum(v for i, v in counts.items() if i <= k) * 100 >= 99 * 5134)
            self.assertEqual(percentile, expected)

    def test_pre_post_ties_and_distinct_timestamp_weighting(self):
        # A carried-in machine is released at the same instant two new ones arrive.
        starts = np.array([1, 5, 5, 7])
        ends = np.array([5, 9, 9, 8])
        wall, pre, post, unique, batch = sampling.distributions(starts, ends, 5, 10, None)
        self.assertEqual(wall.tolist(), [1, 0, 3, 1])
        self.assertEqual(pre.tolist(), [0, 2, 1])
        self.assertEqual(post.tolist(), [0, 0, 2, 1])
        self.assertEqual(unique.tolist(), [0, 0, 1, 1])
        self.assertEqual(batch.tolist(), [2, 1])

    def test_gpu_overlapping_faults_and_zero_duration(self):
        def event(t, kind):
            return {"node_id": "server", "event_type": "fault_" + kind, "event_time": t}
        events = [event(1, "start"), event(2, "start"), event(3, "end"), event(4, "end"),
                  event(5, "start"), event(5, "end")]
        self.assertEqual(sampling.unavailable_episodes(events).tolist(), [[run.DAY, 4 * run.DAY]])
        all_one_hour = next(r for r in sampling.gpu_comparison()
                            if r["classes"] == "all_fault_classes" and r["cap_minutes"] == 60)
        self.assertEqual(tuple(all_one_hour[k] for k in
                               ("starts", "wall_p99", "pre_event_p99", "post_event_p99", "unique_post_p99")),
                         (565, 1, 4, 9, 6))

    def test_gpu_hourly_tail_comes_from_one_logged_batch(self):
        # Reconstruct the onsets and occupied slots directly from the released JSON.
        # Durations use units of 1/10000 day, the finest timestamp in the file.
        records = json.loads((ROOT / "stepfun" / "fault_trace.json").read_text(encoding="utf-8"),
                             parse_float=Decimal)
        by_node = defaultdict(Counter)
        for event in records:
            ticks = event["event_time"] * 10000
            self.assertEqual(ticks, int(ticks))
            dt = 1 if event["event_type"] == "fault_start" else -1
            by_node[event["node_id"]][int(ticks)] += dt
        intervals = []
        for events in by_node.values():
            active = 0
            for time, delta in sorted(events.items()):
                after = active + delta
                if active == 0 and after > 0:
                    first = time
                if active > 0 and after == 0:
                    # Multiplication by 24 makes the exact one-hour cap 10000 units.
                    intervals.append((24*first, min(24*time, 24*first + 10000)))
                active = after
            self.assertEqual(active, 0)
        starts = Counter(t for t, _ in intervals if 4*240000 <= t < 348*240000)
        end_of_batch, serialized, by_stamp = [], [], {}
        for t, batch in starts.items():
            occupied = sum(a < t < b for a, b in intervals)
            by_stamp[t] = occupied + batch
            end_of_batch.extend([occupied + batch]*batch)
            serialized.extend(range(occupied+1, occupied+batch+1))
        at_peak = [t for t, load in by_stamp.items() if load == 9]
        self.assertEqual(at_peak, [1459442*24])
        self.assertEqual(starts[at_peak[0]], 8)
        self.assertEqual((len(starts), len(end_of_batch), max(end_of_batch)), (524, 565, 9))
        rank = (99*len(end_of_batch) + 99)//100
        self.assertEqual((rank, sorted(end_of_batch)[rank-1], sorted(serialized)[rank-1]), (560, 9, 6))
        saved = {(r["classes"], r["cap_minutes"]): int(r["serialized_post_p99"])
                 for r in archived("gpu_sampling.csv")}
        self.assertEqual((saved["all_fault_classes", "60"], saved["GPU_class_only", "60"]), (6, 2))

        # Check every leave-one-timestamp-out row against independently reconstructed
        # post-batch loads. Removing a reading leaves the underlying history intact.
        influence = archived("gpu_timestamp_influence.csv")
        self.assertEqual(len(influence), len(starts))
        self.assertEqual({Decimal(row["omitted_day"])*240000 for row in influence}, set(starts))
        for row in influence:
            omitted = int(Decimal(row["omitted_day"])*240000)
            remaining = sorted(level for t, level in by_stamp.items()
                               if t != omitted for _ in range(starts[t]))
            rank = (99*len(remaining) + 99)//100
            self.assertEqual((int(row["omitted_starts"]), int(row["remaining_starts"]),
                              int(row["post_load"]), int(row["remaining_post_p99"])),
                             (starts[omitted], len(remaining), by_stamp[omitted], remaining[rank-1]))

    def test_thinned_masks_are_shared_across_caps_and_nested(self):
        by_replicate = defaultdict(lambda: defaultdict(set))
        rows = archived("request_sensitivity.csv")
        self.assertEqual(len(rows), len(sampling.CAPS) * len(sampling.REQUEST_FRACTIONS) * run.REPLICATES)
        for row in rows:
            by_replicate[row["replicate"]][float(row["request_probability"])].add(int(row["starts"]))
        for fractions in by_replicate.values():
            self.assertTrue(all(len(v) == 1 for v in fractions.values()))
            counts = [next(iter(fractions[p])) for p in sampling.REQUEST_FRACTIONS]
            self.assertEqual(counts, sorted(counts))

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
