# How much standby capacity disappears when machine removals overlap?

**Vedant Thaker**  
Working paper · 30 November 2026

## Abstract

A warm replacement can shorten a training interruption only if one is available when a machine leaves. This study asks how much reserve demand depends on machines leaving together. The evidence is a 29-day Google Borg trace with 8,957 recorded machine removals. A removed machine draws one modeled reserve until it rejoins or an external supplier replenishes capacity after a specified delay. With a 60-minute replenishment cap, the wall-time 99th percentile in the first 14 days calls for 12 reserves. In the next 15 days, demand exceeds 12 for 4.19% of elapsed time and leaves 277.95 node-hours uncovered. The observed held-out 99th percentile is 28. Shifting each machine's recorded intervals by independently sampled whole days reduces the median replay percentile to 17. Allowing any phase reduces it to 12. Both transformations preserve every machine's occupied time. Even at the observed chronology, the 99th percentile seen immediately after a removal is 120, compared with 28 at an arbitrary time. These differences quantify how event alignment and the choice of denominator affect a reserve estimate. They do not measure GPU failure rates or training downtime.

## 1. Which shortage does a warm standby prevent?

A runtime can replace a departing worker quickly and still face a long wait for a free machine. Lao and colleagues demonstrate that TrainMover can move a role to an elastic or standby machine with roughly 20 seconds of downtime in their reported 1,024-GPU experiments [1]. Their paper also describes production practices for setting aside capacity. Wan and colleagues study recovery and fault management on a large GPU platform [2]. The spare-count question belongs upstream of runtime handoff. A replacement that handles one role in twenty seconds may remain occupied for much longer if the original worker takes an hour to return.

Dependence among events is an established issue in computing reliability. Yigitbasi and colleagues measured temporal correlations, including peaks and daily patterns, across distributed-system traces [3]. Sebastio, Trivedi and Alonso used the 2011 Google trace to characterize machine lifecycles and model expected available machine counts [4]. Recording how long each machine draws on the reserve tells us little about whether other machines need one at the same time. We compare the original timeline with shifted timelines that keep each machine's occupied time intact. How far does the upper tail of fleet demand move? It then asks whether a historical percentile covers time, arrivals and the quantity of missing capacity equally well.

## 2. From event records to a reserve ledger

The source is Google's public ClusterData 2011 version 2.1 machine-events shard [5]. It contains 37,780 records and 12,583 distinct machine identifiers. At the initial timestamp, 12,477 ADD records describe machines present at initialization. After initialization the shard contains 8,966 ADD, 8,957 REMOVE and 7,380 UPDATE records. The REMOVE records involve 5,141 distinct machines. A removal says that a machine left the cell. Both maintenance and failures can generate one. The shard supplies neither a root cause nor an association with a particular training job.

For each removal, the ledger opens one interval. Its end is the earliest of that machine's next ADD, a replenishment cap H after the removal, or the observation endpoint. A machine already has a substitute while that interval is open. A replacement received from outside the measured cell is assumed to restore one unit of reserve capacity even if the original machine has yet to return. Caps of 15, 60 and 240 minutes are design settings. Of the recorded removals, 8,860 have a subsequent ADD and 97 have no observed return. The median interval to a known return is 16.64 minutes. This conditional median excludes the 97 unresolved cases. It does not measure supplier speed. All REMOVE records are treated identically regardless of workload.

The 29-day clock starts at the documented trace timestamp of 600 seconds. The first 14 days, with 3,823 removals, set the fixed budgets. The final 15 days, with 5,134 removals, evaluate them. A reservation open at the split carries into the test window. Its start is counted only in the earlier window. Half-open intervals ensure that a release and a new reservation at exactly the same instant can use one slot. The sweep groups simultaneous changes before evaluating load.

Let N(t) count open intervals and let S be the number of available reserves. The wall-time 99th percentile is the smallest S that covers at least 99% of elapsed time. The arrival percentile instead samples N immediately after each removal, including all changes at that timestamp. The fraction of time over capacity counts the duration for which N(t) exceeds S. Uncovered node-hours integrate the positive part of N(t) minus S. A 10-minute deficit of six spares therefore contributes one uncovered node-hour. These statistics describe offered demand. They do not simulate a decision to block a job, drop a request or borrow a spare from another tenant.

