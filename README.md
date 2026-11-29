# ClickBench

Open a CLICK project, edit its ladder in a native Tk window, and run supported logic in an offline scan simulator. This prototype reads the ladder portion of compatible project files. Hardware configuration, compilation for the CPU, USB project transfer and online monitoring are still open.

## On this Ubuntu workstation

From the directory containing this README, open the included AutomationDirect project.

```sh
./click editor examples/EP-MISC-021.ckp
```

Select a program at the upper right. Each row shows its instruction in AF and its contacts or wires in columns A through AE. Double-click a cell to edit it. **Save ladder CSV** saves the selected program's ladder in laddercodec's editable CSV format. **Export model** translates a supported main program and its called subroutines to a Python file for simulation. The original CKP is opened read-only.

The terminal commands below exercise the model included with the editor. It uses X001 for start, X002 for stop, and C1 for an internal relay. Every invocation creates a fresh simulated CPU. For stateful sequences, use one pyrung PLC instance across several scans, as shown in the tests.

```sh
./click scan example.py --set X001=true --watch C1
./click inspect examples/EP-MISC-021.ckp --rungs
./click csv examples/EP-MISC-021.ckp motor.csv
./click model motor.csv motor.py
./click scan motor.py --set X001=true --watch Y001 --watch Y005 --watch Y006
```

The last command returns Y001 and Y005 true and Y006 false after one simulated scan. The three values exist in process memory. The `scan` command executes the Python file you name, so review it as you would any Python script. Reading a CKP, SCR or CSV does not execute project code. Terminal exports require a new destination filename.

## Compare two saved projects

```sh
./click compare before.ckp after.ckp
./click compare examples/v4-copy-binary.scr examples/v4-copy-plain.scr
```

The first command compares complete CKP files. It reports content changes and relocated sections, accounts for bytes outside the recognized sections, and matches decoded programs by ID. The second compares two standalone ladder sections. A decoded row comparison covers the editable ladder representation. The byte comparison also picks up formatting or metadata that the ladder representation may omit. Sections labelled “Unmapped” still have unknown meaning.

The two included SCR captures were saved by CLICK 4.00. Both use contact X001 and copy CTD1 to DF1. The comparison identifies the conversion option on rung 1 as the sole decoded cell change. The captures came from cases 01 and 07 in laddercodec, distributed under MPL 2.0. [Capture notes and original files](https://github.com/ssweber/laddercodec/tree/2a0a3f0b0588655d8a845a5b2d72e96a8f60524b/tests/fixtures/v4_captures/copy_forms) · [Upstream license](https://github.com/ssweber/laddercodec/blob/2a0a3f0b0588655d8a845a5b2d72e96a8f60524b/LICENSE)

On two complete CKP revisions with a 3.70 ladder stamp, the main program grew from 82 to 85 rungs. The three-rung subroutine stayed byte-identical. SC-CMORE moved by 1,997 bytes with its contents intact. SC-INI also changed. The files establish which bytes changed, while their configuration differences still need independent interpretation. [Earlier CKP](https://github.com/ssweber/laddercodec/blob/cdb7be757682/tests/fixtures/coverage/coverage.ckp) · [Later CKP](https://github.com/ssweber/laddercodec/blob/40269efc2e00/tests/fixtures/coverage/coverage.ckp)

## Set up another workstation

Use Python 3.11 or newer with Tk available for the editor. Create this environment locally on each workstation, including on a Mac. Testing so far covers Ubuntu MATE 24.04 with Python 3.12.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
./click editor
.venv/bin/python -m unittest -v
```

## File compatibility

The reader checks the known project directory entries, ladder offsets, lengths, signatures and overlaps before decoding rungs. It also opens an individual SC-SCR ladder section. The displayed version comes from the ladder header. It describes the format of that section. It does not identify CPU firmware.

The CSV contains contacts, wiring, instructions and rung comments for one program. It omits the CPU configuration, retentive values, I/O mappings, nickname database and transfer data. Keep the original project for those. A CSV loaded on its own is interpreted as a main ladder. Reading a complete CKP preserves program identities in memory.

The editor reports partial decoding and blocks export of an affected scope. The scan-model exporter covers a subset of instructions including ordinary coils, timers, counters, math, copy and called routines. It rejects unsupported instructions and unmapped programs. Timing, initial values and physical I/O behavior require independent validation against the configured PLC.

## Evidence

- The included `examples/EP-MISC-021.ckp` is AutomationDirect's original motor-latching example. Its SHA-256 is `c25a5b57252c7b0074528ec537beb7cba2422e8e0ebc37a36fe66a023c5d1796`. The regression test imports its five rungs, round-trips the ladder through CSV and checks start and stop behavior in simulation. [AutomationDirect example archive](https://support.automationdirect.com/examples/CLICK/EP-MISC-021_CLICK.zip)
- Three additional vendor examples were inspected during development. EP-MISC-005 and EP-COM-024 each opened as one program. EP-CT-007 exposed one undecoded rung in its main program and yielded two readable interrupt programs. [AutomationDirect example catalog](https://support.automationdirect.com/examples.html)
- A public CLICK PLUS project with ladder-format stamp 3.60 yielded five programs and 132 rungs. A separate CLICK 4.00 capture yielded its contact and copy instruction. Full 4.00 project compatibility with the C2-08DR-4VC remains unverified. [CLICK PLUS sample project](https://github.com/ZyntelliTech/FuelTankAutomation/tree/c2dbd316d515be2cb3098e999ff44e0fc2fe782c/Paul%20Tank) · [4.00 ladder capture](https://github.com/ssweber/laddercodec/blob/2a0a3f0b0588655d8a845a5b2d72e96a8f60524b/tests/fixtures/v4_captures/copy_forms/case01.scr)
- The Windows 4.00 installation has separate compiler, communication and configuration components. In the local copy, Compile.dll exports DoCompile and imports MFC42.DLL. The native editor uses the independently implemented file reader and Python libraries. [Earlier CKP directory research](https://github.com/kernelbee/KoyoCLICK) · [laddercodec](https://github.com/ssweber/laddercodec) · [pyrung](https://github.com/ssweber/pyrung)

A small 4.00 project pair saved for the same CPU and C2-08DR-4VC, with one internal relay rung as the only difference, would allow the next offline comparison to distinguish the ladder change from the module setup. AutomationDirect documents the user program, parameters and project as separate parts of the transfer. Validating a CPU download requires evidence for all three. [CLICK PLUS hardware manual, chapter 1](https://cdn.automationdirect.com/static/manuals/c2userm/ch1.pdf)
