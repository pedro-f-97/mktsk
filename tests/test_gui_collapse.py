"""Collapsible groups with persisted state.

In-process, no images: no image is generated, saved or read.
"""

from pathlib import Path

import pytest
from PySide6.QtCore import QEvent, QPoint, QRect, QRectF, Qt
from PySide6.QtGui import QColor, QPainterPath, QPainterPathStroker

from mktsk.gui import MainWindow
from mktsk.gui.icons import (
    _SMALL_ICON_SIZE,
    _draw_chevron_down,
    _draw_chevron_right,
    _icon_pen,
    _stroked_icon_at,
)
from mktsk.gui.taskrow import (
    _CATEGORY_ROLE,
    _COLLAPSED_ROLE,
    _COUNT_ROLE,
    _GROUP_CHEVRON_CELL,
    _GROUP_CHEVRON_MARGIN,
    _GROUP_COUNT_ROLE,
    _GROUP_TITLE_GAP,
    _GROUP_TITLE_PADDING,
    _group_chevron_box,
    _group_chevron_cell,
)
from mktsk.gui.theme import (
    COLLAPSED_GROUPS_KEY,
    Scheme,
    ThemeMode,
    apply_theme_mode,
    stored_collapsed_groups,
    tokens_for,
)
from tests.gui_helpers import (
    find_task,
    painted_texts,
    row_texts,
    select_directory,
    select_tab,
    task_listing,
)


def _heading(listing, title):
    """Returns the heading item with the given title, or raises."""
    for index in range(listing.count()):
        item = listing.item(index)
        if item.data(_COUNT_ROLE) is None and item.text() == title:
            return item
    raise AssertionError(f"there is no {title} heading")


def _group_count(listing, title):
    """Returns the count carried by the heading with the given title."""
    for index in range(listing.count()):
        item = listing.item(index)
        if item.data(_COUNT_ROLE) is None and item.text() == title:
            return item.data(_GROUP_COUNT_ROLE)
    return None


def _click(viewport, qtbot, pos):
    qtbot.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=pos)


def _chevron_pos(listing, heading):
    """The centre of the reserved chevron cell of a group row."""
    rect = listing.visualItemRect(heading)
    return QPoint(
        rect.left() + _GROUP_TITLE_PADDING + _GROUP_CHEVRON_CELL // 2,
        rect.center().y(),
    )


def _title_pos(listing, heading):
    """A point on the group row past the reserved chevron cell."""
    rect = listing.visualItemRect(heading)
    return QPoint(
        rect.left() + _GROUP_TITLE_PADDING + _GROUP_CHEVRON_CELL + 10,
        rect.center().y(),
    )


def _move(listing, qtbot, pos):
    """Moves the pointer to a point of the viewport, through a neutral point.

    Qt only delivers a move where the pointer was not already, and the pointer
    of an earlier test can stand on the same spot.
    """
    qtbot.mouseMove(listing.viewport(), QPoint(1, 1))
    qtbot.mouseMove(listing.viewport(), pos)


def _collapse_veritas(window, qtbot, tmp_path):
    """Collapses the Veritas group and returns its heading."""
    listing = task_listing(window)
    heading = _heading(listing, "Veritas")
    _click(listing.viewport(), qtbot, _chevron_pos(listing, heading))
    assert heading.data(_COLLAPSED_ROLE)
    assert find_task(window, tmp_path / "Veritas" / "260925 - Bar" / "Bar.md").isHidden()
    return heading


def test_collapsing_hides_the_group_rows_and_expanding_restores_them(
    window, qtbot, tmp_path, make_task
):
    make_task(tmp_path, "260918", "Foo")
    make_task(tmp_path / "Veritas", "260925", "Bar")
    window.navigate_to(tmp_path)

    heading = _collapse_veritas(window, qtbot, tmp_path)

    # the heading stays visible, its task row is hidden
    assert not heading.isHidden()

    # clicking the chevron again restores the rows
    listing = task_listing(window)
    heading = _heading(listing, "Veritas")
    _click(listing.viewport(), qtbot, _chevron_pos(listing, heading))
    assert not heading.data(_COLLAPSED_ROLE)
    assert not find_task(window, tmp_path / "Veritas" / "260925 - Bar" / "Bar.md").isHidden()


