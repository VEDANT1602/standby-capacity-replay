"""Compare sampling rules and vary the modeled fraction of removals drawing a spare."""
from collections import Counter, defaultdict
from decimal import Decimal
import hashlib
import json

import numpy as np

import run


CAPS = (15, 60, 240, None)
REQUEST_FRACTIONS = (0.10, 0.25, 0.50, 0.75)
SEED = 312027
GPU_HASH = "5871b881b341c9526223c025eda3a9bd2f0f875cf8d53441688ccd953e11b80d"


def distributions(starts, ends, left, right, cap_minutes):
    """Return occupancy histograms on four sampling schemes over [left, right)."""
    if cap_minutes is not None:
        ends = np.minimum(ends, starts + cap_minutes * run.MINUTE)
    if np.any(ends < starts):
        raise ValueError("An interval ends before it starts.")
    overlap = (starts < right) & (ends > left)
    a = np.maximum(starts[overlap], left) - left
    b = np.minimum(ends[overlap], right) - left
    wall_hist, _, _ = run.sweep(a, b, right - left)
    arrivals = starts[(starts >= left) & (starts < right)]
    if not len(arrivals):
        raise ValueError("An arrival percentile needs a window with at least one start.")
    stamps, multiplicity = np.unique(arrivals, return_counts=True)
    starts_sorted, ends_sorted = np.sort(starts), np.sort(ends)

    def states(side):
        # Equal endpoints are either all pending or all effective. Carry-in at the
        # left boundary is measured against absolute timestamps.
        return (np.searchsorted(starts_sorted, stamps, side=side)
                - np.searchsorted(ends_sorted, stamps, side=side))

    pre, post = states("left"), states("right")
    pre_hist = np.zeros(pre.max() + 1, dtype=np.int64)
    post_hist = np.zeros(post.max() + 1, dtype=np.int64)
    np.add.at(pre_hist, pre, multiplicity)
    np.add.at(post_hist, post, multiplicity)
    return wall_hist, pre_hist, post_hist, np.bincount(post), multiplicity


def measure(starts, ends, left, right, cap_minutes):
    wall_hist, pre_hist, post_hist, unique_hist, multiplicity = distributions(
        starts, ends, left, right, cap_minutes)
    return dict(starts=int(multiplicity.sum()), unique_stamps=len(multiplicity),
                largest_batch=int(multiplicity.max()),
                wall_p99=run.quantile(wall_hist, 990),
                pre_event_p99=run.quantile(pre_hist, 990),
                post_event_p99=run.quantile(post_hist, 990),
                unique_post_p99=run.quantile(unique_hist, 990))


def borg_clock_diagnostic(data):
    starts, ends = data[:, 0], data[:, 1]
    full = distributions(starts, ends, run.SPLIT, run.END, 60)
    wall, _, post, _, _ = full
    curve = [dict(capacity=k, fraction_time_above=wall[k+1:].sum() / wall.sum(),
                  fraction_events_above=post[k+1:].sum() / post.sum())
             for k in range(max(len(wall), len(post)))]
    run.write("sampling_curve.csv", curve)
    leave_out = []
    for i in range(15):
        left = run.SPLIT + i * run.DAY
        day = distributions(starts, ends, left, left + run.DAY, 60)
        row = dict(excluded_holdout_day=i + 1)
        for name, total, excluded in zip(("wall_p99", "pre_event_p99", "post_event_p99"), full, day):
            remaining = total.copy()
            remaining[:len(excluded)] -= excluded
            assert remaining.min() >= 0
            row[name] = run.quantile(remaining, 990)
        leave_out.append(row)
    run.write("leave_day_out.csv", leave_out)


def borg_sensitivity(data):
    exact = []
    for label, left, right in (("calibration", run.START, run.SPLIT),
                               ("holdout", run.SPLIT, run.END)):
        for cap in CAPS:
            row = measure(data[:, 0], data[:, 1], left, right, cap)
            exact.append(dict(split=label, cap_minutes=cap or "until_return", **row))
    run.write("sampling_rules.csv", exact)

    # One uniform draw per removal. Fractions are nested and the same masks are
    # used for every cap. Thin the full timeline before handling carry-in.
    rng = np.random.default_rng(SEED)
    replicates = []
    for i in range(run.REPLICATES):
        u = rng.random(len(data))
        for fraction in REQUEST_FRACTIONS:
            selected = data[u < fraction]
            for cap in CAPS:
                row = measure(selected[:, 0], selected[:, 1], run.SPLIT, run.END, cap)
                replicates.append(dict(replicate=i, request_probability=fraction,
                                       cap_minutes=cap or "until_return", **row))
    run.write("request_sensitivity.csv", replicates)
    return exact, replicates


