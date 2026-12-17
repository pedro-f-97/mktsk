from unittest.mock import Mock

from PySide6.QtCore import QEvent, QMargins, QPoint, QPointF, QRect, QSettings, Qt
from PySide6.QtGui import QColor, QMouseEvent, QPalette
from PySide6.QtWidgets import QApplication, QLabel, QMainWindow

from mktsk import tasks
from mktsk.gui import MainWindow
from mktsk.gui.app import main as gui_main
from mktsk.gui.tasklist import TaskListing
from mktsk.gui.titlebar import TITLEBAR_HEIGHT
from mktsk.gui.tray import TrayController
from mktsk.gui.window import (
    _RAIL_BACKGROUND_ROLE,
    _RAIL_GAP,
    _RAIL_PADDING,
    _forward_to_close_button,
)
from tests.gui_helpers import select_tab, tab_labels, task_listing


def test_base_folder_action_chooses_directory(window, tmp_path, monkeypatch):
    monkeypatch.setattr(
        "PySide6.QtWidgets.QFileDialog.getExistingDirectory",
        lambda *args, **kwargs: str(tmp_path),
    )
    window.title_bar.base_folder_action.trigger()

    assert window.current_directory == tmp_path.resolve()


def test_base_folder_action_cancelled(window, monkeypatch):
    monkeypatch.setattr(
        "PySide6.QtWidgets.QFileDialog.getExistingDirectory",
        lambda *args, **kwargs: "",
    )
    before = window.current_directory
    window.title_bar.base_folder_action.trigger()

    assert window.current_directory == before


def test_refresh_button_reloads(window, tmp_path, qtbot, make_task):
    window.navigate_to(tmp_path)
    make_task(tmp_path, "260918", "Foo")

    qtbot.mouseClick(window.refresh_button, Qt.MouseButton.LeftButton)

    assert tab_labels(window) == [tmp_path.name, "18/09/2026  Foo"]


def test_refresh_keeps_the_active_tab(window, tmp_path, make_task):
    make_task(tmp_path, "260918", "Foo")
    make_task(tmp_path / "Veritas", "260925", "Bar")
    closed = make_task(tmp_path / "Archive", "260924", "Old")
    tasks.close_task(closed.parent, "Old")
    window.navigate_to(tmp_path)
    select_tab(window, "Closed")

    window.refresh()

    assert window.tabs.tabText(window.tabs.currentIndex()) == "Closed"


def test_refresh_falls_back_to_active_when_the_closed_tab_is_gone(
    window, tmp_path, make_task
):
    file = make_task(tmp_path, "260918", "Foo")
    tasks.close_task(file.parent, "Foo")
    window.navigate_to(tmp_path)
    select_tab(window, "Closed")
    tasks.reopen_task(tmp_path, "Foo")
    window.refresh()

    assert window.tabs.tabText(window.tabs.currentIndex()) == "Active"


def test_refresh_missing_directory(window, tmp_path):
    window.current_directory = tmp_path / "a.md"

    window.refresh()

    assert window.tabs.count() == 0


def test_close_leaves_no_last_path(window, tmp_path):
    window.navigate_to(tmp_path)
    window.close()

    assert not window.settings.contains("last_path")


def test_module_entry_point_uses_gui_main():
    from mktsk import __main__ as module

    assert module.main is gui_main


def test_rows_are_tall_enough_for_the_action_bar(window, tmp_path, make_task):
    make_task(tmp_path, "260918", "Foo")
    window.navigate_to(tmp_path)
    listing = task_listing(window)
    listing.setCurrentItem(listing.item(0))

    assert listing.visualItemRect(listing.item(0)).height() >= (
        listing.action_bar.sizeHint().height()
    )


def test_central_widget_is_container_above_splitter(window):
    central = window.centralWidget()
    assert central is not window.splitter
    assert window.splitter.parent() is central


