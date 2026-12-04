"""The task text and the group titles grow by the one tunable delta."""

import pytest
from PySide6.QtCore import QRect
from PySide6.QtGui import QFont, QFontDatabase, QFontMetrics
from PySide6.QtWidgets import QApplication, QStyleOptionViewItem

from mktsk.gui import theme
from mktsk.gui.taskrow import _COUNT_ROLE, _group_title_font
from tests.gui_helpers import find_task, painted_texts, row_texts, task_listing


def _base_points() -> float:
    """The point size the application font is drawn at."""
    return QApplication.font().pointSizeF()


def _heading(listing):
    """The first group row of a listing, which carries no task entry."""
    for index in range(listing.count()):
        item = listing.item(index)
        if item.data(_COUNT_ROLE) is None:
            return item

    raise AssertionError("the listing holds no group heading")


def _size_hint(listing, item):
    """The height the delegate asks for one row."""
    option = QStyleOptionViewItem()
    option.font = listing.font()
    option.widget = listing
    return listing.delegate.sizeHint(option, listing.indexFromItem(item)).height()


def test_task_text_and_group_titles_are_the_base_plus_the_delta(
    monkeypatch, window, tmp_path, make_task
):
    file = make_task(tmp_path / "Reports", "260918", "Fix")
    window.navigate_to(tmp_path)
    listing = task_listing(window)
    task = find_task(window, file)
    heading = _heading(listing)

    painted = painted_texts(monkeypatch, listing)
    task_texts = row_texts(painted, QRect(listing.visualItemRect(task)))
    heading_texts = row_texts(painted, QRect(listing.visualItemRect(heading)))
    mono_points = theme.mono_font(QApplication.font()).pointSizeF()

    # the task title is the second cell, after the date
    assert task_texts[1][3].pointSizeF() == pytest.approx(
        _base_points() + theme.TEXT_SIZE_DELTA_PT
    )
    assert heading_texts[0][3].pointSizeF() == pytest.approx(
        mono_points + theme.TEXT_SIZE_DELTA_PT
    )
    # the date keeps the metadata font, so the columns are untouched
    assert task_texts[0][3].pointSizeF() == pytest.approx(mono_points)

    # a font without a point size falls back to the system font before the delta
    pixel_font = QFont()
    pixel_font.setPixelSize(12)
    system_points = QFontDatabase.systemFont(
        QFontDatabase.SystemFont.GeneralFont
    ).pointSizeF()
    assert theme.text_font(pixel_font).pointSizeF() == pytest.approx(
        system_points + theme.TEXT_SIZE_DELTA_PT
    )


def test_a_row_size_hint_holds_the_larger_of_the_two_new_fonts(
    window, tmp_path, make_task
):
    file = make_task(tmp_path / "Reports", "260918", "Fix")
    window.navigate_to(tmp_path)
    listing = task_listing(window)
    task = find_task(window, file)
    heading = _heading(listing)
    app_font = QApplication.font()
    larger = max(
        QFontMetrics(theme.text_font(app_font)).height(),
        QFontMetrics(_group_title_font(app_font)).height(),
    )

    assert _size_hint(listing, task) >= larger
    assert _size_hint(listing, heading) >= larger
