"""Check burst boundaries on a toy trace and reconstruct every archived row from raw events."""
from bisect import bisect_left
from collections import Counter
import csv
import gzip
import unittest

import numpy as np

from bursts import burst_summary
import run
from test_replay import archived


def nearest99(values):
    return sorted(values)[(99 * len(values) - 1) // 100]


class BurstTests(unittest.TestCase):
    def test_burst_crosses_split_and_release_coincides_with_removal(self):
        starts = np.array([0, 4, 5, 7, 12, 13])
        ends = np.array([5, 11, 9, 14, 14, 20])
        events, (two, all_one) = burst_summary(starts, ends, 5, 14, [2, 30])
        self.assertEqual([row['pre_load'] for row in events], [2, 2, 1, 2])
        self.assertEqual(events[0]['post_load'], 2)
        self.assertEqual((two['holdout_starts_in_cross_boundary_burst'], two['holdout_burst_heads'],
                          two['pre_p99_at_heads']), (2, 1, 1))
        self.assertEqual((all_one['holdout_burst_heads'], all_one['pre_p99_at_heads']), (0, None))

    def test_raw_holdout_departures_and_full_trace_bursts(self):
        # Match each REMOVE with the next ADD for that machine in reverse file order.
        with gzip.open(run.ROOT / 'machine_events.csv.gz', 'rt', newline='') as stream:
            records = list(csv.reader(stream))
        next_add, intervals = {}, []
        for stamp, unit, kind, *_ in reversed(records):
            t = int(stamp)
            if kind == '0':
                next_add[unit] = t
            if kind == '1':
                intervals.append((t, min(t + run.DAY // 24, next_add.get(unit, run.END))))
        intervals.sort()
        starts = [start for start, _ in intervals]
        self.assertEqual(len(set(starts)), len(starts))
        data = archived('removal_gaps.csv')
        occupied = {}
        first = bisect_left(starts, run.SPLIT)
        for i in range(first, len(starts)):
            t = starts[i]
            nearby = intervals[bisect_left(starts, t - run.DAY // 24):i+1]
            old = [a for a, b in nearby if a < t <= b]
            post = sum(a <= t < b for a, b in nearby)
            occupied[t] = old
            actual = {k: int(v) for k, v in data[i-first].items()}
            self.assertEqual(actual, dict(start_us=t, previous_gap_us=t-starts[i-1],
                                          previous_in_holdout=int(i>first), pre_load=len(old), post_load=post))
        self.assertEqual(len(data), len(occupied))
        tail_cutoff = nearest99([len(v) for v in occupied.values()])
        for row in archived('burst_sensitivity.csv'):
            numbers = {k: int(v) for k, v in row.items()}
            gap = numbers['max_adjacent_gap_us']
            counts, head_load, external, tail = Counter(), [], [], []
            previous, head, carried = None, None, 0
            for t in starts:
                if previous is None or t-previous > gap:
                    head = t
                previous = t
                if t < run.SPLIT:
                    continue
                if head < run.SPLIT:
                    carried += 1
                else:
                    counts[head] += 1
                old = occupied[t]
                if head == t:
                    head_load.append(len(old))
                external.append(sum(a < head for a in old))
                if len(old) >= tail_cutoff:
                    tail.append((len(old), sum(a >= head for a in old)))
            self.assertEqual(numbers, dict(
                max_adjacent_gap_us=gap, holdout_burst_heads=len(head_load),
                holdout_starts_in_cross_boundary_burst=carried,
                largest_burst_with_head_in_holdout=max(counts.values()), pre_p99_at_heads=nearest99(head_load),
                pre_p99_at_all_starts=tail_cutoff, prior_bursts_p99_at_all_starts=nearest99(external),
                tail_starts=len(tail), tail_preload_sum=sum(v for v, _ in tail),
                tail_same_burst_sum=sum(v for _, v in tail)))
