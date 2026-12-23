import datetime
from pathlib import Path
from unittest.mock import patch

import pytest
from freezegun import freeze_time
from PySide6.QtCore import QRect, QSettings, Qt
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QApplication, QListWidgetItem

from mktsk import listing
from mktsk.gui import MainWindow
from mktsk.gui.reminders_scheduler import ReminderScheduler
from mktsk.gui.selection import SELECTION_INDICATOR_GAP
from mktsk.gui.shortcuts import ShortcutRegistry
from mktsk.gui.tasklist import TaskListing
from mktsk.gui.taskrow import COUNT_ROLE, ENTRY_ROLE
from mktsk.tasks import close_task
from tests.gui_helpers import (
    action_bar,
    find_task,
    painted_texts,
    row_texts,
    select_tab,
    select_task,
    tab_labels,
    task_listing,
)


def test_action_bar_stays_hidden_without_a_selection(window, tmp_path, make_task):
    make_task(tmp_path, "260918", "Foo")
    window.navigate_to(tmp_path)

    assert task_listing(window).action_bar.isVisible() is False


def test_action_bar_follows_the_selected_task(window, tmp_path, make_task):
    file = make_task(tmp_path, "260918", "Foo")
    window.navigate_to(tmp_path)

    bar = action_bar(window, file)

    assert bar.isVisible() is True
    assert len(bar.buttons()) == 5


def test_action_bar_sits_over_the_selected_row(window, tmp_path, make_task):
    file = make_task(tmp_path, "260918", "Foo")
    window.navigate_to(tmp_path)

    listing = select_task(window, file)
    row = listing.visualItemRect(listing.currentItem())

    band_top = row.top() + listing.delegate.min_height
    assert listing.action_bar.geometry() == QRect(
        row.left() + SELECTION_INDICATOR_GAP,
        band_top,
        listing.inset,
        row.height() - listing.delegate.min_height,
    )


def test_action_bar_shows_icons_and_not_labels(window, tmp_path, make_task):
    file = make_task(tmp_path, "260918", "Foo")
    window.navigate_to(tmp_path)

    bar = action_bar(window, file)

    assert bar.buttons() == (
        bar.open_button,
        bar.resume_button,
        bar.rename_button,
        bar.state_button,
        bar.close_button,
    )
    for button in bar.buttons():
        assert button.text() == ""
        assert button.icon().isNull() is False


def test_action_bar_tooltips_name_the_actions(window, tmp_path, make_task):
    file = make_task(tmp_path, "260918", "Foo")
    window.navigate_to(tmp_path)

    bar = action_bar(window, file)

    assert [button.toolTip() for button in bar.buttons()] == [
        "Open the task folder",
        "Add a note for today",
        "Rename this task",
        "Change the state of this task",
        "Close this task",
    ]


def test_action_bar_is_left_aligned(window, tmp_path, make_task):
    file = make_task(tmp_path, "260918", "Foo")
    window.navigate_to(tmp_path)

    listing = select_task(window, file)
    bar = listing.action_bar
    row = listing.visualItemRect(listing.currentItem())
    lefts = [button.geometry().left() for button in bar.buttons()]

    assert lefts == sorted(lefts)
    assert bar.geometry().left() == row.left() + SELECTION_INDICATOR_GAP
    assert bar.width() < row.width() / 2
    assert bar.buttons()[-1].geometry().right() <= bar.width()


def test_only_the_selected_row_gets_room_for_the_buttons(window, tmp_path, make_task):
    make_task(tmp_path, "260918", "Foo")
    make_task(tmp_path, "260917", "Bar")
    window.navigate_to(tmp_path)
    listing = task_listing(window)

    listing.setCurrentItem(listing.item(0))

    assert listing.delegate.inset_row == 0
    assert listing.itemDelegate() is listing.delegate


def test_the_room_for_the_buttons_goes_away_with_the_selection(
    window, tmp_path, make_task
):
    make_task(tmp_path, "260918", "Foo")
    window.navigate_to(tmp_path)
    listing = select_task(window, tmp_path / "260918 - Foo" / "Foo.md")

    listing.setCurrentItem(None)

    assert listing.delegate.inset_row == -1


