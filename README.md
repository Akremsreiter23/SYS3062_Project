# SYS 3062 Project: Airport Passenger Simulation

A discrete-event simulation of one flight's passengers as they move from airport arrival through security, the boarding gate, and into their seats.

| Document | Contents |
|---|---|
| [README.md](README.md) | Model diagram and process overview (this file) |
| [assumptions.md](assumptions.md) | Every modeling assumption, rule and check, with IDs |
| [scenarios.md](scenarios.md) | The real-world situation and the scenarios we simulate |
| [agent.md](agent.md) | Instructions for LLM coding agents |

---

## Model diagram

```mermaid
flowchart TD
    ARR["<b>Arrive at airport</b><br/>Poisson arrivals, mean interarrival 1 min<br/>Stops after N = 180 passengers<br/>Each passenger gets a seat_number and a group"]
    D1{"<b>D1</b><br/>Before check-in"}
    PC["<b>TSA PreCheck</b> (Q1)<br/>1 server<br/>Lognormal, mean 0.5 min"]
    GEN["<b>General Security</b> (Q2)<br/>1 server<br/>Lognormal, mean 1 min"]
    WAIT["<b>Wait in terminal</b>"]
    D2{"<b>D2</b><br/>Group call"}
    D3{"<b>D3</b><br/>Attendant choice"}
    AT1["<b>Attendant 1</b><br/>1 server<br/>Lognormal, mean 0.05 min"]
    AT2["<b>Attendant 2</b><br/>1 server, only when Q3 ≥ 15<br/>Lognormal, mean 0.05 min"]
    SEAT["<b>Seat</b> (Q4)<br/>One server per row<br/>Deterministic, 0.25 min"]
    EXIT(["<b>Seated (exit)</b><br/>Run ends at t ≥ 210 min<br/>or when Q3 and Q4 are empty"])

    ARR --> D1
    D1 -- "R1: U(0,1) < 0.2" --> PC
    D1 -- "R1: otherwise" --> GEN
    PC --> WAIT
    GEN --> WAIT
    WAIT --> D2
    D2 -. "R2: group > group_called<br/>wait in terminal" .-> WAIT
    D2 -- "R2: group ≤ group_called<br/>join Q3 (R3 sets group_called)" --> D3
    D3 -- "R4" --> AT1
    D3 -. "R4: Q3 ≥ 15" .-> AT2
    AT1 -- "R5: Q4 < 45" --> SEAT
    AT2 -- "R5: Q4 < 45" --> SEAT
    SEAT -- "R6" --> EXIT
```

### Queues

| Queue | Where | Discipline | Capacity |
|---|---|---|---|
| Q1 | TSA PreCheck line | FCFS | Unlimited |
| Q2 | General security line | FCFS | Unlimited |
| Q3 | Gate line (passengers whose group has been called) | FCFS | Unlimited |
| Q4 | Jet bridge and aisle, up to the seat | FCFS, no passing | 45 passengers |

---

## Process walk-through

### 1. Arrival

Passengers arrive at the airport as a Poisson process with a mean interarrival time of **1 minute** (λ = 1 per minute). Arrivals stop after **N = 180** passengers. On arrival, each passenger is given a `seat_number` (1–180) and a boarding `group` (1–8).

### 2. Security (D1)

| Rule | Condition | Action |
|---|---|---|
| **R1** | U ~ Uniform(0, 1) < 0.2 | Join Q1, TSA PreCheck |
| **R1** | Otherwise | Join Q2, General Security |

| Server | Count | Service time |
|---|---|---|
| TSA PreCheck | 1 | Lognormal, mean 0.5 min |
| General Security | 1 | Lognormal, mean 1 min |

After screening, every passenger waits in the terminal.

### 3. Group call (D2)

The gate calls one boarding group at a time. The group most recently called is stored in `group_called`.

