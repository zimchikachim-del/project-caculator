"""HTTP tests for the standard-library web interface."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from typing import Any, Dict, Iterator, Tuple

import pytest

from calculator.server import create_server


@pytest.fixture(scope="module")
def base_url() -> Iterator[str]:
    """Run the real HTTP server on an ephemeral port for this module."""
    server = create_server("127.0.0.1", 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    port = server.server_address[1]
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def _request(
    base_url: str, path: str, data: bytes | None = None
) -> Tuple[int, str, str]:
    """Send one request and return ``(status, body, content_type)``."""
    request = urllib.request.Request(base_url + path, data=data)
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return (
                response.status,
                response.read().decode("utf-8"),
                response.headers.get("Content-Type", ""),
            )
    except urllib.error.HTTPError as error:
        return (
            error.code,
            error.read().decode("utf-8"),
            error.headers.get("Content-Type", ""),
        )


def _request_json(
    base_url: str,
    path: str,
    payload: Any = None,
    raw: bytes | None = None,
) -> Tuple[int, Dict[str, Any]]:
    data = raw
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
    status, body, _content_type = _request(base_url, path, data)
    return status, json.loads(body)


def _calculate(base_url: str, left: str, right: str, operation: str) -> Tuple[int, Dict[str, Any]]:
    return _request_json(
        base_url,
        "/api/calculate",
        payload={"left": left, "right": right, "operation": operation},
    )


# --------------------------------------------------------------- static page
def test_index_page_serves_the_calculator(base_url: str) -> None:
    status, body, content_type = _request(base_url, "/")
    assert status == 200
    assert "text/html" in content_type
    assert "<title>Calculator</title>" in body
    assert 'id="first"' in body
    assert 'id="second"' in body
    assert 'id="result"' in body
    assert 'id="clear"' in body
    assert 'data-op="+"' in body
    assert 'data-op="&times;"' in body
    assert 'data-op="&divide;"' in body


def test_static_assets_are_served(base_url: str) -> None:
    status, body, content_type = _request(base_url, "/style.css")
    assert status == 200
    assert "text/css" in content_type
    assert "--accent" in body

    status, body, content_type = _request(base_url, "/app.js")
    assert status == 200
    assert "javascript" in content_type
    assert "/api/calculate" in body


def test_unknown_paths_return_404(base_url: str) -> None:
    status, body, _content_type = _request(base_url, "/does-not-exist")
    assert status == 404
    assert json.loads(body)["status"] == "error"


def test_path_traversal_attempts_return_404(base_url: str) -> None:
    status, _body, _content_type = _request(base_url, "/../calculator/server.py")
    assert status == 404


# --------------------------------------------------------------- api: health
def test_health_endpoint(base_url: str) -> None:
    status, body = _request_json(base_url, "/api/health")
    assert status == 200
    assert body == {"status": "ok"}


def test_calculate_endpoint_rejects_get(base_url: str) -> None:
    status, body = _request_json(base_url, "/api/calculate")
    assert status == 405
    assert body["status"] == "error"


# ------------------------------------------------------- api: calculations
@pytest.mark.parametrize(
    ("operation", "left", "right", "expected", "word"),
    [
        ("+", "12", "5", "17", "addition"),
        ("-", "7", "10", "-3", "subtraction"),
        ("×", "6", "7", "42", "multiplication"),
        ("÷", "9", "2", "4.5", "division"),
    ],
)
def test_api_performs_all_four_operations(
    base_url: str,
    operation: str,
    left: str,
    right: str,
    expected: str,
    word: str,
) -> None:
    status, body = _calculate(base_url, left, right, operation)
    assert status == 200
    assert body["status"] == "ok"
    assert body["result"] == expected
    assert body["expression"] == f"{left} {operation} {right} ="
    assert body["message"] == f"Calculated with {word}."


def test_api_formats_float_noise(base_url: str) -> None:
    status, body = _calculate(base_url, "0.1", "0.2", "+")
    assert status == 200
    assert body["result"] == "0.3"


def test_api_division_by_zero_reports_friendly_error(base_url: str) -> None:
    status, body = _calculate(base_url, "8", "0", "÷")
    assert status == 200
    assert body == {
        "status": "error",
        "expression": "8 ÷ 0 =",
        "result": "Error",
        "message": "Cannot divide by zero. Please enter a non-zero second number.",
    }


def test_api_rejects_invalid_number(base_url: str) -> None:
    status, body = _calculate(base_url, "abc", "2", "+")
    assert status == 200
    assert body["status"] == "error"
    assert body["result"] == "Error"
    assert body["expression"] == ""
    assert body["message"] == "First number 'abc' is not a valid number."


def test_api_half_typed_value_shows_idle_hint(base_url: str) -> None:
    status, body = _calculate(base_url, "12", "-", "+")
    assert status == 200
    assert body["status"] == "idle"
    assert body["result"] == "—"
    assert body["message"] == "Finish typing the second number…"


def test_api_empty_inputs_are_idle(base_url: str) -> None:
    status, body = _calculate(base_url, "", "", "+")
    assert status == 200
    assert body["status"] == "idle"
    assert body["result"] == "—"
    assert body["message"] == "Enter two numbers to begin."


def test_api_missing_second_number_is_idle(base_url: str) -> None:
    status, body = _calculate(base_url, "5", "", "+")
    assert status == 200
    assert body["status"] == "idle"
    assert body["message"] == "Enter the second number to see the result."


def test_api_unknown_operation_is_an_error(base_url: str) -> None:
    status, body = _calculate(base_url, "2", "3", "%")
    assert status == 200
    assert body["status"] == "error"
    assert body["result"] == "Error"
    assert "Unknown operation" in body["message"]


def test_api_malformed_json_returns_bad_request(base_url: str) -> None:
    status, body = _request_json(base_url, "/api/calculate", raw=b"not json")
    assert status == 400
    assert body["status"] == "error"


def test_api_non_object_payload_returns_bad_request(base_url: str) -> None:
    status, body = _request_json(
        base_url, "/api/calculate", payload=["1", "2", "+"]
    )
    assert status == 400
    assert body["status"] == "error"
