import contextlib
import io
from pathlib import Path
import runpy
import struct
import tempfile
import unittest

import laddercodec as lc
from pyrung import PLC

from click_native import main
from compare import compare_files
from project import Drawing, ProjectError, Scope, csv_matrix, csv_text, project_sections, python_model, read_drawing, script_sections


ROOT = Path(__file__).resolve().parent
SAMPLE = ROOT / "examples/EP-MISC-021.ckp"


class NativeLadderTests(unittest.TestCase):
    def test_compare_vendor_generated_v4_captures(self):
        folder = ROOT / "examples"
        message = compare_files(folder / "v4-copy-binary.scr", folder / "v4-copy-plain.scr")
        self.assertIn("587 -> 584 bytes", message)
        self.assertIn("'copy(CTD1,DF1,convert=to_binary)' -> 'copy(CTD1,DF1)'", message)
        self.assertEqual(message.count("Row 1,"), 1)

    def test_compare_accounts_for_unmapped_bytes_and_relocated_sections(self):
        data = SAMPLE.read_bytes()
        offset, size = struct.unpack_from("<II", data, 34)
        self.assertEqual(offset + size, len(data))  # SC-CMORE is last in this sample.
        with tempfile.TemporaryDirectory() as folder:
            changed = Path(folder, "relocated.ckp")
            source = bytearray(data[:offset] + b"pad" + data[offset:] + b"tail")
            struct.pack_into("<I", source, 34, offset + 3)
            changed.write_bytes(source)
            parts = project_sections(source)
            self.assertEqual(b"".join(p.content(source) for p in parts), bytes(source))
            message = compare_files(SAMPLE, changed)
            self.assertIn("SC-CMORE: identical contents, offset", message)
            self.assertIn("Unmapped after SC-CMORE: added (4 bytes)", message)
            self.assertIn("Identical decoded ladder rows", message)
            self.assertEqual(changed.read_bytes(), bytes(source))

    def test_compare_rejects_mixed_input_types(self):
        with self.assertRaisesRegex(ProjectError, "two CKP"):
            compare_files(SAMPLE, ROOT / "examples/v4-copy-plain.scr")

    def test_real_ckp_round_trip_and_scans(self):
        drawing = read_drawing(SAMPLE)
        scope = drawing.select(1)
        self.assertEqual(drawing.version, "ladder format 1.10")
        self.assertEqual((scope.program.name, len(scope.program.rungs), scope.notes), ("Main Program", 5, ()))
        with tempfile.TemporaryDirectory() as folder:
            csv = Path(folder, "edited.csv")
            csv.write_text(csv_text(csv_matrix(scope)), encoding="utf-8")
            restored = read_drawing(csv)
            self.assertEqual(csv_matrix(restored.select(1)), csv_matrix(scope))
            model = Path(folder, "logic.py")
            model.write_text(python_model(restored), encoding="utf-8")
            plc = PLC(runpy.run_path(str(model))["logic"], dt=0.01)
            for start, stop, expected in [(False, False, False), (True, False, True), (True, True, False)]:
                plc.patch({"X001": start, "X002": stop})
                tags = plc.step().tags
                self.assertEqual((tags["Y001"], tags["Y005"], tags["Y006"]),
                                 (expected, expected, not expected))

    def test_file_bounds_and_wrong_section(self):
        original = SAMPLE.read_bytes()
        for offset, size in [(0, 50), (len(original), 2), struct.unpack_from("<II", original, 2)]:
            data = bytearray(original)
            struct.pack_into("<II", data, 44, offset, size)
            with self.assertRaises(ProjectError):
                script_sections(data)
        with self.assertRaises(ProjectError):
            script_sections(original[:43])

    def test_warnings_block_export(self):
        program = read_drawing(SAMPLE).select(1).program
        scope = Scope(program, ("part of rung 1 could not be decoded",))
        with self.assertRaisesRegex(ProjectError, "rung 1"):
            csv_matrix(scope)
        with self.assertRaisesRegex(ProjectError, "rung 1"):
            python_model(Drawing([scope], "test"))

    def test_unmapped_auxiliary_is_never_silently_dropped(self):
        scope = read_drawing(SAMPLE).select(1)
        extra = Scope(lc.Program("Interrupt01", 988, []))
        with self.assertRaisesRegex(ProjectError, "CALL target"):
            python_model(Drawing([scope, extra], "test"))

    def test_extraction_preserves_an_existing_destination(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder, "export.csv")
            args = ["csv", str(SAMPLE), str(target)]
            self.assertEqual(main(args), 0)
            target.write_text("my edits", encoding="utf-8")
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main(args), 1)
            self.assertEqual(target.read_text(encoding="utf-8"), "my edits")

    def test_latch_start_release_stop(self):
        plc = PLC(runpy.run_path(str(ROOT / "example.py"))["logic"], dt=0.01)
        for start, stop, expected in [(True, False, True), (False, False, True), (False, True, False)]:
            plc.patch({"X001": start, "X002": stop})
            self.assertIs(plc.step().tags["C1"], expected)


if __name__ == "__main__":
    unittest.main()