def test_action_bar_hides_again_when_the_selection_goes(window, tmp_path, make_task):
    file = make_task(tmp_path, "260918", "Foo")
    window.navigate_to(tmp_path)
    listing = select_task(window, file)

    listing.setCurrentItem(None)

    assert listing.action_bar.isVisible() is False


def test_action_bar_never_appears_over_a_heading(window, tmp_path, make_task):
    make_task(tmp_path, "260918", "Foo")
    make_task(tmp_path / "Veritas", "260925", "Bar")
    window.navigate_to(tmp_path)
    listing = task_listing(window)
    heading = listing.item(0)

    assert heading.flags() == Qt.ItemFlag.NoItemFlags
    assert listing.selected_entry() is None

    # Qt lets a heading become the current item, and it still gets no bar
    listing.setCurrentItem(heading)

    assert listing.selected_entry() is None
    assert listing.action_bar.isVisible() is False


def test_buttons_do_nothing_without_a_selection(
    window, tmp_path, fake_open, make_task
):
    file = make_task(tmp_path, "260918", "Foo")
    window.navigate_to(tmp_path)
    listing = select_task(window, file)

    listing.setCurrentItem(None)
    for button in listing.action_bar.findChildren(type(listing.action_bar.open_button)):
        button.click()

    assert fake_open == []


def test_open_button_reveals_the_task_folder(window, tmp_path, fake_open, make_task):
    file = make_task(tmp_path, "260918", "Foo")
    window.navigate_to(tmp_path)

    action_bar(window, file).open_button.click()

    assert fake_open == [file.parent]


def test_open_button_reveals_a_task_from_a_category_tab(
    window, tmp_path, fake_open, make_task
):
    file = make_task(tmp_path / "Veritas", "260925", "FSociety")
    window.navigate_to(tmp_path)

    action_bar(window, file).open_button.click()

    assert fake_open == [file.parent]


def test_revealing_the_folder_leaves_the_task_untouched(
    window, tmp_path, fake_open, make_task
):
    file = make_task(tmp_path / "Veritas", "260918", "FSociety")
    file.write_text("# 18/09/2026\n\n", encoding="utf-8")
    window.navigate_to(tmp_path)

    action_bar(window, file).open_button.click()

    assert fake_open == [file.parent]
    assert file.read_text(encoding="utf-8") == "# 18/09/2026\n\n"


def test_double_click_on_a_task_does_nothing(qtbot, window, tmp_path, fake_open, make_task):
    file = make_task(tmp_path, "260918", "Foo")
    window.navigate_to(tmp_path)

    task_listing(window).itemDoubleClicked.emit(find_task(window, file))

    assert fake_open == []


@freeze_time("2026-09-30")
def test_resume_button_adds_today_and_opens(window, tmp_path, fake_open, make_task):
    file = make_task(tmp_path / "Veritas", "260918", "FSociety")
    file.write_text("# 18/09/2026\n\nnotes\n", encoding="utf-8")
    window.navigate_to(tmp_path)

    action_bar(window, file).resume_button.click()

    assert file.read_text(encoding="utf-8") == (
        "# 18/09/2026\n\nnotes\n\n# 30/09/2026\n\n\n"
        '[mktsk:2026-09-30T00:00]: # "in-progress"\n'
    )
    assert fake_open == [file]


@freeze_time("2026-09-30")
def test_resume_button_resumes_a_task_outside_the_current_directory(
    window, tmp_path, fake_open, make_task
):
    file = make_task(tmp_path / "Veritas", "260918", "FSociety")
    window.navigate_to(tmp_path)
    listing = task_listing(window)

    listing.setCurrentItem(find_task(window, file))
    listing.action_bar.resume_button.click()

    assert "# 30/09/2026" in file.read_text(encoding="utf-8")
    assert fake_open == [file]


