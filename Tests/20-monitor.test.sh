#!/bin/sh
# Tests/20-monitor.test.sh - starting, stopping and restarting the file monitor.
#
# The monitor is a background worker: the start handler spawns watch_folder.py and
# returns without waiting for it. What the handler is responsible for is the
# command line it builds and the buttons it flips, and that is what is asserted
# here - the embedded interpreter is a recorder throughout, so no directory is
# ever really watched and no process is ever really signaled.
#
# POSIX sh only. Validate with "sh -n", never "bash -n".

. "${OMCTEST_LIB:?set OMCTEST_LIB, or run via: appletbuilder test}"
. "$OMCTEST_TESTS/lib.test.watchdog.sh"

install_fakes
watch_dir="$(make_watch_dir)"

section "start builds the monitor's command line from the window"
omc_object "$watch_dir"
omc_control_defaults Watchdog
tools_reset
ui_reset
omc_run watchdog.monitor.start
check_status "start exits cleanly" 0
check "the monitor was launched" "yes" "$(wait_for_tool python)"
check "  running the applet's monitor script" "yes" \
    "$(tool_got_arg python "$(wd_eval 'lib_watchdog.MONITOR_SCRIPT')")"
check "  for this window" "yes" "$(tool_got_arg python "$OMC_ACTIONUI_WINDOW_UUID")"
check "  owned by this applet" "yes" "$(tool_got_arg python "$OMC_APP_PROCESS_ID")"
check "  recursive, the declared default" "yes" "$(tool_got_arg python "--recursive")"
check "  without directory events, the declared default" "no" \
    "$(tool_got_arg python "--include-directories")"
check "  watching the dropped directory" "yes" "$(tool_got_arg python "$watch_dir")"
check "no watch pattern was passed" "no" "$(tool_got_arg_like python '--patterns=.*')"
check "no ignore pattern was passed" "no" "$(tool_got_arg_like python '--ignore-patterns=.*')"
check "the event list was emptied first" "1" "$(ui_calls omc_table_remove_all_rows)"
check "Start went dead" "disabled" "$(enabled_state "$ID_BTN_START")"
check "Stop came alive" "enabled" "$(enabled_state "$ID_BTN_STOP")"
check "a monitor this window already had is stopped" "yes" \
    "$(tool_got_arg pkill "$(wd_eval 'lib_watchdog.monitor_pattern()')")"

section "start says so when the monitor cannot be launched"
ui_reset
alerts_reset
saved_python="$WATCHDOG_PYTHON"
WATCHDOG_PYTHON="$OMCTEST_WORK/no-such-python"
omc_run watchdog.monitor.start
WATCHDOG_PYTHON="$saved_python"
check_status "start reports failure" 1
check "the user was told" "1" "$(alerts_mention 'Could not start the monitor')"
check "Start came back" "enabled" "$(enabled_state "$ID_BTN_START")"
check "Stop went dead" "disabled" "$(enabled_state "$ID_BTN_STOP")"

section "the checkboxes are read as ActionUI booleans, not as 1 and 0"
# An ActionUI Toggle carries a Bool and exports "true"/"false"; the nib checkbox
# it replaced exported "1"/"0". A handler still comparing against "1" would read
# both boxes as off, so this section fails if the boolean handling regresses.
tools_reset
ui_reset
omc_control_defaults Watchdog
omc_control "$ID_RECURSIVE" "false"
omc_control "$ID_INCLUDE_DIRS" "true"
omc_run watchdog.monitor.start
check "the monitor was launched" "yes" "$(wait_for_tool python)"
check "recursive off drops --recursive" "no" "$(tool_got_arg python "--recursive")"
check "including directories is passed on" "yes" \
    "$(tool_got_arg python "--include-directories")"

section "the filter fields reach the command line"
tools_reset
ui_reset
omc_control_defaults Watchdog
omc_control "$ID_WATCH_PATTERNS" "*.txt;*.rtf"
omc_control "$ID_IGNORE_PATTERNS" "*.tmp"
omc_run watchdog.monitor.start
check "the monitor was launched" "yes" "$(wait_for_tool python)"
check "the watch pattern was passed" "yes" \
    "$(tool_got_arg python "--patterns=*.txt;*.rtf")"
check "the ignore pattern was passed" "yes" \
    "$(tool_got_arg python "--ignore-patterns=*.tmp")"

section "a file name is only ever data"
# The monitor used to be watchmedo, which pasted file names into a shell command:
# a file whose name held a quote could run code. The real watch_folder.py is given
# such names here, and what reaches the table is asserted. args[0] is the folder.
event_rows() { # <event class> <path> [<new path>] -> the rows, time column left out
    wd_eval '"\n".join(row.split("\t", 1)[1] for row in __import__("watch_folder").event_rows(getattr(__import__("watchdog.events").events, args[0])(*args[1:]), "now"))' "$@"
}
nasty_name="$watch_dir/a\"; touch pwned; \$(touch pwned) 'b'.txt"
check "a name with quotes and a command arrives as it is" "$(printf '📄\t❇️\t%s' "$nasty_name")" \
    "$(event_rows FileCreatedEvent "$nasty_name")"
