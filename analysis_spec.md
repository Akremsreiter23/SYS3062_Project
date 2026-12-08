# Analysis Specification: Airport Passenger Simulation

This document states how simulation output is turned into results: which systems are compared, how runs are set up, which measures are reported, and how they are presented. The scenarios themselves are described in [scenarios.md](scenarios.md); the code that produces these outputs is described in [architecture.md](architecture.md).

---

## 1. Question

**Where are the bottlenecks between airport arrival and seating, and does adding a second general security lane remove the main one?**

---

## 2. Systems compared

| System | Driver | General security lanes |
|---|---|---|
| Current | `code/main.py` | 1 |
| Proposed | `code/main_two_security.py` | 2 (shared waiting line, shortest-lane rule) |

All other settings are identical (see [assumptions.md](assumptions.md)): 180 passengers, Poisson arrivals with mean gap 75 s from 07:00, 20% PreCheck, group calls from 10:00, boarding cutoff at 10:30.

---

## 3. Run design

| Item | Setting |
|---|---|
| Simulation type | Terminating. Each run is one morning: it starts empty at 07:00 and ends when every passenger is seated or denied. No warm-up period is needed. |
| Replications | 50 per system |
| Seeds | 1–50. Both systems use the **same seeds**, so they are compared on the same passengers (common random numbers). |
| Time step | 30 s |

---

## 4. Output measures

Each replication records:

| Measure | Definition |
|---|---|
| Arrived in time | Passengers who reached the airport before 10:30 |
| Boarded | Passengers seated on the plane |
| Boarding rate (% of booked) | Boarded / 180 |
| Boarding rate (% of on-time arrivals) | Boarded / arrived in time |
| Denied boarding (total) | 180 − boarded |
| – stuck in security | Arrived in time but still in Q1 or Q2 at 10:30 |
| – arrived too late | Had not arrived by 10:30 |
| Boarding finished | Clock time the last passenger is seated |
| Passengers per stage over time | Count in each stage (security wait, security lane, PreCheck wait, PreCheck lane, gate area, desk line, jet bridge, aisle, seated, denied, not arrived) at every step |
| Time in each stage | Per passenger, from the step they enter a stage until they leave it |
| Utilization | Share of steps each server is busy |

---

## 5. Statistics reported

- For every measure: **mean and standard deviation over the 50 replications**.
- For the comparison: the **change** (proposed − current) in each mean, computed on paired runs with the same seed.
- Stage counts over time are averaged across replications at each 30 s step.
- **Not yet done:** 95% confidence intervals for each mean and for the paired differences. These are left for future work (see §8).

---

## 6. Outputs

| Output | Produced by | File |
|---|---|---|
| Current system outcome table | `security_tables.py --png` | `charts/summary_one_lane.png` |
| One lane vs. two lanes table | `security_tables.py --png` | `charts/summary_comparison.png` |
| Passengers per stage over time, current | `analysis.py 50` | `charts/stage_counts.png` |
| Passengers per stage over time, proposed | `analysis.py 50 --two-lanes` | `charts/stage_counts_two_lanes.png` |

---

## 7. Results

### 7.1 Current system

![Current system outcomes](charts/summary_one_lane.png)

| Metric | Mean | Std. dev. |
|---|---|---|
| Passengers booked | 180 | – |
| Arrived in time (before 10:30) | 168.2 | 9.6 |
| Boarded | 136.1 | 8.0 |
| Boarding rate (% of booked) | 75.6 | 4.5 |
| Boarding rate (% of on-time arrivals) | 81.1 | 6.1 |
| Denied boarding (total) | 43.9 | 8.0 |
| – stuck in security | 32.1 | 11.1 |
| – arrived too late | 11.8 | 9.6 |
| Boarding finished | 10:31 | 1.1 min |

![Stage counts, current system](charts/stage_counts.png)

The general security line grows linearly all morning, while every other stage except the gate area stays near zero. This matches a capacity check: general passengers arrive about once every 94 s (75 s / 0.8), but each takes 120 s on average to screen, so ρ = 120 / 94 ≈ 1.28 > 1 and the queue cannot clear.

### 7.2 One lane vs. two lanes

![Comparison](charts/summary_comparison.png)

| Metric | One lane | Two lanes | Change |
|---|---|---|---|
| Arrived in time | 168.2 | 168.2 | no change |
| Boarded | 136.1 | 167.1 | +31.0 |
| Boarding rate (% of booked) | 75.6% | 92.8% | +17.2 pts |
| Boarding rate (% of on-time arrivals) | 81.1% | 99.3% | +18.2 pts |
| Denied boarding (total) | 43.9 | 12.9 | −31.0 |
| – stuck in security | 32.1 | 1.1 | −31.0 |
| – arrived too late | 11.8 | 11.8 | no change |
| Boarding finished | 10:31 | 10:33 | +2.3 min |

![Stage counts, two lanes](charts/stage_counts_two_lanes.png)

With two lanes the security line stays near zero all morning, so the bottleneck is removed. Boarding finishes about 2 minutes later only because more passengers reach the gate. The remaining denials are passengers who arrived after 10:30, which security cannot affect. The desk line now grows as more passengers reach the gate, which makes it the next stage to watch.

---

## 8. Limitations and future work

- **No confidence intervals.** Add 95% t-based CIs for each mean and for the paired one- vs. two-lane differences.
- **No validation.** All inputs are team estimates. Collect CHO screening and wait times and compare them with model output (see [test_spec.md](test_spec.md) §6).
- **Screening is modeled as exclusive.** One passenger is screened at a time, about 30 per hour. Real lanes overlap steps (loading bins while another passenger is scanned) and handle roughly 150–200 per hour. General security is busy 98% of the time in the model, so with a realistic rate the bottleneck would likely disappear. Future work should model each lane as a pipeline.
- **Sensitivity.** The conclusion depends most on the general screening time; a sensitivity run over that parameter is the first experiment to add.
