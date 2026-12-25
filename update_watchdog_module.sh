#!/bin/bash
# update_watchdog_module.sh - (re)install the watchdog module into Watchdog.app's Packages folder,
# on macOS or Linux.
#
# Contents/Library/Packages is on PYTHONPATH for every command the applet runs, and AppletBuilder
# does not touch it when it replaces the embedded Python (Contents/Library/Python).
#
# On macOS the module has a compiled part made for one minor version of Python: run this again
# after the embedded Python moves to a new one. Run it before thin_watchdog.sh, which removes pip.
#
# Usage:
#   ./update_watchdog_module.sh [/path/to/Watchdog.app]
# Defaults to ./Watchdog.app next to this script.

MODULE="watchdog==7.1.1"

SCRIPT_DIR="$(CDPATH= cd -P -- "$(/usr/bin/dirname -- "$0")" && pwd)"
APP="${1:-$SCRIPT_DIR/Watchdog.app}"
PY="$APP/Contents/Library/Python/bin/python3"
PACKAGES="$APP/Contents/Library/Packages"

if [ ! -x "$PY" ]; then
    echo "Error: embedded Python not found at: $PY"
    echo "Build Watchdog.app with AppletBuilder first."
    exit 1
fi

# No bytecode in the bundle: it would hold this machine's paths and break the code signature
export PYTHONDONTWRITEBYTECODE=1

"$PY" -m pip --version > /dev/null 2>&1
status=$?
if [ "$status" -ne 0 ]; then
    echo "Error: the embedded Python has no pip (already thinned?)."
    echo "Build the applet with a full embedded Python, then run this before thin_watchdog.sh."
    exit 1
fi

# The new copy is made and checked beside the old one, which is replaced only when it works
WORK_DIR="$(/usr/bin/mktemp -d "${TMPDIR:-/tmp}/watchdog-module.XXXXXX")"
if [ ! -d "$WORK_DIR" ]; then
    echo "Error: could not make a temporary folder."
    exit 1
fi
trap '/bin/rm -rf "$WORK_DIR"' EXIT

# On macOS ask for the universal build by name: pip alone picks the one for this Mac's processor
platform_options=()
system="$(/usr/bin/uname -s)"
if [ "$system" = "Darwin" ]; then
    platform_options=(--platform macosx_14_0_universal2)
fi

echo "Installing $MODULE for $("$PY" --version) ..."
"$PY" -m pip install --only-binary :all: --no-deps --no-compile "${platform_options[@]+"${platform_options[@]}"}" \
    --target "$WORK_DIR/new" "$MODULE"
status=$?
if [ "$status" -ne 0 ]; then
    echo "Error: pip could not install $MODULE (exit status $status)."
    exit 1
fi

PYTHONPATH="$WORK_DIR/new" "$PY" "$SCRIPT_DIR/check_watchdog_module.py"
status=$?
if [ "$status" -ne 0 ]; then
    echo "Error: the downloaded module does not work with this Python; the applet was not changed."
    exit 1
fi

# Only the module's own files: Packages also holds the engine's Python modules
/bin/mkdir -p "$PACKAGES"
/bin/rm -rf "$PACKAGES"/watchdog "$PACKAGES"/watchdog-*.dist-info "$PACKAGES"/_watchdog_fsevents*.so "$PACKAGES"/bin/watchmedo
status=$?
if [ "$status" -ne 0 ]; then
    echo "Error: could not remove the old module from $PACKAGES."
    exit 1
fi
for item in "$WORK_DIR"/new/watchdog "$WORK_DIR"/new/watchdog-*.dist-info "$WORK_DIR"/new/_watchdog_fsevents*.so; do
    [ -e "$item" ] || continue
    /bin/cp -R "$item" "$PACKAGES/"
    status=$?
    if [ "$status" -ne 0 ]; then
        echo "Error: could not copy $item to $PACKAGES. Run this script again."
        exit 1
    fi
done
/bin/rmdir "$PACKAGES/bin" 2> /dev/null

echo "Installed in $PACKAGES"
echo "Build the applet with AppletBuilder to sign it again."
