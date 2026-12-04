"""The search panel under the directory tree: filtering and choosing a result."""

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication, QHeaderView, QToolButton

from mktsk import tasks
from mktsk.gui.search import _SearchResults
from mktsk.gui.tree import _PATH_ROLE
from tests.gui_helpers import (
    directory_header,
    find_directory,
    select_directory,
    select_tab,
    task_listing,
)


def _top(widget, ancestor):
    """The top edge of a widget in the coordinates of an ancestor."""
    return widget.mapTo(ancestor, QPoint(0, 0)).y()


def _bottom(widget, ancestor):
    """The edge just past the bottom of a widget, in an ancestor's coordinates."""
    return widget.mapTo(ancestor, QPoint(0, widget.height())).y()


def _results(window):
    """The rows the search panel shows, in order."""
    return [
        window.search_panel.search_results.topLevelItem(index)
        for index in range(window.search_panel.search_results.topLevelItemCount())
    ]


def _result_files(window):
    """The task paths the search results point at, in order."""
    return [row.data(0, _PATH_ROLE) for row in _results(window)]


def _click_result(window, qtbot, row):
    """Clicks a result row, which is what chooses a task."""
    qtbot.mouseClick(
        window.search_panel.search_results.viewport(),
        Qt.MouseButton.LeftButton,
        pos=window.search_panel.search_results.visualItemRect(row).center(),
    )


def test_typing_filters_the_results(window, tmp_path, make_task, qtbot):
    launch = make_task(tmp_path, "260918", "SocietyLaunch")
    naive = make_task(tmp_path, "260917", "NaiveBjork")
    window.navigate_to(tmp_path)

    qtbot.keyClicks(window.search_panel.search_input, "society")

    assert _result_files(window) == [str(launch)]

    window.search_panel.search_input.clear()
    qtbot.keyClicks(window.search_panel.search_input, "naive")

    assert _result_files(window) == [str(naive)]


def test_an_empty_query_shows_no_results(window, tmp_path, make_task):
    make_task(tmp_path, "260918", "SocietyLaunch")
    window.navigate_to(tmp_path)

    assert _results(window) == []

    window.search_panel.search_input.setText("   ")

    assert _results(window) == []


def test_a_result_row_shows_the_date_the_title_and_the_category(
    window, tmp_path, make_task, qtbot
):
    make_task(tmp_path, "260918", "SocietyLaunch")
    make_task(tmp_path / "Veritas", "260925", "SocietyEcho")
    window.navigate_to(tmp_path)
    qtbot.keyClicks(window.search_panel.search_input, "society")
    rows = _results(window)
    dim = window.search_panel.search_results.palette().color(QPalette.ColorRole.PlaceholderText)

    assert [row.text(0) for row in rows] == ["18/09/2026", "25/09/2026"]
    assert [row.text(1) for row in rows] == ["Society Launch", "Society Echo"]
    assert [row.text(3) for row in rows] == [tmp_path.name, "Veritas"]
    for row in rows:
        assert row.foreground(3).color() == dim


def test_a_palette_change_recolours_only_the_dimmed_result_cells(
    window, tmp_path, make_task, qtbot, qapp
):
    make_task(tmp_path, "260918", "SocietyLaunch")
    window.navigate_to(tmp_path)
    qtbot.keyClicks(window.search_panel.search_input, "society")
    row = _results(window)[0]

    original = QPalette(qapp.palette())
    palette = QPalette(original)
    dim = QColor("#123456")
    palette.setColor(QPalette.ColorRole.PlaceholderText, dim)
    try:
        qapp.setPalette(palette)
        qapp.processEvents()

        assert row.foreground(3).color() == dim
        for column in range(3):
            assert row.foreground(column).style() == Qt.BrushStyle.NoBrush
    finally:
        qapp.setPalette(original)


def test_clicking_a_result_selects_it_in_the_table(window, tmp_path, make_task, qtbot):
    file = make_task(tmp_path / "Veritas", "260925", "SocietyEcho")
    make_task(tmp_path / "Veritas", "260918", "NaiveBjork")
    window.navigate_to(tmp_path)
    qtbot.keyClicks(window.search_panel.search_input, "society")

    _click_result(window, qtbot, _results(window)[0])

    assert window.tabs.tabText(window.tabs.currentIndex()) == "Active"
    assert task_listing(window).selected_entry().file == file


