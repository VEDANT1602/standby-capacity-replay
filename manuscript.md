# Modeled standby demand at individual departures and burst starts in Google's 2011 Borg trace

**Vedant Thaker**  
Preprint, not peer reviewed · 30 November 2026

## Abstract

The 99th percentile of modeled standby demand in Google's Borg trace was 119 just before individual departures. It fell to 20 just before bursts when consecutive departures up to a minute apart counted as one burst. Both figures describe the same 5,134 removals over 15 days, with one spare held per removal until return or one hour. The elapsed-time percentile was 28. A ten-second gap still gave 104 at burst starts, so the reversal depends on the grouping timescale. In a separate GPU-server fault log, eight starts at one timestamp set the request-weighted percentile of 9. Omitting those eight readings left 7 against 1 by elapsed time. Counting each timestamp once, or processing its starts one at a time after releases, gave 6.

## Which 99% does a standby pool cover?

Suppose ten machines leave a cluster within a minute. A log of spare requests has ten entries for that minute. A clock gives it as much weight as the quiet minute that follows. Which record should an operator use to size a reserve pool? It depends on whether the promise concerns the fraction of time the pool covers its load or the fraction of requests that arrive while it can cover the load.

Google records when a machine leaves its Borg cell and when it returns [1]. Sebastio, Trivedi and Alonso used those records to model how many machines would be available at a given instant [2]. I use the same records to count how many earlier departures could still be drawing on the reserve when the next machine leaves. A short handoff can still tie up a spare for a long time. TrainMover, for instance, measured about 20 seconds of downtime across the interruptions it tested at the 1,024-GPU scale [3]. That measurement alone cannot tell a planner when the replacement goes back into the pool.

Just before a departure, the next machine has yet to claim its own spare. A high reading can still occur if many machines have left in the preceding minute. How busy was the pool before the first one left? Borg records removals at distinct timestamps, so I vary the gap that joins them into bursts. A second log, from StepFun's GPU servers [4, 5], records several faults at exactly the same time. For that log I vary the treatment of ties.

## From a machine departure to a spare request

The Google machine-events file describes one Borg cell in May 2011 using anonymized machine identifiers, platform labels, and normalized CPU and memory capacities [1]. Its 37,780 records cover 12,583 distinct identifiers. The first timestamp contains 12,477 ADD records. After initialization there are 8,966 ADD, 8,957 REMOVE and 7,380 UPDATE events. The 8,957 removals span 5,141 machines. A REMOVE marks departure from the cell. A planned maintenance operation and a hardware fault can both produce this entry [2].

The baseline assigns one substitute per removal. Its reservation starts at REMOVE and ends at the earlier of the next ADD for the same machine and a replenishment deadline H after removal. If observation ends first, the interval is censored there. Replenishment represents a spare supplied from outside the pool while the original machine may still be absent. A later ADD is visible for 8,860 removals. Their median time to return was 16.64 minutes. The remaining 97 have no recorded return, and the source contains no supplier delivery times. The experiment therefore compares 15-, 60- and 240-minute deadlines and an alternative that waits for the recorded return throughout the observation window.

The documented trace starts at timestamp 600 seconds [1]. The first 14 days, containing 3,823 removals, serve as the calibration window. The last 15 days, containing 5,134 removals, serve as the holdout. A reservation that starts before the split can still occupy a unit in the holdout. Its removal is counted only where it started.

I count a reservation from the instant it starts until just before it ends. The wall-time 99th percentile (p99) is the smallest pool that covers the outstanding count for at least 99% of elapsed time. The sweep sums exact durations in integer microseconds. For the event-time p99, each arriving request gets one reading. I read the count immediately before any change at that timestamp, then again after all starts and releases. In a tied batch, each arrival gets the same final reading. All percentiles use the smallest integer capacity reaching 99% of the relevant observations.

A reading above capacity means the pool could not meet all outstanding demand. To say which request would wait, an operator would also need an admission rule.

