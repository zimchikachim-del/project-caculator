"""Unit tests for :mod:`calculator.logic` (no display required)."""

from __future__ import annotations

import pytest

from calculator.logic import (
    DEFAULT_OPERATION,
    OPERATIONS,
    CalculatorError,
    DivisionByZeroError,
    InvalidNumberError,
    UnknownOperationError,
    apply_operation,
    calculate,
    format_number,
    is_incomplete_number,
    is_partial_number,
    normalize_operation,
    parse_number,
)


def test_all_four_operations_are_defined():
    assert list(OPERATIONS) == ["+", "-", "×", "÷"]
    assert list(OPERATIONS.values()) == [
        "Addition",
        "Subtraction",
        "Multiplication",
        "Division",
    ]
    assert DEFAULT_OPERATION == "+"


class TestParseNumber:
    def test_parses_integers_decimals_and_exponents(self):
        assert parse_number("12") == 12.0
        assert parse_number("  -3.5 ") == -3.5
        assert parse_number("2.5e2") == 250.0
        assert parse_number(".5") == 0.5
        assert parse_number("1.") == 1.0

    @pytest.mark.parametrize("raw", ["", "   ", "-", ".", "abc", "1.2.3", "12,5"])
    def test_rejects_unusable_text(self, raw):
        with pytest.raises(InvalidNumberError):
            parse_number(raw)

    @pytest.mark.parametrize("raw", ["inf", "-inf", "Infinity", "nan"])
    def test_rejects_non_finite_values(self, raw):
        with pytest.raises(InvalidNumberError, match="finite"):
            parse_number(raw)

    def test_error_message_names_the_field(self):
        with pytest.raises(InvalidNumberError, match="First number"):
            parse_number("oops", "First number")


class TestApplyOperation:
    @pytest.mark.parametrize(
        ("symbol", "left", "right", "expected"),
        [
            ("+", 12, 8, 20),
            ("-", 12, 8, 4),
            ("×", 7, 6, 42),
            ("÷", 9, 2, 4.5),
            ("+", -4, 4, 0),
            ("-", 3.5, 1.25, 2.25),
            ("×", -3, -4, 12),
            ("÷", -9, 3, -3),
            ("+", 0.1, 0.2, 0.3),
        ],
    )
    def test_four_operations(self, symbol, left, right, expected):
        assert apply_operation(left, right, symbol) == pytest.approx(expected)

    def test_division_by_zero_raises_clear_error(self):
        with pytest.raises(DivisionByZeroError, match="divide by zero"):
            apply_operation(8, 0, "÷")

    def test_division_by_negative_zero_is_rejected(self):
        with pytest.raises(DivisionByZeroError):
            apply_operation(8, -0.0, "÷")

    def test_zero_numerator_is_allowed(self):
        assert apply_operation(0, 5, "÷") == 0

    def test_zero_divisor_is_fine_for_other_operations(self):
        assert apply_operation(5, 0, "+") == 5
        assert apply_operation(5, 0, "-") == 5
        assert apply_operation(5, 0, "×") == 0

    def test_overflow_is_reported_as_calculator_error(self):
        with pytest.raises(CalculatorError, match="too large"):
            apply_operation(1e308, 10, "×")

    @pytest.mark.parametrize(
        ("alias", "canonical"),
        [("*", "×"), ("/", "÷"), ("x", "×"), ("X", "×"), ("−", "-"), ("+", "+")],
    )
    def test_operation_aliases(self, alias, canonical):
        assert normalize_operation(alias) == canonical

    def test_unknown_operation_is_rejected(self):
        with pytest.raises(UnknownOperationError, match="Unknown operation"):
            apply_operation(1, 2, "%")


class TestCalculate:
    def test_full_text_pipeline(self):
        assert calculate("+", "12", "8") == pytest.approx(20)
        assert calculate("×", "1.5", "4") == pytest.approx(6)

    def test_division_pipeline_rejects_zero(self):
        with pytest.raises(DivisionByZeroError):
            calculate("÷", "12", "0")

    @pytest.mark.parametrize(
        ("left", "right", "field"),
        [("", "5", "First number"), ("5", "", "Second number"), ("abc", "5", "First number"), ("5", "xyz", "Second number")],
    )
    def test_invalid_text_inputs(self, left, right, field):
        with pytest.raises(InvalidNumberError, match=field):
            calculate("+", left, right)


class TestFormatNumber:
    @pytest.mark.parametrize(
        ("value", "expected"),
        [
            (5.0, "5"),
            (-7.0, "-7"),
            (0.0, "0"),
            (-0.0, "0"),
            (2.5, "2.5"),
            (-7.25, "-7.25"),
            (0.1 + 0.2, "0.3"),  # Binary float noise is trimmed.
            (1 / 3, "0.333333333333"),
            (1e20, "1e+20"),
        ],
    )
    def test_formatting(self, value, expected):
        assert format_number(value) == expected

    def test_non_finite_values_raise(self):
        with pytest.raises(CalculatorError, match="too large"):
            format_number(float("nan"))
        with pytest.raises(CalculatorError, match="too large"):
            format_number(float("inf"))


class TestPartialInputHelpers:
    @pytest.mark.parametrize(
        "text", ["", "-", "+", ".", "-.", "+.", "1", "12.5", "1.", ".5", "-0.25"]
    )
    def test_partial_pattern_accepts_typing_steps(self, text):
        assert is_partial_number(text)

    @pytest.mark.parametrize(
        "text", [" 1", "1 ", "abc", "1.2.3", "--1", "1,5", "1e5", "½", "1-"]
    )
    def test_partial_pattern_rejects_impossible_text(self, text):
        assert not is_partial_number(text)

    @pytest.mark.parametrize("text", ["", "-", "+", ".", "-.", "+."])
    def test_incomplete_numbers(self, text):
        assert is_incomplete_number(text)

    @pytest.mark.parametrize("text", ["1", "1.", ".5", "-12.5", "abc", "1.2.3"])
    def test_complete_or_invalid_numbers_are_not_incomplete(self, text):
        assert not is_incomplete_number(text)
