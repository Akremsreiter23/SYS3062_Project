# agent.md: Instructions for LLM Coding Agents

**Project:** Airport Passenger Simulation (SYS 3062)
**Applies to:** any LLM coding agent (Claude Code, Copilot, Codex, Cursor, etc.) that reads, writes or runs code in this repository.
**Version:** v0.1 (2026-12-03). Keep this version in step with [assumptions.md](assumptions.md).

---

## 1. What this project is

A discrete-event simulation of one flight's 180 passengers moving through four stages:

1. TSA PreCheck security lane (1 server)
2. General security lane (1 server, overloaded: ρ = 2)
3. Boarding gate (scanner 1 always on, scanner 2 on demand)
4. Airplane seating (single aisle, row-by-row, bag stowage and seat interference)

The study answers the questions in `assumptions.md` §1.1 and reports the measures M1–M5.

## 2. Source of truth: read these before writing code

| Document | What it decides | Agent's relationship to it |
|---|---|---|
| [assumptions.md](assumptions.md) | **Every** modeling decision: IDs A, D, R, V, M, Q | Read-only unless the user asks you to edit it. Code must match it. |
| [scenarios.md](scenarios.md) | Which configurations are run and compared | Each scenario becomes one config object. |
| Architecture specification | Modules, classes, data flow | Follow its module boundaries. |
| Test specification | Which tests exist and their pass criteria | Implement tests exactly as specified. |
| Analysis specification | Output analysis, CIs, plots | Follow it for anything in `experiment.py` / plotting. |

If two documents disagree, **assumptions.md wins**. Stop and report the conflict; do not choose silently.

## 3. Golden rules

1. **Document first, code second.** Never introduce a parameter value, distribution, rule or behavior that is not in `assumptions.md`. If you need one, stop and tell the user which ID is missing or which Q must be settled.
2. **Do not fill in blanks.** Values shown as `____` or marked **Open** (for example A27 cabin layout, A29 stow time, A34 interference time, A10 probabilities) are team decisions. Do not guess them. Put them in `config.py` as `None` with a comment pointing to the Q, and make the code raise a clear error if a run needs them.
3. **Cite IDs everywhere.** Every parameter, branch, function and test that implements an assumption carries its ID in a comment or docstring, for example `# A16`, `# R4`, `"""Implements R10–R12 (A28)."""`.
4. **One rule, one branch.** Each rule R1–R14 is one `if`/`elif` branch marked `# Rn`, in the order listed in §4 of assumptions.md. Rules at one decision point must be mutually exclusive and exhaustive, so end with an explicit `else` (R2, R6, R12, R14) rather than falling through.
5. **No magic numbers.** All numeric inputs live in `config.py`. Code in other modules reads them from config.
6. **Reproducibility is mandatory.** All randomness goes through the named, seeded streams in `inputs.py` (A30). Never call `random`, `np.random.*` module-level functions, or create an unseeded generator.
7. **Build in versions.** Follow the build plan (assumptions.md §11): v0.1 → v0.2 → … → v1.0. Do not start a version until every check of the earlier versions passes.
8. **Do not commit or push** unless the user asks.

## 4. Tech stack

- Python 3.11+
- **SimPy** for event logic (processes, `Resource`, `Store`, `Environment`)
- **NumPy** `np.random.Generator` for all random draws
- **Matplotlib** for plots
- **pytest** for tests
- SciPy only for statistics (t-quantiles, K–S tests) in analysis and tests

Do not add other dependencies without asking. Keep `requirements.txt` up to date.

## 5. Repository layout

Planned layout (from the traceability table, assumptions.md §9). Create files only as the build plan needs them.

```
SYS3062_Project/
├── agent.md            # this file
├── assumptions.md      # conceptual model (source of truth)
├── scenarios.md        # scenario description
├── requirements.txt
├── src/
│   ├── config.py       # all parameters, one dataclass per scenario (A7, A9, A11, A16, A17, A20, A22–A25, A27–A29, A33, A34)
│   ├── inputs.py       # named, seeded random streams and distribution samplers (A30, §5)
│   ├── entities.py     # Passenger dataclass and attribute draws (A7, A10)
│   ├── routing.py      # decision logic: choose_lane, release_next_group, scanner2_control, assign_group (R1–R9)
│   ├── security.py     # Stages 1–2 SimPy processes
│   ├── gate.py         # Stage 3 SimPy processes
│   ├── cabin.py        # Stage 4 aisle cells and seating (A28, A29, A34, R10–R14)
│   ├── stats.py        # collectors for M1–M5
│   └── experiment.py   # replications, CIs, scenario runner (A31, A32)
├── tests/
│   ├── test_verification.py   # V1–V12
│   └── test_rules.py          # V7 boundary tests, one per rule
└── results/            # generated output; do not hand-edit
```

## 6. Coding conventions

