# Scenario Description: Airport Passenger Simulation

**Version:** v0.1 (2026-12-03). Matches [assumptions.md](assumptions.md) v0.1.
**Purpose:** Part 1 describes the real-world situation the model represents. Part 2 defines the simulation scenarios (configurations) we run and compare. Each scenario names the assumption IDs it uses or changes. Values still marked Open in the assumptions document are shown as **TBD (Qn)**.

---

## Part 1: The situation being modeled

### 1.1 Setting

A single-aisle, 180-seat flight departs from a small airport terminal. On the day of travel, our flight is the only one using this security checkpoint and gate (A2), so every passenger in line is one of our 180 passengers.

### 1.2 A passenger's journey

**Arriving at security.** Passengers arrive at the checkpoint one at a time and at random, about 2.5 per minute on average (A9). About one in five has TSA PreCheck (A7). Each passenger carries exactly one bag (A8).

**Security screening (Stages 1–2).** The checkpoint has two lanes, each with one screening officer (A3):

- **PreCheck lane:** screening takes about 30 seconds per passenger (A16). With only about 0.5 PreCheck arrivals per minute, the officer is busy only about a quarter of the time, and waits are short.
- **General lane:** screening takes about 1 minute per passenger (A17), but General passengers arrive at about 2 per minute. The officer can serve only half of the people who arrive, so the line grows by about one person every minute for as long as passengers keep arriving. This is the central problem the study looks at. With about 144 General passengers, arrivals stop after about 72 minutes, the last arrival waits roughly 72 minutes, and the lane does not empty until about 144 minutes after the first arrival.

Everyone is screened in the order they joined the line (A13). Nobody leaves the line, switches lanes, or needs secondary screening (A6, A14).

**At the gate (Stage 3).** Boarding happens in a separate experiment from security (A5): every passenger is already waiting at the gate (A26). The gate agent first calls pre-boarding (G0: passengers with disabilities, active-duty military and veterans), then groups G1 to G8 in order (A20, A33). Each group lines up at once when called. The next group is not called until the previous group's line has completely cleared, plus a short gap of about a minute for the call and walk-up (A21, A25).

Boarding passes are scanned at about 6 seconds each (A24). Scanner 1 is always open. When 15 or more passengers are in the gate line, a second agent opens scanner 2; when the line drops back to the off threshold (14, or 10; Q5), scanner 2 closes again (A22, A23, R4–R6).

**Walking down the aisle and sitting (Stage 4).** After the scan, passengers walk down the jet bridge and enter the plane through the single front door. The aisle is one person wide, and nobody can pass anybody (A28). Each passenger walks to their row, stops, and puts their bag in the overhead bin, blocking everyone behind them (A29). If someone is already sitting between the aisle and their seat (for example, a window passenger whose middle and aisle neighbors are already seated), those people have to stand up and let them in, which takes extra time while the aisle stays blocked (A34). Boarding ends when the last passenger sits down (A35).

### 1.3 What the decision makers want to know

The airport and airline want to know:

1. How long passengers wait at each security lane, and how long the General lane takes to clear.
2. Which way of handling the General lane overload works best, given that only two lanes are available.
3. How long boarding takes, and how much the on-demand second scanner helps.
4. How the boarding-group order and seat interference in the aisle affect total boarding time.

(assumptions.md §1.1)

### 1.4 What is left out

Check-in, walking time inside the terminal, other flights, staff breaks, late or missing passengers, full overhead bins, rear-door boarding and families with small children are not modeled (A2, A4, A10, A12, A26, A29). See assumptions.md §12.

---

## Part 2: Simulation scenarios

### 2.1 Common settings (all scenarios unless stated)

| Setting | Value | ID |
|---|---|---|
| Passengers per flight | 180; each PreCheck with probability 0.2 | A7 |
| Arrivals | One Poisson stream, 2.5/min, until 180 have arrived; thinned to PreCheck/General | A9 |
| PreCheck service | Lognormal, mean 0.5 min, CV 0.5 | A11, A16 |
| General service | Lognormal, mean 1 min, CV 0.5 | A11, A17 |
| Gate scan | Lognormal, mean 6 s, CV 0.5 | A24 |
| Gap between groups | Lognormal, mean ≈ 60 s, CV TBD (Q9) | A25 |
| Scanner 2 | On at N ≥ 15; off at 14 | A22, A23 |
| Cabin, aisle, stow, interference | TBD (Q9) | A27, A28, A29, A34 |
| Pre-boarding and card-holder probabilities | TBD (Q13) | A10 |
| Run type | Terminating, starts empty, no warm-up | A32 |
| Replications | R, set from target CI half-width (Q10); 95% t-CI | A31 |
| Random numbers | Named, seeded streams; common random numbers across scenarios | A30 |

