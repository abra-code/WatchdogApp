"""Shared helpers for the Watchdog applet's Python command handlers.

Every handler imports this rather than rebuilding tool paths and view ids of its
own. Three things live here and nowhere else:

  1. The ActionUI view ids. They are the tags the Interface Builder nib used,
     carried over verbatim so the numbers in a handler still mean what they
     meant before the port. Only the two buttons the nib left untagged are new.
  2. The OMC support tools, resolved under $OMC_OMC_SUPPORT_PATH.
  3. The system binaries, each named through an overridable environment
     variable. omctest intercepts tools by rebuilding $OMC_OMC_SUPPORT_PATH,
     which cannot reach a binary addressed by absolute path - so anything the
     suite must not really run (pkill, stat) has to be nameable.

The applet runs on macOS and Linux. Where the two differ, a handler asks IS_LINUX.
"""

import os
import subprocess
import sys

IS_LINUX = sys.platform == "linux"

# --- OMC runtime environment --------------------------------------------------

APP_BUNDLE = os.environ.get("OMC_APP_BUNDLE_PATH", "")
SUPPORT_PATH = os.environ.get("OMC_OMC_SUPPORT_PATH", "")
WINDOW_UUID = os.environ.get("OMC_ACTIONUI_WINDOW_UUID", "")
# The window whose handler opened this one, empty outside that case. The engine
# always exports it: see the preview hand-off below, which is its only user.
PARENT_WINDOW_UUID = os.environ.get("OMC_PARENT_DIALOG_GUID", "")
CMD_GUID = os.environ.get("OMC_CURRENT_COMMAND_GUID", "")
OBJ_PATH = os.environ.get("OMC_OBJ_PATH", "")
# The running applet itself. It tells this copy's monitors from another's.
APP_PID = os.environ.get("OMC_APP_PROCESS_ID", "")

SCRIPTS_DIR = os.path.join(APP_BUNDLE, "Contents", "Resources", "Scripts")
MONITOR_SCRIPT = os.path.join(SCRIPTS_DIR, "watch_folder.py")

# --- View ids -----------------------------------------------------------------
# These are the nib tags. Handlers address the same numbers they always did;
# only the variable spelling changed (OMC_NIB_* -> OMC_ACTIONUI_*).

ID_EVENT_TABLE = 1
ID_RECURSIVE = 2
ID_INCLUDE_DIRS = 3
ID_WATCH_PATTERNS = 4
ID_IGNORE_PATTERNS = 5
ID_BTN_START = 6
ID_BTN_STOP = 7
ID_BTN_REVEAL = 8
ID_BTN_INFO = 9
ID_BTN_COPY = 10
ID_BTN_QUICKLOOK = 11
ID_BTN_CLEAR = 12   # the nib button carried no tag; it needed none, having no handler that addressed it
ID_BTN_EXPORT = 13  # likewise

# The preview window (Base.lproj/Preview.json) is a second document, so its one
# id lives in its own range rather than continuing the nib's numbering. Nothing
# enforces that separation - ids are unique per document, not per bundle - but
# reading 200 in a handler says which window is being addressed.
ID_PREVIEW = 200

# The buttons that act on the selected row, and so are live only while there is one.
SELECTION_BUTTON_IDS = (ID_BTN_REVEAL, ID_BTN_INFO, ID_BTN_COPY, ID_BTN_QUICKLOOK)

# Event table columns, 1-based, the way OMC exports them.
# Column 0 is the special "whole row, tab-joined" index.
COLUMN_WHOLE_ROW = 0
COLUMN_TIME = 1
COLUMN_OBJECT = 2
COLUMN_EVENT = 3
COLUMN_PATH = 4

# --- OMC support tools --------------------------------------------------------

DIALOG_TOOL = os.path.join(SUPPORT_PATH, "omc_dialog_control")
NEXT_CMD_TOOL = os.path.join(SUPPORT_PATH, "omc_next_command")
ALERT_TOOL = os.path.join(SUPPORT_PATH, "alert")
PASTEBOARD_TOOL = os.path.join(SUPPORT_PATH, "pasteboard")
# The engine's own "open", which works the same on macOS and Linux
OPEN_TOOL = os.path.join(SUPPORT_PATH, "open")

# --- System binaries, each behind a seam --------------------------------------

