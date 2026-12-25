"""Show the selected event's file: a preview window on macOS, its application on Linux.

macOS: the eye button runs in the event window, which is the only place the
selected path can be read from; the preview window's own init handler runs in a
window that has no table. So this validates the path, hands it over on the board
keyed by this window, and chains to the command that carries the preview window.
One window per click.

Linux has no QuickLook, so there the file opens in its default application. A
folder is shown in the file manager instead: "open" would launch one that is an
applet bundle, and looking at an event must not run anything.
"""

import os
import subprocess

import lib_watchdog as wd

target = ""

for one_path in wd.selected_paths():
    if os.path.exists(one_path):
        target = one_path
        break

if target and wd.IS_LINUX:
    if os.path.isdir(target):
        result = subprocess.run([wd.OPEN_TOOL, "-R", target])
    else:
        result = subprocess.run([wd.OPEN_TOOL, target])
    if result.returncode != 0:
        # Such as a file type that no application is set to open
        wd.alert(f"Could not open the file:\n{target}")
elif target:
    wd.pb_set(wd.preview_handoff_key(wd.WINDOW_UUID), target)
    wd.next_command("watchdog.preview")
else:
    wd.alert("File does not exist")
