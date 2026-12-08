# Assumptions Document: Airport Passenger Simulation

**Version:** v0.2 (2026-12-08)
**Purpose:** This is the conceptual model. It describes the model as it is built in `code/`, and it is what the walk-through reviews. Every assumption has an ID. Code, tests and commits cite these IDs.

**ID scheme**

| Prefix | Meaning |
|---|---|
| **M** | Performance measure (what we report) |
| **A** | Modeling assumption |
| **D** | Decision point in the passenger flow |
| **R** | Routing / control rule at a decision point |
| **V** | Verification check (program vs. this document) |
| **Q** | Open question to settle before or during the walk-through |

**Status**

- **Fixed**: decided and in use.
- **Proposed**: a default we plan to use; it has not been confirmed yet.
- **Open**: still undecided. Must become Fixed or Proposed before the code that uses it is written.

Times are in seconds or minutes as stated. Clock times are for the simulated morning (the run starts at 07:00).

**Rule for changes:** Change this document first, then the code. A new or changed assumption gets a new or revised ID here before any code changes. The document version and the code tag must match (doc v0.3 = code v0.3).

---

## 1. Problem formulation

### 1.1 Questions the study answers

1. For one 180-passenger flight, how long do passengers spend in the PreCheck and general security lanes, and how many miss the flight because they are still in security at the boarding cutoff?
2. Does adding a second general security lane fix this, and by how much?
3. How long does boarding take, from the first group call to the last passenger seated, with an on-demand second attendant at the service desk?

### 1.2 Performance measures

All measures are averaged over independent trials and reported as mean ± standard deviation per trial (see A31).

| ID | Measure | Reported by | Status |
|---|---|---|---|
| M1 | Average time in security (arrival to leaving the lane, so wait plus screening), for PreCheck and for general passengers | `security_tables.py` | Fixed |
| M2 | Longest general security time in a trial | `security_tables.py` | Fixed |
| M3 | Number of people in each stage over the morning | `analysis.py` (charts/stage_counts*.png) | Fixed |
| M4 | General lane busy share: fraction of steps before the cutoff with someone in the lane (averaged over lanes) | `security_tables.py` | Fixed |
| M5 | Passengers seated; passengers denied, split into "still in security at the cutoff" and "arrived after the cutoff" | `security_tables.py`, `main.py` | Fixed |
| M6 | Time the last passenger is seated | `security_tables.py` | Fixed |
| M7 | Peak length of the general security line (waiting line plus lane) | `security_tables.py` | Fixed |

### 1.3 Implementation (not a modeling assumption)

Python 3 with the standard library only (`random`, `math`, `multiprocessing` to run trials in parallel). The model is a fixed time-step loop (A33), not an event library. Matplotlib draws the charts. Tests use `unittest`.

---

## 2. Process flow

```mermaid
flowchart LR
    ARR["Passenger arrivals<br/>Poisson, 1 per 75 s from 07:00<br/>180 passengers (A7, A9)"] --> D1{"D1<br/>lane choice"}
    D1 -- "R1 PreCheck (20%)" --> PW["PreCheck waiting line"] -- "R3" --> PC["PreCheck lane<br/>room for 5, 1 officer<br/>mean 1 min (A16)"]
    D1 -- "R2 General (80%)" --> GW["General waiting line"] -- "R3 / R3b" --> GEN["General lane(s)<br/>room for 10 each, 1 officer each<br/>mean 2 min (A17, A18)"]
    PC --> GATE["Gate area<br/>wait for group call (A19)"]
    GEN --> GATE
    GATE --> D2{"D2<br/>group call<br/>R4, R5"}
    D2 --> DESK["Service desk<br/>S1 always, S2 at 15+ in line<br/>15 s each (A23, A24)"]
    DESK <--> D3{"D3<br/>S2 on/off<br/>R6"}
    DESK --> JB["Jet bridge (A26)"] --> AISLE["Aisle: 45 rows, no passing<br/>5 s per row, 15 s to sit (A27, A28)"] --> DONE["Seated"]
    PW -. "D4 cutoff 10:30 (R7)" .-> DEN["Denied"]
    GW -.-> DEN
    PC -.-> DEN
    GEN -.-> DEN
```

Stages: (1) PreCheck lane, (2) general security lane(s), (3) gate area and group calls, (4) service desk, (5) jet bridge, aisle and seating. Security feeds the gate directly (A5).

