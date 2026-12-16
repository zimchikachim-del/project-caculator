"""Tkinter graphical interface for the calculator application.

Launch the app with::

    python3 main.py

Only the Python standard library is used, so the window runs on any machine
with Python and Tk installed.  All arithmetic lives in :mod:`calculator.logic`;
this module is responsible for layout, styling, input validation and keeping
the display in sync with the two number fields.
"""

from __future__ import annotations

import tkinter as tk
from functools import partial
from tkinter import font as tkfont
from typing import Dict, Tuple

from .logic import (
    DEFAULT_OPERATION,
    OPERATIONS,
    CalculatorError,
    InvalidNumberError,
    apply_operation,
    format_number,
    is_incomplete_number,
    is_partial_number,
    normalize_operation,
    parse_number,
)


class Theme:
    """Dark colour palette and shared style values."""

    WINDOW = "#0f1118"
    CARD = "#191c28"
    CARD_BORDER = "#262a3c"
    INPUT = "#222638"
    INPUT_BORDER = "#323850"
    BUTTON = "#222638"
    BUTTON_HOVER = "#2c3250"
    BUTTON_ACTIVE = "#363d5f"
    TEXT = "#f2f4fb"
    MUTED = "#8b92ab"
    ACCENT = "#5b6cff"
    ACCENT_ACTIVE = "#4757e8"
    ON_ACCENT = "#ffffff"
    ERROR = "#ff6b81"


#: Shown in the result area while no complete calculation can be made.
PLACEHOLDER = "—"
#: First hint displayed while both fields are still empty.
IDLE_HINT = "Enter two numbers to begin."
#: Feedback when a keystroke or paste contains impossible number characters.
INPUT_HINT = "Use digits, one decimal point and a leading minus sign."

WINDOW_SIZE = (440, 700)
MIN_WINDOW_SIZE = (360, 600)

_FONT_CANDIDATES = (
    "Segoe UI",
    "SF Pro Display",
    "Helvetica Neue",
    "Inter",
    "Ubuntu",
    "Cantarell",
    "DejaVu Sans",
    "Liberation Sans",
    "Arial",
)


def _pick_font_family(root: tk.Misc) -> str:
    """Return the first installed font family from ``_FONT_CANDIDATES``."""
    available = set(tkfont.families(root))
    for candidate in _FONT_CANDIDATES:
        if candidate in available:
            return candidate
    return str(tkfont.nametofont("TkDefaultFont").actual("family"))


