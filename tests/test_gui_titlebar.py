"""Tests for the TitleBar widget skeleton."""

import itertools
from typing import cast
from unittest.mock import Mock

from PySide6.QtCore import QEvent, QMargins, QPoint, QPointF, QSize, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QIcon,
    QImage,
    QMouseEvent,
    QPalette,
    QPixmap,
    QWindowStateChangeEvent,
)
from PySide6.QtWidgets import QApplication, QLabel, QToolButton, QWidget

from mktsk.gui.icons import (
    _ICON_SIZE,
    _draw_maximize,
    _draw_restore,
    _IconButton,
    _stroked_icon,
)
from mktsk.gui.titlebar import (
    TITLE_FONT_DELTA_PT,
    TITLE_LEFT_MARGIN,
    TITLEBAR_HEIGHT,
    TitleBar,
)


def _mouse_event(event_type, button, buttons):
    """Builds a mouse event with an explicit pressed-button state."""
    return QMouseEvent(
        event_type,
        QPointF(),
        QPointF(),
        button,
        buttons,
        Qt.KeyboardModifier.NoModifier,
    )


def _send(bar, event_type, button, buttons):
    """Builds a mouse event and sends it straight to the bar."""
    QApplication.sendEvent(bar, _mouse_event(event_type, button, buttons))


def _patch_window_handle(window, monkeypatch):
    """Patches windowHandle to return a mock handle and returns it."""
    handle = Mock()
    monkeypatch.setattr(window, "windowHandle", lambda: handle)
    return handle


def _render(draw, color=None):
    """Renders an icon drawer to an image, like the icon tests do."""
    if color is None:
        color = QColor("#000000")
    icon = _stroked_icon(color, draw)
    return icon.pixmap(QSize(_ICON_SIZE, _ICON_SIZE)).toImage()


def _icon_image(button):
    """The image currently shown by an icon button."""
    return button.icon().pixmap(QSize(_ICON_SIZE, _ICON_SIZE)).toImage()


def _text_color(button):
    """The colour an icon button draws its icon in."""
    return button.palette().color(QPalette.ColorRole.ButtonText)


def test_titlebar_icon_label_exists(qapp, qtbot):
    window = QWidget()
    window.setWindowTitle("Example task")
    window.setWindowIcon(QIcon(QPixmap(16, 16)))

    bar = TitleBar(window)
    qtbot.addWidget(bar)

    icon_label = bar.findChild(QLabel, "titlebar-icon")
    assert icon_label is not None
    assert icon_label.pixmap() is not None
    assert not icon_label.pixmap().isNull()


def test_titlebar_title_label_matches_window(qapp, qtbot):
    window = QWidget()
    window.setWindowTitle("Example task")
    window.setWindowIcon(QIcon(QPixmap(16, 16)))

    bar = TitleBar(window)
    qtbot.addWidget(bar)

    title_label = bar.findChild(QLabel, "titlebar-title")
    assert title_label is not None
    assert title_label.text() == "Example task"


def test_titlebar_three_buttons(qapp, qtbot):
    window = QWidget()
    window.setWindowTitle("Example task")
    window.setWindowIcon(QIcon(QPixmap(16, 16)))

    bar = TitleBar(window)
    qtbot.addWidget(bar)

    layout = bar.layout()
    assert layout is not None
    assert layout.spacing() == 0
    assert layout.contentsMargins() == QMargins(4, 0, 0, 0)

    expected = (
        ("titlebar-minimize", "Minimize"),
        ("titlebar-maximize", "Maximize"),
        ("titlebar-close", "Close"),
    )
    for name, tooltip in expected:
        button = bar.findChild(QToolButton, name)
        assert button is not None
        assert button.toolTip() == tooltip


def test_titlebar_settings_button_exists(qapp, qtbot):
    window = QWidget()
    window.setWindowTitle("Example task")
    window.setWindowIcon(QIcon(QPixmap(16, 16)))

    bar = TitleBar(window)
    qtbot.addWidget(bar)

    button = bar.findChild(QToolButton, "titlebar-settings")
    assert button is not None
    assert button.toolTip() == "Settings"
    assert button.accessibleName() == "Settings"


