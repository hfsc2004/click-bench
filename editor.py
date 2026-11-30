"""Native offline editor for the canonical ladder CSV representation."""
import os
from version import __version__
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

import laddercodec as lc
from ladder_view import LadderView
from project import Drawing, ProjectError, Scope, csv_matrix, csv_text, python_model, read_drawing

# Show the instruction alongside the contacts, even when the rung has long runs of wire.
DISPLAY_ORDER = (0, 32, *range(1, 32))
BLANK_RUNG = ["R", "X001", *(["-"] * 30), "out(C1)"]
END_RUNG = ["R", *(["-"] * 31), "end()"]


def parse_rows(rows):
    with TemporaryDirectory() as folder:
        path = Path(folder, "ladder.csv")
        path.write_text(csv_text(rows), encoding="utf-8")
        return lc.read_csv(path)


def save_copy(path, content):
    temp = None
    try:
        with NamedTemporaryFile(mode="w", dir=path.parent, delete=False,
                                encoding="utf-8", newline="") as out:
            temp = Path(out.name)
            out.write(content)
        os.replace(temp, path)
    finally:
        if temp:
            temp.unlink(missing_ok=True)


class Editor:
    def __init__(self, root):
        self.root = root
        root.title(f"ClickBench {__version__}")
        logo_path = Path(__file__).with_name("logo.png")
        if logo_path.is_file():
            logo = tk.PhotoImage(master=root, file=str(logo_path))
            root.iconphoto(True, logo.subsample(13))
        root.geometry("1050x590")
        bar = ttk.Frame(root, padding=8)
        bar.pack(fill="x")
        for label, action in [("New", self.new), ("Open…", self.open),
                              ("Add rung", self.add), ("Delete row", self.remove),
                              ("Save ladder CSV…", self.save), ("Export model…", self.model)]:
            button = ttk.Button(bar, text=label, command=action)
            button.pack(side="left", padx=2)
            if action == self.add:
                self.add_button = button
            if action == self.remove:
                self.remove_button = button
        self.selector = ttk.Combobox(bar, state="readonly", width=27)
        self.selector.pack(side="right", padx=4)
        self.selector.bind("<<ComboboxSelected>>", lambda _: self.show())

        self.tabs = ttk.Notebook(root)
        self.tabs.pack(expand=True, fill="both", padx=8)
        self.diagram = LadderView(self.tabs, self.edit_cell)
        self.tabs.add(self.diagram, text="Ladder")
        pane = ttk.Frame(self.tabs)
        self.tabs.add(pane, text="Cells")
        self.table = ttk.Treeview(pane, columns=lc.CSV_HEADER, displaycolumns=[
            lc.CSV_HEADER[i] for i in DISPLAY_ORDER], show="headings", selectmode="browse")
        for i, label in enumerate(lc.CSV_HEADER):
            heading = {0: "Row", 32: "Instruction (AF)"}.get(i, label)
            self.table.heading(label, text=heading)
            self.table.column(label, stretch=False, width={0: 54, 32: 230}.get(i, 78))
        horiz = ttk.Scrollbar(pane, orient="horizontal", command=self.table.xview)
        vert = ttk.Scrollbar(pane, orient="vertical", command=self.table.yview)
        self.table.configure(xscrollcommand=horiz.set, yscrollcommand=vert.set)
        self.table.grid(row=0, column=0, sticky="nsew")
        horiz.grid(row=1, column=0, sticky="ew")
        vert.grid(row=0, column=1, sticky="ns")
        pane.rowconfigure(0, weight=1)
        pane.columnconfigure(0, weight=1)
        self.table.bind("<Double-1>", self.edit)
        self.status = tk.StringVar()
        ttk.Label(root, textvariable=self.status, padding=8, wraplength=1000).pack(fill="x")
        self.dirty = set()
        self.tabs.bind("<<NotebookTabChanged>>", lambda _: self.update_controls())
        self.new()
        root.protocol("WM_DELETE_WINDOW", lambda: root.destroy() if self.discard() else None)

    def discard(self):
        return not self.dirty or messagebox.askyesno("Unsaved ladder edits", "Discard the unsaved edits?")

    def new(self):
        if self.discard():
            program = lc.Program("Main Program", 1, parse_rows([BLANK_RUNG, END_RUNG]))
            self.load(Drawing([Scope(program)], "new ladder"), "Untitled")

    def open(self):
        file = filedialog.askopenfilename(filetypes=[("CLICK ladder", "*.ckp *.scr *.tmp *.csv"),
                                                     ("All files", "*")])
        if file:
            self.open_path(Path(file))

    def open_path(self, path):
        try:
            drawing = read_drawing(path)
            if self.discard():
                self.load(drawing, path.name)
        except (OSError, ValueError, Warning) as exc:
            messagebox.showerror("Open ladder", str(exc))

    def load(self, drawing, title):
        self.drawing = drawing
        self.rows = {}
        self.errors = {}
        self.dirty.clear()
        for i, scope in enumerate(drawing.scopes):
            try:
                self.rows[i] = csv_matrix(scope)
            except (ValueError, Warning) as exc:
                self.errors[i] = str(exc)
        self.selector["values"] = [f"{s.program.prog_idx} · {s.program.name}" for s in drawing.scopes]
        self.selector.current(0)
        self.root.title(f"{title} — ClickBench {__version__}")
        self.show()
        self.diagram.canvas.xview_moveto(0)
        self.diagram.canvas.yview_moveto(0)

    def show(self, select=None):
        index = self.selector.current()
        self.table.delete(*self.table.get_children())
        for i, row in enumerate(self.rows.get(index, ())):
            self.table.insert("", "end", iid=str(i), values=row)
        if select is not None and self.table.exists(str(select)):
            self.table.selection_set(str(select))
            self.table.see(str(select))
        self.diagram.render(self.rows.get(index, []))
        self.update_controls()

    def update_controls(self):
        index = self.selector.current()
        cells = self.tabs.index("current") == 1
        for button in (self.add_button, self.remove_button):
            button.state(["!disabled"] if cells and index in self.rows else ["disabled"])
        hint = "Double-click a cell to edit. R starts a rung. A blank marker continues it. # marks a comment."
        if not cells:
            hint = "Double-click a symbol to edit. Use Cells to add rungs and change wiring."
        self.status.set(self.errors.get(index) or
                        (("Unsaved edits. " if index in self.dirty else "") + hint))

    def current(self):
        return self.rows.get(self.selector.current())

    def changed(self, row):
        self.dirty.add(self.selector.current())
        self.show(select=row)

    def add(self):
        rows = self.current()
        if rows is None:
            return
        selected = self.table.selection()
        idx = int(selected[0]) if selected else next(
            (i for i, row in enumerate(rows) if row[-1:] == ["end()"]), len(rows))
        # Insert before the whole selected rung, including its comment and continuation rows.
        while idx > 0 and idx < len(rows) and rows[idx][0] == "":
            idx -= 1
        while idx > 0 and rows[idx - 1][0] == "#":
            idx -= 1
        rows.insert(idx, BLANK_RUNG.copy())
        self.changed(idx)

    def remove(self):
        selected = self.table.selection()
        if selected and self.current() is not None:
            idx = int(selected[0])
            self.current().pop(idx)
            self.changed(min(idx, len(self.current()) - 1))

    def edit(self, event):
        if self.current() is None or self.table.identify_region(event.x, event.y) != "cell":
            return
        item = self.table.identify_row(event.y)
        if not item:
            return
        idx = int(item)
        col = DISPLAY_ORDER[int(self.table.identify_column(event.x)[1:]) - 1]
        self.edit_cell(idx, col)

    def edit_cell(self, idx, col):
        row = self.current()[idx]
        if row[0] == "#" and col > 1:
            return
        value = simpledialog.askstring("Edit ladder cell", lc.CSV_HEADER[col],
                                       initialvalue=row[col] if col < len(row) else "")
        if value is not None:
            while len(row) <= col:
                row.append("")
            row[col] = value
            if col == 0 and value == "#":
                del row[2:]
            elif row[0] != "#" and len(row) < 33:
                row.extend([""] * (33 - len(row)))
            self.changed(idx)

    def write(self, text, suffix):
        file = filedialog.asksaveasfilename(defaultextension=suffix, confirmoverwrite=True,
                                             filetypes=[(suffix[1:].upper(), "*" + suffix)])
        if not file:
            return False
        path = Path(file)
        if path.suffix.lower() != suffix:
            raise ProjectError(f"Choose a file ending in {suffix}.")
        save_copy(path, text)
        return True

    def save(self):
        rows = self.current()
        if rows is None:
            return
        try:
            parse_rows(rows)
            if self.write(csv_text(rows), ".csv"):
                self.dirty.discard(self.selector.current())
                self.show()
        except (OSError, ValueError, Warning) as exc:
            messagebox.showerror("Save ladder CSV", str(exc))

    def model(self):
        try:
            if self.errors:
                raise ProjectError("\n".join(self.errors.values()))
            scopes = []
            for i, scope in enumerate(self.drawing.scopes):
                prog = scope.program
                scopes.append(Scope(lc.Program(prog.name, prog.prog_idx, parse_rows(self.rows[i]))))
            self.write(python_model(Drawing(scopes, self.drawing.version)), ".py")
        except (OSError, ValueError, Warning) as exc:
            messagebox.showerror("Export scan model", str(exc))


def start(path=None):
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        raise ProjectError(f"Could not open the Tk display: {exc}") from exc
    editor = Editor(root)
    if path:
        editor.open_path(path)
    root.mainloop()
