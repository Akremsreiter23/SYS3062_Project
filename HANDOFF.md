# Handoff notes: CHO Airport passenger flow simulation

Status of the simulation as of 2026-12-08, for anyone (or any Claude session) picking up the work.
Project rules are in `claude.md`; modelling assumptions are in `assumptions.md`.

## How to run

```
cd code
python3 main.py                      # current system, 10 seeds in parallel, prints averages
python3 main_two_security.py         # proposed system (two general security lanes)
python3 analysis.py 50               # stage counts over time  -> charts/stage_counts.png
python3 analysis.py 50 --two-lanes   # same for two lanes      -> charts/stage_counts_two_lanes.png
python3 security_tables.py --png     # outcome tables          -> charts/summary_one_lane.png, charts/summary_comparison.png
python3 architecture_diagram.py      # software architecture   -> charts/architecture.png

cd ..
python3 -m unittest discover -s tests   # full test suite (180 tests)
```

## Model (current settings in `code/main.py`)

| Part | Setting |
|---|---|
| Time | 30 s steps from 07:00; boarding starts 10:00; cutoff 10:30 |
| Arrivals | Poisson, 1 passenger per 75 s on average, 180 passengers; 20% precheck |
| Precheck lane | room for 5; lognormal screening, mean 1 min, SD 30 s |
| General security lane | room for 10; lognormal screening, mean 2 min, SD 60 s |
| Group calls | 8 groups (10, 10, 10, 30, 30, 30, 30, 30); next group when desk line <= 5, at most every 15 s |
| Service desk | S1 always on, S2 on when 15+ in line; 15 s per passenger |
| Airplane | 45 rows x 4 seats, one aisle, no passing; 5 s per move, 15 s to sit |

`code/main_two_security.py` is identical except for 2 general security lanes (passengers join the shorter one).

## Findings so far (50 trials, same seeds for both systems)

**Bottleneck: general security.** It receives about 0.64 passengers/min (one every ~94 s) but can screen
only 0.5/min (2 min mean), so utilization is about 1.28 > 1 and the line grows all morning.
The lognormal shape is not the cause; the average rates are.

| Outcome | One lane (current) | Two lanes (proposed) |
|---|---|---|
| Boarded the plane (of 180) | 136.1 | 167.1 |
| Boarding rate, % of on-time arrivals | 81.1% | 99.3% |
| Denied: stuck in security at 10:30 | 32.1 | 1.1 |
| Denied: arrived after 10:30 | 11.8 | 11.8 |
| Avg general security wait | 28.9 min | 3.5 min |
| General lane busy | 97.5% | 59.5% (about 120 s / 188 s = 0.64 expected) |
| Last passenger seated | 10:31 | 10:33 |

- The gate area filling up before 10:00 is expected (nobody can board before then); it is not an inefficiency.
- Precheck is busy only about 5% of the time.

## Open ideas / next steps

1. **Service desk is the next bottleneck** once security is fixed (boarding finishes later with two lanes
   because more people reach the gate). Ideas: turn S2 on earlier, raise `NEXT_GROUP_THRESHOLD`, start boarding earlier.
2. **Cheaper alternative to a second lane:** let general passengers use the precheck lane when it is empty.
3. **Late arrivals (~12 per flight)** cannot be fixed by security changes; they come from the arrival process.
4. `analysis.py` text output: "Security lane busy" counts the two-lane system as busy if either lane is busy,
   so it overstates utilization there. `security_tables.py` measures it correctly.

## Code layout

See `charts/architecture.png`. In short:
- `code/passenger.py`, `precheck.py`, `security.py`, `servicedesk.py`, `airplane.py`: one class per part of the airport
- `code/main.py`, `main_two_security.py`: the time-step loop (`simulate(seed, on_step=...)`)
- `code/analysis.py`, `security_tables.py`, `architecture_diagram.py`: reporting; they read the per-step state through the `on_step` hook
- `tests/`: unit tests per class plus integration tests that check means and variances against expected values
