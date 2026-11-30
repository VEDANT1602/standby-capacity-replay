"""Exact standby-occupancy replay on the public Google machine-events trace."""
import csv
import gzip
import hashlib
import math
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parent
US = 1_000_000
MINUTE = 60 * US
DAY = 24 * 60 * MINUTE
START = 600 * US
SPLIT = START + 14 * DAY
END = START + 29 * DAY
HOLDS = (15, 60, 240)
REPLICATES = 199
HASH = "fc44b8d2b33a96a261382488789855be7a0ce338888c99930ff45cb592249664"


def read_outages():
    path = ROOT / "machine_events.csv.gz"
    if hashlib.sha256(path.read_bytes()).hexdigest() != HASH:
        raise ValueError("Unexpected source data SHA-256")
    opened = {}
    intervals = []
    with gzip.open(path, "rt", newline="") as stream:
        for row in csv.reader(stream):
            time, machine, kind = map(int, row[:3])
            if kind == 1:
                if machine in opened:
                    raise ValueError("Machine removed twice before readmission")
                opened[machine] = time
            elif kind == 0 and machine in opened:
                intervals.append((opened.pop(machine), time, machine))
    intervals.extend((start, END, machine) for machine, start in opened.items())
    data = np.array(sorted(intervals), dtype=np.int64)
    assert len(data) == 8957 and len(opened) == 97
    assert min(data[:, 0]) >= START and max(data[:, 1]) <= END
    return data


def bounded_intervals(data, minutes, left, right):
    starts, ends, machines = data.T
    capped_end = np.minimum(ends, starts + minutes * MINUTE)
    hits = (starts < right) & (capped_end > left)
    local_start = np.maximum(starts[hits], left) - left
    local_end = np.minimum(capped_end[hits], right) - left
    # The leading boundary can contain carried-in reservations. They have occupancy but no arrival.
    arrivals = starts[(starts >= left) & (starts < right)] - left
    _, machine_index = np.unique(machines[hits], return_inverse=True)
    return local_start, local_end, machine_index, arrivals


def sweep(starts, ends, window):
    """Return exact durations by load and the right-continuous step function."""
    stamps = np.concatenate(([0, window], starts, ends))
    deltas = np.concatenate(([0, 0], np.ones(len(starts), dtype=np.int64), -np.ones(len(ends), dtype=np.int64)))
    order = np.argsort(stamps, kind="stable")
    ordered = stamps[order]
    first = np.flatnonzero(np.r_[True, ordered[1:] != ordered[:-1]])
    times = ordered[first]
    levels = np.cumsum(np.add.reduceat(deltas[order], first))
    durations = np.zeros(int(levels.max()) + 1, dtype=np.int64)
    np.add.at(durations, levels[:-1], np.diff(times))
    assert levels[-1] == 0 and levels.min() >= 0 and durations.sum() == window
    assert np.dot(np.arange(len(durations)), durations) == np.sum(ends - starts)
    return durations, times, levels


def circular_shift(starts, ends, offsets, window):
    shifted = (starts + offsets) % window
    final = shifted + (ends - starts)
    wrapped = final > window
    return (np.concatenate([shifted, np.zeros(wrapped.sum(), dtype=np.int64)]),
            np.concatenate([np.minimum(final, window), final[wrapped] - window]))


def quantile(histogram, percentile):
    target = (int(histogram.sum()) * percentile + 999) // 1000
    return int(np.searchsorted(np.cumsum(histogram), target))


def histogram_metrics(hist, capacity):
    load = np.arange(len(hist))
    return (float(hist[load > capacity].sum()) / hist.sum(),
            float(np.dot(np.maximum(0, load - capacity), hist)) / (60 * MINUTE))


def poisson_capacity(mean, p):
    term = math.exp(-mean)
    cumulative = term
    k = 0
    while cumulative < p:
        k += 1
        term *= mean / k
        cumulative += term
    return k


def write(name, rows):
    with (ROOT / name).open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def compare_platforms(data, budgets):
    # Use the platform recorded at each removal, even if the machine's configuration later changes.
    at_removal = {}
    cpu_labels = {}
    with gzip.open(ROOT / "machine_events.csv.gz", "rt", newline="") as stream:
        for stamp, machine, kind, platform, cpu, _ in csv.reader(stream):
            if kind == "1":
                at_removal[(int(stamp), int(machine))] = platform
                cpu_labels.setdefault(platform, set()).add(cpu)
    assert len(cpu_labels) == 3 and all(len(labels) == 1 for labels in cpu_labels.values())
    names = {platform: next(iter(values)) for platform, values in cpu_labels.items()}
    parts = {name: [] for name in names.values()}
    for start, end, machine in data:
        parts[names[at_removal[(int(start), int(machine))]]].append((start, end, machine))
    parts = {key: np.array(rows, dtype=np.int64) for key, rows in sorted(parts.items())}
    results = []
    for minutes in HOLDS:
        pool = next(r for r in budgets if r["cap_minutes"] == minutes and r["rule"] == "wall99")
        slots = {key: 0 for key in parts}
        train, test = {}, {}
        for key, records in parts.items():
            for dest, left, right in [(train, START, SPLIT), (test, SPLIT, END)]:
                a, b, _, _ = bounded_intervals(records, minutes, left, right)
                dest[key], _, _ = sweep(a, b, right-left)
        for _ in range(pool["standbys"]):
            # Each additional slot saves the time spent above the current class allocation.
            chosen = max(parts, key=lambda key: int(train[key][slots[key]+1:].sum()))
            slots[chosen] += 1
        class_hours = [histogram_metrics(test[key], slots[key])[1] for key in parts]
        assert sum(class_hours) + 1e-5 >= pool["shortage_node_hours"]
        results.append(dict(cap_minutes=minutes,standbys=pool["standbys"],
                            class_cpu_025_slots=slots["0.25"],class_cpu_05_slots=slots["0.5"],
                            class_cpu_1_slots=slots["1"],pooled_shortage_hours=pool["shortage_node_hours"],
                            dedicated_shortage_hours=round(sum(class_hours),6)))
    write("platform_pools.csv", results)


