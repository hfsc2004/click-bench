"""ClickBench offline CLICK ladder tools for Linux and macOS."""
import argparse
from version import __version__
import json
import math
from pathlib import Path
import runpy
import sys

import laddercodec as lc
from pyrung import PLC, Program
from compare import compare_files
from project import ProjectError, csv_matrix, csv_text, python_model, read_drawing, save_new


def inspect_file(path, detail):
    drawing = read_drawing(path)
    print(f"{path.name} ({drawing.version})")
    for scope in drawing.scopes:
        prog = scope.program
        count = len(prog.rungs)
        print(f"  [{prog.prog_idx}] {prog.name} — {count} {'rung' if count == 1 else 'rungs'}")
        for note in scope.notes:
            print(f"    WARNING: {note}")
        if detail:
            for i, rung in enumerate(prog.rungs, 1):
                print(f"    Rung {i}")
                if rung.comment:
                    print("      " + rung.comment.replace("\n", "\n      "))
                for cells, op in zip(rung.conditions, rung.instructions, strict=True):
                    contacts = [f"{column}={cell}" for column, cell in zip(lc.CSV_HEADER[1:], cells)
                                if cell not in ("-", "")]
                    print("      " + " ".join(contacts) + " -> " + str(op or "(wire)"))


def scan(path, settings, watches, count, dt):
    if count < 1 or not math.isfinite(dt) or dt <= 0:
        raise ProjectError("Scan count and scan period must be positive.")
    # Loading the user's Python program is explicit. Opening CKP/CSV never executes Python.
    model = runpy.run_path(str(path)).get("logic")
    if not isinstance(model, Program):
        raise ProjectError("The Python file must define a pyrung Program named logic.")
    plc = PLC(model, dt=dt)
    inputs = {}
    for setting in settings:
        name, sep, raw = setting.partition("=")
        if not sep or name not in plc.tags:
            raise ProjectError(f"Unknown tag or missing '=' in {setting!r}.")
        inputs[name] = json.loads(raw)
    for name in watches:
        if name not in plc.tags:
            raise ProjectError(f"Unknown tag {name!r}.")
    plc.patch(inputs)
    state = plc.run(count)
    print(json.dumps({"scan": state.scan_id, "seconds": state.timestamp,
                      "tags": {n: state.tags.get(n, plc.tags[n].default) for n in watches}}, indent=2))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=f"ClickBench {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    gui = commands.add_parser("editor", help="open the native offline rung editor")
    gui.add_argument("file", type=Path, nargs="?")
    info = commands.add_parser("inspect", help="list programs and decode warnings")
    info.add_argument("file", type=Path)
    info.add_argument("--rungs", action="store_true")
    diff = commands.add_parser("compare", help="compare two saved CKP files or two SCR ladder sections offline")
    diff.add_argument("before", type=Path)
    diff.add_argument("after", type=Path)
    extract = commands.add_parser("csv", help="export one ladder to a new editable CSV file")
    extract.add_argument("file", type=Path)
    extract.add_argument("output", type=Path)
    extract.add_argument("--program", type=int, default=1)
    model = commands.add_parser("model", help="translate supported ladder logic into editable Python")
    model.add_argument("file", type=Path)
    model.add_argument("output", type=Path)
    sim = commands.add_parser("scan", help="execute a trusted local Python model in the offline simulator")
    sim.add_argument("file", type=Path)
    sim.add_argument("--set", action="append", default=[], metavar="TAG=JSON")
    sim.add_argument("--watch", action="append", required=True, metavar="TAG")
    sim.add_argument("--scans", type=int, default=1)
    sim.add_argument("--dt", type=float, default=0.01, help="seconds per simulated scan")
    args = parser.parse_args(argv)
    try:
        if args.command == "editor":
            from editor import start
            start(args.file)
        elif args.command == "inspect":
            inspect_file(args.file, args.rungs)
        elif args.command == "compare":
            print(compare_files(args.before, args.after))
        elif args.command == "csv":
            if args.output.suffix.lower() != ".csv":
                raise ProjectError("Choose a .csv destination for the exported ladder.")
            scope = read_drawing(args.file).select(args.program)
            save_new(args.output, csv_text(csv_matrix(scope)))
        elif args.command == "model":
            if args.output.suffix.lower() != ".py":
                raise ProjectError("Choose a .py destination for the scan model.")
            save_new(args.output, python_model(read_drawing(args.file)))
        elif args.command == "scan":
            scan(args.file, args.set, args.watch, args.scans, args.dt)
    except (OSError, ValueError, lc.LaddercodecError, Warning, ImportError) as exc:
        print(f"click-bench: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
