"""Start the file monitor for the watched directory."""

import os
import subprocess
import sys

import lib_watchdog as wd

if not wd.OBJ_PATH:
    print("Error: directory to monitor not specified")
    sys.exit(1)

if not os.path.isdir(wd.OBJ_PATH):
    print(f"Error: '{wd.OBJ_PATH}' is not a directory")
    sys.exit(1)

print(f"DIR_TO_WATCH: {wd.OBJ_PATH}")

recursive = wd.is_on(wd.view_value(wd.ID_RECURSIVE))
include_dirs = wd.is_on(wd.view_value(wd.ID_INCLUDE_DIRS))
patterns = wd.view_value(wd.ID_WATCH_PATTERNS).strip()
ignore_patterns = wd.view_value(wd.ID_IGNORE_PATTERNS).strip()

print(f"RECURSIVE = {recursive}")
print(f"INCLUDE_DIRS = {include_dirs}")
print(f"PATTERNS = {patterns}")
print(f"IGNORE_PATTERNS = {ignore_patterns}")

# A run starts from an empty list: the rows on screen describe the previous run's
# directory and settings.
wd.clear_event_table()

options = []
if recursive:
    options.append("--recursive")
if include_dirs:
    options.append("--include-directories")
if patterns:
    options.append(f"--patterns={patterns}")
if ignore_patterns:
    options.append(f"--ignore-patterns={ignore_patterns}")

args = wd.monitor_command(wd.OBJ_PATH, options)

print("$ " + " ".join(args) + " &")

# The monitor outlives this handler, so it must not hold the handler's input and
# output: the engine counts a command as running until every holder of its output
# pipe has closed it, and a monitor that inherited it would keep this command
# "running" for as long as it watched. Standard error is left alone: the engine
# does not pipe it (the handler shares the applet's own), so it holds no command
# open, and it is where a traceback shows up - the terminal or console the applet
# runs from, or applet.log in an integration test.
#
# The buttons change before it starts: a monitor that cannot watch the folder
# sets them back, and must be the last to do so.
wd.set_monitor_buttons(running=True)

# A double click on Start, or two quick restarts, run this handler twice: a second
# monitor in the same window would list every event twice.
wd.stop_monitor()

try:
    process = subprocess.Popen(
        args,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
    )
except OSError as err:
    print(f"Error: could not start the monitor: {err}")
    wd.set_monitor_buttons(running=False)
    wd.alert(f"Could not start the monitor:\n{err}")
    sys.exit(1)
print(f"monitor started with PID: {process.pid}")