The distinction has a familiar counterpart in queueing theory. When arrivals follow a Poisson process and the observed state cannot anticipate future arrivals, arriving requests see the time-average distribution [6]. This trace analysis imposes no Poisson model. The pre-event measurement also makes it possible to distinguish arriving during a busy period from the mechanical increase caused by recording the arrival itself.

## Counting each departure

At the one-hour cap the pool averaged 6.17 occupied spares. A pool of 28 covered 99.001% of elapsed time. Just after 458 of 5,134 departures (8.92%), demand exceeded 28. The p99 immediately before a departure was 119. Every holdout removal had its own timestamp and none coincided with a modeled release. Each post-departure count was therefore exactly one higher than its pre-departure count, and the p99 rose to 120.

| Reservation ends at | Wall-time p99 | Before removal p99 | After removal p99 |
|---|---:|---:|---:|
| 15 minutes or return | 14 | 68 | 69 |
| 60 minutes or return | 28 | 119 | 120 |
| 240 minutes or return | 52 | 139 | 140 |
| Recorded return or end of observation | 142 | 213 | 214 |

Table 1. All 5,134 removals in the Borg holdout request a reserve. The final row allows reservations from earlier in the trace to remain active until their machines return or observation ends.

## Counting the first departure in each burst

The 5,133 gaps between successive holdout departures ranged from 6 microseconds to 35.74 minutes. The median was 113.89 seconds. There were 90 gaps of at most a millisecond, 814 of at most ten seconds and 2,049 of at most a minute. These counts describe the timing of log entries. The trace does not say which departures had a common cause.

To count each burst once, start a new burst whenever the gap from the preceding removal exceeds a chosen limit. The rule chains adjacent removals, so the whole burst can last longer than that limit. I group the full 29-day trace first, then take one reading just before each burst whose first removal falls in the holdout. All reservations remain in the load history. The first holdout removal came 498.09 seconds after the preceding one, so no burst crosses the split at any of the limits in Table 2.

| Gap limit | Burst starts | Pre-load p99 at first departure | Earlier-burst p99 at all departures |
|---|---:|---:|---:|
| 1 microsecond | 5,134 | 119 | 119 |
| 1 millisecond | 5,044 | 120 | 119 |
| 1 second | 4,889 | 122 | 119 |
| 10 seconds | 4,320 | 104 | 119 |
| 1 minute | 3,085 | 20 | 35 |
| 5 minutes | 1,509 | 13 | 12 |

Table 2. One-hour reservations throughout. The third column gives each burst one reading before its first departure. The last column retains every departure but counts only occupied spares left by earlier bursts. The elapsed-time p99 is 28 throughout.

At a ten-second gap the pre-load p99 at burst starts was still 104. At a minute it fell below the wall-time value, to 20. A departure in the middle of a burst can still inherit some load from earlier bursts. When all 5,134 departures get a reading, the p99 of that inherited load is 35 under the one-minute rule. Reading only at burst starts gives large bursts less weight.

The 52 individual departures with pre-load at least 119 provide a direct count. Summing their pre-loads gives 7,424 occupied-spare observations. A spare that remains occupied at two departures contributes twice. Under the one-minute rule, 4,409 of those 7,424 observations (59.4%) came from earlier departures in the same burst. Under the five-minute rule the count was 7,200 (97.0%). By either definition, much of the high load at individual departures accumulated after their burst had begun.

## Variation across dates

The gap changes substantially with the dates. During calibration, the same one-hour rule gave 12 by wall time, 18 immediately before removal and 19 immediately afterward. A pool sized to the calibration wall-time p99 spent 15.09 of 360 holdout hours over capacity (4.19%). It was over capacity at 1,135 of 5,134 post-removal observations (22.11%). The accumulated shortfall was 277.95 node-hours, of which 158.91 fell on holdout day 12. One uncovered node-hour means one missing spare for an hour or an equivalent combination of duration and deficit.

Dropping each holdout day in turn kept the one-hour post-event p99 above the corresponding wall-time p99 in all 15 comparisons. Removing day 11 gave the lowest post-event value, 73 against 26 by wall time. Removing day 12 gave the lowest wall-time value, 17 against 100 after removals. These deletions omit the measurements on that day while preserving the original history on either side. They show how much individual dates influence the result.

