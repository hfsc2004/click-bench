# ClickBench

Current version **0.1.0**.

<img src="logo.png" alt="ClickBench logo" width="180">

ClickBench is a native, offline ladder logic workbench for AutomationDirect CLICK and CLICK PLUS PLCs. It opens compatible project files, lets you edit ladder cells, compares saved projects, and simulates supported logic.

ClickBench is in early development. It has been tested on Linux. The desktop app uses Python and Tk, and macOS validation is pending.

## Getting started

Install Python 3.11 or later with virtual environment support. The graphical editor also requires Tkinter. Run the following from your terminal.

```sh
git clone https://github.com/hfsc2004/click-bench.git
cd click-bench
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
./click editor
```

After installing the dependencies, Linux desktop users can double-click **ClickBench.desktop** in the project folder to open the editor. If the file manager asks, choose **Allow Launching** or **Trust and Launch**. If a ZIP download loses executable permissions, enable **Allow executing file as program** in the file properties for both `ClickBench.desktop` and `click`. Keep the launcher beside `click` so it can find this installation.

To explore a working example, open the included AutomationDirect motor-latching project.

```sh
./click editor examples/EP-MISC-021.ckp
```

The **Ladder** tab shows the selected program as numbered rungs with contacts, branches, coils, and instruction boxes. Double-click a symbol to edit its cell. Use the **Cells** tab to edit wiring, add rungs, or read full rung comments. **Save ladder CSV** exports the selected program's ladder. **Export model** generates a Python simulation model for supported main programs and called routines. ClickBench opens the original project read-only.

## Command line

```sh
./click inspect examples/EP-MISC-021.ckp --rungs
./click csv examples/EP-MISC-021.ckp motor.csv
./click model motor.csv motor.py
./click scan motor.py --set X001=true --watch Y001 --watch Y005 --watch Y006
./click compare examples/v4-copy-binary.scr examples/v4-copy-plain.scr
```

The simulation runs one scan by default and prints the requested tag values. Each invocation starts with a fresh simulated CPU. Run `scan` only with Python files you trust. CLI exports require a new destination filename.

The comparison command accepts two `.ckp` projects or two standalone SCR ladder sections. It reports changed or relocated binary sections alongside changes in decoded rungs.

## Compatibility and roadmap

- CSV export preserves one program's contacts, wiring, instructions, and rung comments. Keep the original `.ckp` for hardware configuration, I/O mappings, nicknames, and retentive values.
- Simulation supports a subset of CLICK instructions, including common coils, timers, counters, math, copy operations, and called routines. Decoder warnings identify partially supported ladder sections.
- Full project writing, CPU compilation, USB project transfer, and live monitoring are future work. Complete CLICK 4.00 project coverage is still being evaluated.

## Development and contributions

Run the tests with `.venv/bin/python -m unittest -v` from the repository root. For a file compatibility report, include the CLICK software version, CPU model, and a small project you can share publicly.

ClickBench uses laddercodec for ladder decoding and CSV and pyrung for simulation. The example fixtures include AutomationDirect's motor-latching project and two CLICK 4.00 ladder captures from laddercodec. The captures are distributed under MPL 2.0. [laddercodec](https://github.com/ssweber/laddercodec) · [pyrung](https://github.com/ssweber/pyrung) · [AutomationDirect example](https://support.automationdirect.com/examples/CLICK/EP-MISC-021_CLICK.zip) · [Capture sources](https://github.com/ssweber/laddercodec/tree/2a0a3f0b0588655d8a845a5b2d72e96a8f60524b/tests/fixtures/v4_captures/copy_forms) · [Capture license](https://github.com/ssweber/laddercodec/blob/2a0a3f0b0588655d8a845a5b2d72e96a8f60524b/LICENSE)


## Versioning

The release version is defined in `version.py` and displayed in the editor title and by `./click --version`. Keep the version in this README synchronized with that file.

Increment the patch version for each merged change, starting with `0.1.1`. Use a minor increment for a planned feature release and a major increment for a stable release with breaking changes.