def test_the_count_is_unchanged_by_collapsing(window, qtbot, tmp_path, make_task):
    make_task(tmp_path / "Veritas", "260925", "Bar")
    make_task(tmp_path / "Veritas", "260926", "Baz")
    window.navigate_to(tmp_path)

    listing = task_listing(window)
    assert _group_count(listing, "Veritas") == 2

    heading = _heading(listing, "Veritas")
    _click(listing.viewport(), qtbot, _chevron_pos(listing, heading))
    assert _group_count(listing, "Veritas") == 2

    _click(listing.viewport(), qtbot, _chevron_pos(listing, heading))
    assert _group_count(listing, "Veritas") == 2


def test_a_click_on_the_chevron_cell_toggles_and_does_not_change_destination_or_selection(
    window, qtbot, tmp_path, make_task
):
    make_task(tmp_path / "Veritas", "260925", "Bar")
    window.navigate_to(tmp_path)

    listing = task_listing(window)
    heading = _heading(listing, "Veritas")
    before = window.creation_directory()

    _click(listing.viewport(), qtbot, _chevron_pos(listing, heading))

    # the destination and the selection are untouched
    assert window.creation_directory() == before
    assert listing.currentItem() is None
    assert heading.data(_COLLAPSED_ROLE)

    _click(listing.viewport(), qtbot, _chevron_pos(listing, heading))
    assert window.creation_directory() == before
    assert listing.currentItem() is None
    assert not heading.data(_COLLAPSED_ROLE)


def test_a_click_elsewhere_on_the_row_chooses_the_destination_and_does_not_toggle(
    window, qtbot, tmp_path, make_task
):
    make_task(tmp_path / "Veritas", "260925", "Bar")
    window.navigate_to(tmp_path)

    listing = task_listing(window)
    heading = _heading(listing, "Veritas")
    key = heading.data(_CATEGORY_ROLE)

    _click(listing.viewport(), qtbot, _title_pos(listing, heading))

    # the destination becomes the group and the group is not collapsed
    assert window.creation_directory() == Path(key).resolve()
    assert not heading.data(_COLLAPSED_ROLE)


def test_an_empty_group_has_no_chevron_and_does_not_toggle(
    window, qtbot, tmp_path, make_task
):
    make_task(tmp_path, "260918", "Foo")
    (tmp_path / "Empty").mkdir()
    window.navigate_to(tmp_path)

    listing = task_listing(window)
    heading = _heading(listing, "Empty")
    assert heading.data(_GROUP_COUNT_ROLE) == 0

    before = window.creation_directory()
    _click(listing.viewport(), qtbot, _chevron_pos(listing, heading))
    assert window.creation_directory() == before
    assert not heading.data(_COLLAPSED_ROLE)


def test_collapsing_the_base_folder_group_hides_its_rows(
    window, qtbot, tmp_path, make_task
):
    base_file = make_task(tmp_path, "260918", "Foo")
    window.navigate_to(tmp_path)

    listing = task_listing(window)
    heading = _heading(listing, tmp_path.name)
    _click(listing.viewport(), qtbot, _chevron_pos(listing, heading))
    assert heading.data(_COLLAPSED_ROLE)
    assert find_task(window, base_file).isHidden()

    _click(listing.viewport(), qtbot, _chevron_pos(listing, heading))
    assert not heading.data(_COLLAPSED_ROLE)
    assert not find_task(window, base_file).isHidden()


def test_the_state_survives_a_refresh(window, qtbot, tmp_path, make_task):
    make_task(tmp_path / "Veritas", "260925", "Bar")
    window.navigate_to(tmp_path)
    _collapse_veritas(window, qtbot, tmp_path)

    window.refresh()

    listing = task_listing(window)
    heading = _heading(listing, "Veritas")
    assert heading.data(_COLLAPSED_ROLE)
    assert find_task(window, tmp_path / "Veritas" / "260925 - Bar" / "Bar.md").isHidden()