![Borg holdout exceedance curves and the pre-departure 99th percentile under six definitions of a burst](figure.png)

Figure 1. Left, the share of elapsed time and removals above each capacity at the 60-minute cap. Markers show the first capacities with exceedance at or below 1%. Right, reading the pre-load once per burst. Each square corresponds to a different maximum gap between consecutive departures. The dashed line is the elapsed-time p99.

## If only some departures draw a spare

A machine removed for scheduled work may have no role to transfer. To test the assumption that every removal requests a substitute, the replay assigns one independent uniform random number to each of the 8,957 removals. Keeping draws below a chosen probability selects the departures that request a spare. Selection occurs before the train/test split, so it also applies to earlier requests that carry into the holdout. The event clock samples only the retained arrivals. Each of 199 draws supplies nested selections at 10%, 25%, 50% and 75%, reused across all four replenishment settings. These probabilities are scenarios. Borg supplies no labels from which to estimate the actual fraction.

| Chance of requesting a substitute | Wall-time p99 | Post-request p99 |
|---|---:|---:|
| 10% | 4 (3–5) | 12 (8–20) |
| 25% | 8 (7–9) | 30 (21–40) |
| 50% | 15 (13–17) | 60 (50–74) |
| 75% | 21 (20–23) | 90 (80–100) |
| 100% | 28 | 120 |

Table 3. One-hour cap. Entries are medians across 199 selections. Parentheses give the central 95% of the selection results using nearest observed order statistics. They describe variability under independent selection on this trace.

A separate control leaves individual machines' occupied time intact and changes which machines are busy together. Each machine's intervals are clipped to the holdout window and shifted together around a circle of that duration. Independent uniform whole-day shifts preserve the time of day. Independent uniform microsecond shifts can move intervals to any time of day. Across 199 repetitions per control, mean demand remains 6.17. The median wall-time p99 falls from the observed 28 to 17 under whole-day shifts and to 12 under unrestricted shifts. Shared dates contribute to the tail, although the records cannot distinguish a maintenance schedule, a shared incident and a logging practice.

## Eight fault starts on one GPU-cluster timestamp

The public InfiniteHBD-Trace release from StepFun documents a sample of 400 GPU servers drawn from a pretraining cluster, with faults recorded on 231 servers [4, 5]. The file contains 584 fault starts and 584 ends across hardware, software and other fault classes. Each event has a server ID, a type and a timestamp in fractional days. The authors define time relative to the first event, although the published values run from day 3.8955 to day 348.9798. I used those coordinates directly. The event sweep groups changes at each timestamp on each server and combines overlapping faults into continuous periods with at least one active fault. A pair with no positive elapsed duration generates no occupied interval. These rules yield 568 episodes across the file. Restricting observation to the full days between the earliest and latest record, from day 4 inclusive to day 348 exclusive (344 days), leaves 565 episode starts and preserves any episodes already open at day 4.

| Horizon and fault selection | Wall-time p99 | Before episode p99 | After episode p99 | After, one vote per timestamp |
|---|---:|---:|---:|---:|
| 60 minutes, all fault classes | 1 | 4 | 9 | 6 |
| 60 minutes, GPU-class faults only | 1 | 1 | 3 | 2 |
| Until repair, all fault classes | 31 | 32 | 33 | 33 |
| Until repair, GPU-class faults only | 6 | 6 | 7 | 7 |

Table 4. A unit now denotes a server with an active modeled reserve request. The GPU-only rows use the recorded fault class and reconstruct episodes after filtering. Every positive-duration episode requests one unit.

The 565 all-class episode starts occur at 524 timestamps. On day 145.9442, eight servers begin episodes at the same recorded instant. With one spare already occupied, the one-hour load jumps to 9. The log has 8.64-second resolution. Giving each of the eight starts the final load fills the eight highest places in the ranked sample. The sixth-highest sets the p99 (rank 560 of 565).