There are two versions of the model, run on the same passengers:

- **Current system** (`main.py`): one PreCheck lane and one general lane.
- **Proposed system** (`main_two_security.py`): one PreCheck lane and two general lanes. Everything else is identical.

---

## 3. Assumptions

Sources: "Team choice" means a team decision about how to model the system. "Team estimate" means a numeric value from team members' personal experience. Because of time constraints, no team estimate was fitted to data or tested with a sensitivity analysis (see §8 and §12).

### 3.1 Scope

| ID | Assumption | Status | Source |
|---|---|---|---|
| A1 | Five stages are modeled: (1) TSA PreCheck lane, (2) general security lane(s), (3) gate area and group calls, (4) service desk, (5) jet bridge, aisle and seating. | Fixed | Team choice |
| A2 | Ours is the only flight. Security and the gate serve only our flight's passengers, so the results do not capture congestion from other flights. | Fixed | Team choice |
| A3 | Current system: one PreCheck lane and one general lane, one officer each. Proposed system: the same, plus a second general lane (A18). | Fixed | Team choice |
| A4 | Check-in, bag drop, walking between stages, aircraft ground operations and disruptions are out of scope. Walking from security to the gate takes no time. | Fixed | Team choice |
| A5 | Security and boarding are linked: a passenger enters the gate area at the end of the step in which their screening finishes. | Fixed | Team choice (closes Q1) |
| A6 | Screening is one service step. There is no PreCheck eligibility check and no secondary screening (for example a bag re-check). | Fixed | Team choice |

### 3.2 Passengers

| ID | Assumption | Status | Source |
|---|---|---|---|
| A7 | 180 passengers per flight, one per seat (a full flight). Each passenger is PreCheck with probability 0.2, independently, so a flight has about 36 PreCheck passengers on average, varying from trial to trial. | Fixed | Team estimate (closes Q2) |
| A8 | Each passenger has exactly 1 bag, so screening and seating are alike from one passenger to the next. | Fixed | Team choice |
| A9 | Arrivals form a Poisson process with a mean of 75 s between arrivals (0.8 per minute), starting at 07:00. The arrival times of all 180 passengers are drawn at the start of the run. Because the count is fixed, the last arrival comes at about 07:00 + 180 × 75 s ≈ 10:45, so about 12 passengers per flight arrive after the 10:30 cutoff and are denied (A34). This is by design. Splitting the stream gives PreCheck λ = 0.16/min and general λ = 0.64/min. | Fixed | Team estimate (closes Q3) |
| A10 | Passengers are alike apart from PreCheck status. There are no families, no mobility assistance and no priority boarding. Boarding group and seat do not depend on PreCheck status. | Fixed | Team choice |

### 3.3 Global stochastic and queue behavior

| ID | Assumption | Status | Source |
|---|---|---|---|
| A11 | Screening times are lognormal with a coefficient of variation (CV) of 0.5: the standard deviation is half the mean. Service desk, aisle and sitting times are fixed (not random). | Fixed | Team estimate |
| A12 | Service rates are stationary: each officer's and attendant's mean rate stays the same for the whole run, with no fatigue, breaks or staffing changes. | Fixed | Team choice |
| A13 | Every stage is first come, first served (FCFS). No one skips ahead, including in the aisle (A28). | Fixed | Team choice |
| A14 | Each security lane holds a limited number of people, counting the person being screened: 5 for PreCheck and 10 for each general lane. Everyone else waits in an unlimited waiting line in front of the lane. Passengers do not balk (refuse to join), renege (leave the line) or switch lanes. | Fixed | Team choice |
| A15 | Interarrival and screening times are independent and identically distributed (i.i.d.). | Fixed | Team choice |
| A33 | Time advances in fixed 30 s steps from 07:00. Within a step, screening is tracked continuously: several passengers can finish in one step, and leftover time carries into the next step. Passengers move between stages only at step boundaries, so measured times in security are accurate to about ±30 s. | Fixed | Team choice |

### 3.4 Stage 1: TSA PreCheck lane

| ID | Assumption | Status | Source |
|---|---|---|---|
| A16 | PreCheck screening has a mean of 60 s (μ = 1/min) and a standard deviation of 30 s. With λ = 0.16/min (A9), ρ = 0.16, so the lane is stable and lightly used. | Fixed | Team estimate |

### 3.5 Stage 2: General security lane

