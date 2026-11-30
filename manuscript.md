# Event-time and wall-time percentiles for overlapping machine removals in Google's 2011 Borg trace

**Vedant Thaker**  
Preprint, not peer reviewed · 30 November 2026

## Abstract

A reserve pool can cover demand for nearly every minute and still run short when machines leave. I replayed Google's May 2011 Borg trace, assigning one spare per removal until return or one hour. In the holdout, 28 units covered demand for 99% of elapsed time. At removal timestamps, the 99th percentile was 120. Most of the gap was already present just before departure. A public GPU-server fault trace showed the same ordering on a different scale. Sizing for immediate handoffs calls for measuring outstanding demand when machines leave as well as over elapsed time.

## 1. A spare at the moment of departure

Consider a planner who promises to have enough standbys for 99% of a month. The planner might count the minutes when the pool can meet all outstanding demand. An operator handling a removal has a different record in hand, one row for each machine that left. Ten departures in a short burst contribute ten observations to that log. The burst may occupy only a few minutes on the planner's clock. Both can correctly report a 99th percentile and disagree about the size of the pool.

Google's 29-day Borg trace [1] makes the comparison possible at the original machine-event timestamps. Sebastio, Trivedi and Alonso previously used the same release to characterize machine lifecycles and model the expected number available at a given instant [2]. The quantity of interest here is the upper tail of simultaneous *modeled requests for replacements*. Actual handoff time answers yet another question. For example, Lao et al. report about 20 seconds of downtime across the interruptions tested by TrainMover at the 1,024-GPU scale [3]. A machine that takes over a role can remain occupied long after that handoff finishes.

This paper contributes three measurements. First, it reconstructs the reserve load at every removal and between removals, including the state immediately before the arriving machine can add to the count. Second, it varies both the replenishment horizon and the share of removals that request substitutes. Third, it repeats the clock comparison on public server-fault records from an LLM pretraining cluster, where both fault onset and repair are recorded [4, 5].

## 2. Building the Borg event history

The Google machine-events file describes one Borg cell in May 2011 using anonymized machine identifiers, platform labels, and normalized CPU and memory capacities [1]. Its 37,780 records cover 12,583 distinct identifiers. The first timestamp contains 12,477 ADD records. After initialization there are 8,966 ADD, 8,957 REMOVE and 7,380 UPDATE events. The 8,957 removals span 5,141 machines. A REMOVE marks departure from the cell. A planned maintenance operation and a hardware fault can both produce this entry [2].

The baseline assigns one substitute per removal. Its reservation starts at REMOVE and ends at the earlier of the next ADD for the same machine and a replenishment deadline H after removal. If observation ends first, the interval is censored there. Replenishment represents a spare supplied from outside the pool while the original machine may still be absent. A later ADD is visible for 8,860 removals. Their median time to return was 16.64 minutes. The remaining 97 have no recorded return, and the source contains no supplier delivery times. The experiment therefore compares 15-, 60- and 240-minute deadlines and an alternative that waits for the recorded return throughout the observation window.

The documented trace starts at timestamp 600 seconds [1]. The first 14 days, containing 3,823 removals, serve as the calibration window. The last 15 days, containing 5,134 removals, serve as the holdout. A reservation that starts before the split can still occupy a unit in the holdout. Its removal is counted only where it started.

Let N(t) be the number of open reservations. Intervals include their start and exclude their end. The wall-time p99 is the smallest integer capacity that covers N(t) for at least 99% of elapsed time. The event-time p99 gives equal weight to every recorded request. A *pre-event* observation reads the count before any changes at its timestamp. A *post-event* observation reads it after all starts and releases at that timestamp. A tied batch consequently supplies the same observation once per arriving request. Counting each distinct arrival timestamp just once is a separate diagnostic. An event above capacity means that the outstanding requests collectively exceed the modeled pool. The replay has no admission or queue policy that would identify which requests a real operator would deny. The event sweep sums exact durations in integer microseconds. It uses the smallest capacity reaching the required empirical fraction, without interpolation.

The distinction has a familiar counterpart in queueing theory. When arrivals follow a Poisson process and the observed state cannot anticipate future arrivals, arriving requests see the time-average distribution [6]. This trace analysis imposes no Poisson model. The pre-event measurement also makes it possible to distinguish arriving during a busy period from the mechanical increase caused by recording the arrival itself.

## 3. The two readings of the same holdout

