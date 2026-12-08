#Security comparison tables: one general security lane (main.py) vs two (main_two_security.py).
#Runs both simulations on the same seeds and groups passengers by the 30-minute window they arrived in.
#For each window it reports: arrivals, people in the general line at the end of the window,
#average general / precheck security wait, and how many were still in a security line at the cutoff.
#Prints an overall summary table first (one row per metric, one column per system).
#Run:  python3 security_tables.py        (50 seeds)
#      python3 security_tables.py 20     (20 seeds)
import os
import sys
import math
import main
import main_two_security

WINDOW = 30 * 60   # seconds per table row
NUM_WINDOWS = 7    # 07:00-10:30
DEFAULT_TRIALS = 50

# All charts and diagrams go in the project's charts/ folder (next to code/ and tests/)
CHARTS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "charts")

AFTER_SECURITY = ("gate_area", "desk_line", "jet_bridge", "aisle", "seated")


def _avg(values):
    return sum(values) / len(values) if values else float("nan")


def run_seed(module, seed):
    """Run one trial of `module` and return what happened to each passenger at security."""
    seen = {}        # id(passenger) -> passenger, for everyone who has arrived
    first_after = {} # id(passenger) -> first sim_time seen past security (end of the step they cleared)
    line_at = {}     # window end time -> people in the general line (waiting + lane)
    peak = {"line": 0, "last_seated": None, "busy": 0.0, "steps": 0}

    def hook(t, st):
        if t % WINDOW == 0 and t < module.BOARDING_CUTOFF:
            line_at[t] = len(st["security_waiting"]) + len(st["security_lane"])
        if t < module.BOARDING_CUTOFF:
            peak["line"] = max(peak["line"], len(st["security_waiting"]) + len(st["security_lane"]))
            # share of general lanes with someone in them (main.py has one lane, two-lane file reports each)
            lanes = st.get("security_lanes", [st["security_lane"]])
            peak["busy"] += sum(1 for lane in lanes if lane) / len(lanes)
            peak["steps"] += 1
        if len(st["seated"]) > (peak.get("n_seated") or 0):
            peak["n_seated"] = len(st["seated"])
            peak["last_seated"] = t
        for key in ("security_waiting", "security_lane", "precheck_waiting", "precheck_lane"):
            for p in st[key]:
                seen[id(p)] = p
        for key in AFTER_SECURITY:
            for p in st[key]:
                seen[id(p)] = p
                first_after.setdefault(id(p), t)

    result = module.simulate(seed, verbose=False, realtime=False, on_step=hook)

    passengers = []
    for pid, p in seen.items():
        cleared = pid in first_after
        window = int((p.arrival_time - module.START_TIME) // WINDOW)
        # measured at the end of the step they cleared, so accurate to about one STEP
        wait = (first_after[pid] - p.arrival_time) / 60 if cleared else None
        passengers.append({"window": window, "precheck": p.precheck, "cleared": cleared, "wait": wait})

    return {"result": result, "passengers": passengers, "line_at": line_at,
            "peak_line": peak["line"], "last_seated": peak["last_seated"],
            "busy": peak["busy"] / peak["steps"] if peak["steps"] else 0.0}


def _sd(values):
    if len(values) < 2:
        return 0.0
    m = _avg(values)
    return math.sqrt(sum((v - m) ** 2 for v in values) / (len(values) - 1))


# (label, key, format) for the summary table; format "clock" shows a time of day
SUMMARY_ROWS = [
    ("Passengers seated (of 180)", "seated", "num"),
    ("Denied boarding (total)", "denied", "num"),
    ("  - still in security at 10:30", "denied_in_line", "num"),
    ("  - arrived after 10:30", "denied_late", "num"),
    ("Avg general security wait (min)", "gen_wait", "num"),
    ("Longest general security wait (min)", "max_gen_wait", "num"),
    ("Avg precheck wait (min)", "pre_wait", "num"),
    ("Peak general security line (people)", "peak_line", "num"),
    ("General security lane busy (%)", "busy_pct", "num"),
    ("Last passenger seated", "last_seated", "clock"),
]


# General passenger outcomes (used for the slide PNGs)
OVERALL_ROWS = [
    ("Passengers booked", "booked", "int"),
    ("Arrived at the airport in time (before 10:30)", "arrived_in_time", "num"),
    ("Boarded the plane", "seated", "num"),
    ("Boarding rate (% of booked)", "boarded_pct", "num"),
    ("Boarding rate (% of on-time arrivals)", "boarded_on_time_pct", "num"),
    ("Denied boarding (total)", "denied", "num"),
    ("  - arrived in time but stuck in security", "denied_in_line", "num"),
    ("  - arrived too late", "denied_late", "num"),
    ("Boarding finished (last passenger seated)", "last_seated", "clock"),
]


def summary_stats(module, seeds):
    """Overall results per trial, returned as {key: (mean, sd)}."""
    per_trial = {key: [] for _, key, _ in SUMMARY_ROWS + OVERALL_ROWS}
    for seed in seeds:
        run = run_seed(module, seed)
        res = run["result"]
        gen = [p["wait"] for p in run["passengers"] if p["cleared"] and not p["precheck"]]
        pre = [p["wait"] for p in run["passengers"] if p["cleared"] and p["precheck"]]
        in_line = sum(1 for p in run["passengers"] if not p["cleared"])
        values = {
            "seated": res["seated"],
            "denied": res["denied"],
            "denied_in_line": in_line,
            "denied_late": res["denied"] - in_line,
            "gen_wait": _avg(gen),
            "max_gen_wait": max(gen) if gen else float("nan"),
            "pre_wait": _avg(pre),
            "peak_line": run["peak_line"],
            "busy_pct": 100 * run["busy"],
            "booked": main.TOTAL_PASSENGERS,
            "arrived_in_time": len(run["passengers"]),
            "boarded_pct": 100 * res["seated"] / main.TOTAL_PASSENGERS,
            "boarded_on_time_pct": 100 * res["seated"] / len(run["passengers"]) if run["passengers"] else float("nan"),
            "last_seated": run["last_seated"],
        }
        for key, v in values.items():
            if v is not None and not (isinstance(v, float) and math.isnan(v)):
                per_trial[key].append(v)
    return {key: (_avg(v), _sd(v)) for key, v in per_trial.items()}


def format_summary(one, two, n_trials, rows=None, title="Overall results"):
    rows = SUMMARY_ROWS if rows is None else rows
    lines = [f"{title} ({n_trials} trials, mean ± standard deviation)", ""]
    lines.append("| Metric | One security lane (current) | Two security lanes (proposed) |")
    lines.append("|---|---|---|")
    for label, key, kind in rows:
        cells = []
        for stats in (one, two):
            mean, sd = stats[key]
            if kind == "int":
                cells.append(f"{mean:.0f}")
            elif kind == "clock":
                cells.append(f"{main.clock(mean)[:5]} ± {sd / 60:.1f} min")
            else:
                cells.append(f"{mean:.1f} ± {sd:.1f}")
        lines.append(f"| {label} | {cells[0]} | {cells[1]} |")
    return "\n".join(lines)


def window_stats(module, seeds):
    """Average the per-window numbers over all seeds."""
    seeds = list(seeds)
    n = len(seeds)
    arrivals = [0] * NUM_WINDOWS
    denied = [0] * NUM_WINDOWS
    gen_wait = [[] for _ in range(NUM_WINDOWS)]
    pre_wait = [[] for _ in range(NUM_WINDOWS)]
    line = [[] for _ in range(NUM_WINDOWS)]
    seated, denied_total, denied_in_line = [], [], []

    for seed in seeds:
        run = run_seed(module, seed)
        in_line = 0
        for p in run["passengers"]:
            w = p["window"]
            arrivals[w] += 1
            if not p["cleared"]:
                denied[w] += 1
                in_line += 1
            elif p["precheck"]:
                pre_wait[w].append(p["wait"])
            else:
                gen_wait[w].append(p["wait"])
        for w in range(NUM_WINDOWS):
            end = module.START_TIME + (w + 1) * WINDOW
            if end in run["line_at"]:
                line[w].append(run["line_at"][end])
        seated.append(run["result"]["seated"])
        denied_total.append(run["result"]["denied"])
        denied_in_line.append(in_line)

    rows = []
    for w in range(NUM_WINDOWS):
        start = module.START_TIME + w * WINDOW
        rows.append({
            "start": start,
            "end": start + WINDOW,
            "arrivals": arrivals[w] / n,
            "line_at_end": _avg(line[w]) if line[w] else None,   # None = window ends at the cutoff
            "general_wait": _avg(gen_wait[w]),
            "precheck_wait": _avg(pre_wait[w]),
            "denied_in_line": denied[w] / n,
        })
    return {
        "rows": rows,
        "trials": n,
        "seated": _avg(seated),
        "denied": _avg(denied_total),
        "denied_in_line": _avg(denied_in_line),
        "denied_late": _avg(denied_total) - _avg(denied_in_line),
    }


def _fmt(x):
    return "-" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.1f}"


