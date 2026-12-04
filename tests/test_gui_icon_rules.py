"""Icon rules: one stroke, one grid, colour from tokens, one 16 px exception.

State tests only: no images are generated, saved or read.
"""

import pytest
from PySide6.QtCore import QSize
from PySide6.QtGui import QColor, QIcon, QPalette, QPixmap
from PySide6.QtWidgets import QWidget

from mktsk.gui.icons import (
    _ROW_ICON_SIZE,
    _draw_clip,
    _stroked_icon_at,
)
from mktsk.gui.theme import (
    Scheme,
    ThemeMode,
    apply_theme_mode,
    build_palette,
    tokens_for,
)
from mktsk.gui.titlebar import TitleBar


def test_row_icon_size_is_sixteen():
    assert _ROW_ICON_SIZE == 16


def test_clip_icon_is_row_icon_size_square(qapp):
    icon = _stroked_icon_at(QColor("black"), _draw_clip, _ROW_ICON_SIZE)
    pixmap = icon.pixmap(QSize(_ROW_ICON_SIZE, _ROW_ICON_SIZE))
    assert pixmap.width() == _ROW_ICON_SIZE
    assert pixmap.height() == _ROW_ICON_SIZE


@pytest.mark.parametrize("scheme", list(Scheme))
def test_disabled_accent_equals_text_muted(scheme):
    palette = build_palette(tokens_for(scheme))
    disabled = QPalette.ColorGroup.Disabled
    assert palette.color(disabled, QPalette.ColorRole.Accent) == QColor(
        tokens_for(scheme).text_muted
    )


@pytest.mark.parametrize("scheme", list(Scheme))
def test_danger_token_exists_in_both_schemes(scheme):
    tokens = tokens_for(scheme)
    assert hasattr(tokens, "danger")
    assert tokens.color("danger").isValid()


@pytest.mark.parametrize("scheme", list(Scheme))
def test_close_button_hover_colour_is_the_danger_token(qapp, qtbot, scheme):
    apply_theme_mode(qapp, ThemeMode(scheme.value))
    window = QWidget()
    window.setWindowTitle("Example task")
    window.setWindowIcon(QIcon(QPixmap(16, 16)))
    bar = TitleBar(window)
    qtbot.addWidget(bar)
    expected = tokens_for(scheme).color("danger")
    assert bar.close_button._hover_color == expected


def test_clip_colour_is_the_palette_text_token(qapp):
    palette = qapp.palette()
    # the unselected clip is coloured from ButtonText, which build_palette maps
    # from the text token, so it follows the scheme with nothing written down
    assert palette.color(QPalette.ColorRole.ButtonText) == palette.color(
        QPalette.ColorRole.Text
    )


@pytest.mark.parametrize("scheme", list(Scheme))
def test_clip_colour_follows_scheme_change(qapp, scheme):
    apply_theme_mode(qapp, ThemeMode(scheme.value))
    tokens = tokens_for(scheme)
    palette = qapp.palette()
    assert palette.color(QPalette.ColorRole.ButtonText) == QColor(tokens.text)
