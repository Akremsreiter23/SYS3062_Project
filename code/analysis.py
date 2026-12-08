"""Bottleneck analysis: run many trials and measure how many passengers are in
each stage over time, how long they spend in each stage, and how busy each
resource is. Usage:  python3 analysis.py [num_trials] [--two-lanes]
  default      -> one general security lane (main.py), chart saved to charts/stage_counts.png
  --two-lanes  -> two general security lanes (main_two_security.py), chart saved to charts/stage_counts_two_lanes.png"""
import os
import sys
import statistics
from collections import defaultdict

import main

# All charts and diagrams go in the project's charts/ folder (next to code/ and tests/)
CHARTS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "charts")


def default_chart_path(two_lanes=False):
    return os.path.join(CHARTS_DIR, "stage_counts_two_lanes.png" if two_lanes else "stage_counts.png")

STAGES = ["precheck_waiting", "precheck_lane", "security_waiting", "security_lane",
          "gate_area", "desk_line", "jet_bridge", "aisle", "seated", "denied"]
LABELS = {
    "not_arrived": "Not arrived", "precheck_waiting": "Precheck wait", "precheck_lane": "Precheck lane",
    "security_waiting": "Security wait", "security_lane": "Security lane", "gate_area": "Gate area",
    "desk_line": "Desk line", "jet_bridge": "Jet bridge", "aisle": "Aisle", "seated": "Seated",
    "denied": "Denied",
}
# Stages that represent waiting/service, in passenger flow order
FLOW = ["security_waiting", "security_lane", "precheck_waiting", "precheck_lane",
        "gate_area", "desk_line", "jet_bridge", "aisle"]


def run_trial(seed, sim=main):
    """Run one trial and record counts per stage per step and each passenger's stage history."""
    counts = {}                         # sim_time -> {stage: count}
    first_seen = defaultdict(dict)      # passenger id -> {stage: first time seen}
    arrival = {}                        # passenger id -> arrival time
    flags = {"s2_steps": 0, "boarding_steps": 0, "sec_busy": 0, "sec_open": 0,
             "pre_busy": 0, "pre_open": 0, "entry_blocked": 0}

    def on_step(t, state):
        row = {s: len(state[s]) for s in STAGES}
        row["not_arrived"] = main.TOTAL_PASSENGERS - state["created"]
        counts[t] = row
        for s in STAGES:
            for p in state[s]:
                first_seen[id(p)].setdefault(s, t)
                arrival.setdefault(id(p), p.arrival_time)
        # Resource utilization while the airport is open (first arrival to cutoff)
        if t <= main.BOARDING_CUTOFF and state["created"] > 0:
            flags["sec_open"] += 1
            flags["sec_busy"] += row["security_lane"] > 0
            flags["pre_open"] += 1
            flags["pre_busy"] += row["precheck_lane"] > 0
        if t > main.BOARDING_START and (row["desk_line"] or row["jet_bridge"] or row["aisle"]):
            flags["boarding_steps"] += 1
            flags["s2_steps"] += state["s2_on"]
            flags["entry_blocked"] += row["jet_bridge"] > 0

    result = sim.simulate(seed, verbose=False, realtime=False, on_step=on_step)
    return result, counts, first_seen, arrival, flags


def stage_times(first_seen, arrival):
    """Minutes each passenger spent in each stage (until they reached the next stage)."""
    out = defaultdict(list)
    for pid, seen in first_seen.items():
        ordered = sorted(seen.items(), key=lambda kv: kv[1])
        start = arrival[pid]
        for i, (stage, t) in enumerate(ordered):
            if stage in ("seated", "denied"):
                break
            end = ordered[i + 1][1] if i + 1 < len(ordered) else None
            if end is not None:
                out[stage].append((end - t) / 60)
        if "seated" in seen:
            out["total"].append((seen["seated"] - start) / 60)
    return out


def pct(values, q):
    values = sorted(values)
    return values[min(len(values) - 1, int(q * len(values)))]