PKILL_TOOL = os.environ.get("WATCHDOG_PKILL_TOOL", "/usr/bin/pkill")
PGREP_TOOL = os.environ.get("WATCHDOG_PGREP_TOOL", "/usr/bin/pgrep")
STAT_TOOL = os.environ.get("WATCHDOG_STAT_TOOL", "/usr/bin/stat")

# The embedded interpreter that runs the monitor. Overridable for the same reason:
# the monitor is a background worker, and a test asserts that the right one was
# launched with the right arguments rather than actually watching a directory.
PYTHON3 = os.environ.get(
    "WATCHDOG_PYTHON",
    os.path.join(APP_BUNDLE, "Contents", "Library", "Python", "bin", "python3"),
)


# --- Values ------------------------------------------------------------------


def is_on(value):
    """True when a Toggle's exported value reads as on.

    An ActionUI Toggle carries a Bool and exports "true"/"false". The nib
    checkbox it replaced exported "1"/"0", and a handler comparing against "1"
    is dead code the moment the port lands - the failure the migration guide
    calls out as silent. Both spellings are accepted so that neither a stale
    value nor a hand-written one reads as off when it means on.
    """
    return str(value).strip().lower() in ("true", "1", "yes", "on")


def view_value(view_id):
    """The dispatch-time snapshot of a single view's value."""
    return os.environ.get("OMC_ACTIONUI_VIEW_%d_VALUE" % view_id, "")


def table_value(column, table_id=ID_EVENT_TABLE):
    """The selected row's value in one column, as captured at dispatch.

    Column 0 is the whole row, tab-joined. Empty when nothing is selected.
    """
    return os.environ.get(
        "OMC_ACTIONUI_TABLE_%d_COLUMN_%d_VALUE" % (table_id, column), ""
    )


def selected_paths():
    """The file paths of the selected event rows, in order, blanks dropped.

    ActionUI's Table selects a single row, so in practice this yields zero or
    one path. It stays a list because the callers are written to walk one -
    the nib table did allow a multi-row selection, and ActionUI has no
    equivalent today.
    """
    raw = table_value(COLUMN_PATH)
    return [line.strip() for line in raw.split("\n") if line.strip()]


# --- Talking to the window ----------------------------------------------------


def dialog_control(view_id, *args):
    """Run omc_dialog_control against this window for one view."""
    return subprocess.run([DIALOG_TOOL, WINDOW_UUID, str(view_id)] + [str(a) for a in args])


def set_enabled(view_id, enabled):
    """Enable or disable one view."""
    return dialog_control(view_id, "omc_enable" if enabled else "omc_disable")


def set_enabled_many(view_ids, enabled):
    for view_id in view_ids:
        set_enabled(view_id, enabled)


def clear_event_table():
    """Drop every row from the event table, and stand the row actions down.

    Emptying the table does clear the selection - ActionUIModel.clearElementRows
    sets the element's value back to an empty array - but a programmatic change
    fires no actionID, so watchdog.monitor.selection.change never runs and the
    four row buttons would stay live over a selection that no longer exists.
    Clicking one then reaches an empty path and raises a "file does not exist"
    alert, which is a confusing way to say "nothing is selected".
    """
    result = dialog_control(ID_EVENT_TABLE, "omc_table_remove_all_rows")
    set_enabled_many(SELECTION_BUTTON_IDS, False)
    return result


def set_monitor_buttons(running):
    """Start is offered when nothing is running; Stop when something is."""
    set_enabled(ID_BTN_START, not running)
    set_enabled(ID_BTN_STOP, running)


def set_window_title(title):
    """Retitle this window. omc_window is the whole-window target, not a view."""
    return subprocess.run([DIALOG_TOOL, WINDOW_UUID, "omc_window", str(title)])


def next_command(command_id):
    """Chain to another command once this handler exits."""
    return subprocess.run([NEXT_CMD_TOOL, CMD_GUID, command_id])