def test_the_state_survives_a_sort(window, qtbot, tmp_path, make_task):
    from tests.gui_helpers import click_heading

    make_task(tmp_path / "Veritas", "260925", "Bar")
    window.navigate_to(tmp_path)
    _collapse_veritas(window, qtbot, tmp_path)

    click_heading(window, 0)

    listing = task_listing(window)
    heading = _heading(listing, "Veritas")
    assert heading.data(_COLLAPSED_ROLE)
    assert find_task(window, tmp_path / "Veritas" / "260925 - Bar" / "Bar.md").isHidden()


def test_the_state_is_shared_by_both_tabs(window, qtbot, tmp_path, make_task):
    make_task(tmp_path / "Veritas", "260925", "Bar")
    closed = make_task(tmp_path / "Veritas", "260924", "Old")
    from mktsk.tasks import close_task

    close_task(closed.parent, "Old")
    window.navigate_to(tmp_path)
    _collapse_veritas(window, qtbot, tmp_path)

    select_tab(window, "Closed")
    listing = task_listing(window, "Closed")
    heading = _heading(listing, "Veritas")
    assert heading.data(_COLLAPSED_ROLE)

    select_tab(window, "Active")
    listing = task_listing(window)
    heading = _heading(listing, "Veritas")
    assert heading.data(_COLLAPSED_ROLE)


def test_a_search_result_expands_its_collapsed_group(
    window, qtbot, tmp_path, make_task
):
    cat_file = make_task(tmp_path / "Veritas", "260925", "Bar")
    window.navigate_to(tmp_path)
    _collapse_veritas(window, qtbot, tmp_path)

    assert find_task(window, cat_file).isHidden()

    window.search_panel.search_input.setText("Bar")
    results = window.search_panel.search_results
    qtbot.mouseClick(
        results.viewport(),
        Qt.MouseButton.LeftButton,
        pos=results.visualItemRect(results.topLevelItem(0)).center(),
    )

    listing = task_listing(window)
    heading = _heading(listing, "Veritas")
    assert not heading.data(_COLLAPSED_ROLE)
    assert not find_task(window, cat_file).isHidden()
    assert listing.currentItem() is find_task(window, cat_file)


def test_a_created_task_expands_its_collapsed_group(
    window, qtbot, tmp_path, make_task, monkeypatch
):
    monkeypatch.setattr("mktsk.helpers.open_file", lambda path: None)
    make_task(tmp_path / "Veritas", "260925", "Bar")
    window.navigate_to(tmp_path)
    _collapse_veritas(window, qtbot, tmp_path)

    select_directory(window, tmp_path / "Veritas")
    window.title_input.setText("New Task")
    window.create_task()

    listing = task_listing(window)
    heading = _heading(listing, "Veritas")
    assert not heading.data(_COLLAPSED_ROLE)


def test_a_moved_task_expands_its_collapsed_group(window, qtbot, tmp_path, make_task):
    base_file = make_task(tmp_path, "260918", "Foo")
    make_task(tmp_path / "Veritas", "260925", "Bar")
    window.navigate_to(tmp_path)
    _collapse_veritas(window, qtbot, tmp_path)

    window.move_task(Path(base_file).parent, tmp_path / "Veritas")

    listing = task_listing(window)
    heading = _heading(listing, "Veritas")
    assert not heading.data(_COLLAPSED_ROLE)


def test_the_state_is_saved_to_settings_and_applied_at_start_up(
    qtbot, tmp_path, make_task
):
    settings_path = tmp_path / "settings.ini"
    from PySide6.QtCore import QSettings

    settings = QSettings(str(settings_path), QSettings.Format.IniFormat)
    win = MainWindow(settings=settings)
    win.show()
    qtbot.addWidget(win)
    win.navigate_to(tmp_path)
    make_task(tmp_path / "Veritas", "260925", "Bar")
    win.refresh()
    _collapse_veritas(win, qtbot, tmp_path)

    assert str(tmp_path / "Veritas") in settings.value(COLLAPSED_GROUPS_KEY)

    win2 = MainWindow(settings=settings)
    win2.show()
    qtbot.addWidget(win2)
    win2.navigate_to(tmp_path)

    listing = task_listing(win2)
    heading = _heading(listing, "Veritas")
    assert heading.data(_COLLAPSED_ROLE)
    assert find_task(win2, tmp_path / "Veritas" / "260925 - Bar" / "Bar.md").isHidden()