## 3. What survives when machines keep their own histories?

Within each evaluation window, place each machine's clipped interval history on a circle of the window's duration. Rotate every interval belonging to a machine by the same independently drawn offset. A whole-day shift samples uniformly from the possible integer-day offsets. It retains each machine's clock-of-day pattern. A free shift samples a uniform integer number of microseconds and can move an interval to any time of day. Intervals that wrap are split at the boundary. Both controls retain the occupied duration of every machine and the spacing of its clipped intervals around the circle. Neither preserves the common date of a busy period across different machines. Circle construction is a statistical control with an artificial window boundary.

Table 1 compares observed held-out occupancy with 199 replays per control and cap. Each simulated percentile is calculated using the full 360-hour holdout. Ranges are the 2.5th and 97.5th percentiles of the 199 replay statistics using nearest observed order statistics. They describe the specified rotations and do not estimate uncertainty across data centers.

| Cap, min | Mean busy | Observed wall p99 | Whole-day shift median (range) | Free-shift median (range) | Observed peak |
|---|---|---|---|---|---|
| 15 | 2.52 | 14 | 8 (8–9) | 7 (7–7) | 96 |
| 60 | 6.17 | 28 | 17 (16–18) | 12 (12–13) | 167 |
| 240 | 15.20 | 52 | 29 (28–32) | 25 (23–26) | 180 |

![Figure 1](figure.png)

Figure 1. Left, the observed wall-time 99th percentile and median percentiles across the two machine-wise phase controls. Right, uncovered node-hours by held-out day for the 12-unit pool calibrated with a 60-minute replenishment cap.

At 60 minutes the mean stays at 6.17 under every replay because the total occupied time is invariant. All 199 whole-day shifts produced a percentile of 18 or less. All free shifts produced 13 or less. Preserving the time of day retained part of the observed concentration, and preserving the date alignment retained more. The shifts also break weekday patterns, longer trends and common-date bursts. The comparison cannot distinguish coordinated maintenance from common load, logging practice or a hardware incident. All would appear as aligned records in this test.

## 4. What did the historical percentile buy?

With a 60-minute cap, the calibration mean is 5.22 and its wall-time 99th percentile is 12. The corresponding held-out mean increases to 6.17, about 18%. The upper percentile more than doubles to 28. A pool sized using 12 is over capacity for 15.09 of the 360 held-out hours. At 1,135 of the 5,134 removal records, the post-event fleet load exceeds 12. That is 22.11% of arrival observations against 4.19% of elapsed time. Neither fraction tells how many training jobs would stop.

Table 2 reprices the same held-out load under several budgets. The last row uses held-out information and serves as a descriptive reference. The calibration arrival-based and wall-time 99.9th-percentile rules happen to select the same 19 units in the 60-minute case. The stationary Poisson comparison calculates a count percentile at the observed calibration mean. It assumes independent Poisson-style occupancy and gives 11 reserves. Its agreement with the median shifted-training rule is specific to these data.

| Rule at 60-minute cap | Reserves | Held-out time over capacity | Uncovered node-hours |
|---|---|---|---|
| Calibration mean, Poisson p99 | 11 | 5.19% | 296.63 |
| Calibration wall p99 | 12 | 4.19% | 277.95 |
| Calibration arrival p99 | 19 | 1.45% | 209.42 |
| Held-out wall p99, hindsight | 28 | 1.00% | 170.26 |

The 28-unit hindsight reference covers just over 99% of wall time and still leaves 170.26 node-hours uncovered. Within the 12-unit experiment, day 12 alone accounts for 158.91 of the 277.95 uncovered node-hours. Ten of the 15 test days exceed a 1% time-shortage threshold. Treating thousands of removals as independent deployment replicates would obscure this concentration.

