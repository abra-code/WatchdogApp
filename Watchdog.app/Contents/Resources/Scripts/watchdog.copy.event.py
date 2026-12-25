"""Copy the selected event row to the clipboard, tab-separated."""

import sys

import lib_watchdog as wd

# Column 0 is the whole row with its columns tab-joined, which is exactly the
# text someone pasting into a spreadsheet wants.
selected_row = wd.table_value(wd.COLUMN_WHOLE_ROW)

if not selected_row:
    print("Nothing selected - nothing copied")
    sys.exit(0)

# "general" is the system clipboard, on macOS and Linux
result = wd.pb_set("general", selected_row)

if result.returncode != 0:
    wd.alert("Could not copy the event to the clipboard")
    sys.exit(1)

print("Copied the selected event to the clipboard")