def test_clicking_a_result_switches_to_the_tab_holding_it(
    window, tmp_path, make_task, qtbot
):
    file = make_task(tmp_path, "260918", "SocietyLaunch")
    make_task(tmp_path / "Veritas", "260925", "NaiveBjork")
    closed = make_task(tmp_path / "Archive", "260924", "Old")
    tasks.close_task(closed.parent, "Old")
    window.navigate_to(tmp_path)
    select_tab(window, "Closed")
    qtbot.keyClicks(window.search_panel.search_input, "society")

    _click_result(window, qtbot, _results(window)[0])

    # the row is not in the Closed tab, so the Active tab had to take over
    assert window.tabs.tabText(window.tabs.currentIndex()) == "Active"
    assert window.tabs.currentWidget().listing.selected_entry().file == file
    assert task_listing(window).selected_entry().file == file


def test_enter_on_a_result_selects_it(window, tmp_path, make_task, qtbot):
    file = make_task(tmp_path, "260918", "SocietyLaunch")
    make_task(tmp_path, "260917", "NaiveBjork")
    window.navigate_to(tmp_path)
    qtbot.keyClicks(window.search_panel.search_input, "society")
    window.search_panel.search_results.setFocus()
    window.search_panel.search_results.setCurrentItem(_results(window)[0])

    qtbot.keyClick(window.search_panel.search_results, Qt.Key.Key_Return)

    assert task_listing(window).selected_entry().file == file


def test_return_in_the_search_field_selects_the_first_result(
    window, tmp_path, make_task, qtbot
):
    make_task(tmp_path, "260918", "SocietyLaunch")
    make_task(tmp_path, "260919", "SocietyEcho")
    window.navigate_to(tmp_path)
    qtbot.keyClicks(window.search_panel.search_input, "society")
    assert len(_results(window)) == 2
    expected = _result_files(window)[0]

    window.search_panel.search_input.setFocus()
    qtbot.keyClick(window.search_panel.search_input, Qt.Key.Key_Return)

    assert str(task_listing(window).selected_entry().file) == expected


def test_return_in_an_empty_search_field_selects_nothing(
    window, tmp_path, make_task, qtbot
):
    make_task(tmp_path, "260918", "SocietyLaunch")
    window.navigate_to(tmp_path)

    window.search_panel.search_input.setFocus()
    qtbot.keyClick(window.search_panel.search_input, Qt.Key.Key_Return)

    assert task_listing(window).selected_entry() is None


def test_escape_clears_the_field_and_the_results(window, tmp_path, make_task, qtbot):
    make_task(tmp_path, "260918", "SocietyLaunch")
    window.navigate_to(tmp_path)
    qtbot.keyClicks(window.search_panel.search_input, "society")
    assert len(_results(window)) == 1
    window.search_panel.search_input.setFocus()

    qtbot.keyClick(window.search_panel.search_input, Qt.Key.Key_Escape)

    assert window.search_panel.search_input.text() == ""
    assert _results(window) == []
    assert task_listing(window).selected_entry() is None


def test_a_task_created_later_appears_in_the_results_after_a_reload(
    window, tmp_path, make_task, qtbot, fake_open
):
    make_task(tmp_path, "260918", "SocietyLaunch")
    window.navigate_to(tmp_path)
    qtbot.keyClicks(window.search_panel.search_input, "society")

    window.title_input.setText("Society Echo")
    window.create_task()

    titles = [row.text(1) for row in _results(window)]
    assert len(titles) == 2
    assert "Society Echo" in titles


