"""The reminders of a task: the list, adding one, and the popup that holds it.

The scheduler carries every store operation, so this module only asks it for
the reminders, adds to it and removes from it, and leaves the task logic and
the file itself where they are.
"""

from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path
from typing import cast

from PySide6.QtCore import QDate, QDateTime, QEvent, Qt, QTime, Signal
from PySide6.QtGui import QBrush, QPalette
from PySide6.QtWidgets import (
    QDateTimeEdit,
    QDialog,
    QDialogButtonBox,
    QHeaderView,
    QLineEdit,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .reminders_scheduler import ReminderScheduler

_WHEN_FORMAT = "%d/%m/%Y %H:%M"
_WHEN_COLUMN = 0
_MESSAGE_COLUMN = 1
_TASK_COLUMN = 2
_WHEN_WIDTH = 130
_DELETE_WIDTH = 24
_DELETE_TEXT = "×"
_DELETE_TOOLTIP = "Delete"
_REMINDER_ROLE = Qt.ItemDataRole.UserRole + 1
_TASK_NAME_ROLE = Qt.ItemDataRole.UserRole + 2
_DIM_ROLE = Qt.ItemDataRole.UserRole + 3


def _next_whole_hour() -> datetime:
    """The first whole hour after now, which the dialog opens with."""
    now = datetime.now()  # noqa: DTZ005
    return now.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)


class RemindersList(QTreeWidget):
    """The reminders of one task, or every reminder, sorted by due.

    The last column carries a `×` that removes the reminder of its row and
    nothing else, so a click anywhere else in a row reports the task it
    belongs to. The list follows `scheduler.changed`, so a reminder added or
    removed anywhere shows up without another call. A resolver that answers
    `None` for the task of a row dims that row and keeps it from reporting a
    click, because there is no task left to select.

    Args:
        scheduler: the scheduler the reminders are read from and removed
            through.
        task: the task folder name to filter by, or None for every reminder.
        parent: the widget the list belongs to.
        resolver: maps a task folder name to the task it still reaches, or
            None when the task is gone; without one every row reports a
            click and none is dimmed.

    Attributes:
        task_clicked: emitted with the task folder name of the row clicked
            outside its delete cell, unless the task cannot be resolved.
    """

    task_clicked = Signal(str)

    def __init__(
        self,
        scheduler: ReminderScheduler,
        task: str | None = None,
        parent: QWidget | None = None,
        resolver: Callable[[str], Path | None] | None = None,
    ) -> None:
        super().__init__(parent)
        self.scheduler = scheduler
        self.task = task
        self.resolver = resolver
        self.setRootIsDecorated(False)
        self.setUniformRowHeights(True)

        headings = ["When", "Message"]
        if task is None:
            headings.append("Task")
        headings.append("")
        self.setColumnCount(len(headings))
        self.setHeaderLabels(headings)

        header = self.header()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(_MESSAGE_COLUMN, QHeaderView.ResizeMode.Stretch)
        self.setColumnWidth(_WHEN_COLUMN, _WHEN_WIDTH)
        self.setColumnWidth(self.columnCount() - 1, _DELETE_WIDTH)

        scheduler.changed.connect(self.refresh)
        self.itemClicked.connect(self._clicked)
        self.refresh()

    def changeEvent(self, event: QEvent) -> None:
        """Recolours the dimmed rows when the palette changes."""
        super().changeEvent(event)
        if event.type() == QEvent.Type.PaletteChange:
            self._refresh_dimmed_rows()

    def _refresh_dimmed_rows(self) -> None:
        """Re-applies the placeholder colour to the rows that use it."""
        dim = QBrush(self.palette().color(QPalette.ColorRole.PlaceholderText))
        for index in range(self.topLevelItemCount()):
            row = self.topLevelItem(index)
            if row is not None and row.data(_WHEN_COLUMN, _DIM_ROLE):
                for column in range(self.columnCount()):
                    row.setForeground(column, dim)

    def refresh(self) -> None:
        """Rebuilds the rows from the scheduler, sorted by due."""
        reminders = (
            self.scheduler.reminders()
            if self.task is None
            else self.scheduler.for_task(self.task)
        )
        self.clear()
        for reminder in sorted(reminders, key=lambda reminder: reminder.due):
            self._add_row(reminder)

    def _add_row(self, reminder) -> None:
        """Adds the row of one reminder, with its delete cell last.

        Args:
            reminder: the reminder to show.
        """
        row = QTreeWidgetItem(self)
        row.setText(_WHEN_COLUMN, reminder.due.strftime(_WHEN_FORMAT))
        # a reminder without a message still says what it is about
        row.setText(_MESSAGE_COLUMN, reminder.message or reminder.title)
        if self.task is None:
            row.setText(_TASK_COLUMN, reminder.title)

        delete = self.columnCount() - 1
        row.setText(delete, _DELETE_TEXT)
        row.setToolTip(delete, _DELETE_TOOLTIP)
        row.setData(_WHEN_COLUMN, _REMINDER_ROLE, reminder.id)
        row.setData(_WHEN_COLUMN, _TASK_NAME_ROLE, reminder.task)

        # a reminder whose task is gone says so by fading, the way the category
        # of a search result does, and no click on it reaches a task
        if self.resolver is not None and self.resolver(reminder.task) is None:
            dim = self.palette().color(QPalette.ColorRole.PlaceholderText)
            row.setData(_WHEN_COLUMN, _DIM_ROLE, True)
            for column in range(self.columnCount()):
                row.setForeground(column, QBrush(dim))

    def _clicked(self, row: QTreeWidgetItem, column: int) -> None:
        """Removes the reminder of the delete cell, or reports the task clicked.

        Args:
            row: the row that was clicked.
            column: the column the click landed in.
        """
        if column == self.columnCount() - 1:
            self.scheduler.remove(row.data(_WHEN_COLUMN, _REMINDER_ROLE))
            return

        task = row.data(_WHEN_COLUMN, _TASK_NAME_ROLE)
        if self.resolver is not None and self.resolver(task) is None:
            return
        self.task_clicked.emit(task)


