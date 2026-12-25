"""The window was closed - stop the monitor it owned.

Wired as END_CANCEL_SUBCOMMAND_ID. The monitor is found by this window's uuid,
which leaves any other Watchdog window's monitor alone.
"""

import lib_watchdog as wd

wd.stop_monitor()
