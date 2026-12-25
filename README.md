# Watchdog.app
![Watchdog Icon](Icon/Watchdog-macOS-128x128@2x.png)

Watchdog is an app for monitoring file changes in directories.<br>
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
Requires Command Workshop 6.0 or newer.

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

### History

Watchdog began as a shell-driven applet with an Interface Builder nib window and a
nib menu bar, and was used as a worked example of moving such an applet to
Python. The original
step-by-step walkthrough and the parallel shell scripts are kept, unmaintained,
under [Archive/](Archive/).