def test_an_unknown_path_in_the_settings_is_ignored(
    qtbot, tmp_path, make_task
):
    from PySide6.QtCore import QSettings

    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    settings.setValue(COLLAPSED_GROUPS_KEY, ["/nonexistent/path"])
    win = MainWindow(settings=settings)
    win.show()
    qtbot.addWidget(win)
    make_task(tmp_path / "Veritas", "260925", "Bar")
    win.navigate_to(tmp_path)

    listing = task_listing(win)
    heading = _heading(listing, "Veritas")
    assert not heading.data(_COLLAPSED_ROLE)
    assert not find_task(win, tmp_path / "Veritas" / "260925 - Bar" / "Bar.md").isHidden()


def test_a_single_string_stored_value_is_read_as_a_one_item_list(
    qtbot, tmp_path, make_task
):
    from PySide6.QtCore import QSettings

    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    settings.setValue(COLLAPSED_GROUPS_KEY, str(tmp_path / "Veritas"))

    assert stored_collapsed_groups(settings) == [str(tmp_path / "Veritas")]

    make_task(tmp_path / "Veritas", "260925", "Bar")
    win = MainWindow(settings=settings)
    win.show()
    qtbot.addWidget(win)
    win.navigate_to(tmp_path)

    listing = task_listing(win)
    heading = _heading(listing, "Veritas")
    assert heading.data(_COLLAPSED_ROLE)
    assert find_task(win, tmp_path / "Veritas" / "260925 - Bar" / "Bar.md").isHidden()


def test_the_chevron_icon_follows_a_scheme_change(
    qapp, qtbot, monkeypatch, window, tmp_path, make_task
):
    make_task(tmp_path / "Veritas", "260925", "Bar")
    window.navigate_to(tmp_path)
    _collapse_veritas(window, qtbot, tmp_path)

    listing = task_listing(window)

    colours = []

    def spy(color, draw, size):
        if draw in (_draw_chevron_right, _draw_chevron_down):
            colours.append(QColor(color))
        return _stroked_icon_at(color, draw, size)

    monkeypatch.setattr("mktsk.gui.taskrow._stroked_icon_at", spy)

    listing.viewport().repaint()
    qapp.processEvents()
    light = list(colours)

    light_muted = QColor(tokens_for(Scheme.LIGHT).text_muted)
    dark_muted = QColor(tokens_for(Scheme.DARK).text_muted)

    colours.clear()
    try:
        apply_theme_mode(qapp, ThemeMode.DARK)
        listing.viewport().repaint()
        qapp.processEvents()
        dark = list(colours)
    finally:
        apply_theme_mode(qapp, ThemeMode.LIGHT)

    assert light
    assert dark
    assert dark[-1] == dark_muted
    assert dark[-1] != light_muted


@pytest.mark.parametrize("collapsed", [False, True])
def test_the_title_does_not_intersect_the_chevron_box(
    monkeypatch, window, qtbot, tmp_path, make_task, collapsed
):
    make_task(tmp_path / "Veritas", "260925", "Bar")
    window.navigate_to(tmp_path)
    if collapsed:
        _collapse_veritas(window, qtbot, tmp_path)

    listing = task_listing(window)
    heading = _heading(listing, "Veritas")
    row = QRect(listing.visualItemRect(heading))
    title = row_texts(painted_texts(monkeypatch, listing), row)[0][0]
    box = _group_chevron_cell(row)

    assert not title.intersects(box)
    # the usual gap separates the box from the title in both states
    assert title.left() == box.right() + 1 + _GROUP_TITLE_GAP


def test_the_chevron_box_sits_inside_its_cell(window, tmp_path, make_task):
    make_task(tmp_path / "Veritas", "260925", "Bar")
    window.navigate_to(tmp_path)

    listing = task_listing(window)
    heading = _heading(listing, "Veritas")
    row = listing.visualItemRect(heading)

    assert _group_chevron_cell(row).contains(_group_chevron_box(row))


