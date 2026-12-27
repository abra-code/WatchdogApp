#!/bin/bash
# Checks Watchdog itself, installed by install-applet.sh: what the monitor runs, its own Python with the
# watchdog module, which must use the system's file events (inotify).
#
# Usage: check-watchdog.sh <path/to/check_watchdog_module.py>

app="$HOME/Applications/Watchdog.app"
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$app/Contents/Library/Packages" \
    "$app/Contents/Library/Python/bin/python3" "$1" || exit 1
echo "Watchdog checked"