- **Time unit is minutes** in all code (assumptions.md says so). Convert seconds at the config boundary only, for example `scan_mean = 6 / 60  # A24: 6 s`.
- **Lognormal parameters:** config stores the *mean* and *CV* (as in the assumptions doc). Convert in one helper in `inputs.py`:
  `sigma² = ln(1 + CV²)`, `mu = ln(mean) − sigma²/2`. Never pass the mean directly as NumPy's `mean` argument.
- **Validation mode:** a config flag `validation_mode=True` switches every service time to exponential with the same mean (assumptions.md §5). V1 and V3 use it.
- **Named streams (A30):** one `np.random.Generator` per process, created from `np.random.SeedSequence(seed).spawn(...)` in a fixed order. Required streams: `arrivals`, `precheck_status`, `attributes`, `seat_assignment`, `precheck_service`, `general_service`, `gate_scan`, `group_gap`, `bag_stow`, and one for interference if it is random. Adding a stream appends to the end so earlier streams do not change.
- **Passenger state** is a dataclass with timestamps for every event (arrive, start service, end service, join gate line, scan, enter aisle, seated). Statistics are computed from these timestamps after the run, not inside processes.
- Type hints on all public functions. Docstrings state the IDs implemented.
- Keep SimPy processes thin: decision logic lives in pure functions in `routing.py` so it can be tested without running a simulation.

## 7. Model-specific traps (read carefully)

| Trap | Correct behavior | ID |
|---|---|---|
| Fixing PreCheck count to 36 | PreCheck is a Bernoulli(0.2) draw per passenger; the count varies per replication. Total is always exactly 180. | A7, V9 |
| Two separate arrival generators | One combined Poisson stream at 2.5/min, stopping after 180 arrivals, then thinning. | A9 |
| Treating Stage 2 as steady state | ρ = 2; it is transient. Do not report steady-state Wq for it. Report time-dependent queue length and time to clear. | A17, M5 |
| Applying warm-up to flight runs | Flight runs are terminating, start empty, no warm-up. Warm-up only in V1. | A32 |
| Releasing the next group too early | Next group waits until the previous group's line is fully empty, then a gap (A25). | A21, R3 |
| Scanner 2 hysteresis | On at N ≥ 15. Off threshold is a config value (14 or 10, Q5). What happens to the scan in progress is Q6; leave it configurable and default to the §6.3 benchmark behavior only when the user confirms. | A22, A23, R4–R6 |
| Passing in the aisle | No one passes anyone. A passenger stowing a bag blocks everyone behind. | A28, A29 |
| Seat interference count | Count only passengers already seated **between the aisle and the target seat on the same side of the same row**. | A34, R13, R14 |
| Overload option | A18 is Open. Do not implement Options A–D (or R7/R8) until the user says which one. Implement them as switchable scenarios if asked for all. | A18, Q4 |
| Linking security to boarding | Separate experiments (A5) unless Q1 is resolved otherwise. | A5 |

## 8. Testing and verification

- Every check V1–V12 in assumptions.md §7 becomes at least one pytest test, named after it (for example `test_v1_mm1_known_answer`).
- Every rule R1–R14 gets a boundary test (V7), for example R4 at N = 14 and N = 15.
- Statistical tests compare a **95% CI** to the analytic value (§6), not a point estimate. Use enough replications that the test is stable; mark slow tests with `@pytest.mark.slow`.
- Run `pytest -m "not slow"` after every change; run the full suite before saying a version is done.
- **Results from Stage 2, Stage 4 and lognormal scenarios are not trusted until V1–V3 pass.** Do not report them otherwise.
- If a test fails, report the failure and its output. Never loosen a tolerance or change an expected value to make a test pass without the user's approval.

## 9. Output and analysis

- Each scenario runs R replications (A31; count set by Q10). Report the mean and a 95% t-based CI for every measure M1–M5.
- Use common random numbers across scenarios (same seed per replication index) so comparisons are paired.
- Save raw per-passenger records to `results/<scenario>/` as CSV, then compute summaries from those files.
- Plots: queue length over time (M3) with replication bands; wait-time histograms; boarding time by scenario.

## 10. Traceability upkeep

When you implement an ID, update the traceability table in assumptions.md §9 **only if the user has allowed edits to that file**; otherwise list the new code locations in your summary so the team can add them.

## 11. When to stop and ask

Stop and ask the user instead of proceeding when:

- a value you need is blank, Open, or tied to an unresolved Q;
- the code would contradict an assumption, or two assumptions contradict each other;
- a verification check fails and the cause is not a clear coding bug;
- you would need a new dependency, a new file outside the layout above, or a change to assumptions.md.

## 12. Definition of done for a change

- [ ] Every new parameter, branch and test cites its ID.
- [ ] No hard-coded numbers outside `config.py`.
- [ ] All randomness goes through named streams.
- [ ] `pytest -m "not slow"` passes (full suite for a version milestone).
- [ ] Same seed gives identical output (`test_same_seed_same_output`).
- [ ] Summary to the user lists: IDs implemented, files changed, tests run and their results, and any open questions hit.