# --- The preview window's hand-off --------------------------------------------
#
# watchdog.quicklook runs in the event window and knows the path; the preview
# window's init handler runs in a window that has no table to read it from. A
# chain request carries no payload, so the path goes through a named pasteboard,
# which is OMC's own inter-script channel.
#
# What the chain DOES carry is the two window uuids, and that is what keys the
# board. Before building a new dialog the engine moves the originating window's
# uuid into the parent slot (OnMyCommand.cp, SetParentDialogUUID), so the init
# handler of the preview window reads $OMC_PARENT_DIALOG_GUID and gets the event
# window that sent it. AppletBuilder's own applet hands its help and new-command
# windows their arguments this way; keying per window rather than globally is
# what keeps two Watchdog windows, each watching its own folder, from reading
# each other's board.
#
# Unlike AppletBuilder's, this one is NOT cleared on read. Clearing is the
# tidier half of that pattern, but it decides what an impatient double-click on
# the eye button looks like: two clicks can both be handled before the first
# preview opens, and a consumed board then leaves the second window blank. Not
# clearing makes that case two windows showing the same file, which is what the
# user asked for twice. A blank window looks broken; a duplicate does not.
#
# That is paid for in hygiene, and the trade is worth stating rather than
# leaving implied: a board that is never consumed keeps the last previewed path
# per event window until the user logs out. In the shipped app these are real
# boards in the login session's pasteboard server, so any process running as the
# user can read them - and could equally repoint a preview by writing one
# between the click and the read. Local only, and no worse than the hand-off
# every other applet in this family uses, but it is a leak and not a tidy detail.
#
# The name needs no test-only prefix: omctest's pasteboard stub is file-backed
# under the run's own scratch tree, which the harness guarantees, so a suite
# never reaches the login session's pasteboard server and cannot collide with
# the copy of the app the developer has open.
PB_PREVIEW_PATH_PREFIX = "WATCHDOG_PREVIEW_PATH_"


def preview_handoff_key(window_uuid):
    """The board the event window with this uuid hands its preview path on."""
    return PB_PREVIEW_PATH_PREFIX + window_uuid


def pb_set(key, value):
    return subprocess.run([PASTEBOARD_TOOL, key, "set", str(value)])


def pb_get(key):
    result = subprocess.run(
        [PASTEBOARD_TOOL, key, "get"], capture_output=True, text=True
    )
    return result.stdout


def alert(message, title="Watchdog", level="caution"):
    return subprocess.run(
        [ALERT_TOOL, "--level", level, "--title", title, message]
    )


# --- The monitor process ------------------------------------------------------


def ere_escape(text):
    """Quote a string for use as a literal inside pgrep/pkill's -f regex.

    The applet's own path is matched, and it can hold regex metacharacters: a
    folder called "Apps (new)" would otherwise build a pattern that matches the
    wrong process or none at all. pkill -f takes an extended regex, so every ERE
    metacharacter is escaped rather than relying on Python's own re.escape,
    whose output is tuned for Python's dialect.
    """
    out = []
    for char in text:
        if char in "\\^$.[]|()*+?{}":
            out.append("\\")
        out.append(char)
    return "".join(out)


def monitor_command(folder, options=()):
    """The command line of this window's monitor, watching a folder.

    The owner and the window come first, right after the script: the patterns
    below find a monitor by that beginning.
    """
    return (
        [PYTHON3, MONITOR_SCRIPT, "--owner", APP_PID, "--window", WINDOW_UUID]
        + list(options)
        + ["--", folder]
    )


def all_monitors_pattern():
    """The pgrep/pkill -f pattern matching every monitor this applet started."""
    return "%s --owner %s --window " % (ere_escape(MONITOR_SCRIPT), ere_escape(APP_PID))


def monitor_pattern():
    """The pattern matching this window's monitor.

    By window and not by folder: two windows can watch the same folder, and
    stopping one must leave the other alone.
    """
    return all_monitors_pattern() + ere_escape(WINDOW_UUID) + " "


def monitor_pid():
    """The pid of this window's monitor, or "" when none runs."""
    result = subprocess.run(
        [PGREP_TOOL, "-U", str(os.getuid()), "-f", monitor_pattern()],
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


def stop_monitor():
    """Stop this window's monitor. Silent when none runs."""
    return subprocess.run([PKILL_TOOL, "-U", str(os.getuid()), "-f", monitor_pattern()])


def stop_all_monitors():
    """Stop the monitors of all this applet's windows. Silent when none runs."""
    return subprocess.run([PKILL_TOOL, "-U", str(os.getuid()), "-f", all_monitors_pattern()])
