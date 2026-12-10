"""The search result column grips: real mouse drag resizes a column, in both modes.

The mouse goes to whatever widget lies under the divider, the way the window
system delivers it, rather than straight to the header.

In-process, no images: no image is generated, saved or read.
"""

from PySide6.QtCore import QPoint, QSettings, Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QListWidget, QListWidgetItem, QStyle

from mktsk.gui import MainWindow
from mktsk.gui.selection import (
    _colour_group,
    _relative_luminance,
    _UnifiedSelectionDelegate,
)
from tests.gui_helpers import painted_texts


def _divider(header, column):
    """The global point of the divider right after `column`."""
    x = header.sectionViewportPosition(column) + header.sectionSize(column)
    return header.viewport().mapToGlobal(QPoint(x, header.viewport().height() // 2))


def _under(header, column):
    """The widget under a divider and the point in that widget's coordinates."""
    point = _divider(header, column)
    widget = QApplication.widgetAt(point)
    assert widget is not None
    return widget, widget.mapFromGlobal(point)


def _drag(header, column, delta):
    """Drag the divider right after `column` by `delta`; return the sizes."""
    before = header.sectionSize(column)
    widget, pos = _under(header, column)
    QTest.mousePress(widget, Qt.MouseButton.LeftButton, pos=pos)
    QTest.mouseMove(widget, pos=pos + QPoint(delta, 0))
    QTest.mouseRelease(widget, Qt.MouseButton.LeftButton, pos=pos + QPoint(delta, 0))
    return before, header.sectionSize(column)


def _search(window, qtbot, text):
    window.search_panel.search_input.setFocus()
    qtbot.keyClicks(window.search_panel.search_input, text)
    QApplication.processEvents()


def _content_search(window, qtbot, text):
    window.search_panel.search_content_checkbox.setChecked(True)
    window.search_panel.search_input.clear()
    _search(window, qtbot, text)
    qtbot.keyClick(window.search_panel.search_input, Qt.Key.Key_Return)
    QApplication.processEvents()


def test_sections_allow_interactive_resizing_in_off_mode(window, tmp_path, make_task, qtbot):
    make_task(tmp_path, "260918", "SocietyLaunch")
    window.navigate_to(tmp_path)
    _search(window, qtbot, "society")

    header = window.search_panel.search_results.header()
    assert header.isVisible()
    assert header.sectionResizeMode(1) == header.ResizeMode.Interactive

    divider = header.sectionViewportPosition(1) + header.sectionSize(1)
    assert divider < header.viewport().width()
    widget, pos = _under(header, 1)
    assert widget is header or widget is header.viewport()

    QTest.mouseMove(widget, pos=pos)
    assert header.viewport().cursor().shape() == Qt.CursorShape.SplitHCursor

    before, after = _drag(header, 1, 40)
    assert after != before
    for _ in range(5):
        QApplication.processEvents()
    assert header.sectionSize(1) == after


def test_the_date_divider_offers_no_drag_in_off_mode(window, tmp_path, make_task, qtbot):
    make_task(tmp_path, "260918", "SocietyLaunch")
    window.navigate_to(tmp_path)
    _search(window, qtbot, "society")

    header = window.search_panel.search_results.header()
    date_before = header.sectionSize(0)
    title_before = header.sectionSize(1)

    _drag(header, 0, 30)

    assert header.sectionSize(0) == date_before
    assert header.sectionSize(1) == title_before


def test_title_and_excerpt_columns_are_draggable_in_content_mode(
    window, tmp_path, make_task, qtbot
):
    file = make_task(tmp_path, "260918", "SocietyLaunch")
    file.write_text("# 18/09/2026\n\nfindsecret here\n\n", encoding="utf-8")
    window.navigate_to(tmp_path)
    _content_search(window, qtbot, "findsecret")

    header = window.search_panel.search_results.header()
    assert header.isVisible()
    assert header.sectionResizeMode(0) == header.ResizeMode.ResizeToContents
    assert header.sectionResizeMode(1) == header.ResizeMode.Interactive
    assert header.sectionResizeMode(2) == header.ResizeMode.Interactive
    assert header.sectionResizeMode(3) == header.ResizeMode.Fixed
    assert header.sectionSize(2) == 200

    # the pane must show the whole excerpt before its divider can be dragged
    window.resize(900, 600)
    window.splitter.setSizes([600, 300])
    QApplication.processEvents()
    divider = header.sectionViewportPosition(2) + header.sectionSize(2)
    assert divider < header.viewport().width()

    before, after = _drag(header, 1, 60)
    assert after == before + 60
    title_after = after
    before, after = _drag(header, 2, -60)
    assert after == before - 60

    # the fit that narrows the title in title mode never runs in content mode
    sizes = window.splitter.sizes()
    window.splitter.setSizes([sizes[0] - 80, sizes[1] + 80])
    QApplication.processEvents()
    assert header.sectionSize(1) == title_after


def test_left_pane_resize_keeps_the_grips(window, tmp_path, make_task, qtbot):
    file = make_task(tmp_path, "260918", "SocietyLaunch")
    file.write_text("# 18/09/2026\n\nfindsecret here\n\n", encoding="utf-8")
    window.navigate_to(tmp_path)
    _content_search(window, qtbot, "findsecret")

    header = window.search_panel.search_results.header()
    before = header.sectionSize(1)

    sizes = window.splitter.sizes()
    window.splitter.setSizes([sizes[0] + 200, max(sizes[1] - 200, 1)])
    window.search_panel.search_results.resize(
        window.search_panel.width(), window.search_panel.height()
    )
    header = window.search_panel.search_results.header()

    assert header.sectionResizeMode(1) == header.ResizeMode.Interactive
    _drag(header, 1, 60)
    assert header.sectionSize(1) != before


def test_a_first_show_with_a_narrow_pane_keeps_the_divider_visible(
    qtbot, tmp_path, make_task
):
    make_task(tmp_path, "260918", "SocietyLaunch")
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    win = MainWindow(settings=settings)
    win.navigate_to(tmp_path)
    win.splitter.setSizes([180, 450])
    win.show()
    qtbot.addWidget(win)
    QApplication.processEvents()
    win.search_panel.search_input.setText("society")
    QApplication.processEvents()

    header = win.search_panel.search_results.header()
    divider = header.sectionViewportPosition(1) + header.sectionSize(1)
    assert divider < header.viewport().width()


def test_a_dark_channel_is_read_linearly():
    assert _relative_luminance(QColor(5, 5, 5)) < 0.01


def test_a_disabled_row_reads_the_disabled_palette_group():
    assert (
        _colour_group(QStyle.StateFlag.State_None)
        == QPalette.ColorGroup.Disabled
    )


def test_a_selected_row_paints_its_text_over_the_tint(qtbot, monkeypatch):
    widget = QListWidget()
    widget.setItemDelegate(_UnifiedSelectionDelegate(widget))
    QListWidgetItem("attachment.txt", widget)
    widget.setCurrentRow(0)
    qtbot.addWidget(widget)
    widget.show()
    QApplication.processEvents()

    painted = painted_texts(monkeypatch, widget)
    assert any(text == "attachment.txt" for _, _, text, _ in painted)