| Rule | Condition | Action |
|---|---|---|
| **R2** | Passenger's `group` ≤ `group_called` | Join the gate line, Q3. |
| **R2** | Otherwise | Wait in the terminal. Check again whenever `group_called` changes. |
| **R3** | Boarding starts at **t = 180 min**. Whenever Q3 is empty **and** both attendants are idle | `group_called += 1`, at most once every **0.25 min**. Stop after group 8. Stop boarding at **t = 210 min**. |

Because the test in R2 is "≤", a passenger who clears security after their group has been called joins Q3 right away.

### 4. Boarding pass scan (D3)

| Rule | Condition | Action |
|---|---|---|
| **R4** | Q3 < 15 | Use Attendant 1 when it is free. |
| **R4** | Q3 ≥ 15 | Use whichever attendant is free first. |
| **R5** | After the scan, Q4 < 45 | Send the passenger to Q4. |
| **R5** | Otherwise | Wait at the scanner until Q4 < 45. |

| Server | Count | Service time |
|---|---|---|
| Attendant 1 | 1 | Lognormal, mean 0.05 min (3 s) |
| Attendant 2 | 1 | Lognormal, mean 0.05 min (3 s) |

**Gate line as a birth–death process.** Let N be the number of passengers in the gate system and μ the scan rate of one attendant (1 / 0.05 min = 20 per min).

| State | Up rate (arrivals) | Down rate (scans) |
|---|---|---|
| N ≤ 14 | λ | μ (Attendant 1 only) |
| N ≥ 15 | λ | 2μ (both attendants) |

The up rate is λ in every state. This is the basis for the analytic check of one boarding group's clear time (see [assumptions.md](assumptions.md) §6.3).

### 5. Seating (Q4)

The cabin has 30 rows of 6 seats. Each row acts as one server, and taking a seat takes a fixed **0.25 min** (15 s).

| Rule | Action |
|---|---|
| **R6** | Move forward one row whenever the next row is free. Passengers cannot pass one another. Sit down when the current row = ⌈`seat_number` / 6⌉. Q4 drops by 1 when a passenger sits. |

### 6. End of simulation

The run ends when **either**:

1. time reaches **210 min**, or
2. Q3 and Q4 are both empty (everyone is seated).

---

## Differences from assumptions.md to settle

The diagram and [assumptions.md](assumptions.md) don't fully agree yet. Pick one value for each row below and update the other document to match.

| Item | Diagram | assumptions.md |
|---|---|---|
| Arrival rate | 1/min total | 2.5/min total (A9) |
| Security → boarding | Linked: passengers walk from security to the terminal and wait for their group | Separate experiments (A5, Open, Q1) |
| Groups | Groups 1–8 | G0 pre-boarding, then G1–G8 (A20, A33) |
| Next group called | When Q3 is empty and both attendants are idle, at most every 0.25 min | After the line clears, plus a lognormal gap with mean ≈ 1 min (A21, A25) |
| Gate scan time | 0.05 min (3 s) per attendant | 0.1 min (6 s), lognormal CV 0.5 (A24) |
| Second scanner | Used when Q3 ≥ 15 | On at N ≥ 15, off at 14 or 10 (A22, A23) |
| Jet bridge / aisle | At most 45 passengers in Q4 | Unlimited room on the bridge (A28) |
| Seating | Fixed 0.25 min per row server; no separate bag stowage or seat interference | Aisle cells, bag stowage and seat interference (A28, A29, A34) |
| Cabin | 30 rows × 6 seats (from ⌈seat_number/6⌉) | First, business and economy sections, layout Open (A27) |
| End of run | t = 210 min or everyone seated | Last passenger seated (A35) |

With 180 arrivals at 1/min, the last passenger reaches security at about t = 180 min, the time boarding starts. That leaves only 30 minutes until the 210 min cutoff, so some passengers may not be seated when the run ends. Record how many are left unseated as an output.

---

## Running the model

Python with SimPy, NumPy and Matplotlib (see [assumptions.md](assumptions.md) §1.3). Setup and run instructions will be added here once the code exists.
