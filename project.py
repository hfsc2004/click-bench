"""Read CLICK ladder sections. All file offsets are relative to the original CKP."""
from dataclasses import dataclass
from struct import unpack_from
import csv
import io
import warnings

import laddercodec as lc
from pyrung.click.codegen import ladder_to_pyrung
from pyrung.click.ladder import LadderBundle


class ProjectError(ValueError):
    pass


@dataclass
class Scope:
    program: lc.Program
    notes: tuple[str, ...] = ()


@dataclass
class Drawing:
    scopes: list[Scope]
    version: str

    def select(self, index):
        for scope in self.scopes:
            if scope.program.prog_idx == index:
                return scope
        raise ProjectError(f"No program with ID {index}.")


@dataclass(frozen=True)
class Section:
    name: str
    offset: int
    size: int

    def content(self, data):
        return data[self.offset:self.offset + self.size]


def project_sections(data):
    """Partition a CKP into its known entries plus all bytes outside them."""
    if len(data) < 44:
        raise ProjectError("Incomplete CKP header.")
    scripts = unpack_from("<H", data, 42)[0]
    directory_end = 44 + 8 * scripts
    if directory_end > len(data) or scripts == 0:
        raise ProjectError("Missing or truncated CKP ladder directory.")

    sections = [Section("Directory", 0, directory_end)]

    def section(entry, marker, name, optional=False):
        start, size = unpack_from("<II", data, entry)
        if optional and (start, size) == (0, 0):
            return
        if start < directory_end or size < 12 or start + size > len(data):
            raise ProjectError(f"Invalid {marker.decode().strip()} section bounds.")
        if data[start:start + 8] != marker:
            raise ProjectError(f"Unrecognized {marker.decode().strip()} layout.")
        sections.append(Section(name, start, size))

    headers = (b"SC-PRJ  ", b"SC-INI  ", b"SC-NICK ", b"SC-DVIEW", b"SC-CMORE")
    for i, marker in enumerate(headers):
        section(2 + 8*i, marker, marker.decode().strip(), optional=i > 0)
    for i in range(scripts):
        section(44 + 8*i, b"SC-SCR  ", f"SC-SCR[{i + 1}]")
    result = []
    cursor = 0
    previous = "Directory"
    for part in sorted(sections, key=lambda s: s.offset):
        if part.offset < cursor:
            raise ProjectError("Overlapping CKP sections.")
        if part.offset > cursor:
            result.append(Section(f"Unmapped after {previous}", cursor, part.offset - cursor))
        result.append(part)
        cursor = part.offset + part.size
        previous = part.name
    if cursor < len(data):
        result.append(Section(f"Unmapped after {previous}", cursor, len(data) - cursor))
    return result


def script_sections(data):
    return [s.content(data) for s in project_sections(data) if s.name.startswith("SC-SCR[")]


def read_drawing(path):
    if path.suffix.lower() == ".csv":
        return Drawing([Scope(lc.Program("Main Program", 1, lc.read_csv(path)))], "rung CSV")
    data = path.read_bytes()
    parts = [data] if data.startswith(b"SC-SCR  ") else script_sections(data)
    return decode_scripts(parts)


def decode_scripts(parts):
    scopes = []
    ids = set()
    versions = set()
    for part in parts:
        if len(part) < 12:
            raise ProjectError("Truncated ladder header.")
        versions.add(f"{part[11]}.{part[10]:02d}")
        with warnings.catch_warnings(record=True) as messages:
            warnings.simplefilter("always")
            program = lc.decode_program(part)
        if program.prog_idx in ids:
            raise ProjectError(f"Duplicate program ID {program.prog_idx}.")
        ids.add(program.prog_idx)
        scopes.append(Scope(program, tuple(str(item.message) for item in messages)))
    scopes.sort(key=lambda scope: scope.program.prog_idx)
    return Drawing(scopes, "ladder format " + ", ".join(sorted(versions)))


def editable(scope):
    if scope.notes:
        raise ProjectError(f"{scope.program.name} has decoder warnings:\n" + "\n".join(scope.notes))
    opaque = (lc.Undecoded, lc.RawInstruction, lc.UnknownInstruction, lc.UnknownCondition)
    for i, rung in enumerate(scope.program.rungs, 1):
        cells = list(rung.instructions)
        for row in rung.conditions:
            cells.extend(item.contact if isinstance(item, lc.Tee) else item for item in row)
        if any(isinstance(cell, opaque) for cell in cells):
            raise ProjectError(f"{scope.program.name}, rung {i} contains an opaque cell.")
    return scope.program


def csv_matrix(scope):
    program = editable(scope)
    stop = "end" if program.prog_idx == 1 else "return"
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        return lc.csv_rows(program.rungs, stop=stop)


def csv_text(rows):
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(lc.CSV_HEADER)
    writer.writerows(rows)
    return stream.getvalue()


def python_model(drawing):
    main = drawing.select(1)
    subs = [scope for scope in drawing.scopes if scope is not main]
    programs = [editable(scope) for scope in drawing.scopes]
    # A standalone scan model cannot recreate configured interrupt tasks or hardware operations.
    supported = (lc.Coil, lc.Timer, lc.Counter, lc.Math, lc.Copy, lc.End, lc.Return, lc.Call)
    called = set()
    for prog in programs:
        for i, rung in enumerate(prog.rungs, 1):
            for op in rung.instructions:
                if isinstance(op, str) and op in ("", "NOP"):
                    continue
                if not isinstance(op, supported):
                    raise ProjectError(f"{prog.name}, rung {i}: {type(op).__name__} has no verified model here.")
                if isinstance(op, lc.Call):
                    called.add(op.subroutine.casefold())
    names = [scope.program.name.casefold() for scope in subs]
    if called != set(names) or len(set(names)) != len(names):
        raise ProjectError("The scan model requires every auxiliary program to be a uniquely named CALL target.")
    project = lc.Project(main.program, [scope.program for scope in subs])
    findings = lc.check(project)
    if findings:
        raise ProjectError("\n".join(f"Rung {f.rung}: {f.message}" for f in findings))
    def rows(scope):
        return (tuple(lc.CSV_HEADER), *(tuple(row) for row in csv_matrix(scope)))
    bundle = LadderBundle(rows(main), tuple((s.program.name, rows(s)) for s in subs))
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        return ladder_to_pyrung(bundle, validate=True)


def save_new(path, text):
    with path.open("x", encoding="utf-8", newline="") as output:
        output.write(text)
