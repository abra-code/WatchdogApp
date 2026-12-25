"""The folder monitor: a process of its own that reports file events into one window.

watchdog.monitor.start launches it with the embedded Python. It watches one
folder with the watchdog module and adds a row to the window's event table for
each event, until it is stopped (pkill, see lib_watchdog.stop_monitor), the
applet that started it is gone, or the folder can no longer be watched.

Why not watchmedo, the module's own command line tool: its shell-command mode
pastes each file name into a command line and gives that to a shell, so a file
whose name holds a quote could run code. Here a file name is only ever data on
the standard input of omc_dialog_control. It also saves starting a shell and
three tools for every event.
"""

import argparse
import datetime
import os
import queue
import subprocess
import sys
import time
from pathlib import PureWindowsPath

import lib_watchdog as wd

try:
    from watchdog.events import FileSystemEventHandler
    from watchdog.observers import Observer
except ImportError as err:
    # The module is installed separately (update_watchdog_module.sh)
    wd.set_monitor_buttons(running=False)
    wd.alert(f"Could not load the watchdog module:\n{err}")
    raise

GLYPH_FILE = "📄"
GLYPH_FOLDER = "📂"
GLYPH_MOVED_FROM = "⬅️"
GLYPH_MOVED_TO = "➡️"
GLYPH_LOST = "⚠️"

# The event types that become rows. The rest (Linux also reports opened, closed
# and closed_no_write) would add rows for files that were only read. "attrib" is
# a change of permissions or dates.
GLYPH_BY_EVENT = {
    "created": "❇️",
    "deleted": "🗑️",
    "modified": "✏️",
    "attrib": "✏️",
}

# Events that arrive close together go to the window in one call.
BATCH_SECONDS = 0.05
BATCH_ROWS = 500
# How often to check that the applet and the observer are still there.
CHECK_SECONDS = 1.0


def split_patterns(text):
    """The glob patterns in a semicolon-separated field.

    Blanks and patterns that name nothing (".") are dropped: match() refuses them.
    """
    parts = [part.strip() for part in text.split(";")]
    return [part for part in parts if PureWindowsPath(part).parts]


def path_matches(path, patterns):
    """True when the end of the path matches one of the patterns, case ignored.

    "*.txt" matches a text file at any depth and "logs/*.txt" one directly in a
    folder named logs. The module's own pattern handler is not used: since
    watchdog 7 it matches a pattern against the whole path, so "*.txt" would no
    longer find files in subfolders. PureWindowsPath is what ignores case.
    """
    pure_path = PureWindowsPath(path)
    return any(pure_path.match(pattern) for pattern in patterns)


def is_wanted(paths, patterns, ignore_patterns):
    """True when at least one of an event's paths passes both filter fields."""
    return any(
        (not patterns or path_matches(path, patterns))
        and not path_matches(path, ignore_patterns)
        for path in paths
    )


def table_cell(text):
    """The text with what would break a table row (tabs, line ends) replaced."""
    return "".join("\ufffd" if ord(char) < 32 else char for char in text)


def event_rows(event, timestamp):
    """The table rows for one event: none, one, or two for a move."""
    source = os.fsdecode(event.src_path)
    kind = GLYPH_FOLDER if event.is_directory else GLYPH_FILE
    if event.event_type == "moved":
        # Two rows, moved out and moved in, as the table has one path column
        cells = [
            (GLYPH_MOVED_FROM, source),
            (GLYPH_MOVED_TO, os.fsdecode(event.dest_path)),
        ]
    elif event.event_type in GLYPH_BY_EVENT:
        cells = [(GLYPH_BY_EVENT[event.event_type], source)]
    else:
        cells = []
    return ["\t".join((timestamp, kind, glyph, table_cell(path))) for glyph, path in cells]


class RowQueue(FileSystemEventHandler):
    """Turns the observer's events into table rows, on the observer's thread."""

    def __init__(self, rows, include_dirs, patterns, ignore_patterns):
        super().__init__()
        self.rows = rows
        self.include_dirs = include_dirs
        self.patterns = patterns
        self.ignore_patterns = ignore_patterns

    def dispatch(self, event):
        timestamp = datetime.datetime.now().isoformat(" ", "milliseconds")
        if event.event_type == "events_lost":
            # The system dropped events: say so, whatever the filters are
            path = table_cell(os.fsdecode(event.src_path))
            self.rows.put("\t".join((timestamp, GLYPH_FOLDER, GLYPH_LOST, path)))
            return
        if event.is_directory and not self.include_dirs:
            return
        paths = [os.fsdecode(path) for path in (event.src_path, event.dest_path) if path]
        if not is_wanted(paths, self.patterns, self.ignore_patterns):
            return
        for row in event_rows(event, timestamp):
            self.rows.put(row)


def next_batch(rows):
    """The rows waiting in the queue, after at most CHECK_SECONDS; may be empty."""
    try:
        batch = [rows.get(timeout=CHECK_SECONDS)]
    except queue.Empty:
        return []
    time.sleep(BATCH_SECONDS)
    while len(batch) < BATCH_ROWS:
        try:
            batch.append(rows.get_nowait())
        except queue.Empty:
            break
    return batch


def add_rows(batch):
    """Append rows to the event table."""
    # "replace": a file name that is not valid UTF-8 must not end the monitor
    text = "\n".join(batch) + "\n"
    subprocess.run(
        [wd.DIALOG_TOOL, wd.WINDOW_UUID, str(wd.ID_EVENT_TABLE), "omc_table_add_rows_from_stdin"],
        input=text.encode("utf-8", "replace"),
    )


def process_exists(pid):
    """False only when there is certainly no such process."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except OSError:
        return True
    return True


def report_stopped(message):
    """Tell the user the monitor is not running, and let them start it again."""
    print(f"watch_folder: {message}", file=sys.stderr)
    wd.set_monitor_buttons(running=False)
    wd.alert(message)


def parse_arguments():
    parser = argparse.ArgumentParser()
    parser.add_argument("--owner", type=int, required=True)
    parser.add_argument("--window", required=True)
    parser.add_argument("--recursive", action="store_true")
    parser.add_argument("--include-directories", action="store_true")
    parser.add_argument("--patterns", default="")
    parser.add_argument("--ignore-patterns", default="")
    parser.add_argument("folder")
    return parser.parse_args()


def main():
    arguments = parse_arguments()
    rows = queue.Queue()
    handler = RowQueue(
        rows,
        arguments.include_directories,
        split_patterns(arguments.patterns),
        split_patterns(arguments.ignore_patterns),
    )

    observer = Observer()
    try:
        observer.schedule(handler, arguments.folder, recursive=arguments.recursive)
        observer.start()
    except Exception as err:
        # On Linux an OSError: more subfolders than the system lets one user watch.
        # On macOS a SystemError: the system did not start its event stream.
        reason = getattr(err, "strerror", None) or err
        report_stopped(f"Could not monitor {arguments.folder}:\n{reason}")
        return 1

    while True:
        batch = next_batch(rows)
        if batch:
            add_rows(batch)
        if not process_exists(arguments.owner):
            return 0
        if not rows.empty():
            continue
        if not os.path.isdir(arguments.folder):
            report_stopped(f"The monitored folder was deleted or moved:\n{arguments.folder}")
            return 1
        if not observer.is_alive() or not all(one.is_alive() for one in observer.emitters):
            report_stopped(f"Monitoring stopped unexpectedly:\n{arguments.folder}")
            return 1


if __name__ == "__main__":
    # The observer's threads do not hold the process: they are daemon threads.
    sys.exit(main())