def test_central_layout_holds_title_bar_and_splitter(window):
    container = window.centralWidget()
    layout = container.layout()
    assert layout is not None
    first = layout.itemAt(0)
    assert first is not None
    assert first.widget() is window.title_bar
    second = layout.itemAt(1)
    assert second is not None
    assert second.widget() is window.splitter
    assert layout.contentsMargins() == QMargins(0, 0, 0, 0)
    assert layout.spacing() == 0


def test_title_bar_sits_right_above_splitter(window):
    assert window.title_bar.geometry().bottom() + 1 == window.splitter.geometry().top()


def test_title_bar_has_no_title_label(window):
    assert window.title_bar.findChild(QLabel, "titlebar-title") is None


def test_settings_menu_shortcuts_entry_opens_dialog(window, qtbot, monkeypatch):
    opened = []

    class FakeDialog:
        def __init__(self, registry, parent=None):
            opened.append((registry, parent))

        def exec(self):
            pass

    monkeypatch.setattr("mktsk.gui.window.ShortcutsDialog", FakeDialog)

    assert window.title_bar.settings_button.isVisible()

    qtbot.mouseClick(window.title_bar.settings_button, Qt.MouseButton.LeftButton)
    action = next(
        action
        for action in window.title_bar.settings_menu.actions()
        if action.text() == "Keyboard shortcuts..."
    )
    action.trigger()

    assert opened == [(window.shortcuts, window)]


def test_title_bar_close_button_hides_window_to_tray(window, monkeypatch, qtbot):
    monkeypatch.setattr("mktsk.gui.tray.tray_available", lambda: True)
    tray = TrayController(window)
    window.tray_controller = tray
    qtbot.mouseClick(window.title_bar.close_button, Qt.MouseButton.LeftButton)
    assert window.isHidden()


def test_window_is_frameless(window):
    assert window.windowFlags() & Qt.WindowType.FramelessWindowHint


def test_resize_grips_are_children_of_the_central_widget(window):
    grips = window.resize_grips.grips
    assert len(grips) == 8
    central = window.centralWidget()
    assert central is not None
    for grip in grips:
        assert grip.parent() is central


def test_corner_grips_sit_at_the_corners_of_the_central_widget(window):
    central = window.centralWidget()
    assert central is not None
    size = central.size()
    grips = window.resize_grips.grips
    top_left = next(
        grip for grip in grips if grip.edges == Qt.Edge.TopEdge | Qt.Edge.LeftEdge
    )
    bottom_right = next(
        grip for grip in grips if grip.edges == Qt.Edge.BottomEdge | Qt.Edge.RightEdge
    )
    assert top_left.geometry().topLeft() == QPoint(0, 0)
    assert bottom_right.geometry().bottomRight() == QPoint(
        size.width() - 1, size.height() - 1
    )


def test_grips_are_hidden_when_maximized(window, monkeypatch):
    grips = window.resize_grips.grips
    assert all(not grip.isHidden() for grip in grips)

    window.showMaximized()
    if window.isMaximized():
        assert all(grip.isHidden() for grip in grips)
        window.showNormal()
        assert all(not grip.isHidden() for grip in grips)
        return

    # offscreen platforms do not always deliver the state change, so drive the
    # event filter the same way a real maximise or restore would
    monkeypatch.setattr(window, "isMaximized", lambda: True)
    QApplication.sendEvent(window, QEvent(QEvent.Type.WindowStateChange))
    assert all(grip.isHidden() for grip in grips)

    monkeypatch.setattr(window, "isMaximized", lambda: False)
    QApplication.sendEvent(window, QEvent(QEvent.Type.WindowStateChange))
    assert all(not grip.isHidden() for grip in grips)


def test_left_edge_press_asks_the_system_to_resize(window, monkeypatch):
    grips = window.resize_grips.grips
    left = next(grip for grip in grips if grip.edges == Qt.Edge.LeftEdge)
    handle = Mock()
    monkeypatch.setattr(window, "windowHandle", lambda: handle)
    QApplication.sendEvent(
        left,
        QMouseEvent(
            QEvent.Type.MouseButtonPress,
            QPointF(),
            QPointF(),
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
        ),
    )
    handle.startSystemResize.assert_called_once_with(Qt.Edge.LeftEdge)


