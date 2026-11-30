# How much standby capacity disappears when machine removals overlap?

**Vedant Thaker**  
Working paper · 30 November 2026

## Abstract

A warm spare can shorten a training interruption only if one is available when a machine leaves. How much reserve capacity does a fleet need when several machines leave close together? The evidence comes from a 29-day Google Borg trace with 8,957 recorded machine removals. In the replay, a machine that leaves draws one modeled reserve until it rejoins or an outside supplier replenishes the pool after a specified delay. With a 60-minute replenishment cap, 12 reserves cover the wall-time 99th percentile in the first 14 days. Over the next 15 days, demand exceeds 12 for 4.19% of elapsed time, leaving 277.95 node-hours uncovered. The held-out wall-time 99th percentile is 28. Independently shifting each machine’s intervals by whole days gives a median replay percentile of 17. Allowing shifts to any time of day brings it down to 12. Each machine spends exactly as long on reserve in both controls as it did in the original trace. The sampling rule matters too. In the recorded timeline, the 99th percentile is 120 when sampled immediately after removals and 28 when sampled by elapsed time. These figures describe reserve demand under the modeled replenishment rule. GPU failure rates and training downtime are outside the measurements.

## 1. Which shortage does a warm standby prevent?

Two clocks matter when a worker leaves a training run. One measures how long the runtime needs to hand off the role. Lao and colleagues report roughly 20 seconds of downtime when TrainMover transfers a role to an elastic or standby machine in their 1,024-GPU experiments [1]. They also describe how production operators reserve capacity. Wan and colleagues examine fault management and recovery on a large GPU platform [2]. The other clock measures how long the replacement remains occupied. A handoff may finish in twenty seconds, yet the spare may still be busy an hour later if the original worker has only just returned. The runtime must first find a free machine.

Departures on different machines need not be independent. Yigitbasi and colleagues found peaks and daily patterns when they measured temporal correlations in distributed-system traces [3]. Sebastio, Trivedi and Alonso characterized machine lifecycles in the 2011 Google trace and modeled the expected number of available machines [4]. A machine’s total time on reserve, however, does not tell us who else drew on the pool at the same moment. This replay shifts the timeline for each machine while keeping its occupied time fixed, then measures how far the upper tail of fleet demand moves. It also tests what a historical percentile covers when shortage is counted in elapsed time, arrivals or missing capacity.

## 2. From event records to a reserve ledger

Google’s public ClusterData 2011 version 2.1 machine-events shard [5] contains 37,780 records for 12,583 distinct machine identifiers. The initial timestamp has 12,477 ADD records, one for each machine present at initialization. Later records comprise 8,966 ADD, 8,957 REMOVE and 7,380 UPDATE events. The REMOVE events span 5,141 distinct machines. A machine can leave the cell for maintenance or because it failed. The record identifies the departure but gives no cause and names no affected training job.

Each REMOVE opens an interval during which the ledger charges the pool for one substitute. It stays open until the machine next appears in an ADD record or the replenishment cap H elapses after removal. The replay closes any interval still open at the end of observation. Once the external supplier replenishes the pool, one reserve becomes available even if the original machine is still absent. The replay sets H to 15, 60 or 240 minutes. A later ADD is visible for 8,860 removals. The other 97 have no observed return. The median interval to a known return is 16.64 minutes. It excludes the 97 unresolved cases and tells us nothing about supplier speed. The ledger applies the same rule to all workloads.

The documented start of the 29-day trace corresponds to a timestamp of 600 seconds. The first 14 days contain 3,823 removals and determine the fixed reserve budgets. The remaining 15 days contain 5,134 removals and test those budgets. A reservation that straddles the split still occupies a unit in the test period, although its arrival belongs to the earlier period. All intervals include their start and exclude their end. A unit released at the instant another reservation starts can serve both. The event sweep therefore applies all changes at a timestamp before recording the load.

At time t, N(t) is the number of open intervals and S is the available reserve capacity. The wall-time 99th percentile is the smallest S sufficient for at least 99% of elapsed time. To compute the arrival percentile, the replay samples N immediately after every removal, once all changes at that timestamp have taken effect. Time over capacity is the share of the observation window for which N(t) exceeds S. Uncovered node-hours measure the size of the deficit as well as its duration, integrating the positive part of N(t) minus S. A six-spare shortfall lasting 10 minutes contributes one uncovered node-hour. Together, these statistics describe offered demand on the pool. The calculation makes no decision about blocking a job, dropping a request or borrowing a spare from another tenant.