class CalculatorApp:
    """Builds the calculator window and wires it to the logic module.

    Parameters
    ----------
    root:
        The Tk root (or ``Toplevel``) that hosts the interface.  Everything is
        created with ``grid`` so the layout stretches with the window.
    """

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.font_family = _pick_font_family(root)

        # Observable state: the StringVars keep widgets, logic and tests in sync.
        self.first_var = tk.StringVar(master=root)
        self.second_var = tk.StringVar(master=root)
        self.selected_op = tk.StringVar(master=root, value=DEFAULT_OPERATION)
        self.result_var = tk.StringVar(master=root, value=PLACEHOLDER)
        self.expression_var = tk.StringVar(master=root, value="")
        self.status_var = tk.StringVar(master=root, value=IDLE_HINT)

        #: ``"idle"`` (waiting for input), ``"ok"`` (result shown) or
        #: ``"error"`` (validation or division problem).
        self.state = "idle"
        self.op_buttons: Dict[str, tk.Button] = {}
        self._last_layout: Tuple[int, int] = (0, 0)

        self._configure_window()
        self._build_ui()
        self._bind_events()
        self._sync_operator_buttons()
        self.update_result()

    # ------------------------------------------------------------------ setup
    def _configure_window(self) -> None:
        """Set title, colours, minimum size and start position of the window."""
        self.root.title("Calculator")
        self.root.configure(bg=Theme.WINDOW)
        self.root.minsize(*MIN_WINDOW_SIZE)

        width, height = WINDOW_SIZE
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        x = max((screen_width - width) // 2, 0)
        y = max((screen_height - height) // 3, 0)
        self.root.geometry(f"{width}x{height}+{x}+{y}")

        self.root.rowconfigure(0, weight=1)
        self.root.columnconfigure(0, weight=1)

    def _build_ui(self) -> None:
        """Create the four sections of the window."""
        self.container = tk.Frame(self.root, bg=Theme.WINDOW)
        self.container.grid(row=0, column=0, sticky="nsew", padx=20, pady=20)
        self.container.columnconfigure(0, weight=1)
        # The display card absorbs extra height when the window is enlarged.
        self.container.rowconfigure(0, weight=1)

        self._build_display()
        self._build_inputs()
        self._build_operations()
        self._build_footer()

    def _build_display(self) -> None:
        """Build the result card with expression, big result and status line."""
        card = tk.Frame(
            self.container,
            bg=Theme.CARD,
            highlightthickness=1,
            highlightbackground=Theme.CARD_BORDER,
        )
        card.grid(row=0, column=0, sticky="nsew")
        card.columnconfigure(0, weight=1)
        card.rowconfigure(1, weight=1)

        self.expression_label = tk.Label(
            card,
            textvariable=self.expression_var,
            bg=Theme.CARD,
            fg=Theme.MUTED,
            font=(self.font_family, 11),
            anchor="e",
            justify="right",
        )
        self.expression_label.grid(row=0, column=0, sticky="ew", padx=20, pady=(18, 0))

        self.result_label = tk.Label(
            card,
            textvariable=self.result_var,
            bg=Theme.CARD,
            fg=Theme.MUTED,
            font=(self.font_family, 36, "bold"),
            anchor="e",
            justify="right",
        )
        self.result_label.grid(row=1, column=0, sticky="nsew", padx=20, pady=4)

        self.status_label = tk.Label(
            card,
            textvariable=self.status_var,
            bg=Theme.CARD,
            fg=Theme.MUTED,
            font=(self.font_family, 10),
            anchor="w",
            justify="left",
        )
        self.status_label.grid(row=2, column=0, sticky="ew", padx=20, pady=(0, 16))

    def _build_inputs(self) -> None:
        """Build the card holding the two validated number fields."""
        card = tk.Frame(
            self.container,
            bg=Theme.CARD,
            highlightthickness=1,
            highlightbackground=Theme.CARD_BORDER,
        )
        card.grid(row=1, column=0, sticky="ew", pady=(14, 0))
        card.columnconfigure(0, weight=1)

        # One shared validation command rejects characters a number cannot
        # contain, while still allowing intermediate entries like "-" or ".".
        vcmd = (self.root.register(self._validate_number_input), "%P")

        self.first_entry = self._add_number_field(
            card, 0, "First number", self.first_var, vcmd, pady=(18, 0)
        )
        self.second_entry = self._add_number_field(
            card, 1, "Second number", self.second_var, vcmd, pady=(10, 18)
        )

    def _add_number_field(
        self,
        parent: tk.Frame,
        row: int,
        label: str,
        variable: tk.StringVar,
        vcmd: tuple,
        pady: tuple,
    ) -> tk.Entry:
        """Create a captioned, key-validated entry on its own grid row."""
        group = tk.Frame(parent, bg=Theme.CARD)
        group.grid(row=row, column=0, sticky="ew", padx=18, pady=pady)
        group.columnconfigure(0, weight=1)

        tk.Label(
            group,
            text=label,
            bg=Theme.CARD,
            fg=Theme.MUTED,
            font=(self.font_family, 10),
            anchor="w",
        ).grid(row=0, column=0, sticky="ew", pady=(0, 6))

        entry = tk.Entry(
            group,
            textvariable=variable,
            font=(self.font_family, 16),
            bg=Theme.INPUT,
            fg=Theme.TEXT,
            insertbackground=Theme.TEXT,
            selectbackground=Theme.ACCENT,
            selectforeground=Theme.ON_ACCENT,
            justify="left",
            relief="flat",
            bd=0,
            highlightthickness=1,
            highlightbackground=Theme.INPUT_BORDER,
            highlightcolor=Theme.ACCENT,
            validate="key",
            validatecommand=vcmd,
        )
        entry.grid(row=1, column=0, sticky="ew", ipady=9)
        return entry

    def _build_operations(self) -> None:
        """Build the row of four operation buttons (+ - × ÷)."""
        section = tk.Frame(self.container, bg=Theme.WINDOW)
        section.grid(row=2, column=0, sticky="ew", pady=(18, 0))
        section.columnconfigure(0, weight=1)

        tk.Label(
            section,
            text="Operation",
            bg=Theme.WINDOW,
            fg=Theme.MUTED,
            font=(self.font_family, 10),
            anchor="w",
        ).grid(row=0, column=0, sticky="ew", pady=(0, 8))

        row = tk.Frame(section, bg=Theme.WINDOW)
        row.grid(row=1, column=0, sticky="ew")
        for column in range(len(OPERATIONS)):
            # ``uniform`` keeps all four buttons the same width while resizing.
            row.columnconfigure(column, weight=1, uniform="operations")

        last = len(OPERATIONS) - 1
        for column, symbol in enumerate(OPERATIONS):
            button = tk.Button(
                row,
                text=symbol,
                command=partial(self.select_operation, symbol),
                font=(self.font_family, 20, "bold"),
                bg=Theme.BUTTON,
                fg=Theme.TEXT,
                activebackground=Theme.BUTTON_ACTIVE,
                activeforeground=Theme.TEXT,
                relief="flat",
                bd=0,
                highlightthickness=1,
                highlightbackground=Theme.WINDOW,
                highlightcolor=Theme.ACCENT,
                cursor="hand2",
            )
            button.grid(
                row=0,
                column=column,
                sticky="nsew",
                padx=(0, 0 if column == last else 6),
                ipady=8,
            )
            button.bind("<Enter>", partial(self._on_operator_hover, symbol, True))
            button.bind("<Leave>", partial(self._on_operator_hover, symbol, False))
            self.op_buttons[symbol] = button

    def _build_footer(self) -> None:
        """Build the Clear button and the keyboard tip under it."""
        footer = tk.Frame(self.container, bg=Theme.WINDOW)
        footer.grid(row=3, column=0, sticky="ew", pady=(18, 0))
        footer.columnconfigure(0, weight=1)

        self.clear_button = tk.Button(
            footer,
            text="Clear",
            command=self.clear,
            font=(self.font_family, 14, "bold"),
            bg=Theme.CARD,
            fg=Theme.TEXT,
            activebackground=Theme.BUTTON_ACTIVE,
            activeforeground=Theme.TEXT,
            relief="flat",
            bd=0,
            highlightthickness=1,
            highlightbackground=Theme.CARD_BORDER,
            highlightcolor=Theme.ACCENT,
            cursor="hand2",
        )
        self.clear_button.grid(row=0, column=0, sticky="ew", ipady=10)
        self.clear_button.bind(
            "<Enter>", lambda _event: self.clear_button.configure(bg=Theme.BUTTON_HOVER)
        )
        self.clear_button.bind(
            "<Leave>", lambda _event: self.clear_button.configure(bg=Theme.CARD)
        )

        self.hint_label = tk.Label(
            footer,
            text="Enter recalculates  ·  Esc clears",
            bg=Theme.WINDOW,
            fg=Theme.MUTED,
            font=(self.font_family, 9),
        )
        self.hint_label.grid(row=1, column=0, pady=(10, 0))

    def _bind_events(self) -> None:
        """Attach variable traces, keyboard shortcuts and resize handling."""
        # Recalculate live on every change of either input.
        self.first_var.trace_add("write", self._on_number_changed)
        self.second_var.trace_add("write", self._on_number_changed)

        for entry in (self.first_entry, self.second_entry):
            entry.bind("<Return>", self._on_return)
            entry.bind("<KP_Enter>", self._on_return)
            entry.bind("<Control-a>", self._select_all)
            entry.bind("<Control-A>", self._select_all)

        self.root.bind("<Escape>", lambda _event: self.clear())
        self.root.bind("<Configure>", self._on_root_configure)

    # ---------------------------------------------------------------- actions
    def select_operation(self, symbol: str) -> None:
        """Select an operation, highlight its button and recalculate."""
        try:
            symbol = normalize_operation(symbol)
        except CalculatorError:
            return  # Defensive: buttons only ever pass known symbols.
        self.selected_op.set(symbol)
        self._sync_operator_buttons()
        self.update_result()

    def clear(self) -> None:
        """Reset both inputs, the result display and the selected operation."""
        self.selected_op.set(DEFAULT_OPERATION)
        self._sync_operator_buttons()
        self.first_var.set("")
        self.second_var.set("")
        self.update_result()  # Explicit call keeps state correct without traces.
        self.first_entry.focus_set()

    def update_result(self) -> None:
        """Validate the inputs, evaluate the selected operation and render it."""
        left_raw = self.first_var.get().strip()
        right_raw = self.second_var.get().strip()
        symbol = self.selected_op.get()

        if not left_raw and not right_raw:
            self._show_idle(IDLE_HINT)
            return

        values: dict[str, float | None] = {}
        for key, raw, label in (
            ("first", left_raw, "First number"),
            ("second", right_raw, "Second number"),
        ):
            if not raw:
                values[key] = None
                continue
            try:
                values[key] = parse_number(raw, label)
            except InvalidNumberError as exc:
                # Half-typed values such as "-" or "." deserve a hint, not an
                # error; anything else (e.g. pasted garbage) is a real error.
                if is_incomplete_number(raw):
                    self._show_idle(f"Finish typing the {key} number…")
                else:
                    self._show_error(str(exc))
                return

        left_value = values["first"]
        right_value = values["second"]
        if left_value is None or right_value is None:
            missing = "first" if left_value is None else "second"
            self._show_idle(f"Enter the {missing} number to see the result.")
            return

        expression = f"{left_raw} {symbol} {right_raw} ="
        try:
            result_text = format_number(apply_operation(left_value, right_value, symbol))
        except CalculatorError as exc:
            self._show_error(str(exc), expression)
            return

        self.state = "ok"
        self.expression_var.set(expression)
        self.result_var.set(result_text)
        self.result_label.configure(fg=Theme.TEXT)
        self._set_status(f"Calculated with {OPERATIONS[symbol].lower()}.", Theme.MUTED)

    # ------------------------------------------------------------ display state
    def _show_idle(self, hint: str) -> None:
        """Show the neutral placeholder together with a helpful hint."""
        self.state = "idle"
        self.expression_var.set("")
        self.result_var.set(PLACEHOLDER)
        self.result_label.configure(fg=Theme.MUTED)
        self._set_status(hint, Theme.MUTED)

    def _show_error(self, message: str, expression: str = "") -> None:
        """Show an error state: 'Error' in the result area plus the message."""
        self.state = "error"
        self.expression_var.set(expression)
        self.result_var.set("Error")
        self.result_label.configure(fg=Theme.ERROR)
        self._set_status(message, Theme.ERROR)

    def _set_status(self, message: str, colour: str) -> None:
        """Update the small status line under the result."""
        self.status_var.set(message)
        label = getattr(self, "status_label", None)
        if label is not None:
            label.configure(fg=colour)

    # ----------------------------------------------------------------- handlers
    def _on_number_changed(self, *_args: str) -> None:
        """StringVar trace: recalculate as soon as either field changes."""
        self.update_result()

    def _on_return(self, event: tk.Event) -> str:
        """Enter recalculates and, from the first empty-second field, advances."""
        self.update_result()
        if (
            getattr(event, "widget", None) is self.first_entry
            and not self.second_var.get().strip()
        ):
            self.second_entry.focus_set()
        return "break"

    @staticmethod
    def _select_all(event: tk.Event) -> str:
        """Ctrl+A selects the whole entry text."""
        widget = event.widget
        if isinstance(widget, tk.Entry):
            widget.select_range(0, "end")
        return "break"

    def _validate_number_input(self, proposed: str) -> bool:
        """Entry validator: allow only text that could be a decimal number."""
        if is_partial_number(proposed):
            return True
        # Rejected key or paste: explain why and keep the old value.
        self._set_status(INPUT_HINT, Theme.MUTED)
        return False

    def _on_operator_hover(
        self, symbol: str, hovering: bool, _event: tk.Event | None = None
    ) -> None:
        """Bind-friendly wrapper around :meth:`_hover_operator`."""
        button = self.op_buttons.get(symbol)
        if button is not None:
            self._hover_operator(button, symbol, hovering)

    def _hover_operator(self, button: tk.Button, symbol: str, hovering: bool) -> None:
        """Lighten an unselected operation button while the pointer is on it."""
        if symbol == self.selected_op.get():
            return  # The selected button keeps its accent colour.
        button.configure(bg=Theme.BUTTON_HOVER if hovering else Theme.BUTTON)

    def _sync_operator_buttons(self) -> None:
        """Colour the selected operation button in the accent colour."""
        selected = self.selected_op.get()
        for symbol, button in self.op_buttons.items():
            if symbol == selected:
                button.configure(
                    bg=Theme.ACCENT,
                    fg=Theme.ON_ACCENT,
                    activebackground=Theme.ACCENT_ACTIVE,
                    activeforeground=Theme.ON_ACCENT,
                )
            else:
                button.configure(
                    bg=Theme.BUTTON,
                    fg=Theme.TEXT,
                    activebackground=Theme.BUTTON_ACTIVE,
                    activeforeground=Theme.TEXT,
                )

    def _on_root_configure(self, event: tk.Event) -> None:
        """Scale display typography so the layout stays readable when resized."""
        width = event.width
        scale = min(max(width / WINDOW_SIZE[0], 0.85), 1.6)
        result_size = int(round(36 * scale))
        wrap = max(width - 84, 200)  # Card padding + frame margin.
        if (result_size, wrap) == self._last_layout:
            return
        self._last_layout = (result_size, wrap)
        self.result_label.configure(
            font=(self.font_family, result_size, "bold"), wraplength=wrap
        )
        self.expression_label.configure(wraplength=wrap)
        self.status_label.configure(wraplength=wrap)


def main() -> None:
    """Create the calculator window and start the Tk event loop."""
    root = tk.Tk()
    CalculatorApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