| ID | Assumption | Status | Source |
|---|---|---|---|
| A17 | General screening has a mean of 120 s (μ = 0.5/min, or 30 passengers per hour) and a standard deviation of 60 s. With λ = 0.64/min (A9), ρ = 1.28: one lane is overloaded, and its line grows by about 0.14 people per minute for the whole morning. This is the assumption the results depend on most (see §12). | Fixed | Team estimate |
| A18 | The overload is addressed by adding a second general lane (proposed system), which gives ρ = 0.64 per lane. General passengers wait in one shared waiting line, and the person at the front moves into whichever lane has fewer people (rule R3b). | Fixed | Team choice (closes Q4) |

The other overload options listed in v0.1 (a peak window, lower demand, balking) were dropped. Letting general passengers use an empty PreCheck lane (candidate rule R8) remains an idea for future work.

### 3.6 Stage 3: Gate area and group calls

| ID | Assumption | Status | Source |
|---|---|---|---|
| A19 | Passengers who clear security wait in the gate area, which has unlimited room, until their group is called. | Fixed | Team choice |
| A20 | There are 8 boarding groups with 10, 10, 10, 30, 30, 30, 30 and 30 passengers (180 in total). Each passenger is assigned to a group at random, without replacement, regardless of PreCheck status. | Fixed | Team choice (closes Q8) |
| A21 | The first group is called at 10:00. The next group is called when the service desk line has 5 or fewer people and at least 15 s have passed since the last call (R4). With 30 s steps, at most one group is called per step. A group is called whether or not its members have cleared security; members still in security join the desk line as soon as they clear. | Fixed | Team choice |
| A22 | Every called passenger who has cleared security goes to the desk line at once. There are no no-shows and no walk-up delay (the v0.1 gap between groups was dropped). | Fixed | Team choice |

### 3.7 Stage 4: Service desk

| ID | Assumption | Status | Source |
|---|---|---|---|
| A23 | Attendant S1 always works. Attendant S2 works during any step that starts with 15 or more people in the desk line, and is off otherwise. The check is made once per step, so S2 stops as soon as a step starts with 14 or fewer (closes Q5, Q6, Q11). | Fixed | Team choice |
| A24 | Each attendant takes 15 s per passenger, so each serves 2 passengers per 30 s step. | Fixed | Team estimate (closes Q9) |

### 3.8 Stage 5: Jet bridge, aisle and seating

| ID | Assumption | Status | Source |
|---|---|---|---|
| A26 | After the desk, passengers wait on the jet bridge (unlimited room) in FCFS order. One passenger enters the aisle at row 1 every 5 s, if row 1 is free. | Fixed | Team choice |
| A27 | The aircraft has 45 rows of 4 seats (180 seats) and one aisle. Each passenger gets a random seat, without replacement. | Fixed | Team choice |
| A28 | In the aisle, a passenger moves forward one row every 5 s if the row ahead is free; nobody passes anyone. At their row, a passenger takes 15 s to stow their bag and sit, and blocks the aisle while doing so. | Fixed | Team estimate (closes Q9) |
| A29 | Aisle blocking is modeled row by row (A28). This replaces the *c* parallel seating servers of v0.1. | Fixed | Team choice |

A25 (gap between groups) was removed in v0.2. See A22.

### 3.9 Boarding cutoff

| ID | Assumption | Status | Source |
|---|---|---|---|
| A34 | Boarding closes to new arrivals at 10:30. Anyone still in a security waiting line or lane is denied boarding, and so is anyone who has not arrived yet. Passengers already in the gate area, desk line, jet bridge or aisle still board, even after 10:30. | Fixed | Team choice |

### 3.10 Experiment design

| ID | Assumption | Status | Source |
|---|---|---|---|
| A30 | Each trial has a seed. Passenger attributes (arrival times, PreCheck status, group, seat) come from the main random stream; screening times come from a separate stream seeded `service-<seed>`. So for the same seed, both systems have exactly the same passengers (common random numbers). The two-lane system may use the screening draws in a different order. | Fixed | Team choice |
| A31 | `main.py` runs 10 trials as a quick check. Reported results use 50 trials (seeds 1–50) and give the mean ± standard deviation per trial. Confidence intervals, and a replication count chosen from a target interval width, have not been done yet. | Open (count) | Team choice (see Q10) |
| A32 | Runs are terminating: each starts empty at 07:00 and ends when every passenger is seated or denied. There is no warm-up period. | Fixed | Team choice (closes Q7) |

