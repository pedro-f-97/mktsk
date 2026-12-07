"""The lines a selected row paints along its top and bottom edges."""

import pytest
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtWidgets import (
    QApplication,
    QProxyStyle,
    QStyle,
    QStyleFactory,
    QStyleOptionViewItem,
)

from mktsk.gui import selection
from mktsk.gui.selection import (
    _SELECTION_TINT_WEIGHT,
    _blend,
    _colour_group,
)
from mktsk.gui.taskrow import (
    _COUNT_ROLE,
    _GROUP_TITLE_GAP,
    _GROUP_TITLE_PADDING,
    _MARKER_INSET,
    _MARKER_RADIUS,
    _group_chevron_cell,
    _group_hairline,
    _group_title_colour,
    _group_title_font,
    _hairline_colour,
    _row_background,
)
from mktsk.gui.theme import (
    GROUP_TITLE_LETTER_SPACING,
    GROUP_TITLE_WEIGHT,
    ThemeMode,
    apply_theme_mode,
    group_title_family,
)
from tests.gui_helpers import (
    find_task,
    render_row,
    row_background,
    select_task,
    task_listing,
)

SHORT_TITLE = "Fix"
OTHER_TITLE = "Check"

_SELECTED = (
    QStyle.StateFlag.State_Enabled
    | QStyle.StateFlag.State_Selected
    | QStyle.StateFlag.State_Active
)
_UNSELECTED = QStyle.StateFlag.State_Enabled


def _selected_row(window, tmp_path, make_task):
    """The listing of one task with its row selected, and that row rendered."""
    file = make_task(tmp_path, "260918", SHORT_TITLE)
    window.navigate_to(tmp_path)
    listing = select_task(window, file)
    image = render_row(listing, listing.currentItem(), _SELECTED)
    return listing, image


def _highlight(listing):
    """The colour the indicator rail and the lines are painted in."""
    return listing.viewport().palette().color(QPalette.ColorRole.Highlight)


def _tint(listing):
    """The faint colour a selected row is filled with."""
    palette = listing.viewport().palette()
    return selection._blend(
        palette.color(QPalette.ColorRole.Base),
        palette.color(QPalette.ColorRole.Highlight),
        selection._SELECTION_TINT_WEIGHT,
    )


def _arm(listing):
    """The whole width a line paints: the rail's thickness plus its reach."""
    return selection._SELECTION_INDICATOR_WIDTH + selection._ROW_LINE_REACH


def _assert_bracket(listing, image):
    """Asserts the lines bracket the row at the rail's two extremes.

    The top line starts at the rail's first pixel row and the bottom one ends
    at its last, both run from the left edge to the end of the arm and no
    further, in the colour and the thickness of the rail.
    """
    highlight = _highlight(listing)
    tint = _tint(listing)
    thickness = selection._SELECTION_INDICATOR_WIDTH
    reach = _arm(listing)
    rows = range(thickness)
    bottom = range(image.height() - thickness, image.height())

    for x in range(reach):
        assert all(image.pixelColor(x, y) == highlight for y in rows)
        assert all(image.pixelColor(x, y) == highlight for y in bottom)
    assert image.pixelColor(reach, 0) == tint
    assert image.pixelColor(reach, image.height() - 1) == tint
    assert not any(
        image.pixelColor(x, y) == highlight
        for y in range(image.height())
        for x in range(reach, image.width())
    )