def test_only_the_cell_of_a_group_with_a_chevron_is_hovered(
    window, qtbot, tmp_path, make_task
):
    file = make_task(tmp_path / "Veritas", "260925", "Bar")
    (tmp_path / "Empty").mkdir()
    window.navigate_to(tmp_path)

    listing = task_listing(window)
    veritas = _heading(listing, "Veritas")
    empty = _heading(listing, "Empty")
    task = find_task(window, file)

    _move(listing, qtbot, _chevron_pos(listing, veritas))
    assert listing.delegate.hover_row == listing.row(veritas)

    # an empty group shows no chevron, so its cell is no hover target
    _move(listing, qtbot, _chevron_pos(listing, empty))
    assert listing.delegate.hover_row == -1

    # nor is the rest of the row, nor a task row
    _move(listing, qtbot, _title_pos(listing, veritas))
    assert listing.delegate.hover_row == -1
    _move(listing, qtbot, _chevron_pos(listing, task))
    assert listing.delegate.hover_row == -1

    # nor the empty room below the rows
    _move(listing, qtbot, QPoint(10, listing.viewport().height() - 2))
    assert listing.delegate.hover_row == -1

    # a move inside the same cell keeps the row marked
    _move(listing, qtbot, _chevron_pos(listing, veritas))
    qtbot.mouseMove(
        listing.viewport(), _chevron_pos(listing, veritas) + QPoint(1, 0)
    )
    assert listing.delegate.hover_row == listing.row(veritas)


def test_the_hover_clears_when_the_pointer_leaves_the_viewport(
    qapp, window, qtbot, tmp_path, make_task
):
    make_task(tmp_path / "Veritas", "260925", "Bar")
    window.navigate_to(tmp_path)

    listing = task_listing(window)
    heading = _heading(listing, "Veritas")
    _move(listing, qtbot, _chevron_pos(listing, heading))
    assert listing.delegate.hover_row == listing.row(heading)

    qapp.sendEvent(listing.viewport(), QEvent(QEvent.Type.Leave))

    assert listing.delegate.hover_row == -1


def test_the_hover_clears_when_the_filter_hides_the_group(
    window, qtbot, tmp_path, make_task
):
    make_task(tmp_path / "Veritas", "260925", "Bar")
    window.navigate_to(tmp_path)

    listing = task_listing(window)
    heading = _heading(listing, "Veritas")
    _move(listing, qtbot, _chevron_pos(listing, heading))
    assert listing.delegate.hover_row == listing.row(heading)

    # the task is open, so a waiting filter hides the heading and its hover
    listing.set_state_filter("waiting")

    assert heading.isHidden()
    assert listing.delegate.hover_row == -1


def test_the_hover_clears_after_a_refresh(window, qtbot, tmp_path, make_task):
    make_task(tmp_path / "Veritas", "260925", "Bar")
    window.navigate_to(tmp_path)

    listing = task_listing(window)
    heading = _heading(listing, "Veritas")
    _move(listing, qtbot, _chevron_pos(listing, heading))
    assert listing.delegate.hover_row == listing.row(heading)

    window.refresh()

    assert task_listing(window).delegate.hover_row == -1


def test_the_delegate_paints_the_hover_only_on_the_hovered_row(
    monkeypatch, window, qtbot, tmp_path, make_task
):
    make_task(tmp_path / "Veritas", "260925", "Bar")
    make_task(tmp_path / "Zeta", "260926", "Baz")
    window.navigate_to(tmp_path)

    listing = task_listing(window)
    veritas = _heading(listing, "Veritas")
    _move(listing, qtbot, _chevron_pos(listing, veritas))

    painted = []
    original = listing.delegate._paint_chevron_hover

    def spy(painter, option, index):
        painted.append(index.row())
        original(painter, option, index)

    monkeypatch.setattr(listing.delegate, "_paint_chevron_hover", spy)
    listing.viewport().repaint()

    # the other group carries a chevron too, and only the hovered one is marked
    assert set(painted) == {listing.row(veritas)}