---

## 4. Decision points and rules

Rules are checked in the order listed. At each decision point they are mutually exclusive and exhaustive: every passenger state and system state leads to exactly one action.

| Rule | Decision point | Condition | Action | IDs | Status |
|---|---|---|---|---|---|
| R1 | D1 arrival at security | Passenger is PreCheck | Join the PreCheck waiting line | A3, A7 | Fixed |
| R2 | D1 arrival at security | Otherwise (general) | Join the general waiting line | A3, A7 | Fixed |
| R3 | Lane entry (every step) | Lane has room and its waiting line is not empty | Move the front of the waiting line into the lane; repeat while there is room | A14 | Fixed |
| R3b | Lane entry, proposed system only | At least one general lane has room and the waiting line is not empty | Move the front of the waiting line into the lane with fewer people (the first lane on a tie) | A18 | Fixed |
| R4 | D2 group call (every step) | Time ≥ 10:00, groups remain, desk line ≤ 5, and ≥ 15 s since the last call | Call the next group | A21 | Fixed |
| R5 | D2 group call (every step) | Passenger is in the gate area and their group has been called | Join the desk line | A19, A22 | Fixed |
| R6 | D3 second attendant (start of every step) | Desk line ≥ 15 | S1 and S2 both serve this step; otherwise only S1 serves | A23 | Fixed |
| R7 | D4 cutoff (first step at or after 10:30) | Passenger is in a security waiting line or lane, or has not arrived | Deny boarding | A34 | Fixed |

**Candidate rule (not implemented)**

| Rule | Decision point | Condition | Action | IDs |
|---|---|---|---|---|
| R8 | PreCheck lane becomes free | PreCheck lane and waiting line empty, general waiting line not empty | Screen the next general passenger in the PreCheck lane | Future work (A18) |

---

## 5. Input modeling

All values are team estimates from personal experience (see §3). They were not fitted to data.

| Random variable | ID | Distribution | Parameters | Data that would confirm it |
|---|---|---|---|---|
| Time between arrivals | A9 | Exponential | mean 75 s | Checkpoint entry timestamps; check whether the rate peaks before departure (a non-homogeneous Poisson process) |
| PreCheck status | A7 | Bernoulli | p = 0.2 | Share of PreCheck passengers on CHO flights |
| PreCheck screening | A11, A16 | Lognormal | mean 60 s, sd 30 s | Time study of screening |
| General screening | A11, A17 | Lognormal | mean 120 s, sd 60 s | Time study of screening; published lane throughput |
| Boarding group | A20 | Random, without replacement | group sizes 10, 10, 10, 30 × 5 | Airline boarding policy |
| Seat | A27 | Uniform, without replacement | seats 1–180 | Seat maps for CHO aircraft |
| Desk service | A24 | Fixed | 15 s | Gate observation |
| Aisle move / sitting | A28 | Fixed | 5 s per row / 15 s | Boarding studies or observation |

If data becomes available, follow the steps in Slideset 12, Part 4. Look at the data (histogram, lag correlation). Fit candidate families by maximum likelihood. Judge the fit with graphs first (Q–Q, density over histogram), then with K–S or χ². Compare upper quantiles, not just means. Keep validation data separate from the data used for fitting.

---

## 6. Analytic benchmarks

These values come from queueing theory with the current inputs. Use them to check that the simulation is in the right range. The simulation measures time in security to the end of a 30 s step (A33), so its averages run up to about 0.5 min above these values.

### 6.1 PreCheck lane as M/M/1 (λ = 0.16/min, μ = 1/min, ρ = 0.16)

The lane holds 5 people (A14), but the waiting line in front of it is unlimited, so the PreCheck line as a whole behaves like a single-server queue with unlimited room.

| Quantity | Formula | Value |
|---|---|---|
| Steady-state distribution | πₙ = (1 − ρ)ρⁿ | 0.84 · 0.16ⁿ |
| Lq | ρ² / (1 − ρ) | 0.030 |
| L | ρ / (1 − ρ) | 0.190 |
| Wq | Lq / λ | 0.19 min (11 s) |
| W (wait plus screening) | 1 / (μ − λ) | 1.19 min |
| P(Wq > t) | ρ e^{−(μ−λ)t} | 0.16 e^{−0.84t} |
| 95th-percentile wait | ln(ρ / 0.05) / (μ − λ) | 1.39 min |