def _fresh_window(qtbot, tmp_path, monkeypatch):
    monkeypatch.setattr("mktsk.gui.window.enable_snap_styles", lambda *args: None)
    monkeypatch.setattr("mktsk.gui.window.handle_native_event", lambda *args: None)
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    window = MainWindow(settings=settings)
    window.show()
    qtbot.addWidget(window)
    return window


def test_first_show_applies_snap_styles_once(qtbot, tmp_path, monkeypatch):
    applied = []
    monkeypatch.setattr("mktsk.gui.window.enable_snap_styles", applied.append)
    monkeypatch.setattr("mktsk.gui.window.handle_native_event", lambda *args: None)
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    window = MainWindow(settings=settings)
    window.show()
    qtbot.addWidget(window)
    assert applied == [int(window.winId())]
    window.close()


def test_hiding_and_showing_again_does_not_reapply_snap_styles(
    qtbot, tmp_path, monkeypatch
):
    applied = []
    monkeypatch.setattr("mktsk.gui.window.enable_snap_styles", applied.append)
    monkeypatch.setattr("mktsk.gui.window.handle_native_event", lambda *args: None)
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    window = MainWindow(settings=settings)
    window.show()
    qtbot.addWidget(window)
    window.hide()
    window.show()
    assert applied == [int(window.winId())]
    window.close()


def test_native_event_returns_the_helpers_result(qtbot, tmp_path, monkeypatch):
    received = []
    window = _fresh_window(qtbot, tmp_path, monkeypatch)
    monkeypatch.setattr(
        "mktsk.gui.window.handle_native_event",
        lambda event_type, message: received.append((event_type, message)) or (True, 0),
    )
    assert window.nativeEvent(b"windows_generic_MSG", 12345) == (True, 0)
    assert received == [(b"windows_generic_MSG", 12345)]
    window.close()


def test_native_event_falls_back_to_the_base(qtbot, tmp_path, monkeypatch):
    base = Mock(return_value=(False, 0))
    monkeypatch.setattr(QMainWindow, "nativeEvent", base)
    window = _fresh_window(qtbot, tmp_path, monkeypatch)
    assert window.nativeEvent(b"windows_generic_MSG", 12345) == (False, 0)
    base.assert_called_once_with(b"windows_generic_MSG", 12345)
    window.close()


def test_rail_has_a_common_palette_background(window):
    assert window.rail.autoFillBackground() is True
    assert window.rail.backgroundRole() == _RAIL_BACKGROUND_ROLE


def test_refresh_button_and_pane_toggle_are_children_of_the_rail(window):
    assert window.refresh_button.parent() is window.rail
    assert window.toggle_button.parent() is window.rail


def test_rail_fill_comes_from_the_palette_without_a_hard_coded_colour(window):
    previous = window.palette()
    trial = QPalette()
    trial.setColor(_RAIL_BACKGROUND_ROLE, QColor("#7c3aed"))
    try:
        window.setPalette(trial)
        assert window.rail.palette().color(_RAIL_BACKGROUND_ROLE) == QColor("#7c3aed")
    finally:
        window.setPalette(previous)


def test_rail_keeps_its_width_and_is_not_narrower_than_the_toggle(window):
    expected = window.refresh_button.sizeHint().width() + 2 * _RAIL_PADDING
    assert window.rail.width() == expected
    assert window.rail.width() >= window.toggle_button.width()


def test_rail_layout_margins_are_symmetric(window):
    margins = window.rail.layout().contentsMargins()
    assert margins.left() == margins.right()


def test_rail_contents_are_horizontally_centered(window):
    rail_center = window.rail.width() / 2.0
    for widget in (window.refresh_button, window.toggle_button):
        center = widget.x() + widget.width() / 2.0
        assert abs(center - rail_center) < 3