def test_choosing_a_result_keeps_the_new_task_destination(
    window, tmp_path, make_task, qtbot
):
    file = make_task(tmp_path, "260918", "SocietyLaunch")
    make_task(tmp_path / "Veritas", "260925", "NaiveBjork")
    window.navigate_to(tmp_path)
    category = (tmp_path / "Veritas").resolve()
    select_directory(window, category)
    qtbot.keyClicks(window.search_panel.search_input, "society")

    _click_result(window, qtbot, _results(window)[0])

    assert task_listing(window).selected_entry().file == file
    assert window.creation_directory() == category
    assert window.directory_tree.currentItem() == find_directory(window, category)
    assert window.target_label.isVisible() is True


def test_the_highlighted_result_survives_a_reload(window, tmp_path, make_task, qtbot):
    make_task(tmp_path, "260918", "SocietyLaunch")
    make_task(tmp_path, "260917", "SocietyEcho")
    window.navigate_to(tmp_path)
    qtbot.keyClicks(window.search_panel.search_input, "society")
    kept = _result_files(window)[1]
    window.search_panel.search_results.setCurrentItem(_results(window)[1])

    window.refresh()

    current = window.search_panel.search_results.currentItem()
    assert current is not None
    assert current.data(0, _PATH_ROLE) == kept


def test_a_highlight_goes_when_the_query_leaves_the_result_out(
    window, tmp_path, make_task, qtbot
):
    make_task(tmp_path, "260918", "SocietyLaunch")
    make_task(tmp_path, "260917", "SocietyEcho")
    window.navigate_to(tmp_path)
    qtbot.keyClicks(window.search_panel.search_input, "society")
    assert len(_results(window)) == 2
    window.search_panel.search_results.setCurrentItem(_results(window)[1])

    window.search_panel.search_input.setText("launch")

    assert _result_files(window) != []
    assert window.search_panel.search_results.currentItem() is None


def test_the_search_panel_sits_below_the_tree_inside_the_left_panel(window):
    container_layout = window.left_container.layout()
    splitter = window.left_splitter

    assert splitter is not None
    assert splitter.parent() is window.left_container
    assert window.left_panel.parent() is splitter
    assert window.search_panel.parent() is splitter
    assert splitter.orientation() == Qt.Orientation.Vertical
    assert _top(window.left_panel, window) < _top(window.search_panel, window)
    assert _bottom(window.left_panel, window) <= _top(window.search_panel, window)
    assert _bottom(window.search_panel, window) <= _bottom(window.left_container, window)
    assert container_layout.indexOf(splitter) >= 0
    sizes = splitter.sizes()
    assert sizes[0] > sizes[1]


def test_the_left_pane_has_a_vertical_splitter_holding_the_directory_block_and_search_panel(
    window
):
    splitter = window.left_splitter
    assert splitter is not None
    assert splitter.orientation() == Qt.Orientation.Vertical
    assert splitter.parent() is window.left_container
    assert window.left_panel.parent() is splitter
    assert window.search_panel.parent() is splitter


def test_set_sizes_changes_the_search_panel_height_and_both_stay_inside_the_left_pane(
    window
):
    splitter = window.left_splitter
    total_height = window.left_container.height()
    directory_height = total_height // 2
    search_height = total_height - directory_height
    splitter.setSizes([directory_height, search_height])

    QApplication.processEvents()

    sizes = splitter.sizes()
    assert sum(sizes) > 0
    assert all(s > 0 for s in sizes)
    assert _top(window.left_panel, window) >= _top(window.left_container, window)
    assert _bottom(window.search_panel, window) <= _bottom(window.left_container, window)


def test_the_initial_split_keeps_the_directory_block_larger(window):
    splitter = window.left_splitter
    sizes = splitter.sizes()

    assert len(sizes) == 2
    assert sizes[0] > 0
    assert sizes[1] > 0
    assert sizes[0] > sizes[1]


def test_neither_child_can_be_collapsed_to_zero_height(window):
    splitter = window.left_splitter

    splitter.setSizes([0, window.left_container.height()])
    QApplication.processEvents()

    sizes = splitter.sizes()
    assert sizes[0] > 0
    assert sizes[1] >= 0

    splitter.setSizes([window.left_container.height(), 0])
    QApplication.processEvents()

    sizes = splitter.sizes()
    assert sizes[0] >= 0
    assert sizes[1] > 0


