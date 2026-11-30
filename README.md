# Event-time and wall-time percentiles in the 2011 Google Borg trace

**Vedant Thaker · Preprint, not peer reviewed · 30 November 2026**

A replacement pool can cover 99% of elapsed time while more than 1% of departures arrive during shortages. In the last 15 days of Google's 2011 Borg trace, the 99th percentile was 28 occupied reserves over elapsed time, 119 immediately before a removal, and 120 immediately after it. These numbers assume that each removal draws one substitute until the machine returns or one hour elapses.

[Read the manuscript](manuscript.pdf) · [Markdown edition](manuscript.md) · [Figure](figure.png) · [Exact Borg results](sampling_rules.csv) · [GPU-server cross-check](gpu_sampling.csv)

![Borg holdout exceedance by sampling clock and sensitivity to request selection](figure.png)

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

StepFun documents 400 sampled GPU servers with faults recorded on 231. Over 344 complete days there are 565 positive-duration all-class episode starts at 524 timestamps. At one hour the p99 of 9 depends on a single eight-start batch at day 145.9442. Each server in the batch receives its final load, so the sixth-highest observation (rank 560 of 565) belongs to this timestamp. The released times have 8.64-second precision. Giving each timestamp one vote, or counting the starts one at a time after releases, gives a p99 of 6. The exceedance fraction measures offered demand at arrival. It cannot tell which handoffs a real pool would deny. Each server can occupy at most one reserve at a time across overlapping faults. The released timestamps describe faults and repairs. Neither input contains actual standby acquisition or release transactions.

## Reproduce

Use Python 3.11 with NumPy 1.26.0. The two source traces are bundled and the scripts verify their SHA-256 hashes before analysis. From this directory:

```shell
python -m pip install -r requirements.txt
python run.py
python sampling.py
python -m unittest -v
```

`run.py` writes six tables for descriptive statistics, history-based sizing and phase-shift controls. `sampling.py` writes five tables for exact clock comparisons, the exceedance curve, single-day deletions, Bernoulli selection of removals and the GPU-server replication. The thinning uses NumPy's default PCG64 generator with seed 312027. Within each of the 199 replicates, the same full-trace uniform variates select nested subsets at all four request probabilities and all four horizons. An independent Python reconstruction of the raw Borg records verifies all three headline clock percentiles, peak occupancy and uncovered node-hours.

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

ACM SIGMETRICS 2027, Measurement & Applied Modeling. The winter round lists abstract registration on January 4, 2027 and paper submission on January 11, 2027, both at 23:59 Anywhere on Earth. The public working paper carries its author's name. The track uses double-anonymous review. [Official call and submission rules](https://www.sigmetrics.org/sigmetrics2027/pages/cfp.html)

[Download the latest preprint](https://github.com/VEDANT1602/standby-capacity-replay/releases/latest)
