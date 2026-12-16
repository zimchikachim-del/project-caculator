#!/usr/bin/env bash
# Run the calculator test suite.
#
# On headless Linux (CI, containers) the Tkinter GUI tests need a virtual
# X display, so this wrapper starts pytest under Xvfb when no DISPLAY is set.
# Any extra arguments are passed straight through to pytest.
set -euo pipefail

cd "$(dirname "$0")/.."

if [ -z "${DISPLAY:-}" ] && command -v xvfb-run >/dev/null 2>&1; then
    exec xvfb-run -a python3 -m pytest "$@"
fi

exec python3 -m pytest "$@"