def test_titlebar_settings_menu_opens_on_click(qapp, qtbot):
    window = QWidget()
    window.setWindowTitle("Example task")
    window.setWindowIcon(QIcon(QPixmap(16, 16)))

    bar = TitleBar(window)
    qtbot.addWidget(bar)

    qtbot.mouseClick(bar.settings_button, Qt.MouseButton.LeftButton)
    assert bar.settings_menu.isVisible()

    texts = [action.text() for action in bar.settings_menu.actions()]
    assert texts == ["Keyboard shortcuts..."]


def test_titlebar_settings_menu_can_hold_future_entries(qapp, qtbot):
    window = QWidget()
    window.setWindowTitle("Example task")
    window.setWindowIcon(QIcon(QPixmap(16, 16)))

    bar = TitleBar(window)
    qtbot.addWidget(bar)

    bar.settings_menu.addAction("Appearance...")

    qtbot.mouseClick(bar.settings_button, Qt.MouseButton.LeftButton)
    assert bar.settings_menu.isVisible()

    texts = [action.text() for action in bar.settings_menu.actions()]
    assert texts == ["Keyboard shortcuts...", "Appearance..."]


def test_titlebar_fixed_height(qapp, qtbot):
    window = QWidget()
    window.setWindowTitle("Example task")
    window.setWindowIcon(QIcon(QPixmap(16, 16)))

    bar = TitleBar(window)
    qtbot.addWidget(bar)

    assert bar.height() == TITLEBAR_HEIGHT


def test_minimize_button_calls_show_minimized(qapp, qtbot, monkeypatch):
    window = QWidget()
    window.setWindowTitle("Example task")
    window.setWindowIcon(QIcon(QPixmap(16, 16)))

    show_minimized = Mock()
    monkeypatch.setattr(window, "showMinimized", show_minimized)

    bar = TitleBar(window)
    qtbot.addWidget(bar)

    qtbot.mouseClick(bar.minimize_button, Qt.MouseButton.LeftButton)
    show_minimized.assert_called_once()


def test_maximize_button_calls_show_maximized_when_normal(qapp, qtbot, monkeypatch):
    window = QWidget()
    window.setWindowTitle("Example task")
    window.setWindowIcon(QIcon(QPixmap(16, 16)))

    show_maximized = Mock()
    monkeypatch.setattr(window, "showMaximized", show_maximized)

    bar = TitleBar(window)
    qtbot.addWidget(bar)

    qtbot.mouseClick(bar.maximize_button, Qt.MouseButton.LeftButton)
    show_maximized.assert_called_once()


def test_maximize_button_calls_show_normal_when_maximized(qapp, qtbot, monkeypatch):
    window = QWidget()
    window.setWindowTitle("Example task")
    window.setWindowIcon(QIcon(QPixmap(16, 16)))
    window.setWindowState(Qt.WindowState.WindowMaximized)

    show_normal = Mock()
    monkeypatch.setattr(window, "showNormal", show_normal)

    bar = TitleBar(window)
    qtbot.addWidget(bar)

    qtbot.mouseClick(bar.maximize_button, Qt.MouseButton.LeftButton)
    show_normal.assert_called_once()


def test_close_button_calls_close(qapp, qtbot, monkeypatch):
    window = QWidget()
    window.setWindowTitle("Example task")
    window.setWindowIcon(QIcon(QPixmap(16, 16)))

    close = Mock()
    monkeypatch.setattr(window, "close", close)

    bar = TitleBar(window)
    qtbot.addWidget(bar)

    qtbot.mouseClick(bar.close_button, Qt.MouseButton.LeftButton)
    close.assert_called_once()