def format_table(title, stats):
    lines = [title, ""]
    lines.append("| Arrival window | Arrivals | People in general line at end | "
                 "Avg general wait (min) | Avg precheck wait (min) | Denied in security line |")
    lines.append("|---|---|---|---|---|---|")
    for r in stats["rows"]:
        span = f"{main.clock(r['start'])[:5]}-{main.clock(r['end'])[:5]}"
        line = "(cutoff)" if r["line_at_end"] is None else _fmt(r["line_at_end"])
        lines.append(f"| {span} | {_fmt(r['arrivals'])} | {line} | {_fmt(r['general_wait'])} | "
                     f"{_fmt(r['precheck_wait'])} | {_fmt(r['denied_in_line'])} |")
    total_arr = sum(r["arrivals"] for r in stats["rows"])
    lines.append(f"| **Total per trial** | **{total_arr:.1f}** | | | | **{stats['denied_in_line']:.1f}** |")
    lines.append("")
    lines.append(f"Seated: {stats['seated']:.1f}  |  Denied: {stats['denied']:.1f} "
                 f"({stats['denied_in_line']:.1f} still in security at the cutoff, "
                 f"{stats['denied_late']:.1f} arrived after the cutoff)  |  {stats['trials']} trials")
    return "\n".join(lines)