A second policy sets each day's capacity from the preceding seven full days, using only information already available. It averages 25.33 reserves, with 3.07% of time over capacity and 246.12 uncovered node-hours. It deploys 16 units on held-out day 12, then 63 on each of days 13–15. The delayed response spends much of the additional reserve budget after the costly day. A rolling estimate and a fixed 12-unit pool use different budgets; their totals do not isolate an efficiency gain from adaptation.

## 5. Can any free machine fill the role?

The preceding ledger treats machines as interchangeable. The removal records name three anonymized hardware platforms, corresponding in this shard to normalized CPU values of 0.25, 0.5 and 1. A sensitivity test assigns a separate pool to each platform and requires an exact platform match. This deliberately coarse constraint ignores memory differences within each class. It is a model of replacement compatibility. It does not show how many real roles could migrate across these machines.

Hold the total at the wall-p99 budget. On the calibration segment, assign each additional slot to the class where it would remove the most uncovered node-time. Within a class that marginal benefit is exactly the duration for which load exceeds its current capacity. The returns decrease with every added slot, so this greedy allocation minimizes total historical uncovered node-time under the class constraint. With 12 units, the allocation is 1, 9 and 2 slots in ascending CPU order. On holdout it leaves 336.98 uncovered node-hours, compared with 277.95 for the fungible pool. Some reserves can sit idle while another platform runs short. At the 15- and 240-minute caps, strict pooling by platform raises the corresponding shortage from 105.99 to 137.47 and from 373.61 to 414.07 node-hours.

## 6. Limits and reproducibility

These results use one mixed-workload Borg cell from May 2011. Its events can test a dependence-sensitive calculation without supplying accelerator failures, topology, modern workload placement, role-specific warmup time or training throughput. The model assumes a reserve request for every removal, immediate acquisition if capacity is available, a deterministic maximum replenishment time and healthy standby resources. Secondary failures, a saturated external supplier or rack-level compatibility could increase demand. A production study would need removal causes, affected roles, reserve acquisition and release timestamps, and the amount of work delayed. A study that targeted a particular training job would also need to identify which cell removals actually touched that job.

The artifact includes the unmodified, checksummed Google input, the event sweep, all control runs, per-day coverage and an independent reconstruction of the main 60-minute result. Run `python run.py` to regenerate the six result tables and `python -m unittest -v` for the tests. A separate pure-Python sweep checks the key count, peak and shortage against the raw trace. Further checks cover simultaneous endpoints, boundary carry-in, and invariance under common rotation. What the trace establishes is that identical occupied machine-time can support very different tail capacity estimates. A reliability claim needs to say which event alignment, replenishment horizon, compatibility rule and denominator it assumes.

## Research and writing assistance

Vedant Thaker selected the research directions and provided the project brief and writing references. OpenAI Codex assisted with the study design, code, analysis, literature review and manuscript. A locally run Qwen2.5 model provided wording suggestions for the abstract and introduction. Numerical claims were checked against the archived results.

## References

[1] C. Lao et al. TrainMover: An Interruption-Resilient Runtime for ML Training. 20th USENIX Symposium on Operating Systems Design and Implementation, 2026. https://www.usenix.org/conference/osdi26/presentation/lao

[2] B. Wan et al. Robust LLM Training Infrastructure at ByteDance. ACM Symposium on Operating Systems Principles, 2025. https://arxiv.org/abs/2509.16293

[3] N. Yigitbasi, M. Gallet, D. Kondo, A. Iosup and D. Epema. Analysis and modeling of time-correlated failures in large-scale distributed systems. IEEE/ACM International Conference on Grid Computing, 2010. https://doi.org/10.1109/GRID.2010.5697961

[4] S. Sebastio, K. S. Trivedi and J. Alonso. Characterizing machines lifecycle in Google data centers. Performance Evaluation, 2018. https://doi.org/10.1016/j.peva.2018.08.001

[5] Google, with trace documentation by John Wilkes and Charles Reiss. ClusterData 2011, version 2.1. Borg cluster traces and accompanying documentation. Data licensed under Creative Commons Attribution 4.0 International. https://github.com/google/cluster-data/blob/master/ClusterData2011_2.md