At H = 60 minutes, mean demand was 6.17 units. Capacity 28 covered 99.001% of elapsed time, yet 8.92% of removal records saw more than 28 reservations after the event. To cover at least 99% of removal records required 120 units. Demand already stood at a p99 of 119 before the removal. All 5,134 holdout removals occur at distinct timestamps, which rules out giving repeated weight to simultaneous starts as an explanation for the Borg result.

| Reservation ends at | Wall-time p99 | Before removal p99 | After removal p99 |
|---|---:|---:|---:|
| 15 minutes or return | 14 | 68 | 69 |
| 60 minutes or return | 28 | 119 | 120 |
| 240 minutes or return | 52 | 139 | 140 |
| Recorded return or end of observation | 142 | 213 | 214 |

Table 1. All 5,134 removals in the Borg holdout request a reserve. The final row allows reservations from earlier in the trace to remain active until their machines return or observation ends.

The gap changes substantially with the dates. During calibration, the same one-hour rule gave 12 by wall time, 18 immediately before removal and 19 immediately afterward. A pool sized to the calibration wall-time p99 spent 15.09 of 360 holdout hours over capacity (4.19%). It was over capacity at 1,135 of 5,134 post-removal observations (22.11%). The accumulated shortfall was 277.95 node-hours, of which 158.91 fell on holdout day 12. One uncovered node-hour means one missing spare for an hour or an equivalent combination of duration and deficit.

Dropping each holdout day in turn kept the one-hour post-event p99 above the corresponding wall-time p99 in all 15 comparisons. Removing day 11 gave the lowest post-event value, 73 against 26 by wall time. Removing day 12 gave the lowest wall-time value, 17 against 100 after removals. These deletions omit the measurements on that day while preserving the original history on either side. They show how much individual dates influence the result.

![Borg holdout exceedance curves by elapsed time and by removal, alongside sensitivity to the probability of requesting a spare](figure.png)

Figure 1. Left, the share of elapsed time and removals above each capacity at the 60-minute cap. The dots mark the first capacities at which the respective shares fall to 1% or lower. Right, the median p99 when only a fraction of removals request a spare. Bands span the 2.5th to 97.5th percentiles across the random selections. At 100% the recorded timeline gives a single value.

## 4. Selecting which departures need substitutes

A machine removed for scheduled work may have no role to transfer. To test the assumption that every removal requests a substitute, the replay assigns one independent uniform random number to each of the 8,957 removals. Keeping draws below a chosen probability selects the departures that request a spare. Selection occurs before the train/test split, so it also applies to earlier requests that carry into the holdout. The event clock samples only the retained arrivals. Each of 199 draws supplies nested selections at 10%, 25%, 50% and 75%, reused across all four replenishment settings. These probabilities are scenarios. Borg supplies no labels from which to estimate the actual fraction.

| Chance of requesting a substitute | Wall-time p99 | Post-request p99 |
|---|---:|---:|
| 10% | 4 (3–5) | 12 (8–20) |
| 25% | 8 (7–9) | 30 (21–40) |
| 50% | 15 (13–17) | 60 (50–74) |
| 75% | 21 (20–23) | 90 (80–100) |
| 100% | 28 | 120 |

Table 2. One-hour cap. Entries are medians across 199 selections. Parentheses give the central 95% of the selection results using nearest observed order statistics. They describe variability under independent selection on this trace.

A separate control leaves individual machines' occupied time intact and changes which machines are busy together. Each machine's intervals are clipped to the holdout window and shifted together around a circle of that duration. Independent uniform whole-day shifts preserve the time of day. Independent uniform microsecond shifts can move intervals to any time of day. Across 199 repetitions per control, mean demand remains 6.17. The median wall-time p99 falls from the observed 28 to 17 under whole-day shifts and to 12 under unrestricted shifts. Shared dates contribute to the tail, although the records cannot distinguish a maintenance schedule, a shared incident and a logging practice.

## 5. A second measurement on GPU-server faults

The public InfiniteHBD-Trace release from StepFun documents a sample of 400 GPU servers drawn from a pretraining cluster, with faults recorded on 231 servers [4, 5]. The file contains 584 fault starts and 584 ends across hardware, software and other fault classes. Each event has a server ID, a type and a timestamp in fractional days. The authors define time relative to the first event, although the published values run from day 3.8955 to day 348.9798. I used those coordinates directly. The event sweep groups changes at each timestamp on each server and combines overlapping faults into continuous periods with at least one active fault. A pair with no positive elapsed duration generates no occupied interval. These rules yield 568 episodes across the file. Restricting observation to the full days between the earliest and latest record, from day 4 inclusive to day 348 exclusive (344 days), leaves 565 episode starts and preserves any episodes already open at day 4.

