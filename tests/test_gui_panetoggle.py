"""The pane toggle: a continuous vertical line with an integrated chevron."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette, QPixmap
from PySide6.QtWidgets import QSizePolicy, QWidget

from mktsk.gui.panetoggle import PaneToggle
from mktsk.gui.window import _RAIL_PADDING


def _toggle_pixels(toggle: PaneToggle) -> list[list[bool]]:
    """Renders the toggle's current paint, one cell per logical pixel."""
    pixmap = QPixmap(toggle.size())
    pixmap.fill(Qt.GlobalColor.transparent)
    toggle.render(pixmap)
    image = pixmap.toImage()
    return [
        [image.pixelColor(x, y).alpha() > 0 for x in range(toggle.width())]
        for y in range(toggle.height())
    ]


def _leading_ink_colour(toggle: PaneToggle) -> QColor:
    """The first painted pixel of the toggle, which is its stroke colour."""
    pixmap = QPixmap(toggle.size())
    pixmap.fill(Qt.GlobalColor.transparent)
    toggle.render(pixmap)
    image = pixmap.toImage()
    for y in range(image.height()):
        for x in range(image.width()):
            color = image.pixelColor(x, y)
            if color.alpha() > 0:
                return color
    raise AssertionError("the toggle paints nothing")


def test_the_toggle_keeps_the_rail_width(window):
    toggle = window.toggle_button

    assert toggle.width() == (
        window.refresh_button.sizeHint().width() + 2 * _RAIL_PADDING
    )
    policy = toggle.sizePolicy()
    assert policy.horizontalPolicy() == QSizePolicy.Policy.Fixed
    assert policy.verticalPolicy() == QSizePolicy.Policy.Expanding


def test_the_toggle_paints_a_continuous_line_with_a_chevron(window):
    toggle = window.toggle_button

    shown = _toggle_pixels(toggle)
    assert any(any(row) for row in shown)

    height = len(shown)
    # a single vertical stroke runs the full height of the button
    best_column = max(
        range(toggle.width()),
        key=lambda x: sum(shown[y][x] for y in range(height)),
    )
    assert (
        sum(shown[y][best_column] for y in range(height)) > height * 3 // 4
    )

    toggle.set_points_right(True)
    hidden = _toggle_pixels(toggle)
    assert hidden != shown

    toggle.set_points_right(False)
    assert _toggle_pixels(toggle) == shown


def test_the_toggle_paint_follows_the_palette(qapp):
    light = QWidget()
    dark = QWidget()
    light_palette = light.palette()
    light_palette.setColor(QPalette.ColorRole.ButtonText, QColor("#000000"))
    light.setPalette(light_palette)
    dark_palette = dark.palette()
    dark_palette.setColor(QPalette.ColorRole.ButtonText, QColor("#ffffff"))
    dark.setPalette(dark_palette)

    light_button = PaneToggle(light)
    dark_button = PaneToggle(dark)
    light_button.setFixedSize(30, 200)
    dark_button.setFixedSize(30, 200)

    assert _leading_ink_colour(light_button) != _leading_ink_colour(dark_button)


def test_the_toggle_bar_is_transparent_and_paints_no_fill(window):
    toggle = window.toggle_button

    assert toggle.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground) is True
    assert toggle.testAttribute(Qt.WidgetAttribute.WA_NoSystemBackground) is True
    assert toggle.autoFillBackground() is False


def test_collapsing_and_expanding_follows_the_toggle_state(window):
    toggle = window.toggle_button

    assert toggle.toolTip() == "Hide panel"
    shown = _toggle_pixels(toggle)

    window.toggle_left_pane()

    assert toggle.toolTip() == "Show panel"
    hidden = _toggle_pixels(toggle)
    assert hidden != shown

    window.toggle_left_pane()

    assert toggle.toolTip() == "Hide panel"
    assert _toggle_pixels(toggle) == shown
