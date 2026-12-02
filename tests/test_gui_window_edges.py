"""The right edge of the window belongs to the title bar buttons."""

from typing import cast
from unittest.mock import Mock, patch

from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, Qt
from PySide6.QtGui import QEnterEvent, QMouseEvent
from PySide6.QtWidgets import QApplication

from mktsk.gui.icons import _IconButton
from mktsk.gui.resize_grips import (
    GRIP_CORNER,
    GRIP_THICKNESS,
    right_edge_rects,
)
from mktsk.gui.titlebar import TITLEBAR_HEIGHT


def _press(grip, button=Qt.MouseButton.LeftButton):
    """Sends a mouse button press to a grip."""
    QApplication.sendEvent(
        grip,
        QMouseEvent(
            QEvent.Type.MouseButtonPress,
            QPointF(),
            QPointF(),
            button,
            button,
            Qt.KeyboardModifier.NoModifier,
        ),
    )


def _rightmost_pixels(window):
    """The container, the close button and the right-most column over it."""
    container = window.centralWidget()
    close = window.title_bar.close_button
    x = close.mapTo(container, QPoint(0, 0)).x() + close.width() - 1
    return container, close, x


def test_right_edge_rects_clear_a_positive_top_band():
    rects = right_edge_rects(200, 100, TITLEBAR_HEIGHT)

    assert rects[Qt.Edge.TopEdge | Qt.Edge.RightEdge].isEmpty()
    assert rects[Qt.Edge.RightEdge] == QRect(
        200 - GRIP_THICKNESS,
        TITLEBAR_HEIGHT,
        GRIP_THICKNESS,
        100 - TITLEBAR_HEIGHT - GRIP_CORNER,
    )


def test_right_edge_rects_keep_the_corner_without_a_top_band():
    rects = right_edge_rects(200, 100, 0)

    assert rects[Qt.Edge.TopEdge | Qt.Edge.RightEdge] == QRect(
        200 - GRIP_CORNER, 0, GRIP_CORNER, GRIP_CORNER
    )
    assert rects[Qt.Edge.RightEdge] == QRect(
        200 - GRIP_THICKNESS,
        GRIP_CORNER,
        GRIP_THICKNESS,
        100 - 2 * GRIP_CORNER,
    )


