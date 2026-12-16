# Calculator (Python + Tkinter)

A modern, dark-themed desktop calculator built with Python and Tkinter.
It performs **addition (+)**, **subtraction (-)**, **multiplication (×)** and
**division (÷)** on two user-entered numbers and shows the result the moment
both numbers (and an operation) are available.

## Features

- **Two validated number fields** - typing or pasting anything that cannot be
  part of a number (letters, a second decimal point, ...) is blocked, and the
  status line explains what is allowed.
- **Four operation buttons** `+` `-` `×` `÷` - the selected one is highlighted
  in the accent colour; clicking another button recalculates instantaneously.
- **Live result display** - the expression (`12 + 5 =`) and the result update
  on every keystroke, not only when you press a button.
- **Clear button** (or `Esc`) resets both inputs, the result and the selected
  operation, and returns focus to the first field.
- **Friendly error handling** - division by zero shows *"Cannot divide by
  zero. Please enter a non-zero second number."* in red; invalid or half-typed
  input is explained rather than raising an exception. Values that overflow a
  float are reported as *"The result is too large to display."*
- **Clean result formatting** - `15.0` prints as `15`, `-0.0` as `0`, and
  binary float noise such as `0.1 + 0.2` is displayed as `0.3`.
- **Responsive layout** - the grid stretches with the window, the display card
  absorbs extra space and its typography scales between 85 % and 160 %.
- **Zero third-party dependencies** - only the Python standard library.

## Screenshot-free quick start

```bash
# Python 3.10+ with Tk installed (on Debian/Ubuntu: sudo apt install python3-tk)
python3 main.py
```

## How to use

1. Type the **first number** and the **second number** (decimals and negative
   numbers are supported, e.g. `-12.5`).
2. Press one of the **operation buttons** `+` `-` `×` `÷` - or keep the default
   operation selected on start (addition).
3. The expression and result appear in the display card as you type. Changing
   an input or the operation recalculates immediately.
4. Press **Clear** (or `Esc`) to start over.

### Keyboard shortcuts

| Key | Action |
| --- | --- |
| `Enter` / numpad `Enter` | Recalculate; moves from the first field to the second one when it is still empty |
| `Esc` | Clear everything |
| `Ctrl+A` | Select all text in the focused field |

## Project structure

```
├── main.py               # Entry point: python3 main.py
├── calculator/
│   ├── __init__.py       # Convenience re-exports
│   ├── logic.py          # Pure logic: operators, validation, errors, formatting
│   └── app.py            # Tkinter GUI (Theme, CalculatorApp, main)
├── tests/
│   ├── conftest.py       # Starts a private Xvfb display when headless
│   ├── test_logic.py     # Unit tests for the arithmetic and validation
│   └── test_app.py       # GUI tests driving the real Tk widgets
├── scripts/
│   └── run_tests.sh      # Convenience wrapper that uses Xvfb when needed
├── pyproject.toml        # Project metadata, dev dependency group, pytest config
├── uv.lock               # Resolved dependency lockfile (source of truth)
└── requirements-dev.txt  # Hashed requirements exported from uv.lock (for pip)
```

### Architecture

- `calculator/logic.py` has **no Tkinter code**. It exposes
  `parse_number()`, `apply_operation()`, `calculate()`, `format_number()` and
  raises `CalculatorError` subclasses (`InvalidNumberError`,
  `DivisionByZeroError`, `UnknownOperationError`) with user-facing messages.
- `calculator/app.py` owns presentation only: a `Theme` colour palette, the
  `CalculatorApp` controller (StringVars, traces, event handlers) and a
  `main()` that starts the Tk event loop. Because the arithmetic is delegated
  to `logic.py`, the GUI stays simple and both layers can be tested separately.

## Running the tests

```bash
# Option A - pip with hash-verified pins exported from uv.lock:
pip install -r requirements-dev.txt

# Option B - uv (syncs the exact versions from uv.lock):
uv sync

# Works both with a display and on headless Linux/CI:
python3 -m pytest
# or: ./scripts/run_tests.sh
```

`tests/test_logic.py` covers arithmetic, validation and formatting and needs
no display. The GUI tests in `tests/test_app.py` drive the real Tk widgets;
when no X display is reachable, `tests/conftest.py` starts a private `Xvfb`
virtual display automatically so they still run. If neither a display nor
`Xvfb` is installed, those GUI tests are skipped instead of failing.

`uv.lock` is the project lockfile. The only dependency is the development
`pytest` group declared in `pyproject.toml` - the calculator itself uses only
the standard library - and `requirements-dev.txt` is a hash-verified export of
that lockfile for pip users. After changing the dev dependency group, refresh
both with:

```bash
uv lock
uv export --format requirements-txt --group dev --no-emit-project \
    -o requirements-dev.txt
```

## Notes

- This is a **desktop Tkinter application**, so it runs locally in a Python
  environment with Tk installed (it is not a web app and cannot be opened in a
  browser).
- On Linux distributions that split Tk into a separate package, install it
  first: `sudo apt install python3-tk` (Debian/Ubuntu) or
  `sudo dnf install python3-tkinter` (Fedora).