def test_resume_button_reports_a_missing_file(
    window, tmp_path, monkeypatch, fake_messages, make_task
):
    file = make_task(tmp_path, "260918", "Foo")
    window.navigate_to(tmp_path)

    def raise_error(folder, title):
        raise OSError("boom")

    monkeypatch.setattr("mktsk.tasks.resume_task", raise_error)
    action_bar(window, file).resume_button.click()

    assert fake_messages["critical"] == ["boom"]


def test_resume_button_skips_the_success_steps_on_error(
    window, tmp_path, monkeypatch, fake_messages, make_task
):
    file = make_task(tmp_path, "260918", "Foo")
    window.navigate_to(tmp_path)
    calls = []
    monkeypatch.setattr(window, "refresh", lambda: calls.append("refresh"))
    monkeypatch.setattr(window, "_reveal_task", calls.append)
    monkeypatch.setattr(window, "open_with_default_app", calls.append)

    def raise_error(folder, title):
        raise OSError("boom")

    monkeypatch.setattr("mktsk.tasks.resume_task", raise_error)
    action_bar(window, file).resume_button.click()

    assert fake_messages["critical"] == ["boom"]
    assert calls == []


def test_rename_button_keeps_the_date_and_updates_the_list(
    window, tmp_path, make_task, monkeypatch
):
    file = make_task(tmp_path, "260918", "FSociety")
    window.navigate_to(tmp_path)
    monkeypatch.setattr(
        "mktsk.gui.window.QInputDialog.getText", lambda *args: ("F Society Everbind", True)
    )

    action_bar(window, file).rename_button.click()

    renamed = tmp_path / "260918 - FSocietyEverbind" / "FSocietyEverbind.md"
    # the names move and the content is left as it was
    assert renamed.read_text(encoding="utf-8") == "# 18/09/2026\n\n"
    assert tab_labels(window) == [tmp_path.name, "18/09/2026  F Society Everbind"]


def test_rename_button_keeps_the_active_tab(
    window, tmp_path, make_task, monkeypatch
):
    file = make_task(tmp_path / "Veritas", "260918", "FSociety")
    window.navigate_to(tmp_path)
    monkeypatch.setattr(
        "mktsk.gui.window.QInputDialog.getText", lambda *args: ("F Society Everbind", True)
    )

    action_bar(window, file).rename_button.click()

    assert window.tabs.tabText(window.tabs.currentIndex()) == "Active"


def test_cancelling_the_rename_changes_nothing(
    window, tmp_path, make_task, monkeypatch
):
    file = make_task(tmp_path, "260918", "FSociety")
    window.navigate_to(tmp_path)
    monkeypatch.setattr("mktsk.gui.window.QInputDialog.getText", lambda *args: ("", False))

    action_bar(window, file).rename_button.click()

    assert file.is_file()
    assert tab_labels(window) == [tmp_path.name, "18/09/2026  F Society"]


def test_blank_rename_changes_nothing(window, tmp_path, make_task, monkeypatch):
    file = make_task(tmp_path, "260918", "FSociety")
    window.navigate_to(tmp_path)
    monkeypatch.setattr("mktsk.gui.window.QInputDialog.getText", lambda *args: ("  ", True))

    action_bar(window, file).rename_button.click()

    assert file.is_file()
    assert tab_labels(window) == [tmp_path.name, "18/09/2026  F Society"]


def test_rename_button_reports_a_collision(
    window, tmp_path, fake_messages, make_task, monkeypatch
):
    make_task(tmp_path, "260917", "FSocietyEverbind")
    file = make_task(tmp_path, "260918", "FSociety")
    window.navigate_to(tmp_path)
    monkeypatch.setattr(
        "mktsk.gui.window.QInputDialog.getText", lambda *args: ("F Society Everbind", True)
    )

    action_bar(window, file).rename_button.click()

    assert fake_messages["critical"] == ["'FSocietyEverbind' is already a task here"]
    assert file.is_file()


