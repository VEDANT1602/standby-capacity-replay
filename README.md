# Modeled standby demand just before machine removals in Google's 2011 Borg trace

**Vedant Thaker · Preprint, not peer reviewed · 30 November 2026**

In the last 15 days of the Borg trace, the 99th percentile was 119 occupied spares immediately **before** a machine left. Over elapsed time it was 28. Adding the departing machine raised the arrival-time percentile by one, to 120. This replay assigns one spare per removal until the machine returns or one hour elapses. Google did not record actual spare requests.

[Read the manuscript](manuscript.pdf) · [Markdown edition](manuscript.md) · [Figure](figure.png) · [Borg results](sampling_rules.csv) · [GPU-server tie conventions](gpu_sampling.csv) · [All 524 timestamp omissions](gpu_timestamp_influence.csv)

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

StepFun documents 400 sampled GPU servers with faults recorded on 231. Across 344 complete days the replay has 565 episode starts at 524 timestamps. Under the one-hour cap, the elapsed-time p99 is 1. The request-weighted p99 of 9 depends on eight starts at day 145.9442. All eight receive the same batch-end reading, which takes up the eight highest ranks in the sample. Omitting that timestamp's readings gives 7 among 557 remaining starts. Omitting any other timestamp leaves 9. These checks retain all faults in the load history.

Giving each distinct timestamp one vote, or counting starts one at a time after releases, gives a p99 of 6 with all the data. The timestamps have 8.64-second resolution. The GPU comparison shows only the direction of the one-hour gap. The counts describe demand on the modeled pool. The log records neither standby purchases nor individual handoffs.

## Reproduce

Use Python 3.11 with NumPy 1.26.0. The two source traces are bundled and the scripts verify their SHA-256 hashes before analysis. From this directory:

```shell
python -m pip install -r requirements.txt
python run.py
python sampling.py
python -m unittest -v
```

`run.py` writes six tables for descriptive statistics, history-based sizing and phase-shift controls. `sampling.py` writes six tables covering the Borg clock comparisons, exceedance curve, daily omissions and random selection of removals, plus the StepFun clock comparisons and timestamp omissions. The random selections use NumPy's default PCG64 generator with seed 312027. Within each of the 199 repetitions, the same full-trace uniform draws select nested subsets at all four request probabilities and all four horizons. The tests reconstruct the three Borg percentiles, peak occupancy and uncovered node-hours from the original records. An independent loop over the raw StepFun events verifies the percentile for each timestamp omission.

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
