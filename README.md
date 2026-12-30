# Watchdog.app
![Watchdog Icon](Icon/Watchdog-macOS-128x128@2x.png)

Watchdog is a macOS and Linux app for monitoring file changes in directories.<br>
It is built with Command Workshop (formerly OMC):<br>
https://github.com/abra-code/OMC/<br>

It utilizes "watchdog" python module:<br>
https://pypi.org/project/watchdog/<br>
<br>

![Watchdog Screenshot](Images/Watchdog.png)

### How it is put together

The window is an ActionUI JSON document, `Watchdog.app/Contents/Resources/Base.lproj/Watchdog.json`,
and every command handler is a Python script under `Watchdog.app/Contents/Resources/Scripts/`.
The commands themselves are declared in `Watchdog.app/Contents/Resources/Command.json`.
Requires Command Workshop 6.0.1 or newer.

`watch_folder.py` is the monitor: a process of its own, one for each window, that
watches the folder with the `watchdog` module and adds a row to the window's table
for each event. A filter pattern such as `*.txt` matches at any depth.

The `watchdog` module is installed in `Watchdog.app/Contents/Library/Packages` by
`update_watchdog_module.sh`. On macOS a part of it is compiled for one minor version
of Python, so run the script again after the embedded Python moves to a new one:
without that part, watchdog falls back to a method that keeps every watched file
open.

The eye button opens a second ActionUI document, `Base.lproj/Preview.json`, holding
one `QuickLook` element. That element comes from the `ActionUIQuickLook` add-on,
which `Command.framework` links and registers at launch, so the preview is a
window of this app rather than a `qlmanage` process. A chain request carries no
payload, so the selected path travels from the event window to the preview
window's init handler on a named pasteboard, keyed by the event window's uuid -
which the engine hands the new window's subcommands as `$OMC_PARENT_DIALOG_GUID`.

### Services

The Services menu has "Monitor with Watchdog" for folders. On Linux it is in the file
manager's context menu, when the Command Engine's package for that file manager is
installed and Watchdog is on the desktop's app list.

### Linux

The same bundle source builds on Linux with AppletBuilder for Linux. An applet
built on one system does not run on the other: copy the folder and build it there.
The `watchdog` module copied from a Mac works on Linux as it is.

What differs: the eye button opens the file in its default application, as there is
no QuickLook, and folder watches count against the user's `inotify` limit
(`/proc/sys/fs/inotify/max_user_watches`), one for each subfolder. When a folder has
more subfolders than that, Watchdog says so and does not start.

### Menu bar

The applet ships no nib of its own. `Info.plist` names no `NSMainNibFile`, so the
engine installs the standard macOS menu bar programmatically. There is no
`MainMenu.json` either: Watchdog adds nothing to that bar and needs no overrides.

`watchdog.export.events` reads the event table over the ActionUI remote
bridge (`import omc`), which is the only way a handler can ask the window what it
currently holds. Every other handler reads the values the engine exports when it
dispatches the command.

### Tests

```
appletbuilder test Watchdog.app
```

`Tests/` sits next to the bundle and runs the real handlers against a simulated
engine environment. `appletbuilder itest Watchdog.app` runs the applet itself through
the real engine. See `omctest_guide.md` and `omcitest_guide.md` in the Command
Workshop documentation.

### Making a macOS release

```
Distribution/make-mac-release.sh          # both architectures
Distribution/make-mac-release.sh --help   # all options
```

The script builds `<version>/arm64/Watchdog.app` and `<version>/x86_64/Watchdog.app` in
`../../Development-Distributions/WatchdogApp-Distributions`, signed with the Developer ID
in the keychain and tested, ready to notarize. The development bundle is not changed.
The engine and Python come from AppletBuilder, and the `watchdog` module from PyPI, at
the version `update_watchdog_module.sh` names. It stops when something the release is
made from is not committed.

`Watchdog.thinning-plan.json` lists the Python modules a release leaves out. Write it
again and commit it when Watchdog imports something new, when the `watchdog` module
changes, or when AppletBuilder has a new Python version, such as 3.16. The release
script stops when the plan is for another version, or removes something Watchdog needs:

```
appletbuilder build Watchdog.app --update-python
./update_watchdog_module.sh
appletbuilder thin-python plan Watchdog.app
```

### History

Watchdog began as a shell-driven applet with an Interface Builder nib window and a
nib menu bar, and was used as a worked example of moving such an applet to
Python. The original
step-by-step walkthrough and the parallel shell scripts are kept, unmaintained,
under [Archive/](Archive/).