**Lognormal screening, CV = 0.5 (M/G/1, Pollaczek–Khinchine):** Wq = Wq(M/M/1) × (1 + CV²)/2 ≈ 11 s × 0.625 ≈ 7 s, so W ≈ 1.12 min. The simulation's average PreCheck time (about 1.6 min) matches this once the step rounding is added.

### 6.2 One general lane: overloaded (λ = 0.64/min, μ = 0.5/min, ρ = 1.28)

With ρ > 1 there is no steady state, so use a fluid approximation. Between 07:00 and the 10:30 cutoff (210 min), about 0.64 × 210 ≈ 134 general passengers arrive and the lane can screen about 0.5 × 210 = 105. So about 29 general passengers should still be in security at the cutoff. The line grows by about 0.14 people per minute. A passenger who arrives t minutes after 07:00 waits about 0.14t / 0.5 ≈ 0.28t minutes, for example about 34 min at 09:00. The simulation gives about 32 passengers stuck in security at the cutoff.

### 6.3 Two general lanes: approximately M/M/2 (λ = 0.64/min, μ = 0.5/min per lane, ρ = 0.64)

| Quantity | Value |
|---|---|
| P₀ | 0.220 |
| Lq | 0.89 |
| Wq | 1.39 min |
| W (wait plus 2 min screening) | 3.4 min |
| Wq with lognormal screening, CV 0.5 (× 0.625) | 0.87 min, so W ≈ 2.9 min |

These values are approximate: each lane keeps its own line of up to 10 people (A14, R3b), so the lanes are not fully pooled, and the morning is finite. The simulation gives about 3.5 min.

### 6.4 Service desk: one group alone (A23, A24)

A group of 30 that reaches an empty desk at once is served 4 per step while the line is 15 or more (4 steps, 16 people) and then 2 per step (7 steps, 14 people). That is 11 steps, or 5.5 min. A group of 10 takes 5 steps, or 2.5 min. Serving all 180 passengers would take 22.5 min with S2 always on and 45 min with S1 alone, so whole-flight boarding (about 31 min in the simulation) should fall between these values.

### 6.5 Aisle (A28)

A passenger who walks to row 45 in an empty aisle needs about 44 moves × 5 s + 15 s to sit ≈ 4 min. This is a lower bound on the time between the last passenger leaving the desk and the last passenger seated.

---

## 7. Verification plan (does the program match this document?)

| ID | Check | Pass criterion | Status | Tests |
|---|---|---|---|---|
| V1 | Known answer: PreCheck as M/M/1 (exponential screening, long arrival stream) | 95% CIs for Lq, Wq, W and utilization cover the values in §6.1 | Not done (needs a test mode with exponential screening) | — |
| V2 | Known answer: PreCheck as M/G/1 (lognormal, CV 0.5) | Average time in PreCheck matches §6.1 after step rounding | Checked by hand (1.6 min vs. 1.12 min + up to 0.5 min rounding) | — |
| V3 | Known answer: two general lanes vs. M/M/2 | Average general time close to §6.3 | Checked by hand (3.5 min vs. about 2.9–3.4 min + rounding) | — |
| V4 | Flow conservation | Every passenger is in exactly one stage at every step; at the end, seated + denied = 180 | Done | `test_every_passenger_is_seated_or_denied`, `test_every_passenger_is_accounted_for_at_every_step`, `test_no_passenger_is_in_two_stages_at_once`, `test_counts_match_simulation_result` |
| V5 | Little's law | L = λW within sampling error | Not done | — |
| V6 | Input moments | Sample mean and variance of each input match §5 | Done | `TestLognormalScreening`, `TestPoissonArrivalStatistics`, `TestPassengerStatistics`, `TestPassengerDistribution` |
| V7 | Rule tests | One test per rule, at its boundary (for example R6 with 14 vs. 15 in line) | Done | `TestFillLane` (R3), `TestFillShortestLane` (R3b), `TestGroupCallRate` (R4), `test_servicedesk.py` (R6), `test_late_cutoff_denies_people`, `test_cutoff_clears_both_lanes` (R7), `test_sitting_passenger_blocks_the_aisle` (A28) |
| V8 | Transient check: one general lane | Number stuck in security at the cutoff is near the fluid estimate in §6.2 (about 29) | Checked by hand (about 32) | — |
| V9 | Reproducibility and common random numbers | Same seed gives the same result; both systems get the same passengers | Done | `test_same_seed_gives_same_result`, `test_screening_randomness_does_not_change_passengers`, `test_same_arrivals_as_main` |
| V10 | Second lane never makes things worse | On every seed, two lanes deny no more passengers than one lane | Done | `test_never_worse_on_the_same_seed` |

