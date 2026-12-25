"""The app is quitting - take every monitor it started down with it.

Matched by this applet's process id, so windows whose close handler never ran
are covered, and another running copy of the applet keeps its monitors.
"""

import lib_watchdog as wd

wd.stop_all_monitors()