## 3. What survives when machines keep their own histories?

For each window, clip each machine’s occupied intervals to the window boundaries and join the end of the window to its start. On this artificial circle, shift all intervals from one machine by a single offset drawn independently for that machine. The whole-day control draws uniformly from the available integer-day offsets, preserving each machine’s time-of-day pattern. The free-phase control draws a uniform integer offset in microseconds, so an interval may move to any time of day. Intervals that wrap around the circle are split at the window boundary. In either control, each machine retains its occupied time and the circular spacing of its clipped intervals. Busy periods on different machines can now fall on different dates.

For each replenishment cap, Table 1 compares the observed holdout with 199 replays of each shift control. Each replay yields one percentile for the full 360-hour holdout. The reported range uses the nearest observed order statistics for the 2.5th and 97.5th percentiles of the 199 replay values. It measures variation over these rotations. Estimating variation across data centers would require observations from other sites.

| Cap, min | Mean busy | Observed wall p99 | Whole-day shift median (range) | Free-shift median (range) | Observed peak |
|---|---|---|---|---|---|
| 15 | 2.52 | 14 | 8 (8–9) | 7 (7–7) | 96 |
| 60 | 6.17 | 28 | 17 (16–18) | 12 (12–13) | 167 |
| 240 | 15.20 | 52 | 29 (28–32) | 25 (23–26) | 180 |

![Figure 1](figure.png)

Figure 1. The left panel compares the observed wall-time 99th percentile with the median percentile from each of the two machine-wise phase controls. The right panel shows uncovered node-hours on each held-out day for the 12-unit pool calibrated with a 60-minute replenishment cap.

With the cap at 60 minutes, every replay has the same mean of 6.17 busy units because the shifts conserve occupied time. The percentile never exceeded 18 in the 199 whole-day shifts or 13 in the free shifts. Keeping the time of day preserved some of the concentration in demand. Keeping the original dates preserved more. The rotations also disrupt weekday patterns, longer trends and bursts shared across machines on the same date. Coordinated maintenance, shared load, a logging practice and a hardware incident could all leave aligned records. The comparison cannot identify which produced them.

## 4. What did the historical percentile buy?

With a 60-minute cap, the calibration period averages 5.22 busy units and has a wall-time 99th percentile of 12. The held-out mean rises to 6.17, an increase of about 18%, while the upper percentile more than doubles to 28. Demand exceeds the 12-unit pool for 15.09 of the 360 held-out hours. At 1,135 of the 5,134 removals, fleet demand exceeds 12 after all events at that timestamp have been counted. The same shortage therefore appears in 22.11% of arrival observations but occupies 4.19% of elapsed time. The trace supplies no count of training jobs that would stop.

Table 2 holds the observed demand fixed and varies the reserve budget. Its last row uses hindsight and provides a reference for the other rules. At a 60-minute cap, the calibration arrival rule and the wall-time 99.9th-percentile rule both allocate 19 units. The stationary Poisson comparison assumes independent Poisson-style occupancy and takes the count percentile at the observed calibration mean. It yields 11 reserves, the same allocation as the median rule from shifted calibration histories. That agreement is specific to this trace.

| Rule at 60-minute cap | Reserves | Held-out time over capacity | Uncovered node-hours |
|---|---|---|---|
| Calibration mean, Poisson p99 | 11 | 5.19% | 296.63 |
| Calibration wall p99 | 12 | 4.19% | 277.95 |
| Calibration arrival p99 | 19 | 1.45% | 209.42 |
| Held-out wall p99, hindsight | 28 | 1.00% | 170.26 |

Even with hindsight, 28 reserves leave 170.26 node-hours uncovered while covering just over 99% of wall time. With 12 reserves, day 12 alone contributes 158.91 of the 277.95 uncovered node-hours. Ten of the 15 test days spend more than 1% of their time over capacity. Counting the thousands of removals as independent deployments would hide how much of the shortfall accumulated on a few days.