def main_analysis(n_trials=50, chart_path=None, sim=main, system_label=None):
    seeds = range(1, n_trials + 1)
    all_counts, all_times = [], defaultdict(list)
    peaks = defaultdict(list)
    results, util = [], defaultdict(list)
    events = defaultdict(list)

    for seed in seeds:
        result, counts, first_seen, arrival, flags = run_trial(seed, sim)
        results.append(result)
        all_counts.append(counts)
        for stage, vals in stage_times(first_seen, arrival).items():
            all_times[stage].extend(vals)
        for s in STAGES:
            series = [(c[s], t) for t, c in counts.items()]
            peak, when = max(series)
            peaks[s].append((peak, when))
        util["Security lane busy"].append(flags["sec_busy"] / max(1, flags["sec_open"]))
        util["Precheck lane busy"].append(flags["pre_busy"] / max(1, flags["pre_open"]))
        util["S2 open during boarding"].append(flags["s2_steps"] / max(1, flags["boarding_steps"]))
        util["Jet bridge backed up during boarding"].append(flags["entry_blocked"] / max(1, flags["boarding_steps"]))

        times = sorted(counts)
        seated = [(t, counts[t]["seated"]) for t in times]
        total_seated = seated[-1][1]
        events["Security line clears"].append(
            next((t for t in times if t > main.START_TIME + 3600 and counts[t]["security_waiting"] == 0
                  and counts[t]["security_lane"] == 0 and counts[t]["not_arrived"] == 0), times[-1]))
        events["First passenger seated"].append(next(t for t, s in seated if s > 0))
        events["50% of boarded seated"].append(next(t for t, s in seated if s >= total_seated / 2))
        events["Last passenger seated"].append(next(t for t, s in seated if s == total_seated))

    # ---- 1. Passengers in each stage over time (average over trials)
    columns = ["not_arrived", "security_waiting", "security_lane", "precheck_waiting", "precheck_lane",
               "gate_area", "desk_line", "jet_bridge", "aisle", "seated", "denied"]
    print(f"\n=== Average number of passengers in each stage ({n_trials} trials) ===")
    print("Time     " + " ".join(f"{LABELS[c][:9]:>9}" for c in columns))
    start = main.START_TIME
    end = max(max(c) for c in all_counts)
    avg_series = {}
    for t in range(start + main.STEP, end + 1, main.STEP):
        avg_series[t] = {c: statistics.mean(cnt.get(t, cnt[max(cnt)])[c] for cnt in all_counts) for c in columns}
    for t in range(start + 15 * 60, end + 1, 15 * 60):
        if t in avg_series:
            print(f"{main.clock(t)[:5]}    " + " ".join(f"{avg_series[t][c]:9.1f}" for c in columns))

    # ---- 2. Time spent per stage
    print(f"\n=== Minutes each passenger spends in each stage ===")
    print(f"{'Stage':<16}{'passengers':>11}{'mean':>8}{'90th pct':>10}{'max':>8}")
    for s in FLOW + ["total"]:
        vals = all_times.get(s, [])
        if vals:
            label = "Arrival->seated" if s == "total" else LABELS[s]
            print(f"{label:<16}{len(vals) / n_trials:11.1f}{statistics.mean(vals):8.1f}"
                  f"{pct(vals, 0.9):10.1f}{max(vals):8.1f}")

    # ---- 3. Peak queue sizes
    print(f"\n=== Peak number of people in each stage (average over trials) ===")
    for s in FLOW:
        vals = peaks[s]
        print(f"{LABELS[s]:<16} peak {statistics.mean(v for v, _ in vals):6.1f}   "
              f"typically at {main.clock(statistics.median(t for _, t in vals))[:5]}")

    # ---- 4. Utilization
    print(f"\n=== Resource utilization ===")
    for k, vals in util.items():
        print(f"{k:<38}{100 * statistics.mean(vals):6.1f}%")

    # ---- 5. Key events
    print(f"\n=== Key events (average time) ===")
    for k, vals in events.items():
        print(f"{k:<28}{main.clock(statistics.mean(vals))[:5]}")
    print(f"{'Boarding starts':<28}{main.clock(main.BOARDING_START)[:5]}")
    print(f"{'Boarding cutoff':<28}{main.clock(main.BOARDING_CUTOFF)[:5]}")

    # ---- 6. Outcomes
    print(f"\n=== Outcomes ===")
    print(f"Seated: {statistics.mean(r['seated'] for r in results):.1f}   "
          f"Denied: {statistics.mean(r['denied'] for r in results):.1f} "
          f"(sd {statistics.pstdev(r['denied'] for r in results):.1f})")

    if chart_path:
        make_chart(avg_series, columns, chart_path, n_trials, system_label)
    return {
        "avg_series": avg_series,
        "stage_times": dict(all_times),
        "utilization": {k: statistics.mean(v) for k, v in util.items()},
        "results": results,
    }


def make_chart(avg_series, columns, path, n_trials, label=None):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.dates  # noqa: F401

    times = sorted(avg_series)
    hours = [t / 3600 for t in times]
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11, 8), sharex=True)

    queues = ["security_waiting", "security_lane", "precheck_waiting", "precheck_lane",
              "gate_area", "desk_line", "jet_bridge", "aisle"]
    for c in queues:
        ax1.plot(hours, [avg_series[t][c] for t in times], label=LABELS[c], linewidth=1.8)
    ax1.set_ylabel("Passengers (avg)")
    title = f"Where passengers are, averaged over {n_trials} trials"
    ax1.set_title(f"{label}: {title.lower()}" if label else title)
    ax1.legend(ncol=4, fontsize=8, loc="upper left")
    ax1.grid(alpha=0.3)

    for c, style in [("not_arrived", ":"), ("seated", "-"), ("denied", "--")]:
        ax2.plot(hours, [avg_series[t][c] for t in times], style, label=LABELS[c], linewidth=2)
    ax2.set_ylabel("Passengers (avg)")
    ax2.set_xlabel("Time of day")
    ax2.legend(fontsize=8, loc="center left")
    ax2.grid(alpha=0.3)

    for ax in (ax1, ax2):
        for t, name in [(main.BOARDING_START, "boarding starts"), (main.BOARDING_CUTOFF, "cutoff")]:
            ax.axvline(t / 3600, color="gray", linestyle="--", linewidth=1)
        ax.set_xticks([h for h in range(7, 12)] + [h + 0.5 for h in range(7, 11)])
        ax.set_xticklabels([f"{int(h)}:{'30' if h % 1 else '00'}" for h in ax.get_xticks()])
    ax1.text(main.BOARDING_START / 3600, ax1.get_ylim()[1] * 0.95, " boarding", fontsize=8, color="gray")
    ax1.text(main.BOARDING_CUTOFF / 3600, ax1.get_ylim()[1] * 0.95, " cutoff", fontsize=8, color="gray")
    fig.tight_layout()
    if os.path.dirname(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
    fig.savefig(path, dpi=130)
    print(f"\nChart saved to {path}")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    n = int(args[0]) if args else 50
    if "--two-lanes" in sys.argv:
        import main_two_security
        main_analysis(n, chart_path=default_chart_path(two_lanes=True),
                      sim=main_two_security, system_label="Two security lanes")
    else:
        main_analysis(n, chart_path=default_chart_path())