def main_tables(n_trials=DEFAULT_TRIALS):
    seeds = range(1, n_trials + 1)
    one = window_stats(main, seeds)
    two = window_stats(main_two_security, seeds)
    print(format_table("Table 1 - Current system: one general security lane (main.py)", one))
    print()
    print(format_table("Table 2 - Proposed system: two general security lanes (main_two_security.py)", two))
    print()
    print("Note: waits for late windows only include passengers who got through before the cutoff;")
    print("those who would have waited longest are counted in the last column instead.")
    return one, two


def main_summary(n_trials=DEFAULT_TRIALS):
    seeds = range(1, n_trials + 1)
    one = summary_stats(main, seeds)
    two = summary_stats(main_two_security, seeds)
    print(format_summary(one, two, n_trials, rows=OVERALL_ROWS))
    print()
    print(format_summary(one, two, n_trials, title="Detailed security results"))
    return one, two


PNG_FILES = {
    "one": "summary_one_lane.png",
    "two": "summary_two_lanes.png",
    "comparison": "summary_comparison.png",
}

# +1 = higher is better, -1 = lower is better (rows not listed have no "better" direction)
BETTER = {"seated": 1, "boarded_pct": 1, "boarded_on_time_pct": 1,
          "denied": -1, "denied_in_line": -1, "last_seated": -1,
          "gen_wait": -1, "max_gen_wait": -1, "pre_wait": -1, "peak_line": -1}
PCT_KEYS = {"boarded_pct", "boarded_on_time_pct", "busy_pct"}
GOOD, BAD, NEUTRAL = "#1B7F3B", "#B3261E", "#666666"


def _mean_text(stats, key, kind):
    mean = stats[key][0]
    if kind == "int":
        return f"{mean:.0f}"
    if kind == "clock":
        return main.clock(mean)[:5]
    return f"{mean:.1f}%" if key in PCT_KEYS else f"{mean:.1f}"


def _change(one, two, key, kind):
    """Text and color for the change from one lane to two lanes."""
    diff = two[key][0] - one[key][0]
    if kind == "clock":
        diff /= 60
    if abs(diff) < 0.05:
        return "no change", NEUTRAL
    unit = " min" if kind == "clock" else (" pts" if key in PCT_KEYS else "")
    text = f"{'+' if diff > 0 else '\u2212'}{abs(diff):.1f}{unit}"
    direction = BETTER.get(key, 0) * (1 if diff > 0 else -1)
    return text, GOOD if direction > 0 else BAD if direction < 0 else NEUTRAL


def _cell_text(stats, key, kind):
    mean, sd = stats[key]
    if kind == "int":
        return f"{mean:.0f}", "-"
    if kind == "clock":
        return main.clock(mean)[:5], f"{sd / 60:.1f} min"
    return f"{mean:.1f}", f"{sd:.1f}"


