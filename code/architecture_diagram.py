#Software architecture diagram of the CHO Airport simulation, saved as a slide-ready PNG (16:9).
#Three layers: reporting/analysis scripts -> simulation drivers -> component classes,
#plus the tests folder and the generated outputs.
#Run:  python3 architecture_diagram.py      -> charts/architecture.png
import os
import sys

# All charts and diagrams go in the project's charts/ folder (next to code/ and tests/)
CHARTS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "charts")
DEFAULT_PATH = os.path.join(CHARTS_DIR, "architecture.png")

NAVY = "#1F3A5F"
LAYER_COLORS = {
    "report": ("#E8F1FB", "#2F6DB5"),   # (fill, edge)
    "driver": ("#EAF6EE", "#2E8B57"),
    "component": ("#FDF3E6", "#C77C1E"),
    "side": ("#F2F2F2", "#777777"),
}

# Boxes: name -> (x, y, width, height, layer, title, body)
BOXES = {
    "analysis": (0.5, 6.55, 5.6, 1.45, "report", "analysis.py",
                 "Bottleneck analysis: people per stage over time,\n"
                 "time in each stage, utilization, line charts\n"
                 "(--two-lanes runs the two-lane model)"),
    "tables": (6.6, 6.55, 5.6, 1.45, "report", "security_tables.py",
               "One lane vs. two lanes on the same seeds:\n"
               "outcome + security tables, slide PNGs\n"
               "(--png)"),
    "main": (0.5, 3.55, 5.6, 1.9, "driver", "main.py  (current: 1 general lane)",
             "simulate(seed, on_step): 30 s time-step loop\n"
             "Poisson arrivals (1 per 75 s), 20% precheck\n"
             "group calls from 10:00, cutoff at 10:30\n"
             "multiprocessing Pool: parallel trials"),
    "two": (6.6, 3.55, 5.6, 1.9, "driver", "main_two_security.py  (proposed)",
            "Same loop and settings as main.py\n"
            "+ 2 general security lanes\n"
            "passengers join the shorter lane\n"
            "multiprocessing Pool: parallel trials"),
    "passenger": (0.5, 0.45, 2.16, 1.95, "component", "passenger.py",
                  "seat row\ngroup number\nprecheck flag\narrival time"),
    "precheck": (2.86, 0.45, 2.16, 1.95, "component", "precheck.py",
                 "lane, room for 5\nserve(): lognormal\nmean 1 min"),
    "security": (5.22, 0.45, 2.16, 1.95, "component", "security.py",
                 "lane, room for 10\nserve(): lognormal\nmean 2 min"),
    "desk": (7.58, 0.45, 2.16, 1.95, "component", "servicedesk.py",
             "S1 always on\nS2 on at 15 in line\n15 s per person"),
    "plane": (9.94, 0.45, 2.26, 1.95, "component", "airplane.py",
              "45-row aisle\nno passing\n15 s to sit"),
    "outputs": (12.75, 5.7, 2.75, 2.3, "side", "Outputs",
                "console summaries\ncharts/ folder:\nstage_counts*.png\nsummary_*.png\narchitecture.png"),
    "tests": (12.75, 0.45, 2.75, 5.0, "side", "tests/",
              "unittest suite\n\nunit tests:\none file per class\n\n"
              "integration tests:\nfull simulate() runs,\nmeans and variances\n"
              "vs. expected values\n\nreporting scripts\ntested too\n\n"
              "python3 -m unittest\ndiscover -s tests"),
}

LAYER_LABELS = [
    (8.25, "REPORTING & ANALYSIS"),
    (5.7, "SIMULATION DRIVERS"),
    (2.6, "COMPONENTS"),
]


def _box(ax, name):
    from matplotlib.patches import FancyBboxPatch
    x, y, w, h, layer, title, body = BOXES[name]
    fill, edge = LAYER_COLORS[layer]
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.12",
                                facecolor=fill, edgecolor=edge, linewidth=1.6))
    ax.text(x + 0.15, y + h - 0.15, title, fontsize=12, fontweight="bold", color=NAVY, ha="left", va="top")
    ax.text(x + 0.15, y + h - 0.5, body, fontsize=9.2, color="#333333", ha="left", va="top", linespacing=1.35)