def test_maximize_button_matches_window_state(qapp, qtbot):
    window = QWidget()
    window.setWindowTitle("Example task")
    window.setWindowIcon(QIcon(QPixmap(16, 16)))

    bar = TitleBar(window)
    qtbot.addWidget(bar)

    # normal: maximize icon and tooltip
    assert bar.maximize_button.toolTip() == "Maximize"
    normal_image = _icon_image(bar.maximize_button)
    assert normal_image == _render(_draw_maximize, _text_color(bar.maximize_button))

    # maximized: restore icon and tooltip, a different icon
    window.setWindowState(Qt.WindowState.WindowMaximized)
    qapp.sendEvent(window, QWindowStateChangeEvent(Qt.WindowState.WindowNoState))

    assert bar.maximize_button.toolTip() == "Restore"
    maximized_image = _icon_image(bar.maximize_button)
    assert maximized_image == _render(_draw_restore, _text_color(bar.maximize_button))
    assert maximized_image != normal_image


def test_maximize_button_follows_outside_state_change(qapp, qtbot):
    window = QWidget()
    window.setWindowTitle("Example task")
    window.setWindowIcon(QIcon(QPixmap(16, 16)))

    bar = TitleBar(window)
    qtbot.addWidget(bar)

    assert bar.maximize_button.toolTip() == "Maximize"
    normal_image = _icon_image(bar.maximize_button)

    # maximized from outside: switches to restore without a click
    window.setWindowState(Qt.WindowState.WindowMaximized)
    qapp.sendEvent(window, QWindowStateChangeEvent(Qt.WindowState.WindowNoState))
    assert bar.maximize_button.toolTip() == "Restore"
    assert _icon_image(bar.maximize_button) == _render(
        _draw_restore, _text_color(bar.maximize_button)
    )
    assert _icon_image(bar.maximize_button) != normal_image

    # back to normal: switches back to maximize
    window.setWindowState(Qt.WindowState.WindowNoState)
    qapp.sendEvent(window, QWindowStateChangeEvent(Qt.WindowState.WindowMaximized))
    assert bar.maximize_button.toolTip() == "Maximize"
    assert _icon_image(bar.maximize_button) == normal_image


def test_titlebar_title_follows_window_title(qapp, qtbot):
    window = QWidget()
    window.setWindowTitle("Example task")
    window.setWindowIcon(QIcon(QPixmap(16, 16)))

    bar = TitleBar(window)
    qtbot.addWidget(bar)

    title_label = bar.findChild(QLabel, "titlebar-title")
    assert title_label is not None
    assert title_label.text() == "Example task"

    window.setWindowTitle("Another task")
    assert title_label.text() == "Another task"


def test_titlebar_title_keeps_last_of_two_changes(qapp, qtbot):
    window = QWidget()
    window.setWindowTitle("Example task")
    window.setWindowIcon(QIcon(QPixmap(16, 16)))

    bar = TitleBar(window)
    qtbot.addWidget(bar)

    title_label = bar.findChild(QLabel, "titlebar-title")
    assert title_label is not None

    window.setWindowTitle("First title")
    assert title_label.text() == "First title"
    window.setWindowTitle("Second title")
    assert title_label.text() == "Second title"


def test_titlebar_title_can_be_empty(qapp, qtbot):
    window = QWidget()
    window.setWindowTitle("Example task")
    window.setWindowIcon(QIcon(QPixmap(16, 16)))

    bar = TitleBar(window)
    qtbot.addWidget(bar)

    title_label = bar.findChild(QLabel, "titlebar-title")
    assert title_label is not None

    window.setWindowTitle("")
    assert title_label.text() == ""


def test_drag_press_then_move_calls_start_system_move_once(qapp, qtbot, monkeypatch):
    window = QWidget()
    window.setWindowTitle("Example task")
    window.setWindowIcon(QIcon(QPixmap(16, 16)))

    handle = _patch_window_handle(window, monkeypatch)
    bar = TitleBar(window)
    qtbot.addWidget(bar)

    _send(
        bar,
        QEvent.Type.MouseButtonPress,
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.LeftButton,
    )
    assert bar._drag_pending is True

    _send(
        bar, QEvent.Type.MouseMove, Qt.MouseButton.NoButton, Qt.MouseButton.LeftButton
    )
    assert bar._drag_pending is False
    handle.startSystemMove.assert_called_once()


