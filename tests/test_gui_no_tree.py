"""The left pane is the search panel alone and the destination is window state.

In-process, no images: no image is generated, saved or read.
"""

from freezegun import freeze_time
from PySide6.QtCore import QSettings, Qt
from PySide6.QtWidgets import QSplitter, QWidget

from mktsk.gui import MainWindow
from mktsk.gui.taskrow import _ENTRY_ROLE
from tests.gui_helpers import (
    answer_dialog,
    tab_labels,
    task_listing,
)


def _heading(listing, title):
    """The group row with the given name, which carries no task."""
    for index in range(listing.count()):
        item = listing.item(index)
        if item.data(_ENTRY_ROLE) is None and item.text() == title:
            return item

    raise AssertionError(f"there is no {title} heading")


def _click_row(qtbot, listing, item):
    """Clicks a row of a list, where a person would click it."""
    qtbot.mouseClick(
        listing.viewport(),
        Qt.MouseButton.LeftButton,
        pos=listing.visualItemRect(item).center(),
    )


def test_the_window_holds_no_directory_tree(window):
    assert not hasattr(window, "directory_tree")
    assert not hasattr(window, "path_label")
    assert not hasattr(window, "path_row")
    assert not hasattr(window, "left_panel")
    assert not hasattr(window, "left_splitter")


def test_the_left_pane_holds_the_search_panel_alone(window):
    assert window.splitter.count() == 2
    assert window.splitter.widget(0) is window.search_panel
    assert window.splitter.widget(1) is window.right_panel


def test_the_search_panel_fills_the_left_pane(window):
    assert window.search_panel.width() == window.splitter.sizes()[0]
    assert window.search_panel.height() > 0


def test_clicking_a_group_heading_still_sets_the_destination(
    window, tmp_path, make_task, qtbot
):
    make_task(tmp_path / "Veritas", "260925", "Bar")
    window.navigate_to(tmp_path)
    listing = task_listing(window)

    _click_row(qtbot, listing, _heading(listing, "Veritas"))

    category = (tmp_path / "Veritas").resolve()
    assert window._selected_directory() == category
    assert window.creation_directory() == category
    assert window.target_label.text() == "New tasks in Veritas"
    assert window.target_label.isVisible() is True
    assert window.clear_target_button.isVisible() is True
    # the marker of the destination is carried by every listing
    assert listing.delegate.destination == str(category)


def test_a_new_category_appears_as_a_group_and_becomes_the_destination(
    window, tmp_path, monkeypatch
):
    window.navigate_to(tmp_path)
    answer_dialog(monkeypatch, ("Veritas", True))

    window.title_bar.new_category_action.trigger()

    assert (tmp_path / "Veritas").is_dir()
    assert tab_labels(window) == ["Veritas"]
    assert window.creation_directory() == (tmp_path / "Veritas").resolve()


@freeze_time("2026-09-28")
def test_a_new_task_lands_in_the_chosen_category(window, tmp_path, fake_open):
    (tmp_path / "Veritas").mkdir()
    window.navigate_to(tmp_path)
    window.select_destination(str((tmp_path / "Veritas").resolve()))
    window.title_input.setText("Test Task")

    window.create_task()

    assert (tmp_path / "Veritas" / "260928 - TestTask" / "TestTask.md").is_file()


def test_a_layout_saved_with_the_old_left_splitter_still_opens(qtbot, tmp_path):
    settings = QSettings(
        str(tmp_path / "settings.ini"), QSettings.Format.IniFormat
    )
    old = QSplitter(Qt.Orientation.Vertical)
    old.addWidget(QWidget())
    old.addWidget(QWidget())
    settings.setValue("window/directory_splitter", old.saveState())

    window = MainWindow(settings=settings)
    window.show()
    qtbot.addWidget(window)

    assert window.splitter.count() == 2
    assert window.splitter.sizes()[0] > 0
    assert window.search_panel.isVisible() is True


def test_the_toggle_and_refresh_still_work(window, qtbot, tmp_path, make_task):
    window.navigate_to(tmp_path)
    make_task(tmp_path, "260918", "Foo")
    make_task(tmp_path, "260919", "Bar")

    window.refresh_button.click()

    assert tab_labels(window) == [
        tmp_path.name,
        "19/09/2026  Bar",
        "18/09/2026  Foo",
    ]

    window.toggle_left_pane()

    assert window.splitter.sizes()[0] == 0

    window.toggle_left_pane()

    assert window.splitter.sizes()[0] > 0