def test_the_lines_of_a_selected_row_carry_the_indicator_colour_and_thickness(
    window, tmp_path, make_task
):
    listing, image = _selected_row(window, tmp_path, make_task)
    highlight = _highlight(listing)
    tint = _tint(listing)
    thickness = selection._SELECTION_INDICATOR_WIDTH
    probe = _arm(listing) - 1

    # the indicator keeps its colour at the middle of the left edge
    assert image.pixelColor(0, image.height() // 2) == highlight
    # the top line starts at the rail's first pixel row, as thick as the rail
    for y in range(thickness):
        assert image.pixelColor(probe, y) == highlight
    assert image.pixelColor(probe, thickness) == tint
    # and the bottom line ends at the rail's last pixel row
    for y in range(image.height() - thickness, image.height()):
        assert image.pixelColor(probe, y) == highlight
    assert image.pixelColor(probe, image.height() - thickness - 1) == tint


def test_the_lines_of_a_selected_row_bracket_it_at_the_rails_extremes(
    window, tmp_path, make_task
):
    listing, image = _selected_row(window, tmp_path, make_task)

    _assert_bracket(listing, image)


def test_the_arm_of_the_lines_is_the_rail_thickness_plus_the_reach(
    window, tmp_path, make_task
):
    listing, image = _selected_row(window, tmp_path, make_task)
    highlight = _highlight(listing)
    tint = _tint(listing)
    reach = _arm(listing)

    assert reach < image.width()
    # the last pixel of the arm is inked on both lines...
    assert image.pixelColor(reach - 1, 0) == highlight
    assert image.pixelColor(reach - 1, image.height() - 1) == highlight
    # ...and the pixel past it is not
    assert image.pixelColor(reach, 0) == tint
    assert image.pixelColor(reach, image.height() - 1) == tint


def test_the_lines_bracket_a_row_with_and_without_the_action_bar_line(
    window, tmp_path, make_task
):
    file = make_task(tmp_path, "260918", SHORT_TITLE)
    other = make_task(tmp_path, "260919", OTHER_TITLE)
    window.navigate_to(tmp_path)
    listing = select_task(window, file)
    with_band = render_row(listing, listing.currentItem(), _SELECTED)
    without_band = render_row(listing, find_task(window, other), _SELECTED)

    # one row carries the band the action bar opens, the other has no line
    # for it, and the two bracket the same way at the rail's two ends
    assert (
        with_band.height() - without_band.height()
        == listing.delegate.accordion_height
    )
    _assert_bracket(listing, with_band)
    _assert_bracket(listing, without_band)


def test_an_unselected_row_carries_no_lines(window, tmp_path, make_task):
    file = make_task(tmp_path, "260918", SHORT_TITLE)
    window.navigate_to(tmp_path)
    listing = task_listing(window)
    highlight = _highlight(listing)
    image = render_row(listing, find_task(window, file), _UNSELECTED)

    assert not any(
        image.pixelColor(x, y) == highlight
        for y in range(image.height())
        for x in range(image.width())
    )


def test_a_category_separator_row_carries_no_lines(window, tmp_path, make_task):
    make_task(tmp_path, "260918", SHORT_TITLE)
    window.navigate_to(tmp_path)
    listing = task_listing(window)
    highlight = _highlight(listing)
    tint = _tint(listing)
    heading = listing.item(0)

    # the heading takes the separator path, which paints no selection of its
    # own: no line, no rail and no tint reaches it
    assert heading.data(_COUNT_ROLE) is None
    image = render_row(listing, heading, _UNSELECTED)
    assert not any(
        image.pixelColor(x, y) in (highlight, tint)
        for y in range(image.height())
        for x in range(image.width())
    )


def test_the_indicator_of_a_selected_row_keeps_its_colour_and_its_width(
    window, tmp_path, make_task
):
    listing, image = _selected_row(window, tmp_path, make_task)
    highlight = _highlight(listing)
    tint = _tint(listing)
    thickness = selection._SELECTION_INDICATOR_WIDTH

    # the rail fills the left edge down the whole row, the lines inking the
    # corners its rounding leaves open...
    for y in range(image.height()):
        assert image.pixelColor(0, y) == highlight
    # ...is exactly as wide as it was, with the tint right beside it
    assert image.pixelColor(thickness - 1, image.height() // 2) == highlight
    assert image.pixelColor(thickness, image.height() // 2) == tint


# The background and title of a category row.


def test_blend_returns_the_endpoints_and_the_midpoint():
    base = QColor(10, 20, 30)
    text = QColor(110, 220, 230)

    assert _blend(base, text, 0.0) == base
    assert _blend(base, text, 1.0) == text
    assert _blend(base, text, 0.5) == QColor(60, 120, 130)


def test_blend_never_leaves_the_colour_range():
    base = QColor(0, 0, 0)
    text = QColor(255, 255, 255)

    for weight in (-0.5, 0.0, 0.03, 0.5, 0.97, 1.0, 1.5):
        blended = _blend(base, text, weight)
        for channel in (blended.red(), blended.green(), blended.blue()):
            assert 0 <= channel <= 255


def test_even_and_odd_task_rows_paint_no_background(window, tmp_path, make_task):
    make_task(tmp_path / "Veritas", "260918", "Foo")
    make_task(tmp_path / "Veritas", "260919", "Bar")
    window.navigate_to(tmp_path)
    listing = task_listing(window)

    brushes = [
        _row_background(listing.indexFromItem(listing.item(index)))
        for index in range(listing.count())
    ]

    assert len(brushes) == 3
    assert all(brush.style() == Qt.BrushStyle.NoBrush for brush in brushes)


class _NoSelectionStyle(QProxyStyle):
    """A style that paints no selection of its own."""

    def drawControl(self, element, option, painter, widget=None):
        if element == QStyle.ControlElement.CE_ItemViewItem and (
            option.state & QStyle.StateFlag.State_Selected
        ):
            return
        super().drawControl(element, option, painter, widget)

    def drawPrimitive(self, element, option, painter, widget=None):
        if element == QStyle.PrimitiveElement.PE_PanelItemViewItem and (
            option.state & QStyle.StateFlag.State_Selected
        ):
            return
        super().drawPrimitive(element, option, painter, widget)


@pytest.fixture
def no_selection_style(qapp):
    """Puts a style that paints no selection on the application."""
    name = qapp.style().objectName()
    qapp.setStyle(_NoSelectionStyle(QStyleFactory.create(name)))
    yield
    style = QStyleFactory.create(name)
    if style is not None:
        qapp.setStyle(style)


def test_a_selected_row_is_tinted(
    no_selection_style, window, tmp_path, make_task
):
    make_task(tmp_path, "260918", "Foo")
    make_task(tmp_path, "260919", "Bar")
    window.navigate_to(tmp_path)
    listing = task_listing(window)
    item = listing.item(1)
    base = listing.viewport().palette().color(QPalette.ColorRole.Base)
    group = _colour_group(_SELECTED)
    palette = listing.viewport().palette()
    tint = _blend(
        palette.color(group, QPalette.ColorRole.Base),
        palette.color(group, QPalette.ColorRole.Highlight),
        _SELECTION_TINT_WEIGHT,
    )

    # a selected row carries the selection of the delegate, and the style
    # paints no selection of its own to cover that
    assert row_background(render_row(listing, item, _SELECTED)) == tint
    assert tint != base


def test_the_group_row_keeps_the_task_text_and_paints_no_band(
    window, tmp_path, make_task
):
    make_task(tmp_path / "Veritas", "260918", "Foo")
    window.navigate_to(tmp_path)
    listing = task_listing(window)
    heading = listing.item(0)
    base = listing.viewport().palette().color(QPalette.ColorRole.Base)

    image = render_row(listing, heading, QStyle.StateFlag.State_None)
    # the row behind the title and its hairline is the plain palette base
    assert row_background(image) == base
    assert (
        _row_background(listing.indexFromItem(heading)).style()
        == Qt.BrushStyle.NoBrush
    )

    option = QStyleOptionViewItem()
    listing.delegate.initStyleOption(option, listing.indexFromItem(heading))
    assert not option.font.bold()
    # the title is capitalised at paint time, not in the stored item text
    assert heading.text() == "Veritas"


def test_a_group_title_is_painted_in_mono_uppercase_and_semibold():
    font = _group_title_font(QApplication.font())

    assert font.family() == group_title_family()
    assert font.capitalization() == QFont.Capitalization.AllUppercase
    assert font.weight() == GROUP_TITLE_WEIGHT
    assert font.letterSpacingType() == QFont.SpacingType.AbsoluteSpacing
    # Qt stores the spacing in fixed point, so the value comes back rounded
    assert font.letterSpacing() == pytest.approx(
        GROUP_TITLE_LETTER_SPACING, abs=0.02
    )


def test_a_group_hairline_stops_before_the_destination_dot():
    rect = QRect(0, 0, 200, 30)

    line = _group_hairline(rect, 40, 0, True)
    dot_left = rect.right() - _MARKER_INSET - int(_MARKER_RADIUS)

    assert line.left() == (
        rect.left()
        + _GROUP_TITLE_PADDING
        + _group_chevron_cell(rect).width()
        + _GROUP_TITLE_GAP
        + 40
        + _GROUP_TITLE_GAP
    )
    assert line.right() < dot_left
    assert line.height() == 1


def test_a_group_hairline_runs_to_the_edge_without_a_destination_dot():
    rect = QRect(0, 0, 200, 30)

    line = _group_hairline(rect, 40, 0, False)

    assert line.left() == (
        rect.left()
        + _GROUP_TITLE_PADDING
        + _group_chevron_cell(rect).width()
        + _GROUP_TITLE_GAP
        + 40
        + _GROUP_TITLE_GAP
    )
    assert line.right() == rect.right()
    assert line.height() == 1


def test_a_theme_change_recolours_the_group_title_and_hairline_without_rebuilding(
    qapp, window, tmp_path, make_task
):
    make_task(tmp_path, "260918", "Foo")
    window.navigate_to(tmp_path)
    listing = task_listing(window)
    heading = listing.item(0)
    try:
        apply_theme_mode(qapp, ThemeMode.LIGHT)
        light = (_group_title_colour(), _hairline_colour())
        apply_theme_mode(qapp, ThemeMode.DARK)
        dark = (_group_title_colour(), _hairline_colour())
    finally:
        apply_theme_mode(qapp, ThemeMode.LIGHT)

    assert light[0] != dark[0]
    assert light[1] != dark[1]
    assert listing.item(0) is heading


def test_the_separator_text_is_the_task_text_not_the_disabled_grey(
    window, tmp_path, make_task
):
    make_task(tmp_path, "260918", "Foo")
    window.navigate_to(tmp_path)
    listing = task_listing(window)
    recorder = _RecordingStyle(QStyleFactory.create(listing.style().objectName()))
    listing.setStyle(recorder)
    palette = QPalette(listing.viewport().palette())
    # the view hands a non-selectable separator a palette in the Disabled group,
    # which is where the style would otherwise read the grey text from
    palette.setCurrentColorGroup(QPalette.ColorGroup.Disabled)

    render_row(listing, listing.item(0), QStyle.StateFlag.State_None, palette)

    assert recorder.groups
    assert QPalette.ColorGroup.Disabled not in recorder.groups


class _RecordingStyle(QProxyStyle):
    """A style that records the palette group of every item it draws."""

    def __init__(self, base):
        super().__init__(base)
        self.groups = []

    def drawControl(self, element, option, painter, widget=None):
        if element == QStyle.ControlElement.CE_ItemViewItem:
            self.groups.append(option.palette.currentColorGroup())
        super().drawControl(element, option, painter, widget)
