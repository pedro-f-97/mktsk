"""The search panel: a live filter on task titles and an on-demand content search."""

from pathlib import Path

from PySide6.QtCore import QEvent, QObject, QSize, Qt, Signal
from PySide6.QtGui import (
    QAction,
    QBrush,
    QFont,
    QFontMetrics,
    QPainter,
    QPaintEvent,
    QPalette,
    QResizeEvent,
    QShowEvent,
)
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHeaderView,
    QLineEdit,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from mktsk import helpers, listing

from .icons import SMALL_ICON_SIZE, draw_content, icon_button
from .taskrow import COLUMN_PADDING, date_cell
from .theme import current_tokens, mono_font

_PATH_ROLE = Qt.ItemDataRole.UserRole
_HEADER_BUTTON_MARGIN = 4

_TITLE_PLACEHOLDER = "Search tasks"
_CONTENT_PLACEHOLDER = "Type and press Enter to search content"

_DIM_COLUMN = 3
_DIM_ROLE = Qt.ItemDataRole.UserRole + 1

# content search: longer excerpt wrapped to at most three lines
SEARCH_CONTEXT_WORDS = 12
SEARCH_EXCERPT_LINES = 3

_EXCERPT_COLUMN = 2
_SECTION_DATE_ROLE = Qt.ItemDataRole.UserRole + 10
_SEGMENTS_ROLE = Qt.ItemDataRole.UserRole + 11
_SEPARATOR = " · "


def _excerpt_segments(
    excerpt: str, spans: list[tuple[int, int]]
) -> list[tuple[str, bool]]:
    """Splits an excerpt into `(text, highlighted)` segments.

    Pure and independent of painting, so the highlight rule can be tested
    without painting. Matched spans come out highlighted; everything else is
    normal. Spans are expected to be non-overlapping and in excerpt order.
    """
    segments: list[tuple[str, bool]] = []
    pos = 0
    for start, end in sorted(spans):
        if start > pos:
            segments.append((excerpt[pos:start], False))
        segments.append((excerpt[start:end], True))
        pos = end
    if pos < len(excerpt):
        segments.append((excerpt[pos:], False))
    return segments


