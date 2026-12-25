"""Checks that the bundled watchdog module uses the system's own file events.

Run with the applet's embedded Python and PYTHONPATH set to its Packages folder.
When the compiled part does not fit the Python version, watchdog only warns and
falls back to a slower method, so importing it is not enough of a check.
"""

import os
import sys

import watchdog
from watchdog.observers import Observer

EXPECTED = {"darwin": "FSEventsObserver", "linux": "InotifyObserver"}

expected = EXPECTED.get(sys.platform)
if Observer.__name__ != expected:
    print(f"watchdog uses {Observer.__name__}, not {expected}")
    sys.exit(1)
print(f"{Observer.__name__} from {os.path.dirname(watchdog.__file__)}")