def test_rename_button_skips_the_success_steps_on_error(
    window, tmp_path, fake_messages, make_task, monkeypatch
):
    file = make_task(tmp_path, "260918", "FSociety")
    window.navigate_to(tmp_path)
    calls = []
    monkeypatch.setattr(window, "refresh", lambda: calls.append("refresh"))
    monkeypatch.setattr(
        "mktsk.gui.window.QInputDialog.getText",
        lambda *args: ("F Society Everbind", True),
    )

    def raise_error(folder, title, raw_title):
        raise OSError("boom")

    monkeypatch.setattr("mktsk.tasks.rename_task", raise_error)
    action_bar(window, file).rename_button.click()

    assert fake_messages["critical"] == ["boom"]
    assert calls == []


def test_an_unexpected_error_propagates_without_a_dialog(
    window, tmp_path, monkeypatch, fake_messages, make_task
):
    foo = make_task(tmp_path, "260918", "Foo")
    category = tmp_path / "Work"
    category.mkdir()
    window.navigate_to(tmp_path)

    def raise_error(folder, destination):
        raise RuntimeError("boom")

    monkeypatch.setattr("mktsk.tasks.move_task", raise_error)

    with pytest.raises(RuntimeError, match="boom"):
        window.move_task(foo.parent, category)

    assert fake_messages["critical"] == []
    assert fake_messages["warning"] == []


def test_an_error_in_a_success_step_is_not_turned_into_a_dialog(
    window, tmp_path, monkeypatch, fake_messages, make_task
):
    foo = make_task(tmp_path, "260918", "Foo")
    category = tmp_path / "Work"
    category.mkdir()
    window.navigate_to(tmp_path)

    def fake_move(folder, destination):
        return folder

    def fail_refresh():
        raise OSError("refresh failed")

    monkeypatch.setattr("mktsk.tasks.move_task", fake_move)
    monkeypatch.setattr(window, "refresh", fail_refresh)

    with pytest.raises(OSError, match="refresh failed"):
        window.move_task(foo.parent, category)

    assert fake_messages["critical"] == []
    assert fake_messages["warning"] == []


# The archive button stands last in the action bar of a selected row.


class _FakeTray:
    """Records nothing: the tests never reach a notification."""

    def notify(self, title, message):
        pass


def _scheduler(tmp_path):
    return ReminderScheduler(_FakeTray(), tmp_path / "reminders.json")


def _bar_buttons(bar):
    """The widgets of the bar, in the order the layout lays them out."""
    layout = bar.layout()
    return [
        widget
        for index in range(layout.count())
        if (item := layout.itemAt(index)) is not None
        and (widget := item.widget()) is not None
    ]


def test_the_archive_button_is_last_with_a_scheduler(window, tmp_path, make_task):
    file = make_task(tmp_path, "261027", "Teste")
    window.navigate_to(tmp_path)
    window.reminder_scheduler = _scheduler(tmp_path)

    bar = action_bar(window, file)

    ordered = tuple(_bar_buttons(bar))
    assert ordered == (
        bar.open_button,
        bar.resume_button,
        bar.rename_button,
        bar.state_button,
        bar.reminders_button,
        bar.close_button,
    )
    positions = [button.geometry().x() for button in ordered]
    assert positions == sorted(positions)
    assert ordered[-1] is bar.close_button
    assert bar.close_button.geometry().x() == max(positions)


def test_the_archive_button_is_last_without_a_scheduler(window, tmp_path, make_task):
    file = make_task(tmp_path, "261027", "Teste")
    window.navigate_to(tmp_path)

    bar = action_bar(window, file)

    assert [button.isVisible() for button in bar.reminder_buttons()] == [False]
    ordered = tuple(
        button for button in _bar_buttons(bar) if button.isVisible()
    )
    assert ordered == (
        bar.open_button,
        bar.resume_button,
        bar.rename_button,
        bar.state_button,
        bar.close_button,
    )
    positions = [button.geometry().x() for button in ordered]
    assert positions == sorted(positions)
    assert ordered[-1] is bar.close_button


