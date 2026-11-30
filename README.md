# Modeled standby demand at individual departures and burst starts in Google's 2011 Borg trace

**Vedant Thaker · Preprint, not peer reviewed · 30 November 2026**

In the last 15 days of the Borg trace, the 99th percentile was 119 occupied spares just before individual departures and 28 over elapsed time. Taking only the first reading in each burst gave 104 if consecutive departures up to ten seconds apart belonged to the same burst, but only 20 at a one-minute gap. The load history is identical in each comparison. This replay assigns one spare per removal until the machine returns or one hour elapses.

[Read the manuscript](manuscript.pdf) · [Markdown edition](manuscript.md) · [Departure gaps and occupancy](removal_gaps.csv) · [Every burst threshold](burst_sensitivity.csv) · [Figure](figure.png) · [Borg results](sampling_rules.csv) · [GPU-server tie conventions](gpu_sampling.csv) · [All 524 timestamp omissions](gpu_timestamp_influence.csv)

![Borg coverage by sampling clock and the pre-load percentile at six burst gap limits](figure.png)

## What changes the result

| Trace and assumed request duration | Elapsed-time p99 | Pre-request p99 | Post-request p99 |
|---|---:|---:|---:|
| Borg removal, up to 15 minutes | 14 | 68 | 69 |
| Borg removal, up to 60 minutes | 28 | 119 | 120 |
| Borg removal, up to 240 minutes | 52 | 139 | 140 |
| Borg removal, until return or observation end | 142 | 213 | 214 |
| StepFun server fault episode, any class, up to 60 minutes | 1 | 4 | 9 (one eight-start batch) |
| StepFun server fault episode, any class, until repair | 31 | 32 | 33 |
| StepFun server fault episode, GPU class only, up to 60 minutes | 1 | 1 | 3 |

The Borg holdout contains 5,134 removals at distinct timestamps. At the one-hour cap, 28 reserves cover 99.001% of elapsed time but 8.92% of removals still see demand above 28. Across 199 independent selections where each removal has a 25% chance of requesting a substitute, median wall-time and post-request p99 fall to 8 and 30. The gap survives each single-day deletion, although its magnitude changes. [Exceedance curve](sampling_curve.csv) · [All thinning draws](request_sensitivity.csv) · [Leave-one-day-out results](leave_day_out.csv)

The 5,133 within-holdout gaps range from 6 microseconds to 35.74 minutes. The median is 113.89 seconds. The burst analysis groups the full trace by adjacent gaps, then samples immediately before each first departure whose timestamp falls in the holdout. The gap across the split was 498.09 seconds. Every threshold tested leaves the first holdout removal at the head of a new burst.

| Largest gap joining two removals | Number of burst starts | Pre-departure p99 at burst starts |
|---|---:|---:|
| 1 microsecond | 5,134 | 119 |
| 1 millisecond | 5,044 | 120 |
| 1 second | 4,889 | 122 |
| 10 seconds | 4,320 | 104 |
| 1 minute | 3,085 | 20 |
| 5 minutes | 1,509 | 13 |

At the one-minute limit, 52 individual departures saw at least 119 occupied spares immediately before they left. Of the 7,424 occupied-spare observations summed across those departures, 4,409 (59.4%) originated in the same burst as the observed departure. A spare seen at several departures contributes once at each reading. Keeping every departure in the sample but counting only spares inherited from earlier bursts gave a p99 of 35. The trace lacks incident labels, so these gaps describe the timescale of clustering.

StepFun documents 400 sampled GPU servers with faults recorded on 231. Across 344 complete days the replay has 565 episode starts at 524 timestamps. Under the one-hour cap, the elapsed-time p99 is 1. The request-weighted p99 of 9 depends on eight starts at day 145.9442. All eight receive the same batch-end reading, which takes up the eight highest ranks in the sample. Omitting that timestamp's readings gives 7 among 557 remaining starts. Omitting any other timestamp leaves 9. These checks retain all faults in the load history.