def run():
    data = read_outages()
    summaries, controls, budgets, daily, rolling = [], [], [], [], []
    for hold in HOLDS:
        rules = {}
        for label, left, right in [("calibration", START, SPLIT), ("holdout", SPLIT, END)]:
            starts, ends, machine, arrivals = bounded_intervals(data, hold, left, right)
            window = right - left
            hist, t, count = sweep(starts, ends, window)
            area = int(np.dot(np.arange(len(hist)), hist))
            arrived_at = count[np.searchsorted(t, arrivals, side="right") - 1]
            arrival_hist = np.bincount(arrived_at)
            observed_q99 = quantile(hist, 990)
            observed_q999 = quantile(hist, 999)
            summaries.append(dict(split=label, cap_minutes=hold, days=window//DAY, removals=len(arrivals),
                                  mean_busy=round(area/window, 6), wall_p99=observed_q99,
                                  wall_p999=observed_q999, arrival_p99=quantile(arrival_hist, 990),
                                  peak=int(max(count))))
            if label == "calibration":
                rules.update(wall99=observed_q99, wall999=observed_q999, arrival99=quantile(arrival_hist, 990),
                             poisson99=poisson_capacity(area/window, .99))
            for null_id, kind in enumerate(("day_preserved", "free_phase")):
                # Identical draws for a split and cap are unnecessary; resets make the controls deterministic.
                rng = np.random.default_rng(20261130 + (int(left != START)*2 + null_id) * 1000)
                q_values = []
                for rep in range(REPLICATES):
                    unit = DAY if kind == "day_preserved" else 1
                    offsets = rng.integers(0, window//unit, size=int(machine.max())+1) * unit
                    a, b = circular_shift(starts, ends, offsets[machine], window)
                    shifted_hist, _, _ = sweep(a, b, window)
                    assert int(np.dot(np.arange(len(shifted_hist)), shifted_hist)) == area
                    q = quantile(shifted_hist, 990)
                    q_values.append(q)
                    controls.append(dict(split=label, cap_minutes=hold, control=kind, replicate=rep,
                                         wall_p99=q, wall_p999=quantile(shifted_hist, 999),
                                         peak=len(shifted_hist)-1))
                if label == "calibration":
                    rules[kind + "99"] = int(np.median(q_values))
            if label == "holdout":
                rules["hindsight_wall99"] = observed_q99
                for rule, capacity in rules.items():
                    over, hours = histogram_metrics(hist, capacity)
                    over_arrivals = int((arrived_at > capacity).sum())
                    budgets.append(dict(cap_minutes=hold, rule=rule, standbys=capacity,
                                        fraction_time_over=round(over, 9), shortage_node_hours=round(hours, 6),
                                        arrivals_in_overloaded_state=over_arrivals, total_arrivals=len(arrivals)))
                for day in range(window//DAY):
                    a, b, _, _ = bounded_intervals(data, hold, left+day*DAY, left+(day+1)*DAY)
                    day_hist, _, _ = sweep(a, b, DAY)
                    for rule, capacity in rules.items():
                        over, hours = histogram_metrics(day_hist, capacity)
                        daily.append(dict(cap_minutes=hold,holdout_day=day+1,rule=rule,standbys=capacity,
                                          fraction_time_over=round(over, 9),shortage_node_hours=round(hours,6)))
                    end_history = left + day * DAY
                    a, b, _, _ = bounded_intervals(data, hold, end_history-7*DAY, end_history)
                    train_hist, _, _ = sweep(a, b, 7*DAY)
                    capacity = quantile(train_hist, 990)
                    over, hours = histogram_metrics(day_hist, capacity)
                    rolling.append(dict(cap_minutes=hold,holdout_day=day+1,lookback_days=7,
                                        standbys=capacity,fraction_time_over=round(over,9),
                                        shortage_node_hours=round(hours,6)))
    write("results.csv", summaries)
    write("phase_controls.csv", controls)
    write("capacity_rules.csv", budgets)
    write("daily_coverage.csv", daily)
    write("rolling_coverage.csv", rolling)
    compare_platforms(data, budgets)
    print(f"Replayed {len(data)} machine removals and {len(controls)} phase controls.")


if __name__ == "__main__":
    run()
