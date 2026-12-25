"""Print stat(1) output for the selected event's file, into an output window."""

import os
import subprocess

import lib_watchdog as wd

paths = wd.selected_paths()

print()

if not paths:
    print("  No event selected.")

# The verbose form is -x in the macOS stat, and what the Linux one prints anyway
stat_command = [wd.STAT_TOOL] if wd.IS_LINUX else [wd.STAT_TOOL, "-x"]

for one_path in paths:
    if os.path.exists(one_path):
        result = subprocess.run(
            stat_command + [one_path], capture_output=True, text=True, errors="replace"
        )
        print(result.stdout, end="")
    else:
        # A deleted or moved-away file is the normal case here: the row records
        # an event that has already happened.
        print(f'  File: "{one_path}"')
        print("  Status: file does not exist")

    print("---------------------------------")

print()