| Horizon and fault selection | Wall-time p99 | Before episode p99 | After episode p99 | After, one vote per timestamp |
|---|---:|---:|---:|---:|
| 60 minutes, all fault classes | 1 | 4 | 9 | 6 |
| 60 minutes, GPU-class faults only | 1 | 1 | 3 | 2 |
| Until repair, all fault classes | 31 | 32 | 33 | 33 |
| Until repair, GPU-class faults only | 6 | 6 | 7 | 7 |

Table 3. A unit now denotes a server with an active modeled reserve request. The GPU-only rows use the recorded fault class and reconstruct episodes after filtering. Every positive-duration episode requests one unit.

The 565 all-class episode starts occur at 524 timestamps. At day 145.9442, eight starts take the one-hour load from 1 to 9. Only this timestamp reaches 9. It supplies all eight highest event observations, including the sixth-highest, which sets the p99 (rank 560 of 565). The timestamps are reported on a 0.0001-day grid, or 8.64 seconds. They do not resolve the physical order within a tie. Giving each timestamp one vote gives a p99 of 6. If releases are processed first and the starts are then counted one at a time, the p99 is also 6. For example, a six-slot pool with one slot already occupied could serve five of those eight starts immediately, although all eight records see the batch-end load of 9.

The GPU-class subset contains 156 in-window starts. Its p99 is the second-highest observation and falls from 3 to 2 under the same sequential convention. When the all-class reservations last until repair, long intervals receive more weight on the wall clock and the wall-time and batch-end percentiles narrow to 31 and 33. Both traces show a sampling difference, but its magnitude depends on the observed fault durations and the convention used for ties.

## 6. Using the measurements

For the Borg holdout, asking for coverage at an arriving request yields a different reserve count from asking for coverage over elapsed time. Which count matters depends on who experiences the shortage. An operator promising immediate handoff can examine the request-weighted distribution. A planner tracking time with a capacity deficit can use the duration-weighted curve and integrate the deficit to get node-hours.

Both replays assume a spare can serve any role immediately and treat a replenishment deadline as exact. In Borg, reason for removal and demand for handoff are unknown. If maintenance is deliberately scheduled when few jobs need substitutes, independent thinning will misrepresent that relationship. In the GPU sample, a fault record identifies an unavailable server, but it contains no standby transactions or job-level delays. Measuring training downtime would require linking affected jobs to spare acquisition, role transfer and recovery. The traces here support a narrower claim about the clocks used to summarize overlapping requests.

## Data, code and contributions

The archive contains the two source traces, their checksums, all generated tables, figure code and tests. Run `python run.py` for the original calibration and phase controls, `python sampling.py` for the clock comparisons and sensitivity analyses, and `python -m unittest -v` for the checks. An independent Python event sweep over the compressed Borg source verifies the 28, 119 and 120 percentiles.

Vedant Thaker is the sole author. He designed the study, analyzed the results and supplied the research brief and writing references. He used OpenAI Codex to implement and run the event sweeps, controls and sensitivity analyses, check sources and draft the paper. A local Qwen2.5 model suggested edits to an earlier draft.

## References

[1] J. Wilkes and C. Reiss. Google ClusterData 2011, version 2.1. Borg cluster trace release and schema documentation. https://github.com/google/cluster-data/blob/master/ClusterData2011_2.md

[2] S. Sebastio, K. S. Trivedi and J. Alonso. Characterizing machines lifecycle in Google data centers. Performance Evaluation, 2018. doi 10.1016/j.peva.2018.08.001. https://lims.ac.uk/wp-content/uploads/10.1016%40j.peva_.2018.08.001.pdf

[3] C. Lao et al. TrainMover: An Interruption-Resilient Runtime for ML Training. USENIX Symposium on Operating Systems Design and Implementation, 2026. https://www.usenix.org/conference/osdi26/presentation/lao

[4] C. Shou et al. InfiniteHBD: Building Datacenter-Scale High-Bandwidth Domain for LLM with Optical Circuit Switching Transceivers. ACM SIGCOMM, 2025. https://arxiv.org/abs/2502.03885

[5] StepFun. InfiniteHBD-Trace. Public GPU-server fault start and repair records, schema and provenance. https://github.com/stepfun-ai/InfiniteHBD-Trace/tree/7aacdc8c3d2352c5b784bc0ea31756e1620daed1

[6] R. W. Wolff. Poisson arrivals see time averages. Operations Research 30(2), 223–231, 1982. doi 10.1287/opre.30.2.223. https://www2.isye.gatech.edu/~spyros/courses/IE7201/Fall-13/PASTA-proof.pdf
