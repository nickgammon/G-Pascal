# Tests

Tests for the maths routines in `src/math.inc`, run on a PC.

## test_math.py: routine tests

This runs the real ROM image (`bin/gpascal.bin`) in the [py65](https://pypi.org/project/py65/) 65C02 emulator. It uses routine addresses from `list/gpascal.list`. It calls each `exp_*` routine in `math.inc` with edge values and random values (about 10,800 cases per routine) and checks the result against Python.

```
python3 -m venv venv && venv/bin/pip install py65
venv/bin/python tests/test_math.py
```

It tests whatever is in `bin/` and `list/`, so rebuild them first (`src/do_assemble.sh`). You can also give another build: `tests/test_math.py some.bin some.list`. It exits with status 1 if anything fails.

## run_emulator_tests.sh: Pascal and editor tests in the emulator

This assembles an `EMULATOR = 1` build of `src/` into a temporary folder, then feeds keystroke files to the PC emulator. The emulator maps console I/O to `$7F22`/`$7F23`/`$7F29`.

```
VASM=/path/to/vasm6502_oldstyle EMULATOR=/path/to/emulator tests/run_emulator_tests.sh
```

You need vasm (oldstyle syntax module 0.16 reproduces `bin/gpascal.bin` exactly) and the emulator built from `emulator.cpp` with the `mos6502` core. Neither is in this repository.

**Pascal tests** (`*_test.txt`, `mod_by_zero.txt`): these compile and run a program. The script checks every output line of the form `... = value   (expect value)`, and checks that mod by zero reports "Divide by zero". To add one, create another `*_test.txt` file containing `insert`, the program, a backtick line, then `compile` and `run`.

**Editor tests** (`editor_*.txt` with `editor_*.expected`): these type editor commands, such as inserting, deleting, replacing and backspacing, and filling memory. Each line of the `.expected` file must appear as a whole line of the output, after leading `: ` prompts are removed. Blank lines and `#` comments are ignored, and the order is not checked. End each `.txt` file with a line `zzz`. It is an unknown command, and its error message marks the end of the output. A backspace is the byte `$08`.