Giving each distinct timestamp one vote, or counting starts one at a time after releases, gives a p99 of 6 with all the data. The timestamps have 8.64-second resolution. The GPU comparison shows only the direction of the one-hour gap. The counts describe demand on the modeled pool. The log records neither standby purchases nor individual handoffs.

## Reproduce

Use Python 3.11 with NumPy 1.26.0. The two source traces are bundled and the scripts verify their SHA-256 hashes before analysis. From this directory:

```shell
python -m pip install -r requirements.txt
python run.py
python sampling.py
python bursts.py
python -m unittest -v
```

`run.py` writes six tables for descriptive statistics, history-based sizing and phase-shift controls. `sampling.py` writes six tables covering the Borg clock comparisons, exceedance curve, daily omissions and random selection of removals, plus the StepFun clock comparisons and timestamp omissions. The random selections use NumPy's default PCG64 generator with seed 312027. Within each of the 199 repetitions, the same full-trace uniform draws select nested subsets at all four request probabilities and all four horizons. The tests reconstruct the three Borg percentiles, peak occupancy and uncovered node-hours from the original records. An independent loop over the raw StepFun events verifies the percentile for each timestamp omission.

`bursts.py` writes the 5,134 holdout timestamps and their prior gaps in microseconds, plus each pre- and post-departure load. Its second output gives the number of burst starts, their pre-load p99, and the earlier-burst contribution when every removal gets a reading. A burst can last longer than the gap limit because adjacent departures are joined in sequence. Independent tests pair removals with returns by reading the raw file in reverse and verify both tables. A small fixture covers a burst spanning the holdout boundary and a release exactly coincident with a removal.

To redraw the figure:

```shell
python -m pip install -r requirements-plot.txt
python make_figure.py
```

## Additional analyses

| File | Measurement |
|---|---|
| [results.csv](results.csv) | Mean, wall-time and post-arrival percentiles, and peak by horizon and split |
| [phase_controls.csv](phase_controls.csv) | All 2,388 independent machine-wise rotations, by cap, split and shift rule |
| [capacity_rules.csv](capacity_rules.csv) | Retrospective and calibration-based fixed budgets |
| [daily_coverage.csv](daily_coverage.csv) | Daily time over capacity and uncovered node-hours |
| [rolling_coverage.csv](rolling_coverage.csv) | Daily capacity based on seven preceding complete days |
| [platform_pools.csv](platform_pools.csv) | Shared and platform-dedicated reserve pools at equal total capacity |

## Source data

- **Google.** [Bundled machine-events shard](machine_events.csv.gz), released as `part-00000-of-00001.csv.gz`. SHA-256 `fc44b8d2b33a96a261382488789855be7a0ce338888c99930ff45cb592249664`. Trace documentation by John Wilkes and Charles Reiss. The shard is unmodified. [ClusterData 2011 v2.1 documentation](https://github.com/google/cluster-data/blob/master/ClusterData2011_2.md) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- **StepFun.** [Bundled fault records](stepfun/fault_trace.json) from the authors of InfiniteHBD, upstream commit `7aacdc8c3d2352c5b784bc0ea31756e1620daed1`. SHA-256 `5871b881b341c9526223c025eda3a9bd2f0f875cf8d53441688ccd953e11b80d`. The original JSON is unmodified. Only complete days inside the published event span are used. [Pinned source and schema](https://github.com/stepfun-ai/InfiniteHBD-Trace/tree/7aacdc8c3d2352c5b784bc0ea31756e1620daed1) · [Bundled Apache-2.0 license](stepfun/LICENSE) · [Dataset paper](https://arxiv.org/abs/2502.03885)

## Submission target

ACM SIGMETRICS 2027, Measurement & Applied Modeling. The winter round lists abstract registration on January 4, 2027 and paper submission on January 11, 2027, both at 23:59 Anywhere on Earth. This public preprint carries its author's name. The track uses double-anonymous review. [Official call and submission rules](https://www.sigmetrics.org/sigmetrics2027/pages/cfp.html)

[Download the latest preprint](https://github.com/VEDANT1602/standby-capacity-replay/releases/latest)
