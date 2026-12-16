"""Helpers shared by the GUI test modules.

Plain functions rather than fixtures, because they read from a window that
the test already asks for and give a result straight back.
"""
import datetime
from collections import Counter

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPalette
from PySide6.QtWidgets import (
    QApplication,
    QProxyStyle,
    QStyle,
    QStyleFactory,
    QStyleOptionViewItem,
)

from mktsk.gui.taskrow import _ENTRY_ROLE


def fill_task(file, activity, state, count):
    """Rewrites the .md of a task with a state, a count and an activity."""
    days = [activity - datetime.timedelta(days=step) for step in range(count)]
    body = "".join(f"# {day.strftime('%d/%m/%Y')}\n\n" for day in days)
    file.write_text(body + f'[mktsk:2026-09-30T10:00]: # "{state}"\n', encoding="utf-8")


def painted_texts(monkeypatch, rows):
    """Repaints a listing, recording every text the painting draws."""
    painted = []
    original = QPainter.drawText

    def record(painter, *args):
        if len(args) == 3 and isinstance(args[0], QRect):
            painted.append((QRect(args[0]), args[1], args[2], QFont(painter.font())))
        return original(painter, *args)

    monkeypatch.setattr(QPainter, "drawText", record)
    rows.viewport().repaint()
    return painted


def row_texts(painted, row):
    """The texts painted on one row, in the order the delegate paints them."""
    return [
        (rect, flags, text, font)
        for rect, flags, text, font in painted
        if row.top() <= rect.top() < row.bottom()
    ]


def tab_index(window, title):
    for index in range(window.tabs.count()):
        if window.tabs.tabText(index) == title:
            return index
    raise AssertionError(f"there is no {title} tab")


def tab_titles(window):
    return [window.tabs.tabText(index) for index in range(window.tabs.count())]


def task_panel(window, title="Active"):
    return window.tabs.widget(tab_index(window, title))


def task_listing(window, title="Active"):
    return task_panel(window, title).listing


def header_labels(window, title="Active"):
    """The names of the columns above a tab of tasks."""
    header = task_panel(window, title).header
    model = header.model()
    if model is None:
        return []
    return [
        model.headerData(i, header.orientation(), Qt.ItemDataRole.DisplayRole)
        for i in range(model.columnCount())
    ]


def tab_labels(window, title="Active"):
    listing = task_listing(window, title)
    return [listing.item(index).text() for index in range(listing.count())]


def select_tab(window, title):
    window.tabs.setCurrentIndex(tab_index(window, title))


def click_heading(window, column, title="Active"):
    """Clicks a column heading, which is what asks for that order."""
    task_panel(window, title).header.sectionClicked.emit(column)


def find_task(window, path, title="Active"):
    listing = task_listing(window, title)
    for index in range(listing.count()):
        item = listing.item(index)
        entry = item.data(_ENTRY_ROLE)
        if entry is not None and entry.file == path:
            return item
    raise AssertionError(f"{path} is not listed in the {title} tab")


def select_directory(window, path):
    """Chooses a category as the creation destination."""
    window.select_destination(str(path))


def answer_dialog(monkeypatch, answer):
    """Makes the next name dialog answer with the given text."""
    monkeypatch.setattr("mktsk.gui.window.QInputDialog.getText", lambda *args: answer)


def select_task(window, path, title="Active"):
    """Selects a task row, which is what brings its action bar up."""
    listing = task_listing(window, title)
    item = find_task(window, path, title)
    listing.setCurrentItem(item)
    return listing


def action_bar(window, path, title="Active"):
    return select_task(window, path, title).action_bar


def render_row(view, item, state, palette=None):
    """Renders one row offscreen the way the view paints it.

    The option is filled from the item, the state is the one an unselected or
    selected row carries, and the palette is the viewport's unless the test
    hands one over. The style paints the row and the delegate paints the
    cells, so the image holds what a person sees.
    """
    rect = QRect(view.visualItemRect(item))
    palette = palette or view.viewport().palette()
    image = QImage(rect.size(), QImage.Format.Format_RGB32)
    image.fill(palette.color(QPalette.ColorRole.Base))
    index = view.indexFromItem(item)
    option = QStyleOptionViewItem()
    view.itemDelegate().initStyleOption(option, index)
    option.rect = QRect(0, 0, rect.width(), rect.height())
    option.state = state
    option.palette = palette
    option.widget = view
    painter = QPainter(image)
    view.itemDelegate().paint(painter, option, index)
    painter.end()
    return image


def row_background(image):
    """The colour most of a row is made of, which is its background."""
    counts = Counter(
        image.pixelColor(x, y).rgb()
        for y in range(image.height())
        for x in range(image.width())
    )
    return QColor(counts.most_common(1)[0][0])


class NoSelectionStyle(QProxyStyle):
    """A style that paints no selection of its own.

    A style that draws nothing for a selected row leaves the row over the base
    colour of the viewport, which is whatever the selection has to be read
    against.
    """

    def drawControl(self, element, option, painter, widget=None):
        if element == QStyle.ControlElement.CE_ItemViewItem and (
            option.state & QStyle.StateFlag.State_Selected
        ):
            return
        super().drawControl(element, option, painter, widget)

    def drawPrimitive(self, element, option, painter, widget=None):
        if element == QStyle.PrimitiveElement.PE_PanelItemViewItem and (
            option.state & QStyle.StateFlag.State_Selected
        ):
            return
        super().drawPrimitive(element, option, painter, widget)


def restore_style(qapp: QApplication, name: str) -> None:
    """Puts the application style back, by name.

    The application owns the style it is given and deletes the one it had, so
    the old style is remembered by name rather than kept as a dangling object.
    """
    style = QStyleFactory.create(name)
    if style is not None:
        qapp.setStyle(style)