---

## 8. Validation plan (is this the right model?)

| Step | What it involves | Status |
|---|---|---|
| Walk-through | Review §3 and §4 with the team (and the instructor, if available) | Planned |
| Face validity | Check that waits, lane throughput and boarding time look plausible against published airport and airline figures | Not done (time constraints) |
| Sensitivity analysis | Vary the screening times (A16, A17), arrival rate (A9) and desk time (A24) to see which assumptions change the conclusion | Not done (time constraints) |
| Results validation | Compare outputs with real CHO data | Not done: no real system data is available. If any is obtained, keep it separate from data used to set inputs. |

Because of time constraints, the input values are team estimates from personal experience and were not tested. The results show how the system behaves under these assumptions, not exact predictions for CHO.

---

## 9. Traceability

| ID(s) | Code location | Tests |
|---|---|---|
| A7, A10, A20, A27 | `passenger.py`: `passenger`, `group_sizes`, `possible_seat_rows`; `main.py`: `TOTAL_PASSENGERS`, `PRECHECK_CHANCE` | `test_passenger.py`, `TestPassengerStatistics` |
| A9 | `main.py`: `generate_arrival_times`, `ARRIVAL_RATE`, `START_TIME` | `TestArrivalTimes`, `TestPoissonArrivalStatistics` |
| A11, A16, A17 | `main.py`: `lognormal_time`, `PRECHECK_TIME`, `PRECHECK_SD`, `SECURITY_TIME`, `SECURITY_SD` | `TestLognormalScreening` |
| A14, R3 | `precheck.py`, `security.py`: `MAX_QUEUE_SIZE`; `main.py`: `fill_lane` | `test_precheck.py`, `test_security.py`, `TestFillLane` |
| A18, R3b | `main_two_security.py`: `fill_shortest_lane`, `NUM_SECURITY_LANES` | `TestFillShortestLane`, `TestTwoLaneSimulation`, `TestSecondLaneImprovesOutcomes` |
| A33 | `main.py`: `STEP`; `precheck.py`, `security.py`: `serve()` | `ServeTestsMixin` (`tests/helpers.py`) |
| A19, A21, A22, R4, R5 | `main.py`: `simulate` (group call block), `BOARDING_START`, `NEXT_GROUP_THRESHOLD`, `GROUP_CALL_INTERVAL`, `NUM_GROUPS` | `TestGroupCallRate`, `TestPipelineIntegration` |
| A23, A24, R6 | `servicedesk.py` | `test_servicedesk.py` |
| A26, A28, A29 | `airplane.py` | `test_airplane.py` |
| A34, R7 | `main.py`, `main_two_security.py`: `BOARDING_CUTOFF` block in `simulate` | `test_late_cutoff_denies_people`, `test_cutoff_clears_both_lanes` |
| A30 | `main.py`: `simulate` (`random.seed`, `service_rng`) | `test_same_seed_gives_same_result`, `test_screening_randomness_does_not_change_passengers` |
| A31 | `main.py`: `SEEDS`; `security_tables.py`: `DEFAULT_TRIALS` | — |
| M1, M2, M4–M7 | `security_tables.py`: `run_seed`, `summary_stats` | `test_security_tables.py` |
| M3 | `analysis.py` | `test_analysis.py` |

---

## 10. Open questions