def test_the_other_buttons_keep_their_order(window, tmp_path, make_task):
    file = make_task(tmp_path, "261027", "Teste")
    window.navigate_to(tmp_path)
    window.reminder_scheduler = _scheduler(tmp_path)

    bar = action_bar(window, file)

    positions = {
        button: button.geometry().x()
        for button in (
            bar.open_button,
            bar.resume_button,
            bar.rename_button,
            bar.state_button,
            bar.reminders_button,
        )
    }
    assert positions[bar.open_button] < positions[bar.resume_button]
    assert positions[bar.resume_button] < positions[bar.rename_button]
    assert positions[bar.rename_button] < positions[bar.state_button]
    assert positions[bar.state_button] < positions[bar.reminders_button]


def test_the_closed_tab_still_offers_only_reopen(window, tmp_path, make_task):
    file = make_task(tmp_path, "260918", "Foo")
    close_task(file.parent, "Foo")
    window.navigate_to(tmp_path)
    select_tab(window, "Closed")

    bar = action_bar(window, tmp_path / "260918 - Foo.zip", "Closed")

    visible = [
        button
        for button in (
            bar.open_button,
            bar.resume_button,
            bar.rename_button,
            bar.state_button,
            bar.close_button,
            bar.reminders_button,
        )
        if button.isVisible()
    ]
    assert visible == [bar.resume_button]


# The auxiliary row that opens below the selected task.


def _cells(monkeypatch, rows, item):
    """Where every cell of a row was painted, in the order they are drawn."""
    painted = painted_texts(monkeypatch, rows)
    row = QRect(rows.visualItemRect(item))
    return [
        (rect.left(), rect.top(), rect.height(), text)
        for rect, _flags, text, _font in row_texts(painted, row)
    ]


def _listing_of(qtbot, count):
    """A listing short enough to scroll, holding plain task rows."""
    rows = TaskListing()
    qtbot.addWidget(rows)
    rows.resize(400, 60)
    rows.show()
    entry = listing.TaskEntry(
        date=datetime.date(2026, 9, 1),
        title="Task",
        file=Path("260901 - Task"),
        last_activity=datetime.date(2026, 9, 1),
        interventions=1,
        state="open",
    )
    for index in range(count):
        item = QListWidgetItem(f"18/09/2026  Task {index}")
        item.setData(ENTRY_ROLE, entry)
        item.setData(COUNT_ROLE, "1")
        rows.addItem(item)
    QApplication.processEvents()
    return rows


def test_selecting_a_task_paints_its_cells_where_they_were(
    monkeypatch, window, tmp_path, make_task
):
    file = make_task(tmp_path, "260918", "Foo")
    window.navigate_to(tmp_path)
    rows = task_listing(window)
    item = find_task(window, file)
    plain = _cells(monkeypatch, rows, item)

    rows.setCurrentItem(item)
    selected = _cells(monkeypatch, rows, item)

    assert len(plain) == 6
    assert selected == plain


def test_an_auxiliary_row_opens_below_the_selected_task(window, tmp_path, make_task):
    file = make_task(tmp_path, "260918", "Foo")
    window.navigate_to(tmp_path)
    rows = task_listing(window)
    item = find_task(window, file)
    plain = QRect(rows.visualItemRect(item)).height()

    rows.setCurrentItem(item)
    row = QRect(rows.visualItemRect(item))
    band_top = row.top() + rows.delegate.min_height

    assert rows.delegate.inset_row == rows.row(item)
    assert row.height() == plain + rows.delegate.accordion_height
    assert rows.action_bar.isVisible() is True
    assert rows.action_bar.geometry() == QRect(
        row.left() + SELECTION_INDICATOR_GAP,
        band_top,
        rows.inset,
        row.bottom() - band_top + 1,
    )


def test_the_auxiliary_row_carries_the_action_icons(window, tmp_path, make_task):
    file = make_task(tmp_path, "260918", "Foo")
    window.navigate_to(tmp_path)
    rows = select_task(window, file)
    bar = rows.action_bar

    assert len(bar.buttons()) == 5
    for button in bar.buttons():
        assert button.isVisible()
        assert button.icon().isNull() is False


def test_the_auxiliary_row_closes_when_the_selection_goes(
    window, tmp_path, make_task
):
    file = make_task(tmp_path, "260918", "Foo")
    window.navigate_to(tmp_path)
    rows = task_listing(window)
    item = find_task(window, file)
    plain = QRect(rows.visualItemRect(item)).height()
    rows.setCurrentItem(item)

    rows.setCurrentItem(None)

    assert rows.delegate.inset_row == -1
    assert rows.action_bar.isVisible() is False
    assert QRect(rows.visualItemRect(item)).height() == plain


