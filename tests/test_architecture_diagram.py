"""Tests for code/architecture_diagram.py (software architecture PNG)."""
import glob
import os
import tempfile
import unittest

import helpers  # noqa: F401  (puts code/ on sys.path)
import architecture_diagram as ad

CODE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "code")
# helper scripts that are not part of the simulation itself
NOT_IN_DIAGRAM = {"architecture_diagram.py", "tests_table.py", "tempCodeRunnerFile.py"}


class TestArchitectureDiagram(unittest.TestCase):
    def test_every_module_is_in_the_diagram(self):
        # if a new .py file is added to code/, the diagram should be updated too
        modules = {os.path.basename(p) for p in glob.glob(os.path.join(CODE_DIR, "*.py"))} - NOT_IN_DIAGRAM
        titles = " ".join(box[5] for box in ad.BOXES.values())
        for module in modules:
            self.assertIn(module, titles, f"{module} is missing from the architecture diagram")

    def test_boxes_do_not_overlap(self):
        boxes = list(ad.BOXES.items())
        for i, (n1, (x1, y1, w1, h1, *_)) in enumerate(boxes):
            for n2, (x2, y2, w2, h2, *_) in boxes[i + 1:]:
                overlap = x1 < x2 + w2 and x2 < x1 + w1 and y1 < y2 + h2 and y2 < y1 + h1
                self.assertFalse(overlap, f"{n1} overlaps {n2}")

    def test_saves_slide_sized_png(self):
        with tempfile.TemporaryDirectory() as d:
            path = ad.make_diagram(os.path.join(d, "arch.png"))
            with open(path, "rb") as f:
                data = f.read()
            self.assertTrue(data.startswith(b"\x89PNG"))
            self.assertEqual((int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")), (2400, 1350))


if __name__ == "__main__":
    unittest.main()