check "a tab in a name cannot add a column" "3" \
    "$(event_rows FileCreatedEvent "$(printf '/w/a\tb')" | /usr/bin/awk -F '\t' '{ print NF }')"
check "a line end in a name cannot add a row" "1" \
    "$(event_rows FileCreatedEvent "$(printf '/w/a\nb')" | /usr/bin/grep -c .)"

section "each event becomes the rows the table shows"
check "a deleted folder" "$(printf '📂\t🗑️\t/w/d')" "$(event_rows DirDeletedEvent /w/d)"
check "a move is two rows" "$(printf '📄\t⬅️\t/w/a\n📄\t➡️\t/w/b')" "$(event_rows FileMovedEvent /w/a /w/b)"
check "changed permissions count as a change" "$(printf '📄\t✏️\t/w/a')" "$(event_rows FileAttribEvent /w/a)"
check "a file that was only opened is not listed" "" "$(event_rows FileOpenedEvent /w/a)"

section "the filter fields match as the window says"
wanted() { # <path> <watch field> <ignore field> -> True|False
    wd_eval '(lambda m: m.is_wanted([args[0]], m.split_patterns(args[1]), m.split_patterns(args[2])))(__import__("watch_folder"))' "$@"
}
check "no pattern takes everything" "True" "$(wanted /w/sub/a.txt "" "")"
check "*.txt matches in a subfolder" "True" "$(wanted /w/sub/a.txt "*.rtf; *.txt" "")"
check "  whatever the case" "True" "$(wanted /w/sub/A.TXT "*.txt" "")"
check "  and nothing else" "False" "$(wanted /w/sub/a.md "*.rtf; *.txt" "")"
check "an ignored pattern wins" "False" "$(wanted /w/sub/a.txt "*.txt" "a.*")"
check "a pattern that names nothing is dropped" "True" "$(wanted /w/a.txt ".;;" ".")"

section "the watchdog module uses the system's own file events"
# With a compiled part made for another Python version, watchdog only warns and
# falls back to a method that keeps every watched file open.
native_observer=InotifyObserver
[ "$(/usr/bin/uname -s)" = "Darwin" ] && native_observer=FSEventsObserver
check "the observer for this system" "$native_observer" \
    "$(wd_eval '__import__("watchdog.observers").observers.Observer.__name__' 2> /dev/null)"

section "the real monitor ends when it cannot go on"
# The recorder stands in for Python in the handlers only: this runs the script.
run_monitor() { # <owner pid> <folder> [<module folder>] -> its exit status, or "timeout"
    PYTHONPYCACHEPREFIX="$OMCTEST_WORK/pycache" PYTHONPATH="${3:-$OMCTEST_APP/Contents/Library/Packages}" \
        "$OMCTEST_PYTHON" "$OMCTEST_APP/Contents/Resources/Scripts/watch_folder.py" \
        --owner "$1" --window "$OMC_ACTIONUI_WINDOW_UUID" --recursive -- "$2" 2> /dev/null &
    local _monitor=$!
    omc_wait_for "! kill -0 $_monitor 2> /dev/null" 20
    if [ $? -ne 0 ]; then kill "$_monitor"; printf 'timeout'; return; fi
    wait "$_monitor"
    printf '%s' "$?"
}
/bin/sleep 0 &
dead_pid=$!
wait "$dead_pid"
alerts_reset
check "the applet that started it is gone" "0" "$(run_monitor "$dead_pid" "$watch_dir")"
check "  which is no reason for an alert" "0" "$(alerts_count)"
gone_dir="$(make_watch_dir Gone)"
( /bin/sleep 2; /bin/rmdir "$gone_dir" ) &
ui_reset
check "the watched folder was deleted" "1" "$(run_monitor "$OMC_APP_PROCESS_ID" "$gone_dir")"
check "  and the user was told" "1" "$(alerts_mention 'deleted or moved')"
check "  and can start again" "enabled" "$(enabled_state "$ID_BTN_START")"
ui_reset
alerts_reset
check "the watchdog module is not installed" "1" "$(run_monitor "$OMC_APP_PROCESS_ID" "$watch_dir" "$OMCTEST_WORK/no-modules")"
check "  and the user was told" "1" "$(alerts_mention 'watchdog module')"
check "  and can start again" "enabled" "$(enabled_state "$ID_BTN_START")"