def test_the_auxiliary_row_is_counted_by_the_content_height(qtbot):
    rows = _listing_of(qtbot, 30)
    plain = rows.contentsSize().height()

    rows.setCurrentRow(15)

    assert plain > 0
    assert rows.contentsSize().height() == plain + rows.delegate.accordion_height


def test_return_in_the_table_resumes_the_selected_task(
    qtbot, window, tmp_path, make_task, fake_open, fake_messages
):
    file = make_task(tmp_path, "260918", "Foo")
    window.navigate_to(tmp_path)
    listing = select_task(window, file)
    listing.setFocus()

    with qtbot.waitSignal(listing.resume_requested) as signal:
        qtbot.keyClick(listing, Qt.Key.Key_Return)

    assert signal.args[0].file == file
    assert fake_open == [file]


def test_return_without_a_selection_resumes_nothing(qtbot, window, tmp_path, make_task):
    make_task(tmp_path, "260918", "Foo")
    window.navigate_to(tmp_path)
    listing = task_listing(window)
    listing.setFocus()

    with qtbot.assertNotEmitted(listing.resume_requested):
        qtbot.keyClick(listing, Qt.Key.Key_Return)


def test_ctrl_n_moves_the_focus_to_the_title_field(qtbot, window):
    window.activateWindow()
    window.search_panel.search_input.setFocus()

    window.new_task_action.triggered.emit()

    assert QApplication.focusWidget() is window.title_input


def test_ctrl_f_moves_the_focus_to_the_search_field_with_its_text_selected(qtbot, window):
    window.activateWindow()
    window.search_panel.search_input.setText("foo")
    window.title_input.setFocus()

    window.find_action.triggered.emit()

    assert QApplication.focusWidget() is window.search_panel.search_input
    assert window.search_panel.search_input.selectedText() == "foo"


def test_the_window_shortcuts_are_ctrl_n_and_ctrl_f(window):
    assert [
        sequence.toString(QKeySequence.SequenceFormat.PortableText)
        for sequence in window.new_task_action.shortcuts()
    ] == ["Ctrl+N"]
    assert [
        sequence.toString(QKeySequence.SequenceFormat.PortableText)
        for sequence in window.find_action.shortcuts()
    ] == ["Ctrl+F"]


def test_ctrl_w_in_the_table_closes_the_selected_task(qtbot, window, tmp_path, make_task):
    file = make_task(tmp_path, "260918", "Foo")
    window.navigate_to(tmp_path)
    listing = select_task(window, file)
    listing.setFocus()

    qtbot.keyClick(listing, Qt.Key.Key_W, Qt.KeyboardModifier.ControlModifier)

    assert (tmp_path / "260918 - Foo.zip").is_file()
    assert not file.parent.exists()


def test_ctrl_w_on_a_closed_task_closes_nothing(qtbot, window, tmp_path, make_task):
    file = make_task(tmp_path, "260918", "Foo")
    close_task(file.parent, "Foo")
    window.navigate_to(tmp_path)
    select_tab(window, "Closed")
    listing = select_task(window, tmp_path / "260918 - Foo.zip", "Closed")
    listing.setFocus()

    with qtbot.assertNotEmitted(listing.close_requested):
        qtbot.keyClick(listing, Qt.Key.Key_W, Qt.KeyboardModifier.ControlModifier)


def test_enter_resumes_the_selected_task(
    qtbot, window, tmp_path, make_task, fake_open
):
    file = make_task(tmp_path, "260918", "Foo")
    window.navigate_to(tmp_path)
    listing = select_task(window, file)
    listing.setFocus()

    with qtbot.waitSignal(listing.resume_requested) as signal:
        qtbot.keyClick(listing, Qt.Key.Key_Enter)

    assert signal.args[0].file == file
    assert fake_open == [file]


