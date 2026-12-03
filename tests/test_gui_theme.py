"""The theme mode setting: system, light and dark."""

from collections.abc import Callable

from PySide6.QtCore import QSize
from PySide6.QtGui import QColor, QPalette

from mktsk.gui.icons import (
    _ICON_SIZE,
    _draw_cross,
    _draw_plus,
    _IconButton,
    _stroked_icon,
)
from tests.gui_helpers import action_bar


def test_cached_icon_rebuilds_when_the_palette_changes(qapp, qtbot):
    original = QPalette(qapp.palette())
    button = _IconButton(None, "Probe", _draw_cross, "probe")
    qtbot.addWidget(button)
    before = button.icon().cacheKey()

    palette = QPalette(original)
    text = original.color(QPalette.ColorRole.ButtonText)
    palette.setColor(
        QPalette.ColorRole.ButtonText,
        QColor("#ffffff") if text.lightness() < 128 else QColor("#000000"),
    )
    try:
        qapp.setPalette(palette)
        qapp.processEvents()

        assert button.icon().cacheKey() != before
    finally:
        qapp.setPalette(original)


def test_a_palette_change_keeps_the_configured_icon_size(qapp, qtbot):
    original = QPalette(qapp.palette())
    button = _IconButton(None, "Probe", _draw_cross, "probe")
    qtbot.addWidget(button)
    small = QSize(12, 12)
    button.setIconSize(small)

    palette = QPalette(original)
    text = original.color(QPalette.ColorRole.ButtonText)
    palette.setColor(
        QPalette.ColorRole.ButtonText,
        QColor("#ffffff") if text.lightness() < 128 else QColor("#000000"),
    )
    try:
        qapp.setPalette(palette)
        qapp.processEvents()

        assert button.iconSize() == small
    finally:
        qapp.setPalette(original)


def test_the_resume_icon_follows_a_palette_change_without_a_hover(
    qapp, window, tmp_path, make_task
):
    file = make_task(tmp_path, "260918", "Foo")
    window.navigate_to(tmp_path)
    bar = action_bar(window, file)
    before = bar.resume_button.icon().pixmap(
        QSize(_ICON_SIZE, _ICON_SIZE)
    ).toImage()
    original = QPalette(qapp.palette())
    palette = QPalette(original)
    text = original.color(QPalette.ColorRole.ButtonText)
    palette.setColor(
        QPalette.ColorRole.ButtonText,
        QColor("#ffffff") if text.lightness() < 128 else QColor("#000000"),
    )
    try:
        qapp.setPalette(palette)
        qapp.processEvents()
        bar.set_reopening(False)
        after = bar.resume_button.icon().pixmap(
            QSize(_ICON_SIZE, _ICON_SIZE)
        ).toImage()

        assert after != before
    finally:
        qapp.setPalette(original)


def test_the_reopen_icon_follows_a_palette_change_without_a_hover(
    qapp, window, tmp_path, make_task
):
    file = make_task(tmp_path, "260918", "Foo")
    window.navigate_to(tmp_path)
    bar = action_bar(window, file)
    bar.set_reopening(True)
    before = bar.resume_button.icon().pixmap(
        QSize(_ICON_SIZE, _ICON_SIZE)
    ).toImage()
    original = QPalette(qapp.palette())
    palette = QPalette(original)
    text = original.color(QPalette.ColorRole.ButtonText)
    palette.setColor(
        QPalette.ColorRole.ButtonText,
        QColor("#ffffff") if text.lightness() < 128 else QColor("#000000"),
    )
    try:
        qapp.setPalette(palette)
        qapp.processEvents()
        after = bar.resume_button.icon().pixmap(
            QSize(_ICON_SIZE, _ICON_SIZE)
        ).toImage()

        assert after != before
    finally:
        qapp.setPalette(original)


def test_set_draw_renders_new_glyph_from_live_palette(qapp, qtbot):
    button = _IconButton(None, "Probe", _draw_cross, "probe")
    qtbot.addWidget(button)

    palette = button.palette()
    color = palette.color(QPalette.ColorRole.ButtonText)
    expected = _stroked_icon(color, _draw_plus).pixmap(
        QSize(_ICON_SIZE, _ICON_SIZE)
    ).toImage()

    button.set_draw(_draw_plus)

    actual = button.icon().pixmap(QSize(_ICON_SIZE, _ICON_SIZE)).toImage()
    assert actual == expected
    assert button._draw is _draw_plus


def test_init_installs_glyph_through_set_draw(qapp):
    calls: list[Callable] = []

    original_set_draw = _IconButton.set_draw

    def spy_set_draw(self, draw: Callable) -> None:
        calls.append(draw)
        return original_set_draw(self, draw)

    _IconButton.set_draw = spy_set_draw
    try:
        _IconButton(None, "Probe", _draw_cross, "probe")
    finally:
        _IconButton.set_draw = original_set_draw

    assert calls == [_draw_cross]
