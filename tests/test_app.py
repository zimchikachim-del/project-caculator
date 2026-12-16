"""Tkinter GUI tests for :mod:`calculator.app`.

The tests need a display.  On a headless machine run them through Xvfb::

    xvfb-run -a python3 -m pytest

Without a display the tests are skipped rather than failed.
"""

from __future__ import annotations

import tkinter as tk

import pytest

from calculator.app import CalculatorApp, IDLE_HINT, Theme


def type_numbers(app: CalculatorApp, first: str, second: str) -> None:
    """Enter both numbers through the real Entry widgets (with validation)."""
    for entry, text in ((app.first_entry, first), (app.second_entry, second)):
        entry.delete(0, "end")
        if text:
            entry.insert(0, text)


@pytest.fixture()
def app():
    """Build the calculator inside a real Tk root and clean it up afterwards."""
    try:
        root = tk.Tk()
    except tk.TclError as exc:  # pragma: no cover - only without a display
        pytest.skip(f"Tk display not available: {exc}")
    root.withdraw()
    application = CalculatorApp(root)
    yield application
    root.destroy()


@pytest.mark.parametrize(
    ("first", "second", "symbol", "expected"),
    [
        ("12", "8", "+", "20"),
        ("12.5", "2.5", "+", "15"),
        ("9", "4", "-", "5"),
        ("2.5", "4", "-", "-1.5"),
        ("7", "6", "×", "42"),
        ("0.5", "0.25", "×", "0.125"),
        ("9", "2", "÷", "4.5"),
        ("-12", "3", "÷", "-4"),
    ],
)
def test_each_operation_shows_its_result_immediately(
    app, first, second, symbol, expected
):
    type_numbers(app, first, second)
    app.select_operation(symbol)
    assert app.state == "ok"
    assert app.result_var.get() == expected
    assert app.expression_var.get() == f"{first} {symbol} {second} ="


def test_result_updates_while_typing(app):
    type_numbers(app, "20", "")
    app.select_operation("-")
    app.second_entry.insert(0, "1")
    assert app.result_var.get() == "19"
    app.second_entry.insert("end", "0")
    assert app.result_var.get() == "10"
    assert app.expression_var.get() == "20 - 10 ="
    assert app.status_var.get() == "Calculated with subtraction."


def test_operation_buttons_switch_operation_and_highlight(app):
    type_numbers(app, "9", "2")

    app.op_buttons["÷"].invoke()
    assert app.result_var.get() == "4.5"
    assert app.selected_op.get() == "÷"

    app.op_buttons["×"].invoke()
    assert app.result_var.get() == "18"
    assert app.op_buttons["×"].cget("bg") == Theme.ACCENT
    assert app.op_buttons["÷"].cget("bg") == Theme.BUTTON


def test_division_by_zero_shows_clear_error(app):
    type_numbers(app, "8", "0")
    app.select_operation("÷")
    assert app.state == "error"
    assert app.result_var.get() == "Error"
    assert app.result_label.cget("fg") == Theme.ERROR
    assert "divide by zero" in app.status_var.get()
    assert app.expression_var.get() == "8 ÷ 0 ="

    # Correcting the divisor clears the error on the same keystroke.
    app.second_entry.delete(0, "end")
    app.second_entry.insert(0, "4")
    assert app.state == "ok"
    assert app.result_var.get() == "2"


def test_zero_is_allowed_outside_division(app):
    type_numbers(app, "5", "0")
    for symbol, expected in (("+", "5"), ("×", "0")):
        app.op_buttons[symbol].invoke()
        assert app.state == "ok"
        assert app.result_var.get() == expected


def test_letters_and_second_decimal_point_are_blocked(app):
    app.first_entry.insert(0, "abc")
    assert app.first_var.get() == ""
    assert "digits" in app.status_var.get()

    app.first_entry.insert(0, "1.5")
    app.first_entry.insert("end", ".")
    assert app.first_var.get() == "1.5"


def test_invalid_number_set_programmatically_shows_error(app):
    app.first_var.set("abc")
    app.second_var.set("5")
    assert app.state == "error"
    assert app.result_var.get() == "Error"
    assert "First number" in app.status_var.get()
    assert "not a valid number" in app.status_var.get()


def test_half_typed_number_shows_hint_not_error(app):
    app.first_entry.insert(0, "-")
    assert app.state == "idle"
    assert app.result_var.get() == "—"
    assert "Finish typing" in app.status_var.get()


def test_empty_fields_show_guided_hints(app):
    assert app.state == "idle"
    assert app.result_var.get() == "—"
    assert app.status_var.get() == IDLE_HINT

    type_numbers(app, "12", "")
    assert app.result_var.get() == "—"
    assert "second number" in app.status_var.get()

    type_numbers(app, "", "12")
    assert "first number" in app.status_var.get()


def test_clear_button_resets_everything(app):
    type_numbers(app, "12", "0")
    app.op_buttons["÷"].invoke()
    assert app.state == "error"

    app.clear_button.invoke()
    assert app.first_var.get() == ""
    assert app.second_var.get() == ""
    assert app.result_var.get() == "—"
    assert app.expression_var.get() == ""
    assert app.status_var.get() == IDLE_HINT
    assert app.selected_op.get() == "+"
    assert app.op_buttons["+"].cget("bg") == Theme.ACCENT
    assert app.op_buttons["÷"].cget("bg") == Theme.BUTTON
    assert app.result_label.cget("fg") == Theme.MUTED
    assert app.state == "idle"


def test_keyboard_bindings_are_registered(app):
    assert app.root.bind("<Escape>")
    assert app.first_entry.bind("<Return>")
    assert app.second_entry.bind("<KP_Enter>")
    assert app.first_entry.bind("<Control-a>")


def test_return_key_recalculates_and_advances_focus(app, monkeypatch):
    type_numbers(app, "5", "")
    app.select_operation("+")

    focused = []
    monkeypatch.setattr(app.second_entry, "focus_set", lambda: focused.append("second"))

    event = tk.Event()
    event.widget = app.first_entry
    assert app._on_return(event) == "break"
    assert focused == ["second"]


def test_window_opens_and_ui_fits():
    """End-to-end check in a mapped window: the real app is launched."""
    try:
        root = tk.Tk()
    except tk.TclError as exc:  # pragma: no cover - only without a display
        pytest.skip(f"Tk display not available: {exc}")
    try:
        app = CalculatorApp(root)
        root.update()

        assert root.title() == "Calculator"
        assert root.winfo_viewable() == 1
        assert app.first_entry.winfo_viewable() == 1
        assert app.result_label.winfo_width() > 50

        # Bottom-most widget (keyboard tip) must be inside the visible window.
        tip_bottom = app.hint_label.winfo_rooty() + app.hint_label.winfo_height()
        window_bottom = root.winfo_rooty() + root.winfo_height()
        assert app.hint_label.winfo_viewable() == 1
        assert tip_bottom <= window_bottom

        # Drive the real widgets like a user would.
        app.first_entry.insert(0, "15")
        app.second_entry.insert(0, "27")
        app.op_buttons["+"].invoke()
        root.update()
        assert app.result_var.get() == "42"

        app.op_buttons["÷"].invoke()
        assert app.expression_var.get() == "15 ÷ 27 ="
        assert app.result_var.get() == "0.555555555556"

        app.clear_button.invoke()
        root.update()
        assert app.result_var.get() == "—"
    finally:
        root.destroy()