def test_window_owns_a_single_shortcut_registry(window):
    assert isinstance(window.shortcuts, ShortcutRegistry)


def test_all_configurable_actions_are_registered_before_loading(window):
    identifiers = {
        binding.identifier for binding in window.shortcuts.shortcuts()
    }
    assert "task.escape" in identifiers
    assert "task.close" in identifiers
    assert "task.resume" in identifiers
    assert "window.new_task" in identifiers
    assert "window.find" in identifiers
    assert "window.refresh" in identifiers


def test_number_of_registered_shortcuts_is_independent_of_listing_count(
    qtbot, tmp_path, make_task
):
    # the same shortcuts are registered whether there is one listing or several
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)

    def count(window):
        return len(window.shortcuts.shortcuts())

    make_task(tmp_path, "260918", "Foo")
    win = MainWindow(settings=settings, base_folder=tmp_path)
    win.show()
    qtbot.addWidget(win)
    win.navigate_to(tmp_path)
    single = count(win)

    category = tmp_path / "Veritas"
    make_task(category, "260925", "Bar")
    win.navigate_to(tmp_path)
    multiple = count(win)

    assert single == multiple == 6


def test_default_shortcuts_used_when_no_custom_settings(window):
    assert [
        sequence.toString(QKeySequence.SequenceFormat.PortableText)
        for sequence in window.shortcuts.sequences_for("task.close")
    ] == ["Ctrl+W"]
    assert [
        sequence.toString(QKeySequence.SequenceFormat.PortableText)
        for sequence in window.shortcuts.sequences_for("task.resume")
    ] == ["Return", "Enter"]
    assert [
        sequence.toString(QKeySequence.SequenceFormat.PortableText)
        for sequence in window.shortcuts.sequences_for("task.escape")
    ] == ["Esc"]
    assert [
        sequence.toString(QKeySequence.SequenceFormat.PortableText)
        for sequence in window.new_task_action.shortcuts()
    ] == ["Ctrl+N"]
    assert [
        sequence.toString(QKeySequence.SequenceFormat.PortableText)
        for sequence in window.find_action.shortcuts()
    ] == ["Ctrl+F"]
    assert [
        sequence.toString(QKeySequence.SequenceFormat.PortableText)
        for sequence in window.refresh_action.shortcuts()
    ] == ["F5"]
    assert [
        sequence.toString(QKeySequence.SequenceFormat.PortableText)
        for sequence in window.shortcuts.sequences_for("window.refresh")
    ] == ["F5"]


def test_f5_performs_the_same_operation_as_the_refresh_button(
    qtbot, window, tmp_path, make_task
):
    window.navigate_to(tmp_path)
    make_task(tmp_path, "260918", "Foo")

    window.title_input.setFocus()
    qtbot.keyClick(window.title_input, Qt.Key.Key_F5)

    assert tab_labels(window) == [tmp_path.name, "18/09/2026  Foo"]


def test_f5_triggers_refresh_exactly_once(qtbot, window, tmp_path, make_task):
    window.navigate_to(tmp_path)
    make_task(tmp_path, "260918", "Foo")

    window.title_input.setFocus()
    with patch.object(window, "refresh") as refresh:
        qtbot.keyClick(window.title_input, Qt.Key.Key_F5)

    refresh.assert_called_once()


def test_refresh_shortcut_can_be_changed(qtbot, window, tmp_path, make_task):
    window.navigate_to(tmp_path)
    make_task(tmp_path, "260918", "Foo")

    window.shortcuts.set_sequences(
        "window.refresh", [QKeySequence(Qt.Key.Key_F6)]
    )
    assert [
        sequence.toString(QKeySequence.SequenceFormat.PortableText)
        for sequence in window.shortcuts.sequences_for("window.refresh")
    ] == ["F6"]
    assert [
        sequence.toString(QKeySequence.SequenceFormat.PortableText)
        for sequence in window.refresh_action.shortcuts()
    ] == ["F6"]

    window.title_input.setFocus()
    with patch.object(window, "refresh") as refresh:
        qtbot.keyClick(window.title_input, Qt.Key.Key_F6)
    refresh.assert_called_once()

    # the old default no longer triggers refresh
    with patch.object(window, "refresh") as refresh:
        qtbot.keyClick(window.title_input, Qt.Key.Key_F5)
    refresh.assert_not_called()