def unavailable_episodes(records):
    """Union positive-duration active faults per server, grouping tied log times."""
    changes = defaultdict(Counter)
    for record in records:
        timestamp = Decimal(record["event_time"]) * run.DAY
        if timestamp != timestamp.to_integral_value():
            raise ValueError("Source event time cannot be represented in microseconds.")
        sign = {"fault_start": 1, "fault_end": -1}[record["event_type"]]
        changes[record["node_id"]][int(timestamp)] += sign
    episodes = []
    for server in changes.values():
        active = 0
        for timestamp, delta in sorted(server.items()):
            after = active + delta
            if after < 0:
                raise ValueError("A server fault ended before it started.")
            if not active and after:
                start = timestamp
            if active and not after:
                episodes.append((start, timestamp))
            active = after
        if active:
            raise ValueError("The trace ends with an unclosed server fault.")
    return np.array(sorted(episodes), dtype=np.int64)


def serialized_gpu_post_p99(starts, ends, left, right, cap_minutes):
    """Order positive-duration starts after all releases at the same timestamp."""
    releases = ends if cap_minutes is None else np.minimum(ends, starts + cap_minutes * run.MINUTE)
    in_window = starts[(starts >= left) & (starts < right)]
    stamps, counts = np.unique(in_window, return_counts=True)
    # At each stamp, remove all releases before any new start takes a slot.
    before_first = (np.searchsorted(np.sort(starts), stamps, side="left")
                    - np.searchsorted(np.sort(releases), stamps, side="right"))
    levels = np.concatenate([base + np.arange(1, size + 1) for base, size in zip(before_first, counts)])
    return run.quantile(np.bincount(levels), 990)


def read_gpu_trace():
    path = run.ROOT / "stepfun" / "fault_trace.json"
    if hashlib.sha256(path.read_bytes()).hexdigest() != GPU_HASH:
        raise ValueError("Unexpected StepFun trace SHA-256.")
    records = json.loads(path.read_text(encoding="utf-8"), parse_float=Decimal)
    start_day = int(min(r["event_time"] for r in records).to_integral_value(rounding="ROUND_CEILING"))
    end_day = int(max(r["event_time"] for r in records).to_integral_value(rounding="ROUND_FLOOR"))
    return records, start_day, end_day


def gpu_batch_influence():
    """Omit one timestamp's readings at a time, keeping its faults in the load history."""
    records, start_day, end_day = read_gpu_trace()
    starts, ends = unavailable_episodes(records).T
    ends = np.minimum(ends, starts + 60 * run.MINUTE)
    observed = starts[(starts >= start_day * run.DAY) & (starts < end_day * run.DAY)]
    stamps, counts = np.unique(observed, return_counts=True)
    loads = [np.count_nonzero((starts <= t) & (ends > t)) for t in stamps]
    hist = np.zeros(max(loads) + 1, dtype=np.int64)
    np.add.at(hist, loads, counts)
    rows = []
    for stamp, batch, load in zip(stamps, counts, loads):
        remaining = hist.copy()
        remaining[load] -= batch
        rows.append(dict(omitted_day=f"{stamp / run.DAY:.4f}", omitted_starts=int(batch),
                         post_load=int(load), remaining_starts=int(remaining.sum()),
                         remaining_post_p99=run.quantile(remaining, 990)))
    return rows


def gpu_comparison():
    records, start_day, end_day = read_gpu_trace()
    rows = []
    for label, selected in (("all_fault_classes", records),
                            ("GPU_class_only", [r for r in records if r["fault_type"]["Class"] == "GPU"])):
        starts, ends = unavailable_episodes(selected).T
        for cap in CAPS:
            metrics = measure(starts, ends, start_day * run.DAY, end_day * run.DAY, cap)
            metrics["serialized_post_p99"] = serialized_gpu_post_p99(
                starts, ends, start_day * run.DAY, end_day * run.DAY, cap)
            rows.append(dict(classes=label, left_day=start_day, right_day=end_day,
                             total_episodes=len(starts), cap_minutes=cap or "until_return", **metrics))
    return rows


if __name__ == "__main__":
    data = run.read_outages()
    exact, replicates = borg_sensitivity(data)
    borg_clock_diagnostic(data)
    gpu_rows = gpu_comparison()
    run.write("gpu_sampling.csv", gpu_rows)
    run.write("gpu_timestamp_influence.csv", gpu_batch_influence())
    print(f"Wrote {len(exact)} Borg and {len(gpu_rows)} GPU-trace clock comparisons "
          f"and {len(replicates)} thinned Borg replays.")
