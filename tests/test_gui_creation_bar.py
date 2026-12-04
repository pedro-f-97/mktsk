"""The creation bar: its common background and the Create icon inside the field.

The tests read state and geometry, never pixels.
"""

from freezegun import freeze_time
from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication, QLineEdit, QWidget

from mktsk.gui.icons import _ICON_SIZE, _draw_create, _icon_button
from mktsk.gui.window import (
    _CREATE_BAR_BACKGROUND_ROLE,
    _CREATE_BAR_GAP,
    _CREATE_BAR_PADDING,
    _CREATE_BUTTON_WIDTH,
    _title_field_underline,
)


def _leading_ink(icon):
    """The first painted pixel of an icon, which is its stroke colour."""
    image = icon.pixmap(QSize(_ICON_SIZE, _ICON_SIZE)).toImage()
    for y in range(image.height()):
        for x in range(image.width()):
            color = image.pixelColor(x, y)
            if color.alpha() > 0:
                return color
    raise AssertionError("the icon has no ink")


def test_the_creation_bar_paints_the_common_background(window, qapp):
    assert window.bottom_bar.autoFillBackground() is True
    assert window.bottom_bar.backgroundRole() == _CREATE_BAR_BACKGROUND_ROLE

    original = qapp.palette()
    try:
        distinctive = QColor("#7a1fa2")
        palette = QPalette()
        palette.setColor(_CREATE_BAR_BACKGROUND_ROLE, distinctive)
        qapp.setPalette(palette)
        QApplication.processEvents()
        assert (
            window.bottom_bar.palette().color(_CREATE_BAR_BACKGROUND_ROLE)
            == distinctive
        )
    finally:
        qapp.setPalette(original)


def test_the_create_button_lives_inside_the_title_field(window):
    QApplication.processEvents()
    assert window.create_button.parent() is window.title_input

    field = window.title_input
    button = window.create_button
    field_rect = field.rect()
    button_geo = button.geometry()

    # the button lies fully inside the field
    assert button_geo.left() >= field_rect.left()
    assert button_geo.top() >= field_rect.top()
    assert button_geo.right() <= field_rect.right()
    assert button_geo.bottom() <= field_rect.bottom()

    # flush to the right inner edge: the right gap matches the top and bottom
    # gaps (the zero-margin layout makes all three zero)
    right_gap = field_rect.right() - button_geo.right()
    top_gap = button_geo.top() - field_rect.top()
    bottom_gap = field_rect.bottom() - button_geo.bottom()
    assert abs(right_gap - top_gap) <= 1
    assert abs(right_gap - bottom_gap) <= 1


def test_the_title_field_reserves_room_for_the_button_and_stays_short(window):
    field = window.title_input
    button = window.create_button

    assert field.textMargins().right() >= button.sizeHint().width()
    # the field is not taller than a plain line edit: the button fits inside
    assert field.sizeHint().height() <= QLineEdit().sizeHint().height()


def test_the_title_field_has_no_frame_or_fill_and_only_a_hairline_under_it(window):
    field = window.title_input

    assert field.hasFrame() is False
    assert field.autoFillBackground() is False
    assert _title_field_underline(QRect(0, 0, 120, 24)) == QRect(0, 23, 120, 1)


def test_the_create_icon_follows_the_palette(qapp):
    light = QWidget()
    dark = QWidget()
    light_palette = light.palette()
    light_palette.setColor(QPalette.ColorRole.ButtonText, QColor("#000000"))
    light.setPalette(light_palette)
    dark_palette = dark.palette()
    dark_palette.setColor(QPalette.ColorRole.ButtonText, QColor("#ffffff"))
    dark.setPalette(dark_palette)

    light_button = _icon_button(light, "Create (Enter)", _draw_create, "Create")
    dark_button = _icon_button(dark, "Create (Enter)", _draw_create, "Create")

    assert not light_button.icon().isNull()
    assert light_button.text() == ""
    assert light_button.toolTip() == "Create (Enter)"
    assert _leading_ink(light_button.icon()) != _leading_ink(dark_button.icon())


@freeze_time("2026-09-30")
def test_clicking_create_still_creates_the_task(window, qtbot, tmp_path, fake_open):
    window.navigate_to(tmp_path)
    qtbot.keyClicks(window.title_input, "Button Task")

    qtbot.mouseClick(window.create_button, Qt.MouseButton.LeftButton)

    file = tmp_path / "260930 - ButtonTask" / "ButtonTask.md"
    assert file.is_file()
    assert fake_open == [file]
    assert window.title_input.text() == ""


@freeze_time("2026-09-30")
def test_enter_in_the_field_still_creates_the_task(window, qtbot, tmp_path, fake_open):
    window.navigate_to(tmp_path)
    qtbot.keyClicks(window.title_input, "Enter Task")

    window.title_input.setFocus()
    qtbot.keyClick(window.title_input, Qt.Key.Key_Return)

    file = tmp_path / "260930 - EnterTask" / "EnterTask.md"
    assert file.is_file()
    assert fake_open == [file]
    assert window.title_input.text() == ""


def test_the_create_button_is_wide_and_fills_the_field_height(window):
    QApplication.processEvents()
    window.show()
    QApplication.processEvents()

    button = window.create_button
    field = window.title_input

    assert button.width() == _CREATE_BUTTON_WIDTH
    assert abs(button.height() - field.height()) <= 1


def test_the_title_field_reserves_at_least_the_button_width(window):
    QApplication.processEvents()
    window.show()
    QApplication.processEvents()

    assert window.title_input.textMargins().right() >= _CREATE_BUTTON_WIDTH


def test_the_gap_below_the_bar_equals_create_bar_gap(window):
    QApplication.processEvents()
    window.show()
    QApplication.processEvents()

    bar = window.bottom_bar
    # the widget directly below the bar in the right panel grid layout is the
    # table splitter, which holds the tabs and the task table
    below = window.table_splitter

    bar_bottom = bar.mapTo(window, QPoint(0, bar.height())).y()
    below_top = below.mapTo(window, QPoint(0, 0)).y()

    assert abs((below_top - bar_bottom) - _CREATE_BAR_GAP) <= 1


def test_the_bar_height_is_unchanged_by_the_gap(window):
    QApplication.processEvents()
    window.show()
    QApplication.processEvents()

    bar = window.bottom_bar
    field = window.title_input

    assert abs(bar.height() - (field.height() + 2 * _CREATE_BAR_PADDING)) <= 1