### 2.2 Scenario list

Scenarios are grouped by the study question they answer. **Baseline** scenarios run on every build from the version shown; the others are comparisons.

#### Validation scenarios (must pass before any results are reported)

| ID | Name | What changes from common settings | Purpose | Check |
|---|---|---|---|---|
| S-V1 | PreCheck as M/M/1 | Exponential service; long open-ended arrival stream at 0.5/min; warm-up removed | Compare with M/M/1 theory (Wq = 10 s, W = 40 s) | V1, V5 |
| S-V2 | PreCheck as M/G/1 | As S-V1 with lognormal CV 0.5 | Compare with Pollaczek–Khinchine (Wq ≈ 6.25 s) | V2 |
| S-V3 | One boarding group | One group of 30, exponential scans, μ = 10/min per scanner | Clear time 132 s (sd 25 s) | V3 |
| S-V4 | Stage 2 transient | Full flight, exponential General service | Last arrival ≈ 72 min, lane clears ≈ 144 min | V8 |

#### Security scenarios (Questions 1 and 2)

| ID | Name | What changes | Key outputs |
|---|---|---|---|
| S1 | **Security baseline** | None: two lanes, no overload handling beyond the finite population | M1–M3 per lane; General time to clear (M5) |
| S2-A | Peak window | Arrival rate 2/min for a finite peak (e.g. 30 min), then lower (e.g. 0.6/min) | Peak queue, time to clear |
| S2-B | Overflow to PreCheck | PreCheck officer serves a General passenger when the PreCheck line is empty (R7) | Waits in both lanes; combined utilization ≈ 0.83 |
| S2-C | Lower demand | General arrival rate below 1/min (e.g. 0.8/min) | Steady-state Wq (≈ 4 min under M/M/1) |
| S2-D | Balking | General passengers do not join when the line is over a threshold (R8) | Number who balk; waits of those who join |

S2-A to S2-D are the four candidate options in A18. Only the option the team chooses (Q4) is built in v0.5; the others may be run as comparisons if time allows. S2-D requires relaxing A14.

#### Boarding scenarios (Questions 3 and 4)

| ID | Name | What changes | Key outputs |
|---|---|---|---|
| S3 | **Boarding baseline** | None: G0 then G1–G8, scanner 2 on demand (on 15 / off 14) | Total boarding time (M5); time per group; scanner utilization (M4) |
| S3-1 | One scanner only | Scanner 2 never opens | Boarding time without the second scanner (reference: 180 s per full group vs. 132 s) |
| S3-2 | Wider hysteresis | Scanner 2 off threshold 10 instead of 14 (Q5) | Boarding time; number of on/off switches |
| S3-3 | Two scanners always on | Scanner 2 open the whole time | Upper bound on the scanner benefit |
| S4 | Group order variants | Alternative orderings of G3–G8 (e.g. window–middle–aisle vs. random vs. back-to-front); exact variants TBD (Q8) | Total boarding time; aisle blocking |
| S4-1 | No seat interference | Interference time set to 0 | How much of boarding time is due to seat interference |

### 2.3 Sensitivity runs

Run on top of the relevant baseline (S1 or S3), changing one input at a time (assumptions.md §8):

| Input | Range | ID |
|---|---|---|
| Service-time CV | 0.4, 0.5, 0.6 | A11 |
| Scanner 2 thresholds | On 12/15/18; off 10/14 | A22, A23 |
| Scan time mean | e.g. 5, 6, 7.5, 10 s (μ = 12, 10, 8, 6/min) | A24 |
| Bag stow time mean | TBD ± 50% | A29 |
| Interference time | TBD ± 50%, and 0 | A34 |
| PreCheck probability | 0.1, 0.2, 0.3 | A7 |

### 2.4 How scenarios are compared

- Every scenario uses the same R seeds (common random numbers, A30), so differences between scenarios are computed per replication (paired) and reported with a 95% CI.
- A difference is called meaningful only when its CI excludes zero.
- Lognormal scenarios are reported only after S-V1 to S-V4 pass (assumptions.md §7).

### 2.5 Mapping to the build plan

| Version | Scenarios available |
|---|---|
| v0.1 | S-V1 |
| v0.2 | S-V4, S1 (exponential) |
| v0.3 | S-V3, S3, S3-1, S3-2, S3-3 |
| v0.4 | S-V2, S1 and S3 with lognormal times, S4, S4-1, sensitivity runs |
| v0.5 | The chosen S2 option |
| v1.0 | All, with final replication count |

---

## Change log

| Version | Date | Changes |
|---|---|---|
| v0.1 | 2026-12-03 | First version, written from assumptions.md v0.1. |
