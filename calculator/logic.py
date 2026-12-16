"""Pure calculation logic for the calculator application.

This module deliberately contains no Tkinter code so that it can be imported,
reused and unit tested on its own.  Every failure is reported by raising a
:class:`CalculatorError` (or one of its subclasses) whose message is written
for end users and can be shown directly in the interface.
"""

from __future__ import annotations

import math
import operator
import re
from typing import Callable, Dict

#: Operator symbols shown on the buttons, mapped to human readable names.
OPERATIONS: Dict[str, str] = {
    "+": "Addition",
    "-": "Subtraction",
    "×": "Multiplication",
    "÷": "Division",
}

#: Operation selected when the calculator starts or is cleared.
DEFAULT_OPERATION = "+"

#: Keyboard friendly spellings accepted by :func:`normalize_operation`.
_OPERATION_ALIASES: Dict[str, str] = {
    "−": "-",  # Typographic minus sign.
    "*": "×",
    "x": "×",
    "X": "×",
    "/": "÷",
}

_BINARY_OPERATIONS: Dict[str, Callable[[float, float], float]] = {
    "+": operator.add,
    "-": operator.sub,
    "×": operator.mul,
    "÷": operator.truediv,
}

#: Text that could still become a number while it is being typed:
#: an optional sign, then digits with at most one decimal point.
_PARTIAL_NUMBER_PATTERN = re.compile(r"^[+-]?(?:\d*\.?\d*)?$")


class CalculatorError(Exception):
    """Base class for every error raised by this module."""


class InvalidNumberError(CalculatorError):
    """Raised when a value cannot be read as a finite number."""


class DivisionByZeroError(CalculatorError):
    """Raised when a division is attempted with a zero divisor."""


class UnknownOperationError(CalculatorError):
    """Raised when an unsupported operator symbol is requested."""


def normalize_operation(operation: str) -> str:
    """Return the canonical symbol for *operation* or raise if unsupported.

    Accepts the canonical symbols from :data:`OPERATIONS` as well as common
    keyboard alternatives such as ``*``, ``/`` and ``x``.
    """
    symbol = str(operation).strip()
    symbol = _OPERATION_ALIASES.get(symbol, symbol)
    if symbol not in OPERATIONS:
        raise UnknownOperationError(
            f"Unknown operation '{operation}'. Use one of: +, -, ×, ÷."
        )
    return symbol


def parse_number(raw: str, label: str = "Value") -> float:
    """Convert user text into a finite float.

    ``label`` names the field (for example "First number") and is included in
    the error message so the user knows which input to fix.
    """
    text = raw.strip()
    if not text:
        raise InvalidNumberError(f"{label} is empty. Please enter a number.")
    try:
        value = float(text)
    except ValueError:
        raise InvalidNumberError(
            f"{label} '{text}' is not a valid number."
        ) from None
    if not math.isfinite(value):
        raise InvalidNumberError(f"{label} must be a finite number.")
    return value


def is_partial_number(raw: str) -> bool:
    """Return ``True`` if *raw* could be (part of) a typed decimal number.

    Used by the entry fields' key validator to block letters and repeated
    decimal points while still allowing intermediate values like ``"-"``,
    ``"1."`` or ``".5"``.
    """
    return _PARTIAL_NUMBER_PATTERN.match(raw) is not None


def is_incomplete_number(raw: str) -> bool:
    """Return ``True`` for half-typed values such as ``"-"`` or ``"."``.

    Such text is valid while typing but cannot be parsed as a number yet, so
    the interface shows a gentle hint instead of an error.
    """
    text = raw.strip()
    if not is_partial_number(text):
        return False
    try:
        parse_number(text)
    except InvalidNumberError:
        return True
    return False


def apply_operation(left: float, right: float, operation: str) -> float:
    """Apply one of the four arithmetic operations to two numbers.

    Raises :class:`DivisionByZeroError` when dividing by zero and a plain
    :class:`CalculatorError` when the result overflows a float.
    """
    symbol = normalize_operation(operation)

    if symbol == "÷" and right == 0:
        raise DivisionByZeroError(
            "Cannot divide by zero. Please enter a non-zero second number."
        )

    try:
        result = _BINARY_OPERATIONS[symbol](left, right)
    except OverflowError:
        raise CalculatorError("The result is too large to display.") from None

    if not math.isfinite(result):
        raise CalculatorError("The result is too large to display.")
    return result


def calculate(operation: str, left_raw: str, right_raw: str) -> float:
    """Parse two text inputs and apply *operation* in one call."""
    symbol = normalize_operation(operation)
    left = parse_number(left_raw, "First number")
    right = parse_number(right_raw, "Second number")
    return apply_operation(left, right, symbol)


def format_number(value: float) -> str:
    """Format a result for display without float noise.

    Whole numbers are shown without a decimal point, ``-0.0`` becomes ``"0"``
    and binary rounding artefacts such as ``0.1 + 0.2`` are trimmed by
    rounding to twelve significant digits.
    """
    value = float(value)
    if not math.isfinite(value):
        raise CalculatorError("The result is too large to display.")
    if value == 0:
        return "0"
    if value.is_integer() and abs(value) < 1e15:
        return str(int(value))
    return f"{value:.12g}"
