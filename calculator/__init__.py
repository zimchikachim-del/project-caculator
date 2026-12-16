"""A modern Tkinter calculator with four arithmetic operations.

The package is intentionally split into two modules:

* :mod:`calculator.logic` - pure calculation and validation helpers (no GUI).
* :mod:`calculator.app`   - the Tkinter window built on top of the logic.
"""

from .logic import (
    DEFAULT_OPERATION,
    OPERATIONS,
    CalculatorError,
    DivisionByZeroError,
    InvalidNumberError,
    UnknownOperationError,
    apply_operation,
    calculate,
    format_number,
    parse_number,
)

__all__ = [
    "DEFAULT_OPERATION",
    "OPERATIONS",
    "CalculatorError",
    "DivisionByZeroError",
    "InvalidNumberError",
    "UnknownOperationError",
    "apply_operation",
    "calculate",
    "format_number",
    "parse_number",
]