def test_rail_is_as_narrow_as_the_widest_button(window):
    # the rail was narrowed: padding is 0 or 1, so the rail is just the button
    assert _RAIL_PADDING in (0, 1)
    assert window.rail.width() == (
        window.refresh_button.sizeHint().width() + 2 * _RAIL_PADDING
    )


def test_rail_margins_are_symmetric_and_content_is_centered(window):
    margins = window.rail.layout().contentsMargins()
    assert margins.left() == margins.right() == _RAIL_PADDING
    rail_center = window.rail.width() / 2.0
    for widget in (window.refresh_button, window.toggle_button):
        center = widget.x() + widget.width() / 2.0
        assert abs(center - rail_center) < 3


def test_rail_width_is_exactly_the_widest_button(window):
    assert window.rail.width() == window.refresh_button.sizeHint().width()


def test_rail_layout_margins_are_zero(window):
    margins = window.rail.layout().contentsMargins()
    assert margins.left() == 0
    assert margins.top() == 0
    assert margins.right() == 0
    assert margins.bottom() == 0


def test_splitter_handle_is_minimal(window):
    assert window.splitter.handleWidth() in (1, 2)


def test_rail_children_have_equal_horizontal_margins(window):
    QApplication.processEvents()
    rail = window.rail
    rail_right = rail.width()
    for child in (window.refresh_button, window.toggle_button):
        left_gap = child.x()
        right_gap = rail_right - (child.x() + child.width())
        assert abs(left_gap - right_gap) <= 1


def test_rail_children_share_centre_x(window):
    QApplication.processEvents()
    refresh_centre = window.refresh_button.x() + window.refresh_button.width() / 2.0
    toggle_centre = window.toggle_button.x() + window.toggle_button.width() / 2.0
    assert abs(refresh_centre - toggle_centre) <= 1


def test_gap_between_rail_and_panel_equals_rail_gap(window):
    QApplication.processEvents()
    rail = window.rail
    gap = window.bottom_bar.x() - (rail.x() + rail.width())
    assert gap == _RAIL_GAP


def test_rail_width_still_button_width_plus_padding(window):
    QApplication.processEvents()
    assert window.rail.width() == (
        window.refresh_button.sizeHint().width() + 2 * _RAIL_PADDING
    )


def test_forward_to_close_button_decision(window):
    close = window.title_bar.close_button
    last_column_x = close.mapTo(window, QPoint(close.width() - 1, 0)).x()
    window_width = window.width()

    assert _forward_to_close_button(
        QPointF(last_column_x, 0), last_column_x, window_width, TITLEBAR_HEIGHT
    )
    assert _forward_to_close_button(
        QPointF(last_column_x, TITLEBAR_HEIGHT - 1),
        last_column_x,
        window_width,
        TITLEBAR_HEIGHT,
    )
    # the real case: the last physical column, logical x = width - 0.8
    assert _forward_to_close_button(
        QPointF(window_width - 0.8, 16), last_column_x, window_width, TITLEBAR_HEIGHT
    )

    assert not _forward_to_close_button(
        QPointF(last_column_x, TITLEBAR_HEIGHT),
        last_column_x,
        window_width,
        TITLEBAR_HEIGHT,
    )
    assert not _forward_to_close_button(
        QPointF(last_column_x - 50, 16), last_column_x, window_width, TITLEBAR_HEIGHT
    )
    assert not _forward_to_close_button(
        QPointF(last_column_x - 1, 16), last_column_x, window_width, TITLEBAR_HEIGHT
    )


def _send(window, event_type, point, button=Qt.MouseButton.LeftButton):
    QApplication.sendEvent(
        window,
        QMouseEvent(
            event_type,
            point,
            QPointF(),
            QPointF(),
            button,
            button,
            Qt.KeyboardModifier.NoModifier,
        ),
    )