def test_refresh_shortcut_is_persisted_and_restored(
    qtbot, tmp_path, make_task
):
    settings = QSettings(
        str(tmp_path / "settings.ini"), QSettings.Format.IniFormat
    )
    settings.beginGroup("shortcuts")
    settings.setValue("window.refresh", ["F6"])
    settings.endGroup()
    settings.sync()

    win = MainWindow(settings=settings, base_folder=tmp_path)
    win.show()
    qtbot.addWidget(win)
    win.navigate_to(tmp_path)

    # the stored sequence is the active shortcut on the shared action
    assert [
        sequence.toString(QKeySequence.SequenceFormat.PortableText)
        for sequence in win.shortcuts.sequences_for("window.refresh")
    ] == ["F6"]
    assert [
        sequence.toString(QKeySequence.SequenceFormat.PortableText)
        for sequence in win.refresh_action.shortcuts()
    ] == ["F6"]

    # the stored shortcut still routes to the existing refresh operation
    with patch.object(win, "refresh") as refresh:
        win.refresh_action.triggered.emit()
    refresh.assert_called_once()


def test_no_other_shortcut_uses_f5(window):
    f5 = QKeySequence(Qt.Key.Key_F5)
    for binding in window.shortcuts.shortcuts():
        if binding.identifier == "window.refresh":
            continue
        assert f5 not in binding.action.shortcuts()


def test_escape_has_separate_behaviour_in_task_list_and_search(
    qtbot, window, tmp_path, make_task
):
    file = make_task(tmp_path, "260918", "Foo")
    window.navigate_to(tmp_path)

    # Escape in the task list deselects the task.
    listing = select_task(window, file)
    listing.setFocus()
    qtbot.keyClick(listing, Qt.Key.Key_Escape)
    assert listing.currentItem() is None
    assert listing.action_bar.isVisible() is False

    # Escape in the search field clears it and the results.
    window.search_panel.search_input.setText("foo")
    window.search_panel.search_input.setFocus()
    qtbot.keyClick(window.search_panel.search_input, Qt.Key.Key_Escape)
    assert window.search_panel.search_input.text() == ""


def test_custom_shortcut_settings_are_loaded_and_applied(
    qtbot, tmp_path, make_task, fake_open
):
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    settings.beginGroup("shortcuts")
    settings.setValue("task.close", ["Ctrl+Q"])
    settings.endGroup()
    settings.sync()

    file = make_task(tmp_path, "260918", "Foo")

    win = MainWindow(settings=settings, base_folder=tmp_path)
    win.show()
    qtbot.addWidget(win)
    win.activateWindow()

    listing = select_task(win, file)
    listing.setFocus()

    # the stored customization replaced the default on the shared action
    assert [
        sequence.toString(QKeySequence.SequenceFormat.PortableText)
        for sequence in win.shortcuts.sequences_for("task.close")
    ] == ["Ctrl+Q"]

    # the shared action responds to the stored custom sequence
    win.task_close_action.triggered.emit()
    assert (tmp_path / "260918 - Foo.zip").is_file()
    assert not file.parent.exists()


@freeze_time("2026-09-30")
def test_return_in_the_title_field_creates_a_task(
    qtbot, window, tmp_path, make_task, fake_open
):
    # Return in the title field creates a task and must not resume a selected
    # task in the active listing: normal text-field Return behaviour is kept.
    existing = make_task(tmp_path, "260918", "Existing")
    window.navigate_to(tmp_path)
    listing = select_task(window, existing)
    listing.setFocus()

    window.title_input.setFocus()
    window.title_input.setText("New Task")
    qtbot.keyClick(window.title_input, Qt.Key.Key_Return)

    created = tmp_path / "260930 - NewTask" / "NewTask.md"
    assert created.is_file()
    assert fake_open == [created]
    # the selected task was not resumed
    assert listing.currentItem() is not None