class _SearchResults(QTreeWidget):
    """The results list, with a message painted when it is empty.

    The message is painted on the viewport rather than added as an item, so it
    is never selected or counted.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._empty_message = ""

    def changeEvent(self, event: QEvent) -> None:
        """Recolours the dimmed category cells when the palette changes."""
        super().changeEvent(event)
        if event.type() == QEvent.Type.PaletteChange:
            self._refresh_dimmed_rows()

    def _refresh_dimmed_rows(self) -> None:
        """Re-applies the placeholder colour to the rows that use it."""
        dim = QBrush(self.palette().color(QPalette.ColorRole.PlaceholderText))
        for index in range(self.topLevelItemCount()):
            row = self.topLevelItem(index)
            if row is not None and row.data(_DIM_COLUMN, _DIM_ROLE):
                row.setForeground(_DIM_COLUMN, dim)

    def set_empty_message(self, text: str) -> None:
        """Sets the message shown while the list is empty.

        Args:
            text: the message, or an empty string for none.
        """
        if self._empty_message == text:
            return
        self._empty_message = text
        self.viewport().update()

    def showEvent(self, event: QShowEvent) -> None:
        """Re-measures the rows once the view has a width of its own."""
        super().showEvent(event)
        self.doItemsLayout()

    def resizeEvent(self, event: QResizeEvent) -> None:
        """Re-measures the rows when the view is resized."""
        super().resizeEvent(event)
        self.doItemsLayout()

    def paintEvent(self, event: QPaintEvent) -> None:
        super().paintEvent(event)
        if self.topLevelItemCount() == 0 and self._empty_message:
            painter = QPainter(self.viewport())
            rect = self.viewport().rect()
            text = self.fontMetrics().elidedText(
                self._empty_message, Qt.TextElideMode.ElideRight, rect.width()
            )
            painter.setPen(self.palette().color(QPalette.ColorRole.PlaceholderText))
            painter.drawText(
                rect, Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, text
            )


class _ExcerptDelegate(QStyledItemDelegate):
    """Paints the Excerpt column of a content result row.

    The section date, when there is one, is painted first in the mono font and
    the `text_muted` token, followed by a separator. The rest of the excerpt is
    wrapped to at most `SEARCH_EXCERPT_LINES` lines, with the matched text bold
    in the `accent` token and the remainder in the `text` token. Colours come
    from the theme tokens and follow a scheme change.
    """

    def paint(self, painter, option, index):
        if index.column() == _EXCERPT_COLUMN:
            # the base paint refills the text from the display role, so the
            # style is asked to paint the row directly: it draws only the
            # chrome, and the excerpt is painted here once
            opt = QStyleOptionViewItem(option)
            self.initStyleOption(opt, index)
            opt.text = ""
            widget = opt.widget
            style = widget.style() if widget is not None else QApplication.style()
            style.drawControl(
                QStyle.ControlElement.CE_ItemViewItem,
                opt,
                painter,
                widget,
            )
            self._paint_excerpt(painter, option, index)
        else:
            super().paint(painter, option, index)

    def sizeHint(self, option, index):
        if index.column() == _EXCERPT_COLUMN:
            return self._excerpt_size(option, index)
        return super().sizeHint(option, index)

    def _excerpt_data(self, index):
        date_text = index.data(_SECTION_DATE_ROLE)
        segments = index.data(_SEGMENTS_ROLE) or []
        return date_text, segments

    def _excerpt_width(self, option):
        widget = option.widget
        if widget is not None:
            return widget.header().sectionSize(_EXCERPT_COLUMN)
        return option.rect.width()

    def _paint_excerpt(self, painter, option, index):
        date_text, segments = self._excerpt_data(index)
        if not date_text and not segments:
            return
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        normal = QApplication.font()
        bold = QFont(normal)
        bold.setBold(True)
        mono = mono_font(QApplication.font())
        tokens = current_tokens()
        normal_color = (
            option.palette.color(QPalette.ColorRole.HighlightedText)
            if selected
            else tokens.color("text")
        )
        runs = []
        if date_text:
            runs.extend([
                (date_text, mono, tokens.color("text_muted")),
                (_SEPARATOR, normal, normal_color),
            ])
        for text, highlighted in segments:
            font = bold if highlighted else normal
            color = tokens.color("accent") if highlighted else normal_color
            runs.append((text, font, color))
        lines = self._wrap_runs(runs, self._excerpt_width(option) - 2 * COLUMN_PADDING)
        if len(lines) > SEARCH_EXCERPT_LINES:
            lines = lines[:SEARCH_EXCERPT_LINES]
            lines[-1] = lines[-1] + [("…", normal, normal_color)]
        x0 = option.rect.left() + COLUMN_PADDING
        line_height = QFontMetrics(normal).height()
        y = option.rect.top() + line_height
        for line in lines:
            x = x0
            for text, font, color in line:
                painter.setFont(font)
                painter.setPen(color)
                painter.drawText(x, y, text)
                x += QFontMetrics(font).horizontalAdvance(text)
            y += line_height

    def _wrap_runs(self, runs, width):
        """Wraps runs into lines, each a list of `(text, font, color)`, keeping
        whole words together and never splitting a run mid-word."""
        lines = []
        current = []
        current_width = 0
        space_width = QFontMetrics(QApplication.font()).horizontalAdvance(" ")
        for text, font, color in runs:
            metrics = QFontMetrics(font)
            for i, word in enumerate(text.split(" ")):
                if i > 0:
                    if current_width and current_width + space_width > width:
                        lines.append(current)
                        current = []
                        current_width = 0
                    current.append((" ", font, color))
                    current_width += space_width
                if not word:
                    continue
                word_width = metrics.horizontalAdvance(word)
                if current_width and current_width + word_width > width:
                    lines.append(current)
                    current = []
                    current_width = 0
                current.append((word, font, color))
                current_width += word_width
        if current:
            lines.append(current)
        return lines

    def _excerpt_size(self, option, index):
        date_text, segments = self._excerpt_data(index)
        normal = QApplication.font()
        bold = QFont(normal)
        bold.setBold(True)
        mono = mono_font(QApplication.font())
        tokens = current_tokens()
        normal_color = (
            option.palette.color(QPalette.ColorRole.HighlightedText)
            if option.state & QStyle.StateFlag.State_Selected
            else tokens.color("text")
        )
        runs = []
        if date_text:
            runs.extend([
                (date_text, mono, tokens.color("text_muted")),
                (_SEPARATOR, normal, normal_color),
            ])
        for text, highlighted in segments:
            font = bold if highlighted else normal
            color = tokens.color("accent") if highlighted else normal_color
            runs.append((text, font, color))
        lines = self._wrap_runs(runs, self._excerpt_width(option) - 2 * COLUMN_PADDING)
        line_count = min(len(lines), SEARCH_EXCERPT_LINES)
        height = line_count * QFontMetrics(normal).height() + 2 * COLUMN_PADDING
        return QSize(self._excerpt_width(option), height)


class SearchPanel(QWidget):
    """The `Search` header, the query field and the results of the left pane.

    Off by default, the query filters the tasks of the last reload by title as
    it is typed. With the content toggle on, Return searches the text of every
    task file instead. The panel only reports which task a result points at;
    selecting it in the table is left to the window.

    Args:
        margin: the outer margin the panel shares with the rest of the window.
        parent: the widget the panel belongs to.
    """

    task_activated = Signal(object)

    def __init__(
        self,
        margin: int,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        # the tasks of the last reload, each with the title of its category
        self.entries: list[tuple[listing.TaskEntry, str]] = []
        # the groups of the last reload, or None when the panel was given no
        # groups and a content search reads the directory instead
        self._groups: list[listing.TaskGroup] | None = None
        self._directory = Path.cwd()
        self._base_title = ""
        # None until a content search runs for the current text
        self._content_hits: list[listing.ContentHit] | None = None

        self.search_results = _SearchResults()
        self.search_results.setColumnCount(4)
        self.search_results.setHeaderLabels(["Date", "Title", "Excerpt", "Category"])
        self.search_results.setRootIsDecorated(False)
        self.search_results.setFrameShape(QFrame.Shape.NoFrame)
        results_header = self.search_results.header()
        results_header.setStretchLastSection(False)
        results_header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        results_header.setSectionResizeMode(1, QHeaderView.ResizeMode.Interactive)
        results_header.setSectionResizeMode(2, QHeaderView.ResizeMode.Interactive)
        results_header.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        self.search_results.setColumnWidth(1, 150)
        self.search_results.setColumnWidth(2, 200)
        self.search_results.setColumnWidth(3, 65)
        results_header.setMinimumSectionSize(40)
        self.search_results.setItemDelegate(_ExcerptDelegate())
        results_header.sectionResized.connect(
            lambda _column, _old, _new: self.search_results.doItemsLayout()
        )

        # the header shares the model of the results and shows only its first
        # section, renamed `Search`, so it looks like the `Directory` header
        self.search_header = QHeaderView(Qt.Orientation.Horizontal)
        self.search_header.setModel(self.search_results.model())
        for column in (1, 2, 3):
            self.search_header.setSectionHidden(column, True)
        self.search_header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.search_header.setDefaultAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )
        self.search_header.model().setHeaderData(
            0, Qt.Orientation.Horizontal, "Search", Qt.ItemDataRole.DisplayRole
        )

        self.search_content_checkbox = icon_button(
            self.search_header, "Search in content", draw_content, "ContentToggle"
        )
        self.search_content_checkbox.setCheckable(True)
        self.search_content_checkbox.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.search_content_checkbox.setChecked(False)
        self.search_content_checkbox.setIconSize(
            QSize(SMALL_ICON_SIZE, SMALL_ICON_SIZE)
        )
        self.search_header.geometriesChanged.connect(self._place_header_toggle)
        # the Title column gives way when the pane cannot hold every column,
        # so the divider to Category stays inside the header
        results_header.viewport().installEventFilter(self)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(_TITLE_PLACEHOLDER)
        self.search_input.setClearButtonEnabled(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(margin, margin, 0, margin)
        layout.setSpacing(0)
        layout.addWidget(self.search_header)
        layout.addWidget(self.search_input)
        layout.addWidget(self.search_results, 1)

        self.search_input.textChanged.connect(self._on_input_changed)
        self.search_input.returnPressed.connect(self._on_return_pressed)
        self.search_content_checkbox.toggled.connect(self._on_content_toggled)
        # only a click or an activation reaches the table, so typing and a
        # refill of the results never move its selection
        self.search_results.itemClicked.connect(self.activate_result)
        self.search_results.itemActivated.connect(self.activate_result)
        self.escape_action = QAction("Clear the search field", self.search_input)
        self.escape_action.triggered.connect(
            lambda _checked=False: self.search_input.clear()
        )

    def set_entries(
        self,
        entries: list[tuple[listing.TaskEntry, str]],
        directory: Path,
        base_title: str,
        groups: list[listing.TaskGroup] | None = None,
    ) -> None:
        """Points the panel at the tasks of a reload and runs the query again.

        Args:
            entries: each listed task, closed ones included, with the title of
                its category.
            directory: the base folder a content search runs in.
            base_title: the category name of the tasks in the base folder.
            groups: the task groups of the same reload, which a content search
                reuses instead of reading the directory; None reads the
                directory when a content search runs.
        """
        self.entries = entries
        self._groups = groups
        self._directory = directory
        self._base_title = base_title
        self._content_hits = None
        self._filter()

    def activate_first_result(self) -> None:
        """Reports the first result, as Return in the field asks."""
        item = self.search_results.topLevelItem(0)
        if item is not None:
            self.activate_result(item, 0)

    def activate_result(self, item: QTreeWidgetItem, _column: int = 0) -> None:
        """Reports the task a result points at.

        Args:
            item: the result row that was clicked or activated.
            _column: the column of the row, unused.
        """
        self.task_activated.emit(Path(str(item.data(0, _PATH_ROLE))))

    def _content_mode(self) -> bool:
        return self.search_content_checkbox.isChecked()

    def _place_header_toggle(self) -> None:
        """Places the content toggle at the right end of the header, like the
        `Directory` header buttons."""
        header = self.search_header
        side = min(self.search_content_checkbox.sizeHint().height(), header.height())
        self.search_content_checkbox.resize(side, side)
        x = header.width() - _HEADER_BUTTON_MARGIN - side
        self.search_content_checkbox.move(x, (header.height() - side) // 2)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        """Fits the result columns to the header's viewport when it resizes."""
        if event.type() == QEvent.Type.Resize:
            self._fit_title_column()
        return super().eventFilter(watched, event)

    def _fit_title_column(self) -> None:
        """Shrinks the Title column to the room the other columns leave.

        The Date column sizes itself and the Category column is fixed, so the
        Title is the one that gives way; the divider to Category never leaves
        the visible width of the header. Content mode keeps its own widths.
        """
        if self._content_mode():
            return
        header = self.search_results.header()
        available = (
            header.viewport().width() - header.sectionSize(0) - header.sectionSize(3)
        )
        width = max(header.minimumSectionSize(), available)
        if width != header.sectionSize(1):
            header.resizeSection(1, width)

    def _on_input_changed(self, _text: str) -> None:
        if self._content_mode():
            # a content search runs only on Return, so new text drops old hits
            self.search_results.clear()
            self._content_hits = None
            self._refresh_content_message()
            return
        self._filter()

    def _on_content_toggled(self, checked: bool) -> None:
        self.search_results.clear()
        self._content_hits = None
        self.search_input.setPlaceholderText(
            _CONTENT_PLACEHOLDER if checked else _TITLE_PLACEHOLDER
        )
        self._refresh_content_message()
        if not checked:
            self._filter()

    def _refresh_content_message(self) -> None:
        """Shows the hint before a content search and `No results` after an
        empty one. The title filter shows no message."""
        if not self._content_mode():
            self.search_results.set_empty_message("")
        elif self._content_hits is None:
            self.search_results.set_empty_message("Press Enter to search content")
        elif not self._content_hits:
            self.search_results.set_empty_message("No results")
        else:
            self.search_results.set_empty_message("")

    def _on_return_pressed(self) -> None:
        if self._content_mode():
            self._run_content_search()
            return
        self.activate_first_result()

    def _run_content_search(self) -> None:
        query = self.search_input.text()
        if not query.strip():
            self.search_results.clear()
            self._content_hits = None
            self._refresh_content_message()
            return
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            if self._groups is not None:
                hits = listing.search_groups_contents(
                    self._groups, query, context_words=SEARCH_CONTEXT_WORDS
                )
            else:
                hits = listing.search_task_contents(
                    self._directory, query, context_words=SEARCH_CONTEXT_WORDS
                )
            self._content_hits = hits
            self._show_content_results(hits)
            self._refresh_content_message()
        finally:
            QApplication.restoreOverrideCursor()

    def _add_result(
        self,
        path: Path,
        date: str,
        title: str,
        excerpt: str,
        category: str,
        spans: list[tuple[int, int]] | None = None,
        section_date: str | None = None,
    ) -> QTreeWidgetItem:
        """Adds one result row: date, title, excerpt and a dimmed category.

        The excerpt is stored as plain text for the model and painted by the
        excerpt delegate, which wraps it and highlights the matched spans.
        """
        row = QTreeWidgetItem([date, helpers.readable_title(title), excerpt, category])
        row.setData(0, _PATH_ROLE, str(path))
        row.setData(_EXCERPT_COLUMN, _SECTION_DATE_ROLE, section_date)
        row.setData(
            _EXCERPT_COLUMN, _SEGMENTS_ROLE, _excerpt_segments(excerpt, spans or [])
        )
        dim = self.search_results.palette().color(QPalette.ColorRole.PlaceholderText)
        row.setData(_DIM_COLUMN, _DIM_ROLE, True)
        row.setForeground(_DIM_COLUMN, QBrush(dim))
        row.setTextAlignment(
            3, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        for column in range(4):
            row.setToolTip(column, str(path))
        self.search_results.addTopLevelItem(row)
        return row

    def _show_content_results(self, hits: list[listing.ContentHit]) -> None:
        self.search_results.clear()
        # the excerpt column only exists in content mode
        self.search_results.setHeaderHidden(False)
        self.search_results.setColumnHidden(2, False)
        results_header = self.search_results.header()
        results_header.setSectionResizeMode(2, QHeaderView.ResizeMode.Interactive)
        results_header.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        self.search_results.setColumnWidth(3, 65)

        for hit in hits:
            category = (
                hit.category.name if hit.category is not None else self._base_title
            )
            section_date = (
                hit.section_date.strftime(helpers.DATE_FORMAT)
                if hit.section_date is not None
                else None
            )
            self._add_result(
                hit.task_path,
                hit.date.strftime(helpers.DATE_FORMAT),
                hit.title,
                hit.excerpt,
                category,
                hit.spans,
                section_date,
            )

    def _filter(self) -> None:
        """Refills the results with the tasks whose title matches the query,
        keeping the current result selected when it still matches."""
        if self._content_mode():
            self.search_results.clear()
            self._content_hits = None
            return
        self.search_results.set_empty_message("")
        self.search_results.setColumnHidden(2, True)
        self.search_results.setHeaderHidden(False)

        tasks = [entry for entry, _ in self.entries]
        found = {
            entry.file
            for entry in listing.search_tasks(tasks, self.search_input.text())
        }
        current = self.search_results.currentItem()
        kept = str(current.data(0, _PATH_ROLE)) if current is not None else None

        self.search_results.clear()
        restored: QTreeWidgetItem | None = None
        for entry, category in self.entries:
            if entry.file not in found:
                continue
            row = self._add_result(
                entry.file, date_cell(entry), entry.title, "", category
            )
            if str(entry.file) == kept:
                restored = row

        if restored is not None:
            self.search_results.setCurrentItem(restored)

        self._fit_title_column()
