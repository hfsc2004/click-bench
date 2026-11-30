"""Tk ladder diagram drawn from the same canonical rows as the cell editor."""
import re
import tkinter as tk
from tkinter import font, ttk
from textwrap import shorten


WIRE = "#324b58"
INK = "#172e40"
ACCENT = "#246473"
PAPER = "#fbfcfa"
PITCH = 60


def group_rungs(rows):
    """Keep continuation rows with their rung and attach leading comments."""
    comments, block = [], []
    for index, row in enumerate(rows):
        marker = row[0]
        if marker == "#" or marker.startswith("R"):
            if block:
                yield comments, block
                comments, block = [], []
        if marker == "#":
            comments.append(row[1] if len(row) > 1 else "")
        else:
            block.append((index, row))
    if block or comments:
        yield comments, block


class LadderView(ttk.Frame):
    def __init__(self, parent, edit_cell):
        super().__init__(parent)
        self.canvas = tk.Canvas(self, background=PAPER, highlightthickness=0)
        self.font = font.nametofont("TkDefaultFont")
        self.canvas.grid(row=0, column=0, sticky="nsew")
        for orient, command, option, position in [
            ("horizontal", self.canvas.xview, "xscrollcommand", dict(row=1, column=0, sticky="ew")),
            ("vertical", self.canvas.yview, "yscrollcommand", dict(row=0, column=1, sticky="ns")),
        ]:
            bar = ttk.Scrollbar(self, orient=orient, command=command)
            bar.grid(**position)
            self.canvas.configure(**{option: bar.set})
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        self.edit_cell = edit_cell
        self.canvas.bind("<Double-1>", self.edit_symbol)

    def edit_symbol(self, event):
        for tag in self.canvas.gettags("current"):
            if tag.startswith("cell/"):
                _, row, col = tag.split("/")
                self.edit_cell(int(row), int(col))
                return

    def render(self, rows):
        c = self.canvas
        c.delete("all")
        # Compress wire-only columns without dropping any horizontal or vertical segment.
        widths = [6] * 31 + [96]
        for row in rows:
            if row[0] == "#":
                continue
            for i, token in enumerate(row[1:33]):
                if token not in ("", "-", "|", "T"):
                    widths[i] = max(widths[i], 80, self.font.measure(token) + 32)
        left = 54
        right = left + sum(widths)
        top = 22
        for number, (comments, block) in enumerate(group_rungs(rows), 1):
            heading = next((s.strip() for s in comments if s.strip()), "")
            if heading:
                c.create_text(left, top, text=shorten(heading.splitlines()[0], width=96, placeholder="…"), anchor="w",
                              fill=ACCENT, font=self.font)
                top += 24
            if not block:
                continue
            y = top + 24
            bottom = y + (len(block) - 1) * PITCH + 14
            c.create_text(24, y, text=str(number), fill=ACCENT, font=self.font)
            for x in (left, right):
                c.create_line(x, top, x, bottom, fill=ACCENT, width=3)
            for k, (index, row) in enumerate(block):
                x = left
                for col, (token, width) in enumerate(zip(row[1:], widths), 1):
                    self.cell(x, y, width, token, index, col, k + 1 < len(block))
                    x += width
                y += PITCH
            top = bottom + 26
        bounds = c.bbox("all")
        content_width = max(right, bounds[2] if bounds else 0)
        c.configure(scrollregion=(0, 0, content_width + 26, top))

    def cell(self, x, y, width, token, row, col, has_next):
        if not token:
            return
        c = self.canvas
        middle = x + width / 2
        tag = f"cell/{row}/{col}"

        def line(*points):
            c.create_line(*points, fill=WIRE, width=2, tags=tag)

        if token in ("T", "|") or token.startswith(("T:", "|:")):
            line(x, y, x, y + (PITCH if has_next else 12))
            c.create_oval(x-3, y-3, x+3, y+3, fill=WIRE, outline="", tags=tag)
            if token.startswith(("T:", "|:")):
                token = token[2:]
        if token == "|":
            return
        if token in ("-", "T"):
            line(x, y, x + width, y)
            return
        contact = re.fullmatch(r"(~?)([A-Za-z]+[0-9]+)", token) if col < 32 else None
        coil = re.fullmatch(r"out\(([A-Za-z]+[0-9]+)\)", token) if col == 32 else None
        if contact or coil:
            edge = 6 if contact else 13
            line(x, y, middle-edge, y)
            line(middle+edge, y, x+width, y)
            if contact:
                for dx in (-6, 6):
                    line(middle+dx, y-8, middle+dx, y+8)
                if contact[1]:
                    line(middle-9, y+10, middle+9, y-10)
                label = contact[2]
            else:
                for dx, start in [(-6, 120), (6, -60)]:
                    c.create_arc(middle+dx-7, y-10, middle+dx+7, y+10,
                                 start=start, extent=120, style="arc", outline=WIRE, width=2, tags=tag)
                label = coil[1]
            c.create_text(middle, y-18, text=label, fill=INK, font=self.font, tags=tag)
        else:
            line(x, y, x+width, y)
            half = self.font.measure(token)/2 + 8
            c.create_rectangle(middle-half, y-12, middle+half, y+12, outline=WIRE, fill=PAPER, tags=tag)
            c.create_text(middle, y, text=token, fill=INK, font=self.font, tags=tag)
