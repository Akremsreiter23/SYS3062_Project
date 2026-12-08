#Table of how many tests each test file has, grouped by the layer of the program it tests.
#Counts are read from the tests/ folder every time, so the table stays correct when tests are added.
#Run:  python3 tests_table.py      -> prints the table and saves charts/test_counts.png
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TESTS_DIR = os.path.join(ROOT, "tests")
# All charts and diagrams go in the project's charts/ folder (next to code/ and tests/)
CHARTS_DIR = os.path.join(ROOT, "charts")
DEFAULT_PATH = os.path.join(CHARTS_DIR, "test_counts.png")

# (layer, test file, what it tests), in the same order as the architecture diagram
TEST_FILES = [
    ("Components (unit)", "test_passenger.py", "Seat row and group assignment"),
    ("Components (unit)", "test_precheck.py", "Precheck lane: capacity, lognormal screening"),
    ("Components (unit)", "test_security.py", "Security lane: capacity, lognormal screening"),
    ("Components (unit)", "test_servicedesk.py", "Service desk: S1 always on, S2 at 15 in line"),
    ("Components (unit)", "test_airplane.py", "Aisle movement, no passing, sitting time"),
    ("Simulation (integration)", "test_main.py", "Current system: full runs, means and variances"),
    ("Simulation (integration)", "test_main_two_security.py", "Two lanes: lane balance, fewer denials"),
    ("Reporting & charts", "test_analysis.py", "Stage counts over time, line charts"),
    ("Reporting & charts", "test_security_tables.py", "One vs. two lane tables, slide PNGs"),
    ("Reporting & charts", "test_architecture_diagram.py", "Architecture diagram"),
    ("Reporting & charts", "test_charts_folder.py", "Charts saved in charts/"),
    ("Reporting & charts", "test_tests_table.py", "This test-count table"),
]


def count_tests(tests_dir=TESTS_DIR):
    """Number of test cases in each test_*.py file in tests_dir."""
    loader = unittest.TestLoader()
    counts = {}
    for name in sorted(os.listdir(tests_dir)):
        if name.startswith("test_") and name.endswith(".py"):
            counts[name] = loader.discover(tests_dir, pattern=name, top_level_dir=tests_dir).countTestCases()
    return counts


def table_rows(counts):
    """Rows (layer, file, description, count); test files not listed in TEST_FILES go under 'Other'."""
    rows = [(layer, f, desc, counts[f]) for layer, f, desc in TEST_FILES if f in counts]
    listed = {f for _, f, _ in TEST_FILES}
    rows += [("Other", f, "", n) for f, n in sorted(counts.items()) if f not in listed]
    return rows


def format_table(rows):
    lines = ["| Layer | Test file | What it tests | Tests |", "|---|---|---|---|"]
    for layer, f, desc, n in rows:
        lines.append(f"| {layer} | {f} | {desc} | {n} |")
    lines.append(f"| **Total** | **{len(rows)} files** | | **{sum(r[3] for r in rows)}** |")
    return "\n".join(lines)


def save_png(rows, path=DEFAULT_PATH):
    """Slide-ready PNG (16:9) of the test counts, with a subtotal per layer."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    header = ["Layer", "Test file", "What it tests", "Tests"]
    cells, kinds = [], []          # kinds: "row", "subtotal", "total"
    layers = []
    for layer, *_ in rows:
        if layer not in layers:
            layers.append(layer)
    for layer in layers:
        group = [r for r in rows if r[0] == layer]
        for i, (_, f, desc, n) in enumerate(group):
            cells.append([layer if i == 0 else "", f, desc, str(n)])
            kinds.append("row")
        cells.append(["", "", f"{layer} subtotal", str(sum(r[3] for r in group))])
        kinds.append("subtotal")
    cells.append(["Total", f"{len(rows)} files", "", str(sum(r[3] for r in rows))])
    kinds.append("total")

    fig = plt.figure(figsize=(12, 6.75), dpi=200)   # 16:9, fills a slide
    fig.text(0.04, 0.955, "Test suite: number of tests", fontsize=22, fontweight="bold", ha="left", va="top")
    fig.text(0.04, 0.89, "Python unittest · run with: python3 -m unittest discover -s tests",
             fontsize=13, color="#555555", ha="left", va="top")
    ax = fig.add_axes([0.04, 0.03, 0.92, 0.80])
    ax.axis("off")

    table = ax.table(cellText=cells, colLabels=header, colWidths=[0.22, 0.27, 0.41, 0.10],
                     bbox=[0, 0, 1, 1], cellLoc="left")
    table.auto_set_font_size(False)
    table.set_fontsize(11.5)
    for (r, c), cell in table.get_celld().items():
        cell.set_edgecolor("#DDDDDD")
        cell.set_linewidth(0.8)
        cell.PAD = 0.03
        if c == 3:
            cell.set_text_props(ha="center")
        if r == 0:
            cell.set_facecolor("#1F3A5F")
            cell.set_text_props(color="white", fontweight="bold")
            continue
        kind = kinds[r - 1]
        if kind == "subtotal":
            cell.set_facecolor("#E8EEF6")
            cell.get_text().set_fontweight("bold")
            cell.get_text().set_color("#1F3A5F")
        elif kind == "total":
            cell.set_facecolor("#1F3A5F")
            cell.set_text_props(color="white", fontweight="bold")
        else:
            cell.set_facecolor("white")
            if c == 0:
                cell.get_text().set_fontweight("bold")

    if os.path.dirname(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
    fig.savefig(path, facecolor="white")
    plt.close(fig)
    return path


if __name__ == "__main__":
    rows = table_rows(count_tests())
    print(format_table(rows))
    out = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_PATH
    print(f"\nSaved {save_png(rows, out)}")