| ID | Question | Resolution |
|---|---|---|
| Q1 | Should security exit times feed the gate? | Closed: yes, the stages are linked (A5). |
| Q2 | Confirm the passenger count and PreCheck share. | Closed: 180 passengers, each PreCheck with probability 0.2 (A7). |
| Q3 | Poisson arrivals with a fixed count: how? | Closed: Poisson arrivals until 180 are drawn; late arrivals after 10:30 are part of the model (A9, A34). |
| Q4 | How is the general-lane overload handled? | Closed: compare one lane with two lanes (A18). Overflow to PreCheck (R8) is future work. |
| Q5 | Second scanner off threshold: 14 or 10? | Closed: the scanners were replaced by a service desk; S2 works in any step that starts with 15 or more in line (A23). |
| Q6 | Does scanner 2 finish a scan in progress? | Closed: no longer applies; the desk serves whole passengers per step (A23, A24). |
| Q7 | Warm-up only for the V1 run? | Closed: runs are terminating with no warm-up; V1 is not done yet (A32). |
| Q8 | How are passengers assigned to groups? | Closed: at random, regardless of PreCheck status (A20). |
| Q9 | Set the scan, gap and seating values. | Closed: desk 15 s, no gap, aisle 5 s per row, 15 s to sit (A22, A24, A28). |
| Q10 | Set the replication count from a target CI half-width (for example ±5% of the mean). | **Open.** 50 trials are used (A31). |
| Q11 | Which idle scanner takes the next passenger? | Closed: no longer applies; S1 serves first (A23). |
| Q12 | Should arrivals peak 1–2 hours before departure (a non-homogeneous Poisson process) instead of coming at a constant rate? | **Open** (A9). |
| Q13 | Which aircraft are we modeling? Real 180-seat jets have about 30 rows of 6 seats, and CHO mostly sees smaller regional jets. | **Open** (A27). |
| Q14 | Should security also serve passengers from other flights that morning? | **Open** (A2). |

---

## 11. Build history and next steps

The v0.1 build plan (SimPy, versions v0.1 to v1.0) was not followed. The model was built as one fixed time-step program with unit and integration tests for each part (§7, §9).

Remaining work, in priority order:

1. Report 95% confidence intervals, including a paired interval for the difference between the two systems, and justify the replication count (A31, Q10).
2. Add a test mode with exponential screening and a long arrival stream, and run V1 and V5.
3. Run a sensitivity analysis on the screening times and arrival rate (§8).
4. Fix `analysis.py`: in the two-lane system it counts security as busy whenever either lane is busy, which overstates utilization. Use M4 from `security_tables.py` instead.

---

## 12. Known limitations

- **Inputs are not tested.** Every numeric input is a team estimate from personal experience. Because of time constraints, none was fitted to data or tested with a sensitivity analysis (§5, §8).
- **The general screening time matters most.** One general lane is overloaded only because a 2 min mean screening time (A17) limits it to 30 passengers per hour. The case for a second lane depends on this value.
- **Only one flight** passes through security (A2).
- **Arrivals come at a constant rate** from 07:00 (A9). Real passengers mostly arrive 1–2 hours before departure. The roughly 12 late arrivals per flight are a result of this choice.
- **The aircraft layout** of 45 rows × 4 seats (A27) does not match a typical 180-seat jet.
- **30 s time steps** (A33): times in security are accurate to about ±30 s, which matters most for short PreCheck times.
- **No confidence intervals yet**: results are reported as mean ± standard deviation per trial (A31).
- **Not modeled:** staffing changes, breaks, fatigue, secondary screening, no-shows, families, mobility assistance, walking time (A4, A6, A10, A12, A22).
- **Fixed times:** desk, aisle and sitting times are not random (A11).

---

## 13. Change log

| Version | Date | Changes |
|---|---|---|
| v0.1 | 2026-11-18 | Restructured into the Slideset 12 format: added IDs (M, A, D, R, V, Q), sources, a rule table, a traceability map, verification and validation plans, a build plan and open questions. No assumption values or statuses were changed. Added the open questions Q3, Q5, Q6 and Q7, which came from inconsistencies found during the restructuring. |
| v0.2 | 2026-12-08 | Brought the document in line with the code. Passengers 150 → 180; arrivals 2.5/min → 0.8/min (1 per 75 s); PreCheck screening 30 s → 60 s; general screening 1 min → 2 min, both lognormal CV 0.5. Lanes now have limited room (5 and 10) with waiting lines in front (A14). Security now feeds the gate (A5). Gate scanners replaced by a service desk with an on-demand second attendant (A23, A24); the *c* seating servers replaced by a 45-row aisle with no passing (A27–A29); 8 boarding groups (A20); 10:30 cutoff (A34); 30 s time steps (A33); second general lane as the proposed system (A18). Removed A25 (gap between groups). Rewrote the rules (§4), inputs (§5), benchmarks (§6), verification status (§7) and traceability (§9). Closed Q1–Q9 and Q11; added Q12–Q14. Stated that inputs are team estimates from personal experience and were not tested, because of time constraints. |