def _release(window, point):
    QApplication.sendEvent(
        window,
        QMouseEvent(
            QEvent.Type.MouseButtonRelease,
            point,
            QPointF(),
            QPointF(),
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
        ),
    )


def test_window_forwards_last_column_click_to_close_button(qtbot, window, monkeypatch):
    close = window.title_bar.close_button
    # never let the window really close
    monkeypatch.setattr(window, "close", Mock())
    pressed: list[bool] = []
    clicked: list[bool] = []
    close.pressed.connect(lambda: pressed.append(True))
    close.clicked.connect(lambda: clicked.append(True))

    width = window.width()
    point = QPointF(width - 0.8, 16)

    _send(window, QEvent.Type.MouseButtonPress, point)
    _release(window, point)

    assert pressed == [True]
    assert clicked == [True]

    pressed.clear()
    clicked.clear()
    # below the band does not fire
    _send(window, QEvent.Type.MouseButtonPress, QPointF(width - 0.8, TITLEBAR_HEIGHT))
    _release(window, QPointF(width - 0.8, TITLEBAR_HEIGHT))
    assert pressed == []
    assert clicked == []

    pressed.clear()
    clicked.clear()
    # over the title area, well left of the close button, does not fire
    _send(window, QEvent.Type.MouseButtonPress, QPointF(width - 0.8 - 100, 16))
    _release(window, QPointF(width - 0.8 - 100, 16))
    assert pressed == []
    assert clicked == []


def test_mouse_move_at_last_column_is_not_forwarded(window):
    close = window.title_bar.close_button
    pressed: list[bool] = []
    close.pressed.connect(lambda: pressed.append(True))

    width = window.width()
    QApplication.sendEvent(
        window,
        QMouseEvent(
            QEvent.Type.MouseMove,
            QPointF(width - 0.8, 16),
            QPointF(),
            QPointF(),
            Qt.MouseButton.NoButton,
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
        ),
    )
    assert pressed == []


def test_task_select_requested_switches_to_the_tab_holding_the_row(
    window, tmp_path, make_task
):
    file = make_task(tmp_path, "260918", "Foo")
    closed = make_task(tmp_path / "Archive", "260924", "Old")
    tasks.close_task(closed.parent, "Old")
    window.navigate_to(tmp_path)

    listing = task_listing(window, "Closed")
    listing.task_select_requested.emit(file)

    assert window.tabs.tabText(window.tabs.currentIndex()) == "Active"
    assert (
        window.tabs.currentWidget().listing.selected_entry().file == file
    )


def test_task_select_requested_without_a_window_raises_nothing(qtbot, tmp_path):
    listing = TaskListing()
    qtbot.addWidget(listing)

    listing.task_select_requested.emit(
        tmp_path / "260918 - Foo" / "Foo.md"
    )


def test_show_item_selects_the_row_and_runs_the_deferred_scroll(
    window, tmp_path, make_task, qtbot
):
    for index in range(40):
        make_task(tmp_path, "260918", f"Task{index:02d}")
    window.navigate_to(tmp_path)
    window.resize(420, 200)
    qtbot.wait(1)
    listing = task_listing(window)
    last = listing.item(listing.count() - 1)
    visible = QRect(QPoint(0, 0), listing.viewport().size())
    listing.verticalScrollBar().setValue(0)

    listing.show_item(last)
    listing.verticalScrollBar().setValue(0)
    QApplication.processEvents()

    assert listing.currentItem() is last
    assert visible.intersects(listing.visualItemRect(last))


def test_select_handler_marks_the_emitting_listing_as_handled(
    window, tmp_path, make_task
):
    file = make_task(tmp_path, "260918", "Foo")
    closed = make_task(tmp_path / "Archive", "260924", "Old")
    tasks.close_task(closed.parent, "Old")
    window.navigate_to(tmp_path)
    closed_listing = task_listing(window, "Closed")

    window._on_task_select_requested(closed_listing, file)

    assert closed_listing.select_task(file) is True
