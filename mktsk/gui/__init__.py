"""The desktop interface, over the task logic the CLI uses.

One responsibility per module:

- `window`: the main window, which puts the rest together
- `tasklist`: the task list of a tab, with drag and drop and sorting
- `taskrow`: the columns of a task row and the delegate that paints it
- `actionbar`: the actions under the selected task
- `selection`: the selection look shared by the task rows and the attachment list
- `search`: the title filter and the content search
- `preview`: the notes and attachments of the selected task
- `statefilter`: the funnel button that filters the task list by state
- `panetoggle`: the bar that hides the left pane
- `icons` and `app_icon`: icons drawn in code
- `first_run`, `single_instance`, `tray`, `reminders_*`: startup, the tray and reminders
"""

from . import first_run
from .reminders_scheduler import ReminderScheduler
from .window import MainWindow

__all__ = ["MainWindow", "ReminderScheduler", "first_run"]
