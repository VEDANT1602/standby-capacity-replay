"""Group adjacent Borg departures, then read the one-hour load at burst starts."""
import numpy as np

import run


# Traced time is integer microseconds. Zero is the distinct-timestamp baseline.
GAPS_US = (0, 1, 1000, run.US, 10 * run.US, run.MINUTE, 5 * run.MINUTE)


def p99(values):
    return run.quantile(np.bincount(values), 990)


def burst_summary(starts, ends, left, right, thresholds=GAPS_US):
    """Starts must be ordered and unique; ends are the uncapped return times."""
    starts = np.asarray(starts, dtype=np.int64)
    gaps = np.diff(starts)
    if np.any(gaps <= 0):
        raise ValueError("Expected one departure per distinct timestamp, in order.")
    releases = np.minimum(ends, starts + 60 * run.MINUTE)
    if np.any(releases < starts):
        raise ValueError("Negative holding time.")
    ii = np.arange(len(starts))
    inside = (starts >= left) & (starts < right)
    if not np.any(inside):
        raise ValueError("The observation window contains no departures.")
    order = np.sort(releases)
    # A release at t is still active immediately before t.
    before = ii - np.searchsorted(order, starts, side="left")
    after = ii + 1 - np.searchsorted(order, starts, side="right")
    pre99 = p99(before[inside])
    tail = inside & (before >= pre99)
    previous_gap = np.r_[-1, gaps]
    event_rows = [dict(start_us=int(starts[i]), previous_gap_us=int(previous_gap[i]),
                       previous_in_holdout=int(i > 0 and inside[i-1]),
                       pre_load=int(before[i]), post_load=int(after[i])) for i in ii[inside]]
    summaries = []
    for threshold in thresholds:
        # Partition the full trace: a burst can cross the calibration/holdout split.
        heads = np.r_[0, 1 + np.flatnonzero(gaps > threshold)]
        head_in_window = heads[inside[heads]]
        same = np.zeros(len(starts), dtype=np.int64)
        for head, stop in zip(heads, np.r_[heads[1:], len(starts)]):
            if stop - head < 2:
                continue
            part = slice(head, stop)
            group_ends = np.sort(releases[part])
            same[part] = ii[part] - head - np.searchsorted(group_ends, starts[part], side="left")
        prior = before - same
        assert np.all(prior >= 0) and not np.any(same[heads])
        group_id = np.searchsorted(heads, ii[inside], side="right") - 1
        window_counts = np.bincount(group_id, minlength=len(heads))
        summaries.append(dict(
            max_adjacent_gap_us=int(threshold), holdout_burst_heads=len(head_in_window),
            holdout_starts_in_cross_boundary_burst=int((starts[heads[group_id]] < left).sum()),
            largest_burst_with_head_in_holdout=int(window_counts[inside[heads]].max(initial=0)),
            pre_p99_at_heads=p99(before[head_in_window]) if len(head_in_window) else None,
            pre_p99_at_all_starts=p99(before[inside]), prior_bursts_p99_at_all_starts=p99(prior[inside]),
            tail_starts=int(tail.sum()), tail_preload_sum=int(before[tail].sum()),
            tail_same_burst_sum=int(same[tail].sum())))
    return event_rows, summaries


if __name__ == "__main__":
    starts, ends, _ = run.read_outages().T
    events, summaries = burst_summary(starts, ends, run.SPLIT, run.END)
    run.write("removal_gaps.csv", events)
    run.write("burst_sensitivity.csv", summaries)
    print(f"Wrote {len(events)} holdout departures and {len(summaries)} gap thresholds.")