def test_move_without_press_does_not_call_start_system_move(qapp, qtbot, monkeypatch):
    window = QWidget()
    window.setWindowTitle("Example task")
    window.setWindowIcon(QIcon(QPixmap(16, 16)))

    handle = _patch_window_handle(window, monkeypatch)
    bar = TitleBar(window)
    qtbot.addWidget(bar)

    _send(
        bar, QEvent.Type.MouseMove, Qt.MouseButton.NoButton, Qt.MouseButton.LeftButton
    )
    handle.startSystemMove.assert_not_called()


def test_two_moves_after_one_press_call_start_system_move_once(
    qapp, qtbot, monkeypatch
):
    window = QWidget()
    window.setWindowTitle("Example task")
    window.setWindowIcon(QIcon(QPixmap(16, 16)))

    handle = _patch_window_handle(window, monkeypatch)
    bar = TitleBar(window)
    qtbot.addWidget(bar)

    _send(
        bar,
        QEvent.Type.MouseButtonPress,
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.LeftButton,
    )
    _send(
        bar, QEvent.Type.MouseMove, Qt.MouseButton.NoButton, Qt.MouseButton.LeftButton
    )
    _send(
        bar, QEvent.Type.MouseMove, Qt.MouseButton.NoButton, Qt.MouseButton.LeftButton
    )
    handle.startSystemMove.assert_called_once()


def test_press_release_then_move_does_not_call_start_system_move(
    qapp, qtbot, monkeypatch
):
    window = QWidget()
    window.setWindowTitle("Example task")
    window.setWindowIcon(QIcon(QPixmap(16, 16)))

    handle = _patch_window_handle(window, monkeypatch)
    bar = TitleBar(window)
    qtbot.addWidget(bar)

    _send(
        bar,
        QEvent.Type.MouseButtonPress,
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.LeftButton,
    )
    _send(
        bar,
        QEvent.Type.MouseButtonRelease,
        Qt.MouseButton.NoButton,
        Qt.MouseButton.NoButton,
    )
    _send(
        bar, QEvent.Type.MouseMove, Qt.MouseButton.NoButton, Qt.MouseButton.LeftButton
    )
    assert bar._drag_pending is False
    handle.startSystemMove.assert_not_called()


def test_right_button_press_then_move_does_not_call_start_system_move(
    qapp, qtbot, monkeypatch
):
    window = QWidget()
    window.setWindowTitle("Example task")
    window.setWindowIcon(QIcon(QPixmap(16, 16)))

    handle = _patch_window_handle(window, monkeypatch)
    bar = TitleBar(window)
    qtbot.addWidget(bar)

    _send(
        bar,
        QEvent.Type.MouseButtonPress,
        Qt.MouseButton.RightButton,
        Qt.MouseButton.RightButton,
    )
    _send(
        bar, QEvent.Type.MouseMove, Qt.MouseButton.NoButton, Qt.MouseButton.LeftButton
    )
    handle.startSystemMove.assert_not_called()


def test_drag_with_no_window_handle_does_not_raise(qapp, qtbot, monkeypatch):
    window = QWidget()
    window.setWindowTitle("Example task")
    window.setWindowIcon(QIcon(QPixmap(16, 16)))

    monkeypatch.setattr(window, "windowHandle", lambda: None)
    bar = TitleBar(window)
    qtbot.addWidget(bar)

    _send(
        bar,
        QEvent.Type.MouseButtonPress,
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.LeftButton,
    )
    _send(
        bar, QEvent.Type.MouseMove, Qt.MouseButton.NoButton, Qt.MouseButton.LeftButton
    )
    assert bar._drag_pending is False