class AddReminderDialog(QDialog):
    """Asks when a reminder is due and what it says.

    The due time opens at the next whole hour, and `OK` stands enabled only
    while the chosen minute is still ahead, because a past reminder would fire
    at once and remind no one.

    Args:
        task_title: the readable title of the task, used in the dialog title.
        parent: the widget the dialog is shown over.
    """

    def __init__(self, task_title: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Add reminder - {task_title}")
        self.task_title = task_title

        self.date_edit = QDateTimeEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("dd/MM/yyyy HH:mm")
        next_hour = _next_whole_hour()
        # the value is built from its parts rather than from a Python datetime,
        # because a patched `datetime` module no longer converts that way
        self.date_edit.setDateTime(
            QDateTime(
                QDate(next_hour.year, next_hour.month, next_hour.day),
                QTime(next_hour.hour, next_hour.minute),
            )
        )
        self.message_input = QLineEdit()
        self.message_input.setPlaceholderText("Message (optional)")

        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
        )
        self.ok_button = self.buttons.button(QDialogButtonBox.StandardButton.Ok)

        layout = QVBoxLayout(self)
        layout.addWidget(self.date_edit)
        layout.addWidget(self.message_input)
        layout.addWidget(self.buttons)

        self.date_edit.dateTimeChanged.connect(self._update_ok)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        self._update_ok()

    def _update_ok(self) -> None:
        """Enables OK while the chosen minute is in the future."""
        self.ok_button.setEnabled(self.due() > datetime.now())  # noqa: DTZ005

    def due(self) -> datetime:
        """The chosen due time, naive and to the minute."""
        chosen = cast(datetime, self.date_edit.dateTime().toPython())
        return chosen.replace(tzinfo=None, second=0, microsecond=0)

    def message(self) -> str:
        """The message typed, stripped of the surrounding whitespace."""
        return self.message_input.text().strip()


class RemindersDialog(QDialog):
    """The reminders of one task, or of every task, in a popup window.

    With a `task` it is a modal popup for that task; with `task` set to None it
    is a modeless window listing every reminder ("all reminders" mode), with a
    `Task` column and a resolver that turns a reminder's task into the task it
    still reaches so rows can be clicked and gone tasks dimmed.

    Args:
        scheduler: the scheduler the reminders are read from and removed
            through.
        task: the task folder name whose reminders are listed, or None for
            every reminder.
        task_title: the readable title of the task, used in the dialog title.
        parent: the widget the dialog is shown over.
        resolver: maps a task folder name to the task it still reaches, or
            None when no dimming or task selection is needed.
    """

    def __init__(
        self,
        scheduler: ReminderScheduler,
        task: str | None = None,
        task_title: str = "",
        parent: QWidget | None = None,
        resolver: Callable[[str], Path | None] | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(
            f"Reminders - {task_title}" if task_title else "Reminders"
        )
        self.setModal(task is not None)

        self.reminders_list = RemindersList(scheduler, task, self, resolver=resolver)
        self.close_button = QPushButton("Close")

        layout = QVBoxLayout(self)
        layout.addWidget(self.reminders_list)
        layout.addWidget(self.close_button)

        self.close_button.clicked.connect(self.accept)