def test_the_search_panel_keeps_the_left_pane_margin_on_its_left_and_bottom(window):
    search_margins = window.search_panel.layout().getContentsMargins()
    panel_margins = window.left_panel.layout().getContentsMargins()

    assert search_margins[0] == panel_margins[0]
    assert search_margins[3] == panel_margins[3]


def test_the_search_panel_holds_the_header_the_field_and_the_results(window):
    panel = window.search_panel

    assert window.search_panel.search_header.parent() is panel
    assert window.search_panel.search_input.parent() is panel
    assert window.search_panel.search_results.parent() is panel
    assert _bottom(window.search_panel.search_header, panel) <= _top(window.search_panel.search_input, panel)
    assert _bottom(window.search_panel.search_input, panel) <= _top(window.search_panel.search_results, panel)
    assert window.search_panel.search_results.height() > 0
    assert window.search_panel.search_header.height() == directory_header(window).height()


def test_off_mode_searches_while_typing_and_excerpt_column_hidden(
    window, tmp_path, make_task, qtbot
):
    make_task(tmp_path, "260918", "SocietyLaunch")
    window.navigate_to(tmp_path)

    # OFF by default
    assert window.search_panel.search_content_checkbox.isChecked() is False
    qtbot.keyClicks(window.search_panel.search_input, "society")
    assert len(_results(window)) == 1
    # excerpt column hidden in off mode
    assert window.search_panel.search_results.isColumnHidden(2) is True


def test_on_mode_does_not_search_while_typing_enter_runs_and_shows_excerpt(
    window, tmp_path, make_task, qtbot
):
    file = make_task(tmp_path, "260918", "SocietyLaunch")
    file.write_text("# 18/09/2026\n\nfindsecret here\n\n", encoding="utf-8")
    window.navigate_to(tmp_path)

    window.search_panel.search_content_checkbox.setChecked(True)
    qtbot.keyClicks(window.search_panel.search_input, "findsecret")
    # should not search while typing
    assert len(_results(window)) == 0
    window.search_panel.search_input.setFocus()
    qtbot.keyClick(window.search_panel.search_input, Qt.Key.Key_Return)
    # should show results and excerpt column visible
    assert len(_results(window)) == 1
    assert window.search_panel.search_results.isColumnHidden(2) is False


def test_toggling_clears_results_toggling_back_to_off_reruns_title_search(
    window, tmp_path, make_task, qtbot
):
    make_task(tmp_path, "260918", "SocietyLaunch")
    window.navigate_to(tmp_path)
    qtbot.keyClicks(window.search_panel.search_input, "society")
    assert len(_results(window)) == 1

    window.search_panel.search_content_checkbox.setChecked(True)
    assert len(_results(window)) == 0

    window.search_panel.search_content_checkbox.setChecked(False)
    # toggling back to OFF re-runs the live title search for the current text
    assert len(_results(window)) == 1


def test_empty_field_gives_no_results_in_both_modes(
    window, tmp_path, make_task, qtbot
):
    make_task(tmp_path, "260918", "SocietyLaunch")
    window.navigate_to(tmp_path)

    # off mode empty
    window.search_panel.search_input.clear()
    assert _results(window) == []

    # on mode empty
    window.search_panel.search_content_checkbox.setChecked(True)
    window.search_panel.search_input.clear()
    qtbot.keyClick(window.search_panel.search_input, Qt.Key.Key_Return)
    assert _results(window) == []


def test_content_checkbox_is_in_header_row(window):
    """The Content checkbox sits in the Search header row, right-aligned."""
    # Checkbox parent is the search header, not the search panel
    assert window.search_panel.search_content_checkbox.parent() is window.search_panel.search_header
    # Checkbox is not in the search panel layout as a separate widget
    panel_layout = window.search_panel.layout()
    # The layout has: header, input, results (no checkbox widget)
    assert panel_layout.count() == 3


