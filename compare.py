"""Compare saved CLICK project contents and decoded ladder rows without writing to either file."""
from dataclasses import dataclass
from difflib import SequenceMatcher
from hashlib import sha256
import warnings

import laddercodec as lc
from project import ProjectError, Section, decode_scripts, editable, project_sections


@dataclass
class Snapshot:
    kind: str
    data: bytes
    sections: dict
    programs: dict
    notes: list

    @classmethod
    def load(cls, path):
        data = path.read_bytes()
        if data.startswith(b"SC-SCR  "):
            kind = "SCR"
            parts = [Section("SC-SCR[1]", 0, len(data))]
        else:
            kind = "CKP"
            parts = project_sections(data)
        programs, notes = {}, []
        for part in parts:
            if not part.name.startswith("SC-SCR["):
                continue
            try:
                drawing = decode_scripts([part.content(data)])
            except ValueError as exc:
                notes.append(f"{part.name} could not be decoded: {exc}")
                continue
            scope = drawing.scopes[0]
            key = scope.program.prog_idx
            if key in programs:
                raise ProjectError(f"Duplicate program ID {key}.")
            programs[key] = scope
        return cls(kind, data, {p.name: p for p in parts}, programs, notes)


def compare_bytes(before, after):
    lines = []
    for name in dict.fromkeys((*before.sections, *after.sections)):
        left, right = before.sections.get(name), after.sections.get(name)
        if left is None:
            lines.append(f"  {name}: added ({right.size} bytes)")
        elif right is None:
            lines.append(f"  {name}: removed ({left.size} bytes)")
        else:
            old, new = left.content(before.data), right.content(after.data)
            if old != new:
                change = f"{left.size} -> {right.size} bytes"
                if left.size == right.size:
                    count = sum(a != b for a, b in zip(old, new))
                    change = f"{count} differing byte positions out of {left.size}"
                lines.append(f"  {name}: changed ({change})")
            elif left.offset != right.offset:
                lines.append(f"  {name}: identical contents, offset {left.offset} -> {right.offset}")
            else:
                lines.append(f"  {name}: identical contents and offset")
    return lines


def canonical_rungs(scope):
    program = editable(scope)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        stop = "end" if program.prog_idx == 1 else "return"
        return [tuple(tuple(row) for row in lc.csv_rows([rung], stop=stop))
                for rung in program.rungs]


def rung_span(start, end):
    return str(start + 1) if end == start + 1 else f"{start + 1}–{end}"


def rung_edits(old, new):
    lines = []
    for tag, i, j, k, end in SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
        if tag == "equal":
            continue
        if tag == "insert":
            lines.append(f"    Added rung(s) {rung_span(k, end)} in the second file")
        elif tag == "delete":
            lines.append(f"    Removed rung(s) {rung_span(i, j)} from the first file")
        else:
            lines.append(f"    Replaced rung(s) {rung_span(i, j)} with {rung_span(k, end)}")
            if j - i == end - k == 1 and len(old[i]) == len(new[k]):
                for row_number, (a, b) in enumerate(zip(old[i], new[k]), 1):
                    if len(a) != len(b):
                        continue
                    for column, left, right in zip(lc.CSV_HEADER, a, b):
                        if left != right:
                            lines.append(f"      Row {row_number}, {column}: {left!r} -> {right!r}")
    return lines or ["    Identical decoded ladder rows"]


def compare_files(first, second):
    before, after = Snapshot.load(first), Snapshot.load(second)
    if before.kind != after.kind:
        raise ProjectError("Compare two CKP containers or two standalone SCR ladder sections.")
    lines = [f"{s.kind} {p.name}  {len(s.data)} bytes  SHA-256 {sha256(s.data).hexdigest()}"
             for p, s in [(first, before), (second, after)]]
    lines.extend(compare_bytes(before, after))
    for path, snapshot in ((first, before), (second, after)):
        lines.extend(f"  {path.name}: {note}" for note in snapshot.notes)
    for ident in sorted(before.programs.keys() | after.programs.keys()):
        a, b = before.programs.get(ident), after.programs.get(ident)
        if a is None or b is None:
            if before.notes or after.notes:
                state = "decoded on one side only"
            else:
                state = "added" if a is None else "removed"
            lines.append(f"  Program {ident} {(a or b).program.name!r}: {state}")
            continue
        lines.append(f"  Program {ident} {a.program.name!r}: {len(a.program.rungs)} -> {len(b.program.rungs)} rungs")
        if a.program.name != b.program.name:
            lines.append(f"    Renamed to {b.program.name!r}")
        try:
            lines.extend(rung_edits(canonical_rungs(a), canonical_rungs(b)))
        except (ValueError, Warning) as exc:
            lines.append(f"    Ladder comparison incomplete: {exc}")
    return "\n".join(lines)