def test_double_click_toggles_maximized_and_normal(qapp, qtbot, monkeypatch):
    window = QWidget()
    window.setWindowTitle("Example task")
    window.setWindowIcon(QIcon(QPixmap(16, 16)))

    show_maximized = Mock()
    show_normal = Mock()
    monkeypatch.setattr(window, "showMaximized", show_maximized)
    monkeypatch.setattr(window, "showNormal", show_normal)
    monkeypatch.setattr(window, "isMaximized", Mock(return_value=False))

    bar = TitleBar(window)
    qtbot.addWidget(bar)

    _send(
        bar,
        QEvent.Type.MouseButtonDblClick,
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.LeftButton,
    )
    show_maximized.assert_called_once()
    show_normal.assert_not_called()

    monkeypatch.setattr(window, "isMaximized", Mock(return_value=True))
    _send(
        bar,
        QEvent.Type.MouseButtonDblClick,
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.LeftButton,
    )
    show_normal.assert_called_once()


def test_double_click_right_button_does_nothing(qapp, qtbot, monkeypatch):
    window = QWidget()
    window.setWindowTitle("Example task")
    window.setWindowIcon(QIcon(QPixmap(16, 16)))

    show_maximized = Mock()
    show_normal = Mock()
    monkeypatch.setattr(window, "showMaximized", show_maximized)
    monkeypatch.setattr(window, "showNormal", show_normal)

    bar = TitleBar(window)
    qtbot.addWidget(bar)

    _send(
        bar,
        QEvent.Type.MouseButtonDblClick,
        Qt.MouseButton.RightButton,
        Qt.MouseButton.RightButton,
    )
    show_maximized.assert_not_called()
    show_normal.assert_not_called()


def test_titlebar_title_left_margin(qapp, qtbot):
    window = QWidget()
    window.setWindowTitle("Example task")
    window.setWindowIcon(QIcon(QPixmap(16, 16)))

    bar = TitleBar(window)
    qtbot.addWidget(bar)

    title_label = bar.findChild(QLabel, "titlebar-title")
    assert title_label is not None
    assert title_label.contentsMargins() == QMargins(TITLE_LEFT_MARGIN, 0, 0, 0)


def test_titlebar_title_font_is_larger(qapp, qtbot):
    window = QWidget()
    window.setWindowTitle("Example task")
    window.setWindowIcon(QIcon(QPixmap(16, 16)))

    bar = TitleBar(window)
    qtbot.addWidget(bar)

    title_label = bar.findChild(QLabel, "titlebar-title")
    assert title_label is not None

    reference = QLabel()
    title_font = title_label.font()
    reference_font = reference.font()
    if title_font.pointSize() > 0:
        assert title_font.pointSize() == reference_font.pointSize() + int(
            TITLE_FONT_DELTA_PT
        )
    else:
        assert title_font.pixelSize() == reference_font.pixelSize() + 2


def test_titlebar_title_stays_within_bar_height(qapp, qtbot):
    window = QWidget()
    window.setWindowTitle("Example task")
    window.setWindowIcon(QIcon(QPixmap(16, 16)))

    bar = TitleBar(window)
    qtbot.addWidget(bar)

    assert bar.height() == TITLEBAR_HEIGHT

    title_label = bar.findChild(QLabel, "titlebar-title")
    assert title_label is not None
    assert title_label.sizeHint().height() <= TITLEBAR_HEIGHT


def test_titlebar_title_text_is_preserved(qapp, qtbot):
    window = QWidget()
    window.setWindowTitle("Example task")
    window.setWindowIcon(QIcon(QPixmap(16, 16)))

    bar = TitleBar(window)
    qtbot.addWidget(bar)

    title_label = bar.findChild(QLabel, "titlebar-title")
    assert title_label is not None
    assert title_label.text() == "Example task"


def test_titlebar_title_font_grows_by_pixels_when_pixel_sized(qapp, qtbot, monkeypatch):
    window = QWidget()
    window.setWindowTitle("Example task")
    window.setWindowIcon(QIcon(QPixmap(16, 16)))

    monkeypatch.setattr(QFont, "pointSize", lambda self: -1)

    bar = TitleBar(window)
    qtbot.addWidget(bar)

    title_label = bar.findChild(QLabel, "titlebar-title")
    assert title_label is not None
    assert title_label.font().pointSize() <= 0
    assert title_label.font().pixelSize() == 1


