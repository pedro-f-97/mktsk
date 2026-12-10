"""The Reminders entry of the Settings menu opens the all-reminders window."""

import datetime

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QPalette

from mktsk.gui.reminders_scheduler import ReminderScheduler
from tests.gui_helpers import find_task


class _Tray:
    """A tray that never notifies, enough to attach a scheduler."""

    def notify(self, title, message):
        pass


def _scheduler(tmp_path):
    return ReminderScheduler(_Tray(), tmp_path / "reminders.json")


def _at(hour, minute=0, second=0):
    return datetime.datetime(2026, 10, 27, hour, minute, second)  # noqa: DTZ001


def _due(hour, minute=0, day=27):
    return datetime.datetime(2026, 10, day, hour, minute)  # noqa: DTZ001


def _click_cell(qtbot, widget, row, column):
    item = widget.topLevelItem(row)
    rect = widget.visualItemRect(item)
    x = widget.columnViewportPosition(column) + widget.columnWidth(column) // 2
    qtbot.mouseClick(
        widget.viewport(), Qt.MouseButton.LeftButton, pos=QPoint(x, rect.center().y())
    )


def _attach(window, tmp_path):
    scheduler = _scheduler(tmp_path)
    window.attach_reminder_scheduler(scheduler)
    return scheduler


def test_settings_menu_has_reminders_after_directory_before_theme(window):
    texts = [action.text() for action in window.title_bar.settings_menu.actions()]

    assert texts == ["Directory", "Reminders...", "Keyboard shortcuts...", "Theme"]


def test_directory_submenu_has_no_up_one_level(window):
    texts = [action.text() for action in window.title_bar.directory_menu.actions()]

    assert texts == ["Base folder...", "New category..."]


def test_directory_header_has_no_bell(window):
    assert not hasattr(window.directory_tree, "bell_button")


def test_left_panel_has_no_reminders_page(window):
    assert not hasattr(window, "directory_stack")
    assert window.directory_tree.headerItem().text(0) == "Directory"


def test_reminders_action_shows_all_reminders(window, tmp_path, make_task, qtbot):
    make_task(tmp_path, "261027", "Alpha")
    window.navigate_to(tmp_path)
    window.refresh()
    _attach(window, tmp_path)

    scheduler = window.reminder_scheduler
    scheduler.add(_due(9), "first", "261027 - Alpha", "Alpha")
    scheduler.add(_due(10), "second", "261027 - Gone", "Gone")

    window.title_bar.reminders_action.trigger()

    widget = window.reminders_window
    assert widget is not None
    assert widget.windowTitle() == "Reminders"
    assert widget.reminders_list.topLevelItemCount() == 2
    assert [_top_level_item(widget.reminders_list, row).text(1) for row in range(2)] == [
        "first",
        "second",
    ]

    # the reminder whose task can no longer be reached is dimmed, as before
    dim = QColor(widget.reminders_list.palette().color(QPalette.ColorRole.PlaceholderText))
    row = _top_level_item(widget.reminders_list, 1)
    assert row.foreground(1).color() == dim


def test_second_trigger_shows_one_window(window, tmp_path, qtbot):
    _attach(window, tmp_path)
    window.reminder_scheduler.add(_due(9), "first", "261027 - Alpha", "Alpha")

    window.title_bar.reminders_action.trigger()
    first = window.reminders_window

    window.title_bar.reminders_action.trigger()
    second = window.reminders_window

    assert first is second


def test_reminders_action_without_scheduler_opens_nothing(window):
    """No scheduler attached: opening reminders is a defensive no-op."""
    window.title_bar.reminders_action.trigger()

    assert window.reminders_window is None


def test_selecting_an_unknown_reminder_task_selects_nothing(
    window, tmp_path, make_task
):
    make_task(tmp_path, "261027", "Alpha")
    window.navigate_to(tmp_path)
    window.refresh()
    _attach(window, tmp_path)

    before = window.target_label.text()

    window._select_reminder_task("261027 - Beta")

    assert window.target_label.text() == before


def test_clicking_reminder_selects_its_task(window, tmp_path, make_task, qtbot):
    make_task(tmp_path, "261027", "Alpha")
    window.navigate_to(tmp_path)
    window.refresh()
    _attach(window, tmp_path)

    window.reminder_scheduler.add(_due(9), "note", "261027 - Alpha", "Alpha")
    before = window.target_label.text()

    window.title_bar.reminders_action.trigger()
    _click_cell(qtbot, window.reminders_window.reminders_list, 0, 1)

    found = find_task(window, tmp_path / "261027 - Alpha" / "Alpha.md")
    assert found is not None
    assert window.target_label.text() == before


def test_deleting_reminder_removes_it(window, tmp_path, make_task, qtbot):
    make_task(tmp_path, "261027", "Alpha")
    window.navigate_to(tmp_path)
    window.refresh()
    _attach(window, tmp_path)

    window.reminder_scheduler.add(_due(9), "first", "261027 - Alpha", "Alpha")

    window.title_bar.reminders_action.trigger()
    widget = window.reminders_window.reminders_list

    widget.itemClicked.emit(widget.topLevelItem(0), widget.columnCount() - 1)

    assert window.reminder_scheduler.reminders() == []
    assert widget.topLevelItemCount() == 0


def test_window_shows_reminder_added_while_open(window, tmp_path, make_task, qtbot):
    make_task(tmp_path, "261027", "Alpha")
    window.navigate_to(tmp_path)
    window.refresh()
    _attach(window, tmp_path)

    window.reminder_scheduler.add(_due(9), "first", "261027 - Alpha", "Alpha")

    window.title_bar.reminders_action.trigger()
    widget = window.reminders_window.reminders_list
    assert widget.topLevelItemCount() == 1

    window.reminder_scheduler.add(_due(10), "second", "261027 - Alpha", "Alpha")

    assert widget.topLevelItemCount() == 2


def _top_level_item(widget, row):
    item = widget.topLevelItem(row)
    assert item is not None
    return item
