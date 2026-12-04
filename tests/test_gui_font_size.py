"""The task text and the group titles grow by the one tunable delta."""

from pathlib import Path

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
    # the group title is a bit bigger than the task title
    assert heading_texts[0][3].pointSizeF() == pytest.approx(
        _base_points() + theme.GROUP_TITLE_SIZE_DELTA_PT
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


def test_group_titles_are_bold_while_task_text_keeps_its_weight(window):
    app_font = QApplication.font()

    assert _group_title_font(app_font).weight() == theme.GROUP_TITLE_WEIGHT
    assert theme.text_font(app_font).weight() == app_font.weight()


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


def test_ibm_plex_mono_semibold_face_is_registered(qapp, monkeypatch):
    """The bundled IBM Plex Mono SemiBold TTF is registered by load_fonts."""
    monkeypatch.setattr("mktsk.gui.theme._MONO_FAMILY", None)
    monkeypatch.setattr("mktsk.gui.theme._IBM_PLEX_FAMILY", None)

    family = theme.group_title_family()

    assert family is not None
    assert family != "CommitMono"
    assert family in QFontDatabase().families()


def test_group_title_resolves_to_real_semibold_not_synthesised(qapp, monkeypatch):
    """The group title font resolves to a real SemiBold face of the bundled family."""
    monkeypatch.setattr("mktsk.gui.theme._MONO_FAMILY", None)
    monkeypatch.setattr("mktsk.gui.theme._IBM_PLEX_FAMILY", None)

    family = theme.group_title_family()
    app_font = QApplication.font()
    font = _group_title_font(app_font)

    assert font.family() == family
    assert font.weight() == theme.GROUP_TITLE_WEIGHT
    # the bundled family exposes a real SemiBold style
    assert "SemiBold" in QFontDatabase.styles(family)
    # the DemiBold weight maps to the real SemiBold face, not a synthesis
    resolved = QFontDatabase.font(family, "SemiBold", int(font.pointSizeF()))
    assert resolved.weight() >= QFont.Weight.DemiBold


def test_task_text_and_metadata_fonts_are_unchanged(qapp):
    """The task text and metadata fonts still use Commit Mono / the app font."""
    app_font = QApplication.font()

    # the task title stays in the application font, grown by the delta
    task = theme.text_font(app_font)
    assert task.family() == app_font.family()
    assert task.weight() == app_font.weight()

    # the metadata columns stay in Commit Mono, normal weight
    mono = theme.mono_font(app_font)
    assert mono.family() == "CommitMono"
    assert mono.weight() == QFont.Weight.Normal


def test_group_title_family_falls_back_to_commit_mono_when_ibm_plex_missing(
    qapp, monkeypatch
):
    """group_title_family falls back to Commit Mono when IBM Plex fails to load."""
    monkeypatch.setattr("mktsk.gui.theme._MONO_FAMILY", None)
    monkeypatch.setattr("mktsk.gui.theme._IBM_PLEX_FAMILY", None)
    monkeypatch.setattr(
        "mktsk.gui.theme._IBM_PLEX_FILE",
        Path(__file__).resolve().parent / "does-not-exist.ttf",
    )

    family = theme.group_title_family()

    assert family == "CommitMono"


def test_group_title_font_uses_system_font_size_when_app_font_has_no_point_size(
    qapp,
):
    """The group title font falls back to the system font size for sizing."""
    pixel_font = QFont()
    pixel_font.setPixelSize(12)

    system_points = QFontDatabase.systemFont(
        QFontDatabase.SystemFont.GeneralFont
    ).pointSizeF()

    font = _group_title_font(pixel_font)

    assert font.pointSizeF() == pytest.approx(
        system_points + theme.GROUP_TITLE_SIZE_DELTA_PT
    )