def save_summary_png(stats, title, path, n_trials, rows=None):
    """Save one system's summary as a slide-ready PNG table (16:9, white background)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    header = ["Metric", "Mean", "Std. dev."]
    table_rows = OVERALL_ROWS if rows is None else rows
    rows = []
    for label, key, kind in table_rows:
        mean, sd = _cell_text(stats, key, kind)
        rows.append([label.replace("  - ", "     – "), mean, sd])

    fig = plt.figure(figsize=(12, 6.75), dpi=200)   # 16:9, fills a slide
    fig.text(0.04, 0.95, title, fontsize=22, fontweight="bold", ha="left", va="top")
    fig.text(0.04, 0.885, f"CHO Airport simulation · {n_trials} trials (mean and standard deviation per trial)",
             fontsize=13, color="#555555", ha="left", va="top")
    ax = fig.add_axes([0.04, 0.04, 0.92, 0.78])
    ax.axis("off")

    table = ax.table(cellText=rows, colLabels=header, colWidths=[0.58, 0.21, 0.21],
                     bbox=[0, 0, 1, 1], cellLoc="center")
    table.auto_set_font_size(False)
    table.set_fontsize(14)
    for (r, c), cell in table.get_celld().items():
        cell.set_edgecolor("#DDDDDD")
        cell.set_linewidth(0.8)
        if c == 0:
            cell.set_text_props(ha="left")
            cell.PAD = 0.03
        if r == 0:
            cell.set_facecolor("#1F3A5F")
            cell.set_text_props(color="white", fontweight="bold")
        else:
            cell.set_facecolor("#F4F6F9" if r % 2 == 0 else "white")
            if rows[r - 1][0].startswith(" "):          # sub-rows of "Denied boarding"
                cell.get_text().set_color("#555555")

    fig.savefig(path, facecolor="white")
    plt.close(fig)
    return path


def save_comparison_png(one, two, path, n_trials, rows=None,
                        title="One security lane vs. two security lanes"):
    """Save a slide-ready PNG comparing both systems side by side, with the change in a colored column."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    header = ["Metric", "One lane\n(current)", "Two lanes\n(proposed)", "Change"]
    table_rows = OVERALL_ROWS if rows is None else rows
    rows, colors = [], []
    for label, key, kind in table_rows:
        change, color = _change(one, two, key, kind)
        rows.append([label.replace("  - ", "     \u2013 "), _mean_text(one, key, kind),
                     _mean_text(two, key, kind), change])
        colors.append(color)

    fig = plt.figure(figsize=(12, 6.75), dpi=200)   # 16:9, fills a slide
    fig.text(0.04, 0.95, title, fontsize=22, fontweight="bold", ha="left", va="top")
    fig.text(0.04, 0.885, f"CHO Airport simulation \u00b7 average of {n_trials} trials per system (same passengers)",
             fontsize=13, color="#555555", ha="left", va="top")
    ax = fig.add_axes([0.04, 0.04, 0.92, 0.78])
    ax.axis("off")

    table = ax.table(cellText=rows, colLabels=header, colWidths=[0.46, 0.18, 0.18, 0.18],
                     bbox=[0, 0, 1, 1], cellLoc="center")
    table.auto_set_font_size(False)
    table.set_fontsize(14)
    for (r, c), cell in table.get_celld().items():
        cell.set_edgecolor("#DDDDDD")
        cell.set_linewidth(0.8)
        if c == 0:
            cell.set_text_props(ha="left")
            cell.PAD = 0.03
        if r == 0:
            cell.set_facecolor("#1F3A5F")
            cell.set_text_props(color="white", fontweight="bold")
            continue
        cell.set_facecolor("#F4F6F9" if r % 2 == 0 else "white")
        sub_row = rows[r - 1][0].startswith(" ")      # sub-rows of "Denied boarding"
        if c == 3:
            cell.get_text().set_color(colors[r - 1])
            cell.get_text().set_fontweight("bold")
        elif sub_row:
            cell.get_text().set_color("#555555")
        if c == 2 and not sub_row:
            cell.get_text().set_fontweight("bold")

    fig.savefig(path, facecolor="white")
    plt.close(fig)
    return path


def export_summary_pngs(one, two, n_trials, out_dir=CHARTS_DIR):
    """Slide 1: the current system on its own. Slide 2: one lane vs. two lanes side by side.
    Saved in charts/ by default."""
    os.makedirs(out_dir, exist_ok=True)
    return {
        "one": save_summary_png(one, "Current system: one general security lane",
                                os.path.join(out_dir, PNG_FILES["one"]), n_trials),
        "comparison": save_comparison_png(one, two, os.path.join(out_dir, PNG_FILES["comparison"]), n_trials),
    }


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    n = int(args[0]) if args else DEFAULT_TRIALS
    one, two = main_summary(n)
    if "--png" in sys.argv:
        for path in export_summary_pngs(one, two, n).values():
            print(f"Saved {path}")
    print()
    main_tables(n)