How much hangs on that instant? I omitted each timestamp in turn from the sample of arrivals. Its reservations still count in the load history, including at later arrivals. Omitting any of 523 other timestamps left the p99 at 9. Omitting day 145.9442 alone gave 7 across the remaining 557 starts. A different question keeps every start and changes how ties count. Giving each timestamp one reading gives 6. Processing releases first and admitting starts one at a time also gives 6. None of these conventions reveals the physical order inside an 8.64-second bin.

Among the 156 starts labeled GPU faults, the second-highest observation sets the p99. Counting starts sequentially lowers it from 3 to 2. Let all classes reserve a spare until repair and the two clocks come much closer, with 31 by elapsed time and 33 at batch end. On this trace the one-hour comparisons agree only on direction. The size of the difference depends on what the release can distinguish inside one batch.

## What a capacity report can say

Borg supports two different operational readings. A machine arriving late in a burst can find many spares occupied, even when the pool had been comparatively quiet before the first departure. A per-machine handoff target calls for counting each removal. Anyone reporting one reading per incident needs incident labels or an explicit rule for grouping removals. Here changing the maximum within-burst gap from ten seconds to one minute reversed the comparison with elapsed time. In StepFun, recording eight starts at one time raised the request-weighted p99, though omitting them left a gap. A capacity report can give both the per-request readings and the result of grouping the arrivals.

Both replays assume a spare can serve any role immediately and treat a replenishment deadline as exact. In Borg, reason for removal and demand for handoff are unknown. If maintenance is deliberately scheduled when few jobs need substitutes, independent thinning will misrepresent that relationship. In the GPU sample, a fault record identifies an unavailable server, but it contains no standby transactions or job-level delays. Measuring training downtime would require linking affected jobs to spare acquisition, role transfer and recovery. The traces here support a narrower claim about the clocks used to summarize overlapping requests.

## Data, code and contributions

The archive contains both source traces, their checksums, generated tables, figure code and tests. Run `python run.py` for calibration and phase controls, `python sampling.py` for the clock comparisons, thinning runs and GPU timestamp omissions, and `python bursts.py` for the Borg departure gaps and burst analysis. Run `python -m unittest -v` to check the results. A separate reconstruction from the compressed Borg source checks all 5,134 pre- and post-departure readings and every row of Table 2. The GPU check reads the original fault records and recomputes the percentile after each omission.

I am the sole author. I designed the study, directed the development of the methods, and interpreted the results. I led the drafting and revision of the manuscript and take responsibility for its final content. OpenAI Codex wrote and ran the analysis code under my instructions and ongoing supervision. I also used Codex to work out details of the methods and produce draft text. A local Qwen2.5 model suggested line edits to an earlier draft.

## References

[1] J. Wilkes and C. Reiss. Google ClusterData 2011, version 2.1. Borg cluster trace release and schema documentation. https://github.com/google/cluster-data/blob/master/ClusterData2011_2.md

[2] S. Sebastio, K. S. Trivedi and J. Alonso. Characterizing machines lifecycle in Google data centers. Performance Evaluation, 2018. doi 10.1016/j.peva.2018.08.001. https://lims.ac.uk/wp-content/uploads/10.1016%40j.peva_.2018.08.001.pdf

[3] C. Lao et al. TrainMover: An Interruption-Resilient Runtime for ML Training. USENIX Symposium on Operating Systems Design and Implementation, 2026. https://www.usenix.org/conference/osdi26/presentation/lao

[4] C. Shou et al. InfiniteHBD: Building Datacenter-Scale High-Bandwidth Domain for LLM with Optical Circuit Switching Transceivers. ACM SIGCOMM, 2025. https://arxiv.org/abs/2502.03885

[5] StepFun. InfiniteHBD-Trace. Public GPU-server fault start and repair records, schema and provenance. https://github.com/stepfun-ai/InfiniteHBD-Trace/tree/7aacdc8c3d2352c5b784bc0ea31756e1620daed1

[6] R. W. Wolff. Poisson arrivals see time averages. Operations Research 30(2), 223–231, 1982. https://doi.org/10.1287/opre.30.2.223
