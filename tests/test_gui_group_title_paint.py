"""The base delegate paint runs for task rows and not for group rows."""

from PySide6.QtWidgets import QStyledItemDelegate

from mktsk.gui.taskrow import _COUNT_ROLE
from tests.gui_helpers import find_task, task_listing


def _record_base_paint(monkeypatch):
    """Records the rows the base delegate is asked to paint."""
    rows = []
    original = QStyledItemDelegate.paint

    def paint(delegate, painter, option, index):
        rows.append(index.row())
        original(delegate, painter, option, index)

    monkeypatch.setattr(QStyledItemDelegate, "paint", paint)
    return rows


def test_a_group_row_skips_the_base_paint(window, tmp_path, make_task, monkeypatch):
    make_task(tmp_path / "Veritas", "260918", "Foo")
    window.navigate_to(tmp_path)
    listing = task_listing(window)
    heading = listing.item(0)
    painted = _record_base_paint(monkeypatch)

    listing.viewport().repaint()

    assert heading.data(_COUNT_ROLE) is None
    assert listing.row(heading) not in painted


def test_a_task_row_keeps_the_base_paint(window, tmp_path, make_task, monkeypatch):
    file = make_task(tmp_path, "260918", "Foo")
    window.navigate_to(tmp_path)
    listing = task_listing(window)
    task = find_task(window, file)
    painted = _record_base_paint(monkeypatch)

    listing.viewport().repaint()

    assert task.data(_COUNT_ROLE) is not None
    assert listing.row(task) in painted
