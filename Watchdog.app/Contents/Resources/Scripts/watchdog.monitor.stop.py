"""Stop this window's monitor."""

import lib_watchdog as wd

wd.stop_monitor()
wd.set_monitor_buttons(running=False)