def test_close_button_owns_the_rightmost_pixel_column(qapp, window):
    qapp.processEvents()
    container, close, x = _rightmost_pixels(window)

    assert x == container.width() - 1
    for y in (0, close.height() // 2, close.height() - 1):
        assert container.childAt(x, y) is close


def test_click_on_the_rightmost_pixel_emits_close_clicked(qtbot, qapp, window):
    qapp.processEvents()
    _, close, _ = _rightmost_pixels(window)
    close.clicked.disconnect()
    clicked: list[bool] = []
    close.clicked.connect(lambda: clicked.append(True))

    for y in (0, close.height() - 1):
        qtbot.mouseClick(
            close, Qt.MouseButton.LeftButton, pos=QPoint(close.width() - 1, y)
        )

    assert clicked == [True, True]
    assert window.isVisible()


def test_right_edge_starts_below_the_title_bar(qapp, window):
    qapp.processEvents()
    grips = {grip.edges: grip for grip in window.resize_grips.grips}

    right = grips[Qt.Edge.RightEdge]
    assert right.geometry().top() >= TITLEBAR_HEIGHT
    assert right.geometry().right() == window.centralWidget().width() - 1
    assert grips[Qt.Edge.TopEdge | Qt.Edge.RightEdge].geometry().isEmpty()


def test_no_edge_resizes_when_maximized(qapp, window):
    qapp.processEvents()
    window.showMaximized()
    qapp.processEvents()

    assert window.isMaximized()
    for grip in window.resize_grips.grips:
        assert not grip.isVisible()
    assert window.centralWidget().childAt(window.centralWidget().width() - 1, 0) is (
        window.title_bar.close_button
    )


def test_other_edges_and_corners_still_resize(qapp, window, monkeypatch):
    qapp.processEvents()
    handle = Mock()
    monkeypatch.setattr(window, "windowHandle", lambda: handle)
    grips = {grip.edges: grip for grip in window.resize_grips.grips}
    edges = (
        Qt.Edge.TopEdge,
        Qt.Edge.BottomEdge,
        Qt.Edge.LeftEdge,
        Qt.Edge.TopEdge | Qt.Edge.LeftEdge,
        Qt.Edge.BottomEdge | Qt.Edge.LeftEdge,
        Qt.Edge.BottomEdge | Qt.Edge.RightEdge,
        Qt.Edge.RightEdge,
    )

    for edge in edges:
        grip = grips[edge]
        assert grip.isVisible()
        assert not grip.geometry().isEmpty()
        _press(grip)
        handle.startSystemResize.assert_called_with(edge)

    assert handle.startSystemResize.call_count == len(edges)


def _window_move(window, x: float, y: float) -> None:
    """Sends a mouse move straight to the window, at window coordinates."""
    QApplication.sendEvent(
        window,
        QMouseEvent(
            QEvent.Type.MouseMove,
            QPointF(x, y),
            QPointF(),
            QPointF(),
            Qt.MouseButton.NoButton,
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
        ),
    )


def _hovered(button) -> bool:
    return cast(_IconButton, button)._hovered


def _x_is_red(button) -> bool:
    """Whether the button's current icon carries the hover red."""
    image = button.icon().pixmap(button.iconSize()).toImage()
    return any(
        image.pixelColor(x, y).alpha() > 0
        and image.pixelColor(x, y).red() > 127
        and image.pixelColor(x, y).green() < 64
        and image.pixelColor(x, y).blue() < 64
        for x in range(image.width())
        for y in range(image.height())
    )


def test_hover_forced_on_close_button_last_column(qapp, window):
    """A MouseMove on the close button's last column forces its hover on."""
    qapp.processEvents()
    close = window.title_bar.close_button

    _window_move(window, window.width() - 0.8, 16)
    assert _hovered(close) is True

    # below the title bar band: the forcing stops
    _window_move(window, window.width() - 0.8, TITLEBAR_HEIGHT + 8)
    assert _hovered(close) is False


def test_hover_stays_on_moving_left_from_the_edge_inside_the_button(qapp, window):
    """Moving left from the extreme edge keeps the close button hovered."""
    qapp.processEvents()
    close = window.title_bar.close_button

    _window_move(window, window.width() - 0.8, 16)
    assert _hovered(close) is True
    assert _x_is_red(close) is True

    # several pixels left of the edge, still inside the button
    inside = close.mapTo(window, QPoint(close.width() // 2, 0)).x()
    assert inside < window.width() - 1
    _window_move(window, inside + 0.5, 16)
    assert _hovered(close) is True
    assert _x_is_red(close) is True


def test_forced_hover_clears_once_the_pointer_leaves_the_button(qapp, window):
    """Forced hover cannot stick when the pointer moves off the button."""
    qapp.processEvents()
    close = window.title_bar.close_button

    _window_move(window, window.width() - 0.8, 16)
    assert _hovered(close) is True

    outside = close.mapTo(window, QPoint(-2, 0)).x()
    _window_move(window, outside + 0.5, 16)
    assert _hovered(close) is False
    assert _x_is_red(close) is False


def test_leave_forces_hover_off(qapp, window):
    qapp.processEvents()
    close = window.title_bar.close_button

    _window_move(window, window.width() - 0.8, 16)
    assert _hovered(close) is True

    QApplication.sendEvent(window, QEvent(QEvent.Type.Leave))
    assert _hovered(close) is False


def test_last_column_move_only_touches_the_close_button(qapp, window):
    qapp.processEvents()
    bar = window.title_bar
    minimize, maximize, close = (
        bar.minimize_button,
        bar.maximize_button,
        bar.close_button,
    )

    # the neighbours are hovered through Qt's own path
    QApplication.sendEvent(minimize, QEnterEvent(QPointF(), QPointF(), QPointF()))
    QApplication.sendEvent(maximize, QEnterEvent(QPointF(), QPointF(), QPointF()))

    _window_move(window, window.width() - 0.8, 16)

    assert _hovered(minimize) is True
    assert _hovered(maximize) is True
    assert _hovered(close) is True


def test_title_area_move_does_not_cancel_qt_hover(qapp, window):
    """A MouseMove left of the buttons with nothing forced does not cancel
    a hover Qt set itself, and does not call set_forced_hover."""
    qapp.processEvents()
    close = window.title_bar.close_button

    QApplication.sendEvent(close, QEnterEvent(QPointF(), QPointF(), QPointF()))
    assert _hovered(close) is True

    with patch.object(close, "set_forced_hover") as forced:
        _window_move(window, 40, 16)
        forced.assert_not_called()

    assert _hovered(close) is True


def test_qt_enter_leave_still_toggle_hover(qapp, window):
    qapp.processEvents()
    close = window.title_bar.close_button

    QApplication.sendEvent(close, QEnterEvent(QPointF(), QPointF(), QPointF()))
    assert _hovered(close) is True

    QApplication.sendEvent(close, QEvent(QEvent.Type.Leave))
    assert _hovered(close) is False
