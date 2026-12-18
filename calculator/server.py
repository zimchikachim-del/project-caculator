"""Standard-library web server that exposes the calculator in a browser.

The arithmetic, validation and formatting rules all come from
:mod:`calculator.logic`, so the browser interface and the Tkinter desktop
interface behave identically.  Run it with::

    python3 -m calculator.server

The server listens on ``0.0.0.0`` and honours the ``PORT`` environment
variable (default 3000), which makes it suitable for containers.
"""

from __future__ import annotations

import json
import os
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Tuple
from urllib.parse import urlparse

from .logic import (
    DEFAULT_OPERATION,
    OPERATIONS,
    CalculatorError,
    InvalidNumberError,
    apply_operation,
    format_number,
    is_incomplete_number,
    normalize_operation,
    parse_number,
)

HOST = "0.0.0.0"
DEFAULT_PORT = 3000
#: Largest request body (in bytes) accepted by the JSON endpoint.
MAX_BODY_BYTES = 16_384

STATIC_DIR = Path(__file__).resolve().parent / "static"

#: Copy shared with the desktop UI so both interfaces read the same.
PLACEHOLDER = "—"
IDLE_HINT = "Enter two numbers to begin."
ERROR_RESULT = "Error"

_STATIC_FILES: Dict[str, Tuple[str, str]] = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
}

_POST_ONLY_PATHS = {"/api/calculate"}


def _idle(message: str) -> Dict[str, Any]:
    return {
        "status": "idle",
        "expression": "",
        "result": PLACEHOLDER,
        "message": message,
    }


def _error(message: str, expression: str = "") -> Dict[str, Any]:
    return {
        "status": "error",
        "expression": expression,
        "result": ERROR_RESULT,
        "message": message,
    }


def evaluate(left_raw: str, right_raw: str, operation: str) -> Dict[str, Any]:
    """Evaluate one calculation and return a JSON-friendly result.

    The returned ``status`` is ``"ok"``, ``"idle"`` (inputs missing or still
    being typed) or ``"error"``; ``expression``, ``result`` and ``message``
    map directly onto the browser display.
    """
    left_raw = left_raw.strip()
    right_raw = right_raw.strip()

    try:
        symbol = normalize_operation(operation)
    except CalculatorError as exc:
        return _error(str(exc))

    if not left_raw and not right_raw:
        return _idle(IDLE_HINT)

    values: Dict[str, float | None] = {}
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
            if is_incomplete_number(raw):
                return _idle(f"Finish typing the {key} number…")
            return _error(str(exc))

    left_value = values["first"]
    right_value = values["second"]
    if left_value is None or right_value is None:
        missing = "first" if left_value is None else "second"
        return _idle(f"Enter the {missing} number to see the result.")

    expression = f"{left_raw} {symbol} {right_raw} ="
    try:
        result_text = format_number(apply_operation(left_value, right_value, symbol))
    except CalculatorError as exc:
        return _error(str(exc), expression)

    return {
        "status": "ok",
        "expression": expression,
        "result": result_text,
        "message": f"Calculated with {OPERATIONS[symbol].lower()}.",
    }


def _as_text(value: Any) -> str:
    if value is None:
        return ""
    return value if isinstance(value, str) else str(value)


def evaluate_payload(payload: Any) -> Dict[str, Any]:
    """Validate the JSON request body and evaluate its calculation."""
    if not isinstance(payload, dict):
        return _error("Invalid request.")
    left = _as_text(payload.get("left"))
    right = _as_text(payload.get("right"))
    operation = _as_text(payload.get("operation")) or DEFAULT_OPERATION
    return evaluate(left, right, operation)


class CalculatorHandler(BaseHTTPRequestHandler):
    """Serve the static page and the ``/api`` endpoints."""

    server_version = "CalculatorWeb/1.0"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        super().log_message(format, *args)

    def do_GET(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if path in _POST_ONLY_PATHS:
            self._send_json(
                HTTPStatus.METHOD_NOT_ALLOWED,
                {"status": "error", "message": "Method not allowed."},
            )
            return
        if path == "/api/health":
            self._send_json(HTTPStatus.OK, {"status": "ok"})
            return
        static = _STATIC_FILES.get(path)
        if static is None:
            self._send_json(
                HTTPStatus.NOT_FOUND,
                {"status": "error", "message": "Not found."},
            )
            return
        filename, content_type = static
        self._send_static(filename, content_type)

    def do_POST(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if path != "/api/calculate":
            self._send_json(
                HTTPStatus.NOT_FOUND,
                {"status": "error", "message": "Not found."},
            )
            return
        body = self._read_body()
        if body is None:
            return  # Response already sent.
        try:
            payload = json.loads(body.decode("utf-8") or "{}")
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(
                HTTPStatus.BAD_REQUEST,
                {"status": "error", "message": "Invalid request."},
            )
            return
        if not isinstance(payload, dict):
            self._send_json(
                HTTPStatus.BAD_REQUEST,
                {"status": "error", "message": "Invalid request."},
            )
            return
        self._send_json(HTTPStatus.OK, evaluate_payload(payload))

    # -------------------------------------------------------------- helpers
    def _read_body(self) -> bytes | None:
        header = self.headers.get("Content-Length")
        try:
            length = int(header) if header is not None else 0
        except ValueError:
            length = -1
        if length < 0:
            self._send_json(
                HTTPStatus.BAD_REQUEST,
                {"status": "error", "message": "Invalid request."},
            )
            return None
        if length > MAX_BODY_BYTES:
            self._send_json(
                HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                {"status": "error", "message": "Request body is too large."},
            )
            return None
        return self.rfile.read(length) if length else b""

    def _send_static(self, filename: str, content_type: str) -> None:
        try:
            data = (STATIC_DIR / filename).read_bytes()
        except OSError:
            self._send_json(
                HTTPStatus.NOT_FOUND,
                {"status": "error", "message": "Not found."},
            )
            return
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(data)

    def _send_json(self, status: int, payload: Dict[str, Any]) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(int(status))
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)


def create_server(
    host: str = HOST, port: int = DEFAULT_PORT
) -> ThreadingHTTPServer:
    """Create a ``ThreadingHTTPServer`` wired to :class:`CalculatorHandler`."""
    return ThreadingHTTPServer((host, port), CalculatorHandler)


def main() -> None:
    """Start the web server on ``$HOST``:``$PORT`` (0.0.0.0:3000 by default)."""
    raw_port = os.environ.get("PORT")
    try:
        port = int(raw_port) if raw_port else DEFAULT_PORT
    except ValueError:
        port = DEFAULT_PORT
    host = os.environ.get("HOST") or HOST
    server = create_server(host, port)
    print(f"Calculator web UI listening on http://{host}:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
