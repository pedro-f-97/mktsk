"""The tree of the current directory and the categories under it."""

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHeaderView,
    QStyle,
    QStyleOptionHeader,
    QTreeWidget,
    QWidget,
)

_PATH_ROLE = Qt.ItemDataRole.UserRole

_HEADER_BUTTON_MARGIN = 4
_HEADER_ICON_SIZE = 12


class _CategoryTree(QTreeWidget):
    """The directory tree of the current directory and its categories.

    The header is a QHeaderView of its own, held beside the tree in the left
    pane so the path can sit under it, and the tree's own header is hidden. It
    shares the tree's single section, so it carries the same `Directory` title.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._header_text = ""
        self.setHeaderHidden(True)
        self.header_view = QHeaderView(Qt.Orientation.Horizontal)
        self.header_view.setModel(self.model())
        self.header_view.setStretchLastSection(True)
        # the title starts where the path label is indented, so the two read as
        # one column; the default centres it over the section and would drift it
        self.header_view.setDefaultAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )

    def set_header_label(self, text: str) -> None:
        """Sets the header label.

        Args:
            text: the header label.
        """
        self._header_text = text
        self.setHeaderLabel(text)

    def header_text_indent(self) -> int:
        """Returns the left padding the header gives its title.

        The window lines the path up with it, so the header and the path read as
        one column.

        Returns:
            The padding, in pixels.
        """
        option = QStyleOptionHeader()
        option.rect = self.header_view.rect()
        option.section = 0
        option.state = QStyle.StateFlag.State_Enabled
        return self.header_view.style().subElementRect(
            QStyle.SubElement.SE_HeaderLabel, option, self.header_view
        ).left()

    def select_subdirectory(self, directory: Path) -> None:
        """Puts the selection on a subdirectory of the current directory.

        A directory that is not listed is left alone, so a selection that is no
        longer there simply falls away.

        Args:
            directory: the subdirectory to select.
        """
        # findItems only descends with MatchRecursive, and the stored path confirms
        # the text, so a name shared with another level is never picked
        flags = Qt.MatchFlag.MatchExactly | Qt.MatchFlag.MatchRecursive
        for item in self.findItems(directory.name, flags, 0):
            if item.data(0, _PATH_ROLE) == str(directory):
                self.setCurrentItem(item)
                return

    def clear_subdirectory(self) -> None:
        """Drops the selection, so no subdirectory is the target any more.

        The current item carries the selection, so an invalid index is what
        takes it away; that is also the one way to a current item of None,
        which the selection-change signal reports like any other.
        """
        self.setCurrentIndex(self.model().index(-1, -1))
