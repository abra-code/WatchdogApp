#!/bin/bash
# Gives Watchdog.app the embedded Python and the watchdog module, which this repository does not hold:
# a first build adds Python, then update_watchdog_module.sh adds the module. The release script's build
# keeps a working embedded Python and what is in Library/Packages.
#
# Usage: add-python-and-module.sh
#   Run as root, after install-appletbuilder.sh copied WatchdogApp to the user "builder".

scripts="$(CDPATH= cd -P -- "$(/usr/bin/dirname "$0")" && pwd)"

# Status 2 is a build with validation warnings
/bin/bash "$scripts/run-as-builder.sh" /home/builder/Applications/AppletBuilder.app/Contents/Resources/Agents/appletbuilder build WatchdogApp/Watchdog.app
status=$?
if [ "$status" -ne 0 ] && [ "$status" -ne 2 ]; then
    echo "::error::the first build failed (status $status)"
    exit 1
fi
/bin/bash "$scripts/run-as-builder.sh" ./WatchdogApp/update_watchdog_module.sh || exit 1

# Watchdog has no use for curses (the macOS build leaves it out too), and its library is not on every
# system: with it, install.sh would name a missing library that it cannot install
/usr/bin/find /home/builder/WatchdogApp/Watchdog.app/Contents/Library/Python/lib -name '_curses*.so' -delete || exit 1