def _arrow(ax, start, end, text=None, dashed=False, color="#555555", text_offset=(0.08, 0)):
    ax.annotate("", xy=end, xytext=start,
                arrowprops=dict(arrowstyle="-|>", color=color, lw=1.5, mutation_scale=14,
                                linestyle=(0, (4, 3)) if dashed else "-"))
    if text:
        mx, my = (start[0] + end[0]) / 2 + text_offset[0], (start[1] + end[1]) / 2 + text_offset[1]
        ax.text(mx, my, text, fontsize=8.3, color=color, ha="left", va="center", style="italic")


def make_diagram(path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig = plt.figure(figsize=(12, 6.75), dpi=200)       # 16:9, fills a slide
    fig.text(0.03, 0.965, "Software architecture: CHO Airport passenger flow simulation",
             fontsize=19, fontweight="bold", ha="left", va="top")
    ax = fig.add_axes([0.02, 0.01, 0.96, 0.87])
    ax.set_xlim(0, 15.7)
    ax.set_ylim(0, 8.85)
    ax.axis("off")

    for y, label in LAYER_LABELS:
        ax.text(0.5, y, label, fontsize=9, fontweight="bold", color="#777777", ha="left", va="bottom")

    for name in BOXES:
        _box(ax, name)

    # reporting -> drivers: both scripts call simulate() and read the per-step state through on_step
    line = dict(color="#555555", lw=1.3)
    ax.plot([3.3, 3.3], [6.55, 6.0], **line)
    ax.plot([9.4, 9.4], [6.55, 6.0], **line)
    ax.plot([3.3, 9.4], [6.0, 6.0], **line)
    for x in (3.3, 9.4):
        ax.annotate("", xy=(x, 5.45), xytext=(x, 6.0),
                    arrowprops=dict(arrowstyle="-|>", color="#555555", lw=1.3, mutation_scale=12))
    ax.text(6.35, 6.12, "simulate(seed, on_step): per-step state for counts, waits and tables",
            fontsize=8.3, color="#555555", ha="center", va="bottom", style="italic")

    # drivers -> components: both drivers create and step the same component objects
    targets = [BOXES[n][0] + BOXES[n][2] * 0.82 for n in ("passenger", "precheck", "security", "desk", "plane")]
    for x in targets:
        ax.annotate("", xy=(x, 2.4), xytext=(x, 2.95),
                    arrowprops=dict(arrowstyle="-|>", color="#555555", lw=1.3, mutation_scale=12))
    ax.plot([targets[0], targets[-1]], [2.95, 2.95], **line)
    ax.plot([3.3, 3.3], [3.55, 2.95], **line)
    ax.plot([9.4, 9.4], [3.55, 2.95], **line)
    ax.text(3.45, 3.25, "create + advance every 30 s step", fontsize=8.3, color="#555555",
            ha="left", va="center", style="italic")

    # reporting -> outputs
    _arrow(ax, (12.2, 7.3), (12.75, 7.3))
    # tests -> drivers and components
    for y in (4.5, 1.4):
        ax.annotate("", xy=(12.2, y), xytext=(12.75, y),
                    arrowprops=dict(arrowstyle="-|>", color="#777777", lw=1.3, linestyle=(0, (4, 3))))
    # tests -> reporting scripts (test_analysis.py, test_security_tables.py): routed up the right edge
    # and across the top so it does not cross the Outputs box or the other arrows
    dashed = dict(color="#777777", lw=1.3, linestyle=(0, (4, 3)))
    top_y, edge_x = 8.32, 15.62
    ax.plot([15.5, edge_x, edge_x, BOXES["analysis"][0] + 4.6], [3.0, 3.0, top_y, top_y], **dashed)
    for name in ("analysis", "tables"):
        x = BOXES[name][0] + 4.6
        ax.annotate("", xy=(x, BOXES[name][1] + BOXES[name][3]), xytext=(x, top_y),
                    arrowprops=dict(arrowstyle="-|>", mutation_scale=12, **dashed))
    ax.text(13.6, top_y + 0.06, "tests", fontsize=8.3, color="#777777", ha="center", va="bottom", style="italic")

    # passenger flow strip under the title: what the components model, in order
    flow = "Passenger flow:  arrival  →  precheck / security  →  gate area  →  " \
           "group call  →  service desk  →  airplane aisle  →  seated"
    fig.text(0.03, 0.905, flow, fontsize=10.5, color="#555555", ha="left", va="top")

    if os.path.dirname(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
    fig.savefig(path, facecolor="white")
    plt.close(fig)
    return path


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_PATH
    print(f"Saved {make_diagram(out)}")