The rolling policy chooses each day’s capacity from the preceding seven full days. It uses only information available at the time. Over the holdout, it assigns an average of 25.33 reserves, spends 3.07% of the time over capacity and leaves 246.12 node-hours uncovered. On held-out day 12, the policy assigns 16 units. Its allocation rises to 63 on each of days 13–15. Much of the extra capacity arrives after the costly day. Because the rolling policy and the fixed 12-unit pool spend different reserve budgets, their totals cannot isolate the efficiency gained through adaptation.

## 5. Can any free machine fill the role?

So far, any free machine has been able to take any role. The removal records distinguish three anonymized hardware platforms, with normalized CPU values of 0.25, 0.5 and 1 in this shard. The sensitivity test gives each platform its own reserve pool and requires an exact platform match. This coarse match ignores memory differences within each class. It models one restriction on replacements. The records do not tell us how many actual roles could migrate across platforms.

Keep the total number of reserves at the wall-p99 budget and allocate them one at a time using the calibration segment. An extra slot saves one node-hour for every hour the class spends above its current capacity. The marginal saving cannot increase as the class receives more slots. Assigning each slot to the class with the largest saving therefore minimizes total historical uncovered node-time under the platform constraint. For a budget of 12, the three classes receive 1, 9 and 2 slots in ascending CPU order. The class-specific pools leave 336.98 node-hours uncovered on holdout, compared with 277.95 when roles can share all the reserves. One platform can have idle reserves while another runs short. At the 15-minute cap, the platform constraint raises shortage from 105.99 to 137.47 node-hours. At the 240-minute cap, it raises shortage from 373.61 to 414.07 node-hours.

## 6. Limits and reproducibility

The trace covers one mixed-workload Borg cell in May 2011. It lets us examine dependence between recorded departures. It provides no measurements of accelerator failures, cluster topology, modern workload placement, role-specific warmup or training throughput. In the model, every removal requests a reserve, any available reserve can be acquired immediately, replenishment takes at most a fixed time and all standby resources stay healthy. Further failures, a saturated external supplier or rack-level compatibility requirements could increase demand. A production evaluation would need the reason for each removal, the affected roles, reserve acquisition and release timestamps, and the amount of work delayed. Evaluating an individual training job would also require mapping removals in the cell to that job.

The artifact includes the unmodified Google input and its checksum, the event sweep, all control runs, daily coverage and an independent reconstruction of the main 60-minute result. Run `python run.py` to regenerate the six result tables and `python -m unittest -v` to run the tests. A separate pure-Python sweep reads the raw trace and checks the principal count, peak and shortage. Other tests cover simultaneous endpoints, reservations carried across the split and invariance when all machines share a rotation. Even with identical occupied machine-time, the replays give very different estimates of how many reserves the upper tail of demand requires. To interpret a reliability claim, a reader needs the timing relationship among events, the replenishment horizon, the rule for matching a spare to a role and the denominator used to count shortages.

## Author contributions and writing assistance

Vedant Thaker designed the study and analyzed the results. He selected the research directions and supplied the brief and writing references. OpenAI Codex assisted with the methods, code, literature review and drafting. A local Qwen2.5 model suggested language edits throughout the manuscript.

## References

[1] C. Lao et al. TrainMover: An Interruption-Resilient Runtime for ML Training. 20th USENIX Symposium on Operating Systems Design and Implementation, 2026. https://www.usenix.org/conference/osdi26/presentation/lao

[2] B. Wan et al. Robust LLM Training Infrastructure at ByteDance. ACM Symposium on Operating Systems Principles, 2025. https://arxiv.org/abs/2509.16293

[3] N. Yigitbasi, M. Gallet, D. Kondo, A. Iosup and D. Epema. Analysis and modeling of time-correlated failures in large-scale distributed systems. IEEE/ACM International Conference on Grid Computing, 2010. https://doi.org/10.1109/GRID.2010.5697961

[4] S. Sebastio, K. S. Trivedi and J. Alonso. Characterizing machines lifecycle in Google data centers. Performance Evaluation, 2018. https://doi.org/10.1016/j.peva.2018.08.001

[5] Google, with trace documentation by John Wilkes and Charles Reiss. ClusterData 2011, version 2.1. Borg cluster traces and accompanying documentation. Data licensed under Creative Commons Attribution 4.0 International. https://github.com/google/cluster-data/blob/master/ClusterData2011_2.md
