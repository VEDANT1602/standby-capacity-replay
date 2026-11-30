# Standby capacity under clustered machine removals

**Vedant Thaker · working paper · 30 November 2026**

If each machine draws on a standby pool for exactly the same length of time, can a different alignment of those intervals change the number of spares a planner needs? This project contrasts a recorded chronology with two machine-wise circular phase controls. It also evaluates historical sizing rules on a later time interval.

[Read the paper (PDF)](manuscript.pdf) · [Download for Tsinghua University](https://github.com/VEDANT1602/standby-capacity-replay/releases/download/working-paper-v1.1/Tsinghua_University_ChonLam_Lao_Standby_Capacity_Vedant_Thaker.pdf) · [Manuscript text](manuscript.md) · [View the figure](figure.png) · [Inspect the recorded-versus-shifted results](phase_controls.csv)

## Main findings

The simulation replays all 8,957 REMOVE events in a public 29-day Google Borg cell trace. For each removal, reserve time ends at readmission or a modeled external replenishment cap, whichever occurs first. The first 14 days calibrate capacity and the last 15 evaluate it.

| 60-minute replenishment assumption | Result |
|---|---|
| Historical wall-time p99 | 12 reserves |
| 12 reserves on holdout | 4.19% of time over capacity and 277.95 uncovered node-hours |
| Held-out wall-time p99 | 28 reserves |
| Same machine intervals, independently shifted by whole days | Median p99 of 17 over 199 rotations |
| Same machine intervals, free phase | Median p99 of 12 over 199 rotations |
| Held-out p99 immediately after removal | 120 reserves |
| Same 12 reserves restricted to three platform classes | 336.98 uncovered node-hours |

![Held-out occupancy tails and shortage by day](figure.png)

The study measures reserve demand under declared assumptions. The source identifies a machine leaving the cell and does not attribute that departure to a GPU failure or a training interruption. A node-hour here is a capacity-time deficit, and does not measure lost training work.

## Reproduce locally

Python 3.11.9 and NumPy 1.26.0 were used for the main analysis. The data are bundled. No runtime credentials, GPU or network connection are needed once dependencies are installed. Run the commands from this directory.

```shell
python -m pip install -r requirements.txt
python run.py
python -m unittest -v
```

The replay overwrites the six saved CSV tables. It performs 199 day-preserving and 199 free-phase randomizations in each combination of interval cap and trace split. Fixed random-number seeds are in [run.py](run.py). The tests include a separate reconstruction directly from the compressed data. To redraw the figure with Matplotlib, run the following commands.

```shell
python -m pip install -r requirements-plot.txt
python make_figure.py
```

## What to inspect

| File | Contents |
|---|---|
| [results.csv](results.csv) | Counts, mean busy units, wall-time and arrival percentiles, peak by cap and split |
| [phase_controls.csv](phase_controls.csv) | All 2,388 phase-shift replicates and their wall-time tail measures |
| [capacity_rules.csv](capacity_rules.csv) | Fixed calibration budgets and a labeled hindsight reference on the test interval |
| [daily_coverage.csv](daily_coverage.csv) | Daily exceedance and uncovered node-hours for each static budget |
| [rolling_coverage.csv](rolling_coverage.csv) | Next-day capacities calculated with seven days of history |
| [platform_pools.csv](platform_pools.csv) | Held-out shortage under fungible and platform-dedicated slots at equal total budget |
| [test_replay.py](test_replay.py) | Independent raw-data sweep, paired controls, accounting and boundary tests |

## Data and attribution

[machine_events.csv.gz](machine_events.csv.gz) is the unmodified Google ClusterData 2011 version 2.1 machine-events shard, originally named `part-00000-of-00001.csv.gz`. Google releases the data and documentation under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Google is the source of the event observations. John Wilkes and Charles Reiss are credited in the trace documentation. The capacity model, phase controls, plot and derived CSV tables are new analyses. The script validates the SHA-256 checksum `fc44b8d2b33a96a261382488789855be7a0ce338888c99930ff45cb592249664`. [Trace documentation](https://github.com/google/cluster-data/blob/master/ClusterData2011_2.md) · [Original shard](https://storage.googleapis.com/clusterdata-2011-2/machine_events/part-00000-of-00001.csv.gz)

## Research context

ChonLam Lao's TrainMover work studies fast role replacement for distributed training. The ledger studies whether a compatible replacement is available when called. The faculty page describes Lao's Fall 2027 appointment at Tsinghua University's Institute for Interdisciplinary Information Sciences and recruiting interests in ML systems. This independent project has no university or company affiliation. [TrainMover](https://www.usenix.org/conference/osdi26/presentation/lao) · [Research and recruiting](https://laochanlam.com/)

The target is the ACM SIGMETRICS 2027 **Measurement & Applied Modeling** track, which includes original analyses of existing data. The stored paper is the named working-paper edition. A submission would use the venue's anonymous review format. An additional accelerator-fleet trace with request, replenishment and compatibility records would provide the most relevant test of external validity. [Official call and submission rules](https://www.sigmetrics.org/sigmetrics2027/pages/cfp.html)
