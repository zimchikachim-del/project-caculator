"""Shared pytest setup for the calculator test suite.

If the environment has no usable X display (CI, containers, WSL without an
X server), the Tkinter tests would normally be skipped.  When ``Xvfb`` is
installed, this session fixture starts a private virtual display and points
``DISPLAY`` at it, so the real Tkinter window is still exercised on headless
machines.  Without Xvfb the tests simply skip themselves.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import time

import pytest

# How long to wait for a freshly started Xvfb server to accept connections.
_STARTUP_TIMEOUT_SECONDS = 5.0
_POLL_INTERVAL_SECONDS = 0.1
# Candidate display numbers used when looking for a free virtual display.
_DISPLAY_NUMBERS = range(90, 120)


def _display_works() -> bool:
    """Return True when Tk can open and close a real window right now."""
    try:
        import tkinter as tk
    except ImportError:
        return False
    try:
        root = tk.Tk()
    except tk.TclError:
        return False
    root.destroy()
    return True


def _start_xvfb(xvfb: str, display: str) -> subprocess.Popen | None:
    """Start Xvfb on *display* and wait until Tk can connect to it."""
    process = subprocess.Popen(
        [xvfb, display, "-screen", "0", "1280x960x24", "-nolisten", "tcp"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    deadline = time.monotonic() + _STARTUP_TIMEOUT_SECONDS
    while time.monotonic() < deadline:
        if process.poll() is not None:  # Xvfb exited immediately
            return None
        if _display_works():
            return process
        time.sleep(_POLL_INTERVAL_SECONDS)
    process.terminate()
    process.wait(timeout=5)
    return None


@pytest.fixture(scope="session", autouse=True)
def virtual_display():
    """Ensure the GUI tests can reach an X display, starting Xvfb if needed."""
    if _display_works():
        yield
        return

    xvfb = shutil.which("Xvfb")
    if xvfb is None:  # No virtual display available: GUI tests skip themselves.
        yield
        return

    previous_display = os.environ.get("DISPLAY")
    server: subprocess.Popen | None = None
    try:
        for number in _DISPLAY_NUMBERS:
            # Skip numbers that already have a live X server socket.
            if os.path.exists(f"/tmp/.X11-unix/X{number}"):
                continue
            display = f":{number}"
            os.environ["DISPLAY"] = display
            server = _start_xvfb(xvfb, display)
            if server is not None:
                break
        yield
    finally:
        if server is not None:
            server.terminate()
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server.kill()
        if previous_display is None:
            os.environ.pop("DISPLAY", None)
        else:
            os.environ["DISPLAY"] = previous_display