def test_no_excerpt_text_in_header_row(window):
    """The Search header shows only 'Search', not 'Excerpt'."""
    model = window.search_panel.search_header.model()
    assert model.headerData(0, Qt.Orientation.Horizontal, Qt.ItemDataRole.DisplayRole) == "Search"
    # Sections 1, 2, 3 are hidden in the header
    assert window.search_panel.search_header.isSectionHidden(1) is True
    assert window.search_panel.search_header.isSectionHidden(2) is True
    assert window.search_panel.search_header.isSectionHidden(3) is True


def test_column_order_off_mode(window, tmp_path, make_task, qtbot):
    """OFF mode column order: Date, Title, Category (Excerpt hidden)."""
    make_task(tmp_path, "260918", "SocietyLaunch")
    window.navigate_to(tmp_path)
    qtbot.keyClicks(window.search_panel.search_input, "society")
    rows = _results(window)

    assert len(rows) == 1
    row = rows[0]
    # Column 0: Date
    assert row.text(0) == "18/09/2026"
    # Column 1: Title
    assert row.text(1) == "Society Launch"
    # Column 2: Excerpt (hidden, empty)
    assert row.text(2) == ""
    # Column 3: Category
    assert row.text(3) == tmp_path.name
    # Excerpt column is hidden
    assert window.search_panel.search_results.isColumnHidden(2) is True
    # Category column is visible
    assert window.search_panel.search_results.isColumnHidden(3) is False


def test_column_order_on_mode(window, tmp_path, make_task, qtbot):
    """ON mode column order: Date, Title, Excerpt, Category."""
    file = make_task(tmp_path, "260918", "SocietyLaunch")
    file.write_text("# 18/09/2026\n\nfindsecret here\n\n", encoding="utf-8")
    window.navigate_to(tmp_path)

    window.search_panel.search_content_checkbox.setChecked(True)
    qtbot.keyClicks(window.search_panel.search_input, "findsecret")
    window.search_panel.search_input.setFocus()
    qtbot.keyClick(window.search_panel.search_input, Qt.Key.Key_Return)

    rows = _results(window)
    assert len(rows) == 1
    row = rows[0]
    # Column 0: Date
    assert row.text(0) == "18/09/2026"
    # Column 1: Title
    assert row.text(1) == "Society Launch"
    # Column 2: Excerpt (visible, has content)
    assert "findsecret" in row.text(2)
    # Column 3: Category
    assert row.text(3) == tmp_path.name
    # Excerpt column is visible
    assert window.search_panel.search_results.isColumnHidden(2) is False
    # Category column is visible
    assert window.search_panel.search_results.isColumnHidden(3) is False


def test_placeholder_changes_with_content_mode(window):
    """Placeholder changes to 'Type and press Enter to search content' when ON."""
    # Default OFF mode
    assert window.search_panel.search_input.placeholderText() == "Search tasks"

    # Switch to ON mode
    window.search_panel.search_content_checkbox.setChecked(True)
    assert window.search_panel.search_input.placeholderText() == "Type and press Enter to search content"

    # Switch back to OFF mode
    window.search_panel.search_content_checkbox.setChecked(False)
    assert window.search_panel.search_input.placeholderText() == "Search tasks"


def test_title_and_excerpt_columns_are_interactive(window):
    """Title and Excerpt columns resize interactively; others keep their mode."""
    header = window.search_panel.search_results.header()
    assert header.sectionResizeMode(0) == QHeaderView.ResizeMode.ResizeToContents
    assert header.sectionResizeMode(1) == QHeaderView.ResizeMode.Interactive
    assert header.sectionResizeMode(2) == QHeaderView.ResizeMode.Interactive
    assert header.sectionResizeMode(3) == QHeaderView.ResizeMode.Fixed


def test_resizing_a_column_changes_its_width_and_excerpt_stays_hidden_in_off(
    window,
):
    """Resizing a column programmatically changes its width.

    The Excerpt column stays hidden in OFF mode.
    """
    header = window.search_panel.search_results.header()
    header.resizeSection(1, 220)
    assert header.sectionSize(1) == 220
    assert window.search_panel.search_results.isColumnHidden(2) is True


# The Content toggle icon and the empty-state message of the search panel.


def _toggle(window):
    return window.search_panel.search_content_checkbox