class _LineRecorder:
    """Records the line segments a chevron drawing function strokes."""

    def __init__(self):
        self.points = []

    def drawLine(self, start, end):
        self.points.extend((start, end))


def _ink_bounds(draw):
    """The ink of a chevron, stroked with the real pen, in the 12 px box."""
    recorder = _LineRecorder()
    draw(recorder, QRectF(0, 0, _SMALL_ICON_SIZE, _SMALL_ICON_SIZE))
    path = QPainterPath()
    path.moveTo(recorder.points[0])
    for point in recorder.points[1:]:
        path.lineTo(point)
    stroker = QPainterPathStroker(_icon_pen(QColor("black")))
    return stroker.createStroke(path).boundingRect()


@pytest.mark.parametrize("draw", [_draw_chevron_right, _draw_chevron_down])
def test_the_chevron_ink_is_centred_inside_the_small_box(draw):
    box = QRectF(0, 0, _SMALL_ICON_SIZE, _SMALL_ICON_SIZE)
    ink = _ink_bounds(draw)

    assert ink.left() - box.left() >= 1
    assert box.right() - ink.right() >= 1
    assert ink.top() - box.top() >= 1
    assert box.bottom() - ink.bottom() >= 1
    assert abs(ink.center().x() - box.center().x()) <= 0.5
    assert abs(ink.center().y() - box.center().y()) <= 0.5


@pytest.mark.parametrize("collapsed", [False, True])
def test_the_hover_box_is_a_square_inside_the_row(
    monkeypatch, window, qtbot, tmp_path, make_task, collapsed
):
    make_task(tmp_path / "Veritas", "260925", "Bar")
    window.navigate_to(tmp_path)
    if collapsed:
        _collapse_veritas(window, qtbot, tmp_path)

    listing = task_listing(window)
    heading = _heading(listing, "Veritas")
    row = QRect(listing.visualItemRect(heading))
    box = _group_chevron_cell(row)
    glyph = _group_chevron_box(row)

    assert box.width() == box.height()
    assert box.width() == row.height() - 2 * _GROUP_CHEVRON_MARGIN
    assert row.contains(box)
    assert box.top() - row.top() >= _GROUP_CHEVRON_MARGIN
    assert row.bottom() - box.bottom() >= _GROUP_CHEVRON_MARGIN
    assert abs(QRectF(glyph).center().x() - QRectF(box).center().x()) <= 0.5
    assert abs(QRectF(glyph).center().y() - QRectF(box).center().y()) <= 0.5

    title = row_texts(painted_texts(monkeypatch, listing), row)[0][0]
    assert not title.intersects(box)


def test_the_click_area_equals_the_hover_box(window, qtbot, tmp_path, make_task):
    make_task(tmp_path / "Veritas", "260925", "Bar")
    window.navigate_to(tmp_path)

    listing = task_listing(window)
    heading = _heading(listing, "Veritas")
    box = _group_chevron_cell(QRect(listing.visualItemRect(heading)))

    # the very corner of the box already toggles the group
    _click(listing.viewport(), qtbot, box.topLeft())
    assert heading.data(_COLLAPSED_ROLE)

    # one pixel outside it does not
    _click(listing.viewport(), qtbot, box.topLeft() - QPoint(1, 0))
    assert heading.data(_COLLAPSED_ROLE)


def test_the_cell_is_reserved_in_a_group_without_a_chevron(
    monkeypatch, window, tmp_path, make_task
):
    make_task(tmp_path, "260918", "Foo")
    (tmp_path / "Empty").mkdir()
    window.navigate_to(tmp_path)

    listing = task_listing(window)
    heading = _heading(listing, "Empty")
    row = QRect(listing.visualItemRect(heading))
    cell = _group_chevron_cell(row)
    title = row_texts(painted_texts(monkeypatch, listing), row)[0][0]

    assert cell.width() == row.height() - 2 * _GROUP_CHEVRON_MARGIN
    assert title.left() == cell.right() + 1 + _GROUP_TITLE_GAP
    assert not title.intersects(cell)