def test_title_bar_flush_with_window_edges(qapp, window):
    """The title bar sits at (0, 0) and spans the full window width."""
    qapp.processEvents()
    bar = window.title_bar

    assert bar.geometry().x() == 0
    assert bar.geometry().y() == 0
    assert bar.geometry().width() == window.width()


def test_buttons_span_full_bar_height_and_touch(qapp, window):
    """Buttons span the full bar height, are flush top/right, and touch each other."""
    qapp.processEvents()
    bar = window.title_bar
    minimize = bar.minimize_button
    maximize = bar.maximize_button
    close = bar.close_button

    assert close.geometry().right() == bar.geometry().right()
    assert close.geometry().top() == bar.geometry().top()
    assert minimize.geometry().height() == bar.height()
    assert maximize.geometry().height() == bar.height()
    assert close.geometry().height() == bar.height()
    # neighbours touch: no gap between buttons
    assert maximize.geometry().left() - minimize.geometry().right() == 1
    assert close.geometry().left() - maximize.geometry().right() == 1


def test_click_at_button_top_edge_triggers_signal(qtbot, monkeypatch):
    """A click at a button's top edge triggers its signal; the window does not close."""
    window = QWidget()
    window.setWindowTitle("Example task")
    window.setWindowIcon(QIcon(QPixmap(16, 16)))

    close = Mock()
    show_minimized = Mock()
    show_maximized = Mock()
    monkeypatch.setattr(window, "close", close)
    monkeypatch.setattr(window, "showMinimized", show_minimized)
    monkeypatch.setattr(window, "showMaximized", show_maximized)

    bar = TitleBar(window)
    qtbot.addWidget(bar)

    close_signals: list[bool] = []
    minimize_signals: list[bool] = []
    maximize_signals: list[bool] = []
    bar.close_button.clicked.connect(lambda: close_signals.append(True))
    bar.minimize_button.clicked.connect(lambda: minimize_signals.append(True))
    bar.maximize_button.clicked.connect(lambda: maximize_signals.append(True))

    # extreme top-right pixel of the title bar is the close button's top-right pixel
    qtbot.mouseClick(
        bar.close_button,
        Qt.MouseButton.LeftButton,
        pos=QPoint(bar.close_button.width() - 1, 0),
    )
    assert close_signals == [True]
    close.assert_called_once()

    qtbot.mouseClick(
        bar.minimize_button,
        Qt.MouseButton.LeftButton,
        pos=QPoint(bar.minimize_button.width() - 1, 0),
    )
    assert minimize_signals == [True]
    show_minimized.assert_called_once()

    qtbot.mouseClick(
        bar.maximize_button,
        Qt.MouseButton.LeftButton,
        pos=QPoint(bar.maximize_button.width() - 1, 0),
    )
    assert maximize_signals == [True]
    show_maximized.assert_called_once()


def _set_hovered(button: QToolButton, hovered: bool) -> None:
    """Forces the hover state of a window button and repaints it."""
    cast(_IconButton, button)._hovered = hovered
    button.update()


