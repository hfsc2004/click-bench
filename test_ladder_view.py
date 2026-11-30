"""Regression coverage for the motor sample's parallel branch and editable symbols."""
from pathlib import Path
import tkinter as tk
import unittest
from unittest.mock import patch

from editor import Editor
from ladder_view import group_rungs
from project import csv_matrix, read_drawing


SAMPLE = Path(__file__).parent / "examples/EP-MISC-021.ckp"


class LadderViewTests(unittest.TestCase):
    def test_branch_rows_belong_to_first_rung(self):
        rows = csv_matrix(read_drawing(SAMPLE).select(1))
        blocks = list(group_rungs(rows))
        self.assertEqual([len(block) for _, block in blocks], [4, 1, 1, 1, 1])
        self.assertEqual([row[1] for _, row in blocks[0][1]], ["X005", "C901", "C101", "X001"])

    def test_branch_geometry_and_shared_coil_edit(self):
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        self.addCleanup(root.destroy)
        app = Editor(root)
        app.open_path(SAMPLE)
        root.update()
        canvas = app.diagram.canvas
        self.assertEqual(app.tabs.tab(app.tabs.select(), "text"), "Ladder")
        first = next(i for i, row in enumerate(app.current()) if row[-1] == "out(Y001)")
        segments = []
        for row in range(first, first + 3):
            items = canvas.find_withtag(f"cell/{row}/2")
            verticals = [canvas.coords(item) for item in items if canvas.type(item) == "line"]
            segments.append(next(coords for coords in verticals if coords[0] == coords[2]))
        self.assertEqual(segments[0][2:], segments[1][:2])
        self.assertEqual(segments[1][2:], segments[2][:2])
        label = canvas.find_withtag(f"cell/{first}/32")[-1]
        x, y = map(int, canvas.coords(label))
        with patch("editor.simpledialog.askstring", return_value="out(C2)"):
            for _ in range(2):
                canvas.event_generate("<ButtonPress-1>", x=x, y=y)
                canvas.event_generate("<ButtonRelease-1>", x=x, y=y)
        root.update()
        self.assertEqual(app.table.item(str(first), "values")[-1], "out(C2)")
        self.assertTrue(app.dirty)
