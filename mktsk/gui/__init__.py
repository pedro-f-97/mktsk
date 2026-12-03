"""The desktop interface, over the task logic the CLI uses.

One responsibility per module:

- `window`: the main window, which puts the rest together
- `tasklist`: the task list of a tab, with drag and drop and sorting
- `taskrow`: the columns of a task row and the delegate that paints it
- `actionbar`: the actions under the selected task
- `selection`: the selection look shared by the lists and the tree
- `search`: the title filter and the content search
- `preview`: the notes and attachments of the selected task
- `tree`: the categories; `panetoggle`: the bar that hides the left pane
- `icons` and `app_icon`: icons drawn in code
- `first_run`, `single_instance`, `tray`, `reminders_*`: startup, the tray and reminders
"""

from PySide6.QtWidgets import QApplication, QMessageBox

from mktsk.gui.theme import load_fonts
from mktsk.reminders import reminders_path

from .first_run import ensure_base_folder
from .reminders_scheduler import ReminderScheduler
from .single_instance import acquire_instance_lock
from .tray import TrayController, tray_available
from .window import MainWindow

__all__ = ["MainWindow", "main"]


def main() -> int:
    """Runs the desktop interface."""
    app = QApplication([])
    # the bundled font must be registered before any widget is built, so the
    # metadata columns and the state tag can paint in it from the first frame
    load_fonts()
    base_folder = ensure_base_folder()

    if base_folder is None:
        return 1

    # one running instance at a time; acquire the lock before opening the
    # window, and keep it alive for the whole run
    lock = acquire_instance_lock(base_folder)
    if lock is None:
        QMessageBox.information(
            None,
            "mktsk",
            "mktsk is already running. Look for its icon in the system tray.",
        )
        return 0

    window = MainWindow(base_folder=base_folder)
    window._instance_lock = lock

    window.show()

    if tray_available():
        tray = TrayController(window)
        window.tray_controller = tray
        QApplication.setQuitOnLastWindowClosed(False)
        scheduler = ReminderScheduler(tray, reminders_path())
        window.attach_reminder_scheduler(scheduler)
        scheduler.check()
        scheduler.start()

    return app.exec()