def test_toggle_is_a_checkable_tool_button_off_by_default(window):
    toggle = _toggle(window)
    assert isinstance(toggle, QToolButton)
    assert toggle.isCheckable()
    assert toggle.isChecked() is False
    assert toggle.toolTip() == "Search in content"


def test_toggle_matches_the_directory_header_buttons(window):
    toggle = _toggle(window)
    header_buttons = (
        window.choose_button,
        window.up_button,
        window.directory_tree.header_button,
        window.directory_tree.bell_button,
    )
    for button in header_buttons:
        assert toggle.iconSize() == button.iconSize()
        assert toggle.sizeHint() == button.sizeHint()


def test_toggle_on_with_nothing_searched_shows_the_hint(window, tmp_path, make_task):
    make_task(tmp_path, "260918", "SocietyLaunch")
    window.navigate_to(tmp_path)

    _toggle(window).setChecked(True)

    assert isinstance(window.search_panel.search_results, _SearchResults)
    assert window.search_panel.search_results._empty_message == "Press Enter to search content"
    assert window.search_panel.search_results.topLevelItemCount() == 0


def test_enter_with_hits_leaves_no_message(window, tmp_path, make_task, qtbot):
    file = make_task(tmp_path, "260918", "SocietyLaunch")
    file.write_text("# 18/09/2026\n\nfindsecret here\n\n", encoding="utf-8")
    window.navigate_to(tmp_path)

    _toggle(window).setChecked(True)
    qtbot.keyClicks(window.search_panel.search_input, "findsecret")
    window.search_panel.search_input.setFocus()
    qtbot.keyClick(window.search_panel.search_input, Qt.Key.Key_Return)

    assert window.search_panel.search_results.topLevelItemCount() == 1
    assert window.search_panel.search_results._empty_message == ""


def test_enter_with_zero_hits_shows_no_results(window, tmp_path, make_task, qtbot):
    make_task(tmp_path, "260918", "SocietyLaunch")
    window.navigate_to(tmp_path)

    _toggle(window).setChecked(True)
    qtbot.keyClicks(window.search_panel.search_input, "findsecret")
    window.search_panel.search_input.setFocus()
    qtbot.keyClick(window.search_panel.search_input, Qt.Key.Key_Return)

    assert window.search_panel.search_results.topLevelItemCount() == 0
    assert window.search_panel.search_results._empty_message == "No results"


def test_editing_the_text_after_a_search_restores_the_hint(
    window, tmp_path, make_task, qtbot
):
    file = make_task(tmp_path, "260918", "SocietyLaunch")
    file.write_text("# 18/09/2026\n\nfindsecret here\n\n", encoding="utf-8")
    window.navigate_to(tmp_path)

    _toggle(window).setChecked(True)
    qtbot.keyClicks(window.search_panel.search_input, "findsecret")
    window.search_panel.search_input.setFocus()
    qtbot.keyClick(window.search_panel.search_input, Qt.Key.Key_Return)
    assert window.search_panel.search_results.topLevelItemCount() == 1
    assert window.search_panel.search_results._empty_message == ""

    window.search_panel.search_input.setText("findsecret other")
    assert window.search_panel.search_results.topLevelItemCount() == 0
    assert window.search_panel.search_results._empty_message == "Press Enter to search content"


def test_toggle_off_no_message_and_title_search_while_typing(
    window, tmp_path, make_task, qtbot
):
    make_task(tmp_path, "260918", "SocietyLaunch")
    window.navigate_to(tmp_path)

    _toggle(window).setChecked(True)
    _toggle(window).setChecked(False)
    assert window.search_panel.search_results._empty_message == ""

    # live title search still returns hits while typing
    window.search_panel.search_input.setText("launch")
    assert window.search_panel.search_results.topLevelItemCount() == 1


def test_repaint_with_a_message_raises_nothing(window, tmp_path, make_task):
    make_task(tmp_path, "260918", "SocietyLaunch")
    window.navigate_to(tmp_path)

    _toggle(window).setChecked(True)
    assert window.search_panel.search_results._empty_message == "Press Enter to search content"

    window.search_panel.search_results.repaint()  # must not raise, no images or grabs