section "start refuses anything that is not a directory"
tools_reset
not_a_dir="$OMCTEST_WORK/regular-file.txt"
printf 'not a directory\n' > "$not_a_dir"
omc_object "$not_a_dir"
omc_run watchdog.monitor.start
check_status "start reports failure" 1
check "no monitor was launched" "0" "$(tool_calls python)"

section "start refuses to run with no directory at all"
tools_reset
omc_object ""
omc_run watchdog.monitor.start
check_status "start reports failure" 1
check "no monitor was launched" "0" "$(tool_calls python)"

section "the kill pattern finds this window's monitor and no other"
# The applet's own path is in the pattern: unescaped, a copy in a folder called
# "Apps (new)" would match the wrong process or none, and Stop would do nothing.
check "a parenthesis is escaped" '/tmp/Apps \(new\)' \
    "$(wd_eval 'lib_watchdog.ere_escape(args[0])' '/tmp/Apps (new)')"
check "a bracket is escaped" '/tmp/apps\[new\]' \
    "$(wd_eval 'lib_watchdog.ere_escape(args[0])' '/tmp/apps[new]')"
check "a plain name is left alone" '/tmp/Applications' \
    "$(wd_eval 'lib_watchdog.ere_escape(args[0])' '/tmp/Applications')"
# <pattern function> <pid> <window>: does the pattern match that monitor's command line?
pattern_finds() {
    wd_eval '__import__("re").search(getattr(lib_watchdog, args[0])(), " ".join([lib_watchdog.PYTHON3, lib_watchdog.MONITOR_SCRIPT, "--owner", args[1], "--window", args[2], "--recursive", "--", "/w"])) is not None' "$@"
}
check "this window's monitor" "True" "$(pattern_finds monitor_pattern "$OMC_APP_PROCESS_ID" "$OMC_ACTIONUI_WINDOW_UUID")"
check "not another window's" "False" "$(pattern_finds monitor_pattern "$OMC_APP_PROCESS_ID" OTHER)"
check "all of them when quitting" "True" "$(pattern_finds all_monitors_pattern "$OMC_APP_PROCESS_ID" OTHER)"
check "but not another running copy's" "False" "$(pattern_finds all_monitors_pattern "9$OMC_APP_PROCESS_ID" OTHER)"

section "stop kills the monitor for this window and flips the buttons"
tools_reset
ui_reset
omc_object "$watch_dir"
omc_run watchdog.monitor.stop
check_status "stop exits cleanly" 0
check "pkill was asked once" "1" "$(tool_calls pkill)"
check "  restricted to this user" "yes" "$(tool_got_arg pkill "-U")"
check "  matching the full command line" "yes" "$(tool_got_arg pkill "-f")"
check "  with the pattern for this window" "yes" \
    "$(tool_got_arg pkill "$(wd_eval 'lib_watchdog.monitor_pattern()')")"
check "Start came back" "enabled" "$(enabled_state "$ID_BTN_START")"
check "Stop went dead" "disabled" "$(enabled_state "$ID_BTN_STOP")"

section "restart does nothing while no monitor is running"
# pgrep's stand-in answers with nothing, which is how it reports no match.
tools_reset
ui_reset
chains_reset
omc_run watchdog.monitor.restart
check_status "restart exits cleanly" 0
check "it looked for a running monitor" "1" "$(tool_calls pgrep)"
check "nothing was killed" "0" "$(tool_calls pkill)"
check "nothing was started" "0" "$(chain_asked watchdog.monitor.start)"

section "restart stops and re-starts a running monitor"
tools_reset
ui_reset
chains_reset
stage_stdout pgrep "4242"
omc_run watchdog.monitor.restart
check_status "restart exits cleanly" 0
check "the running monitor was killed" "1" "$(tool_calls pkill)"
check "  with the pattern for this window" "yes" \
    "$(tool_got_arg pkill "$(wd_eval 'lib_watchdog.monitor_pattern()')")"
check "and a fresh one was chained" "1" "$(chain_asked watchdog.monitor.start)"

section "closing the window stops the monitor it owned"
tools_reset
ui_reset
omc_run watchdog.monitor.close
check_status "the close handler exits cleanly" 0
check "the monitor was killed" "1" "$(tool_calls pkill)"
check "  with the pattern for this window" "yes" \
    "$(tool_got_arg pkill "$(wd_eval 'lib_watchdog.monitor_pattern()')")"

section "quitting takes every monitor down, whatever it was watching"
tools_reset
omc_run app.will.terminate
check_status "the terminate handler exits cleanly" 0
check "pkill was asked once" "1" "$(tool_calls pkill)"
check "  with the pattern for all this applet's monitors" "yes" \
    "$(tool_got_arg pkill "$(wd_eval 'lib_watchdog.all_monitors_pattern()')")"

section "cumulative: nothing was written to a view the window does not declare"
wd_hygiene_check

omctest_end