def _render_button(button):
    """Renders a button to an image, capturing its custom paintEvent."""
    button.resize(button.sizeHint())
    image = QImage(button.size(), QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    button.render(image)
    return image


def _edge_and_corner_colors(button):
    """The pixel colours at the four corners and the middle of each edge."""
    image = _render_button(button)
    width = image.width()
    height = image.height()
    return {
        "top-left": image.pixelColor(0, 0),
        "top-right": image.pixelColor(width - 1, 0),
        "bottom-left": image.pixelColor(0, height - 1),
        "bottom-right": image.pixelColor(width - 1, height - 1),
        "top-mid": image.pixelColor(width // 2, 0),
        "bottom-mid": image.pixelColor(width // 2, height - 1),
        "left-mid": image.pixelColor(0, height // 2),
        "right-mid": image.pixelColor(width - 1, height // 2),
    }


def _same_colour(a, b):
    """True when two colours are equal within rendering quantisation."""
    return (
        abs(a.red() - b.red()) <= 2
        and abs(a.green() - b.green()) <= 2
        and abs(a.blue() - b.blue()) <= 2
    )


def _hover_colour(button):
    return button.palette().color(QPalette.ColorRole.Midlight)


def _pressed_colour(button):
    return button.palette().color(QPalette.ColorRole.Mid)


def test_hover_fill_covers_the_whole_button(qapp, qtbot):
    """Forced hover fills every corner and edge pixel with the hover colour."""
    window = QWidget()
    window.setWindowTitle("Example task")
    window.setWindowIcon(QIcon(QPixmap(16, 16)))

    bar = TitleBar(window)
    qtbot.addWidget(bar)

    for button in (bar.minimize_button, bar.maximize_button, bar.close_button):
        _set_hovered(button, True)
        expected = _hover_colour(button)
        for name, colour in _edge_and_corner_colors(button).items():
            assert _same_colour(colour, expected), (
                button.objectName(),
                name,
                colour.name(),
            )


def test_pressed_fill_covers_the_whole_button(qapp, qtbot):
    """Forced pressed fills every corner and edge pixel with the pressed colour."""
    window = QWidget()
    window.setWindowTitle("Example task")
    window.setWindowIcon(QIcon(QPixmap(16, 16)))

    bar = TitleBar(window)
    qtbot.addWidget(bar)

    for button in (bar.minimize_button, bar.maximize_button, bar.close_button):
        button.setDown(True)
        expected = _pressed_colour(button)
        for name, colour in _edge_and_corner_colors(button).items():
            assert _same_colour(colour, expected), (
                button.objectName(),
                name,
                colour.name(),
            )


def test_idle_button_is_not_hover_filled(qapp, qtbot):
    """An idle button's corners are not the hover colour."""
    window = QWidget()
    window.setWindowTitle("Example task")
    window.setWindowIcon(QIcon(QPixmap(16, 16)))

    bar = TitleBar(window)
    qtbot.addWidget(bar)

    expected = _hover_colour(bar.close_button)
    for button in (bar.minimize_button, bar.maximize_button, bar.close_button):
        for name, colour in _edge_and_corner_colors(button).items():
            assert not _same_colour(colour, expected), (button.objectName(), name)


def test_neighbouring_buttons_touch_with_no_dead_pixel(qapp, qtbot):
    """The last column of one button and the first of the next are both filled."""
    window = QWidget()
    window.setWindowTitle("Example task")
    window.setWindowIcon(QIcon(QPixmap(16, 16)))

    bar = TitleBar(window)
    qtbot.addWidget(bar)

    buttons = (bar.minimize_button, bar.maximize_button, bar.close_button)
    for button in buttons:
        _set_hovered(button, True)

    expected = _hover_colour(bar.minimize_button)
    for first, second in itertools.pairwise(buttons):
        first_image = _render_button(first)
        second_image = _render_button(second)
        height = first_image.height()
        assert _same_colour(
            first_image.pixelColor(first_image.width() - 1, height // 2), expected
        )
        assert _same_colour(second_image.pixelColor(0, height // 2), expected)


def test_icon_still_drawn_on_hover(qapp, qtbot):
    """The centred icon is drawn over the hover fill, so some pixel differs."""
    window = QWidget()
    window.setWindowTitle("Example task")
    window.setWindowIcon(QIcon(QPixmap(16, 16)))

    bar = TitleBar(window)
    qtbot.addWidget(bar)

    for button in (bar.minimize_button, bar.maximize_button, bar.close_button):
        _set_hovered(button, True)
        image = _render_button(button)
        fill = _hover_colour(button)
        has_ink = any(
            not _same_colour(image.pixelColor(x, y), fill)
            for y in range(image.height())
            for x in range(image.width())
        )
        assert has_ink, button.objectName()
