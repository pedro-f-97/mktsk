"""How a task row is laid out and painted: its columns, its cells and its delegate."""

import datetime
from typing import NamedTuple

from PySide6.QtCore import (
    QModelIndex,
    QPersistentModelIndex,
    QPointF,
    QRect,
    QSize,
    Qt,
)
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontDatabase,
    QFontMetrics,
    QPainter,
    QPalette,
    QStandardItem,
    QStandardItemModel,
)
from PySide6.QtWidgets import (
    QApplication,
    QHeaderView,
    QListWidgetItem,
    QProxyStyle,
    QStyle,
    QStyledItemDelegate,
    QStyleFactory,
    QStyleOption,
    QStyleOptionToolButton,
    QStyleOptionViewItem,
    QWidget,
)

from mktsk import helpers, listing, parsing, standards

from .icons import (
    _ICON_SIZE,
    _ROW_ICON_SIZE,
    _SMALL_ICON_SIZE,
    _draw_chevron_down,
    _draw_chevron_right,
    _draw_clip,
    _stroked_icon_at,
)
from .selection import (
    _ROW_LINE_REACH,
    _SELECTION_INDICATOR_GAP,
    _SELECTION_INDICATOR_WIDTH,
    _blend,
    _cell_pen,
    _colour_group,
    _paint_selection,
)
from .theme import (
    GROUP_TITLE_LETTER_SPACING,
    GROUP_TITLE_SIZE_DELTA_PT,
    GROUP_TITLE_WEIGHT,
    current_tokens,
    group_title_family,
    mono_font,
    text_font,
)

_ENTRY_ROLE = Qt.ItemDataRole.UserRole + 1
_COUNT_ROLE = Qt.ItemDataRole.UserRole + 2
_AGE_ROLE = Qt.ItemDataRole.UserRole + 3
_STATE_ROLE = Qt.ItemDataRole.UserRole + 4
# the category a heading stands for, carried by the `All` headings alone: an
# archive heading lists no folder that a new task could land in, so it has none
_CATEGORY_ROLE = Qt.ItemDataRole.UserRole + 5
# the number of tasks of the group a heading stands for in the current tab,
# painted at paint time and never stored in the item text
_GROUP_COUNT_ROLE = Qt.ItemDataRole.UserRole + 6
# whether a heading's group is collapsed, keyed by the group's destination
# path; shared by the Active and Closed tabs
_COLLAPSED_ROLE = Qt.ItemDataRole.UserRole + 7

# the clip column has no heading: the paperclip says it
_HEADINGS = ("Date", "Task", "", "State", "Interventions", "Last activity")

_COLUMN_PADDING = 6

# extra width reserved in the State column so the state text never overlaps
# the funnel filter button, which sits at the column's right edge. The button
# is wider than the drawn icon because of QToolButton padding.
_STATE_FILTER_BUTTON_SPACE = _ICON_SIZE + _COLUMN_PADDING

# how far the heading of a drop target blends from Base towards Highlight
_DROP_TINT_WEIGHT = 0.35

_DATE_TEXT_LEFT_PADDING = _SELECTION_INDICATOR_GAP  # at least _INDICATOR_WIDTH + 2

# the dot at the right end of the heading of the destination category
_MARKER_RADIUS = 4.0
_MARKER_INSET = 12

# the room a group title keeps at its left and the gap between it and its line
_GROUP_TITLE_PADDING = _COLUMN_PADDING
_GROUP_TITLE_GAP = 8
# the chevron glyph keeps the beside-text size; the cell and the hover box
# around it grow with the row, so the style frame stays inside the row
_GROUP_CHEVRON_CELL = _SMALL_ICON_SIZE
# the free room the square cell keeps above and below it inside the row
_GROUP_CHEVRON_MARGIN = 2

# the height of the hairline under a column header
_HEADER_LINE_HEIGHT = 1

_CELL_ALIGNMENT = int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
_COUNT_ALIGNMENT = int(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter)


def _group_chevron_cell(row: QRect) -> QRect:
    """Returns the square cell reserved at the left of a group row.

    The cell is the click area and the hover box, and it keeps the same margin
    above and below it inside the row, so the style frame never touches the row
    boundaries. It is the one geometry the click, the hover and the glyph share.

    Args:
        row: the group row.

    Returns:
        The square cell reserved for the collapse chevron.
    """
    side = row.height() - 2 * _GROUP_CHEVRON_MARGIN
    return QRect(
        row.left() + _GROUP_TITLE_PADDING,
        row.top() + _GROUP_CHEVRON_MARGIN,
        side,
        side,
    )


def _group_chevron_box(row: QRect) -> QRect:
    """Returns the square the chevron glyph is painted in.

    It sits inside the reserved cell, centred on both axes, so the glyph never
    leaves the room its cell keeps.

    Args:
        row: the group row.

    Returns:
        The box of the chevron glyph, inside its cell.
    """
    cell = _group_chevron_cell(row)
    offset = (cell.width() - _GROUP_CHEVRON_CELL) // 2
    return QRect(
        cell.left() + offset,
        cell.top() + offset,
        _GROUP_CHEVRON_CELL,
        _GROUP_CHEVRON_CELL,
    )


def _group_title_left(row: QRect) -> int:
    """Returns the x a group title starts at.

    The title starts after the reserved chevron cell and the same gap that
    separates it from its count and from the hairline, so the chevron never
    touches it, whether the group is collapsed or expanded.

    Args:
        row: the group row.

    Returns:
        The left edge of the title.
    """
    return _group_chevron_cell(row).right() + 1 + _GROUP_TITLE_GAP


def _row_background(
    index: QModelIndex | QPersistentModelIndex,
) -> QBrush:
    """Returns the brush a task row paints behind the style.

    Rows carry no background of their own: the palette shows through, and hover
    and selection stay on top. No row is striped.

    Args:
        index: the row being painted.

    Returns:
        A `NoBrush`, so the fill leaves the style's background in place.
    """
    return QBrush(Qt.BrushStyle.NoBrush)


def _header_hairline(rect: QRect) -> QRect:
    """Returns the hairline a header section paints under itself.

    Args:
        rect: the section rectangle.

    Returns:
        The bottom row of the section, one pixel high.
    """
    return QRect(rect.left(), rect.bottom() + 1 - _HEADER_LINE_HEIGHT, rect.width(), _HEADER_LINE_HEIGHT)


def _group_title_font(app_font: QFont) -> QFont:
    """Returns the font a group title is painted in.

    The bundled IBM Plex Mono SemiBold family at :data:`GROUP_TITLE_WEIGHT`,
    uppercased at paint time, with the theme's absolute letter spacing. Its
    point size is the application font's size plus
    :data:`GROUP_TITLE_SIZE_DELTA_PT`, so group titles are a bit bigger than
    task titles and grow with the application font.

    Args:
        app_font: the application font to size the group title against.

    Returns:
        The font of a group title.
    """
    font = QFont(group_title_family())
    point = app_font.pointSize()
    if point <= 0:
        point = QFontDatabase.systemFont(
            QFontDatabase.SystemFont.GeneralFont
        ).pointSize()
    font.setPointSizeF(point + GROUP_TITLE_SIZE_DELTA_PT)
    font.setWeight(GROUP_TITLE_WEIGHT)
    font.setCapitalization(QFont.Capitalization.AllUppercase)
    font.setLetterSpacing(
        QFont.SpacingType.AbsoluteSpacing, GROUP_TITLE_LETTER_SPACING
    )
    return font


def _group_title_colour() -> QColor:
    """Returns the colour a group title is painted in, read live from the theme."""
    return current_tokens().color("text")


def _hairline_colour() -> QColor:
    """Returns the hairline colour, read live from the theme."""
    return current_tokens().color("hairline")


def _group_hairline(rect: QRect, title_width: int, count_width: int, has_dot: bool) -> QRect:
    """Returns the hairline that runs from a group title to the row's right end.

    The line starts after the title and its count, and stops short of the
    destination dot when the group carries one.

    Args:
        rect: the group row.
        title_width: the width of the painted title.
        count_width: the width of the painted group count.
        has_dot: whether the destination dot is shown at the row's right end.

    Returns:
        The one-pixel hairline beside the title and its count.
    """
    left = _group_title_left(rect) + title_width + _GROUP_TITLE_GAP
    if count_width:
        # the hairline starts after the count and the gap that follows it
        left += count_width + _GROUP_TITLE_GAP
    right = rect.right()
    if has_dot:
        right -= _MARKER_INSET + int(_MARKER_RADIUS) + _GROUP_TITLE_GAP

    return QRect(left, rect.center().y(), max(right - left + 1, 0), 1)


class _Columns(NamedTuple):
    """The widths of the fixed columns of a row, but the task one."""

    date: int
    clip: int
    state: int
    interventions: int
    activity: int


def _heading_width(column: int) -> int:
    """Measures a heading in the bold application font, with its padding.

    Args:
        column: the index of the column, from the date on the left.

    Returns:
        The width the heading needs.
    """
    font = QFont(QApplication.font())
    font.setBold(True)
    return QFontMetrics(font).horizontalAdvance(_HEADINGS[column]) + 2 * _COLUMN_PADDING


def _column_widths() -> _Columns:
    """Measures the fixed columns from the font in use.

    Each starts as wide as its heading; the state column also fits the widest
    state, the clip column fits the icon and two digits, and the date column
    fits a date.

    Returns:
        The width of the date column, of the clip one, of the state one, of the
        interventions one and of the last activity one.
    """
    body = QFontMetrics(QApplication.font())
    mono = QFontMetrics(mono_font(QApplication.font()))
    # the state is painted bracketed in the mono font, so the column must hold
    # the widest bracketed state, not the widest bare state
    widest_state = max(
        mono.horizontalAdvance(f"[{state}]") for state in parsing.STATES
    )

    return _Columns(
        body.horizontalAdvance("dd/mm/yyyy") + 2 * _COLUMN_PADDING,
        _ICON_SIZE + body.horizontalAdvance("44") + 2 * _COLUMN_PADDING,
        max(
            _heading_width(3),
            widest_state + 2 * _COLUMN_PADDING + _STATE_FILTER_BUTTON_SPACE,
        ),
        _heading_width(4),
        _heading_width(5),
    )


def _state_column_min_width() -> int:
    """Minimum width of the State column so its text never overlaps the
    funnel filter button that sits at the column's right edge.

    Fixed at 66px so the column cannot be dragged narrow enough for the state
    text to collide with the button.
    """
    return 66


def _relative_age(last_activity: datetime.date, today: datetime.date) -> str:
    """Says how long ago a task was worked on: today, yesterday or N days ago.

    A future date reads as today.

    Args:
        last_activity: the most recent intervention of the task.
        today: the day the age is counted against.

    Returns:
        The age of the last activity of the task.
    """
    days = (today - last_activity).days

    if days <= 0:
        return "today"

    if days == 1:
        return "yesterday"

    return f"{days} days ago"


def _name_of(entry: listing.TaskEntry) -> str:
    """Returns the folder name of a task, or the archive name without its suffix.

    Args:
        entry: the task folder or archive.

    Returns:
        The task folder name, or the archive name without its suffix.
    """
    name = entry.file.name
    if standards.is_task_archive(name):
        return name.removesuffix(standards._ARCHIVE_SUFFIX)

    return entry.file.parent.name


def _date_cell(entry: listing.TaskEntry) -> str:
    """Returns the date of a task as the Date column shows it.

    A name that is not a task name gives its raw prefix.

    Args:
        entry: the task folder or archive.

    Returns:
        The date of the task as `dd/mm/yyyy`, or the raw prefix of its name.
    """
    name = _name_of(entry)
    parts = standards._task_date_and_title(name)
    if parts is None:
        return name.partition(standards._TASK_NAME_SEPARATOR)[0]

    return parts[0].strftime(helpers.DATE_FORMAT)


def _order_key(item: QListWidgetItem, column: int) -> datetime.date | str | int:
    """Returns the value a row sorts by in a column.

    Dates sort by folder date (other names last), titles without case, states in
    domain order and counts as numbers.

    Args:
        item: the row, carrying its task entry.
        column: the index of the column, from the date on the left.

    Returns:
        The value the row sorts by.
    """
    entry = item.data(_ENTRY_ROLE)

    if column == 0:
        parts = standards._task_date_and_title(_name_of(entry))
        return parts[0] if parts is not None else datetime.date.max

    if column == 1:
        return entry.title.casefold()

    if column == 3:
        return parsing.STATES.index(entry.state)

    if column == 4:
        return entry.interventions

    return entry.last_activity


class _FlatHeaderStyle(QProxyStyle):
    """Paints a header with no vertical separators and no border.

    Each section keeps its native label, alignment and sort indicator and
    paints only a one-pixel hairline under itself.
    """

    def drawControl(
        self,
        element: QStyle.ControlElement,
        option: QStyleOption,
        painter: QPainter,
        widget: QWidget | None = None,
    ) -> None:
        if element in (
            QStyle.ControlElement.CE_HeaderSection,
            QStyle.ControlElement.CE_HeaderEmptyArea,
        ):
            painter.fillRect(_header_hairline(option.rect), _hairline_colour())
            return

        super().drawControl(element, option, painter, widget)


class _ColumnHeader(QHeaderView):
    """The column headings, and the single source of column geometry.

    Sections resize by dragging, except the fixed clip column. The task column
    takes the remaining room.
    """

    def __init__(self, height: int, parent: QWidget | None = None) -> None:
        super().__init__(Qt.Orientation.Horizontal, parent)
        self.setStyle(
            _FlatHeaderStyle(QStyleFactory.create(QApplication.style().objectName()))
        )
        self.setFixedHeight(height)
        model = QStandardItemModel(0, 6, self)
        for i, text in enumerate(_HEADINGS):
            item = QStandardItem(text)
            if i == 4:
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            model.setHorizontalHeaderItem(i, item)
        self.setModel(model)
        self.setSectionsMovable(False)
        self.setSectionsClickable(True)
        self.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        # the clip column is a fixed size, so it holds its paperclip and its
        # number whatever the rest of the row does
        self.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self.setDefaultAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )
        cols = _column_widths()
        self.setMinimumSectionSize(min(cols))
        # the task column starts as the rest of the room a row has; auto-width
        # grows it from here up to the cap and never below it. The state counts
        # with its heading, not its widest state, so a wider state column never
        # pushes this start past the cap
        total = cols.clip + _heading_width(3) + cols.interventions + cols.activity
        self.default_task_width = max(total, 100)
        self.resizeSection(0, cols.date)
        self.resizeSection(1, self.default_task_width)
        self.resizeSection(2, cols.clip)
        self.resizeSection(3, cols.state)
        self.resizeSection(4, cols.interventions)
        self.resizeSection(5, cols.activity)


class _TaskDelegate(QStyledItemDelegate):
    """Paints a task row as the columns of the header, and headings across the
    row.

    Column geometry comes from the header and task data from the item roles, so
    painting reads no file. The selected row grows by the action bar band and gets
    the shared selection look: a tint, a rail and short bracket lines.

    Args:
        min_height: the height a plain row has, which is also the room the
            cells keep on the selected row, above the band it opens.
        accordion_height: the height of the band the action bar takes below the
            cells of the selected row.
        header: the header the geometry of every column is read from.
    """

    def __init__(
        self, min_height: int, accordion_height: int, header: _ColumnHeader
    ) -> None:
        super().__init__()
        self.min_height = min_height
        self.accordion_height = accordion_height
        self.header = header
        self.inset_row = -1
        # the category a heading stands for when it is the destination, held as
        # the string the row carries, or None when no category is the target
        self.destination: str | None = None
        # the row of the heading that stands for the category a drop would move
        # a task into, or -1 while no category is marked
        self.drop_row = -1
        # the row of the heading whose chevron cell the pointer is over, or -1
        # while the pointer is anywhere else
        self.hover_row = -1

    def column_rect(self, row: QRect, column: int) -> QRect:
        """Returns the rectangle of a column within a row, from the header
        geometry.

        Args:
            row: the row the column belongs to.
            column: the index of the column, from the date on the left.

        Returns:
            The rectangle the column occupies in the row.
        """
        return QRect(
            row.left() + self.header.sectionPosition(column),
            row.top(),
            self.header.sectionSize(column),
            row.height(),
        )

    def content_rect(self, row: QRect, column: int) -> QRect:
        """Returns the column rectangle clipped to the right edge of the row.

        Args:
            row: the row the column belongs to.
            column: the index of the column, from the date on the left.

        Returns:
            The rectangle the cell is painted in.
        """
        cell = self.column_rect(row, column)
        available = row.right() - cell.left() + 1
        if available < cell.width():
            cell.setWidth(max(available, 0))
        return cell

    def content_band(self, row: QRect) -> QRect:
        """Returns the part of a row that holds its cells.

        The selected row opens the accordion band below, and its cells keep the
        room a plain row has, so they stay where every other row paints them.
        """
        return QRect(
            row.left(), row.top(), row.width(), min(row.height(), self.min_height)
        )

    def _paint_row_lines(self, painter: QPainter, option: QStyleOptionViewItem) -> None:
        """Paints the short top and bottom lines that bracket the selected row.

        Args:
            painter: the painter the row is being drawn with.
            option: what the row is painted from, holding its rect, state
                and palette.
        """
        rect = option.rect
        thickness = _SELECTION_INDICATOR_WIDTH
        reach = thickness + _ROW_LINE_REACH
        group = _colour_group(option.state)
        colour = option.palette.color(group, QPalette.ColorRole.Highlight)
        for top in (rect.top(), rect.bottom() + 1 - thickness):
            painter.fillRect(QRect(rect.left(), top, reach, thickness), colour)

    def initStyleOption(
        self,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        """Clears the text of a task row so the style paints only its background.

        The cells are drawn in `paint`; headings keep their text.

        Args:
            option: the option the style will paint the row from.
            index: the index of the row being painted.
        """
        super().initStyleOption(option, index)
        if index.data(_COUNT_ROLE) is not None:
            option.text = ""

    def _paint_group_title(
        self,
        painter: QPainter,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
        has_dot: bool,
    ) -> None:
        """Paints a group title in mono uppercase, with its hairline.

        The title is capitalised by the font at paint time, so the text stored
        on the row is left exactly as it was.

        Args:
            painter: the painter the row is being drawn with.
            option: what the row is painted from, holding its rect.
            index: the row being painted.
            has_dot: whether the destination dot is shown at the row's right end.
        """
        font = _group_title_font(QApplication.font())
        metrics = QFontMetrics(font)
        text = str(index.data(Qt.ItemDataRole.DisplayRole) or "")
        count = index.data(_GROUP_COUNT_ROLE)
        count_text = str(count) if count is not None else ""
        left = _group_title_left(option.rect)
        right = option.rect.right() - _GROUP_TITLE_PADDING
        if has_dot:
            right = (
                option.rect.right()
                - _MARKER_INSET
                - int(_MARKER_RADIUS)
                - _GROUP_TITLE_GAP
            )
        title = metrics.elidedText(
            text.upper(), Qt.TextElideMode.ElideRight, max(right - left + 1, 0)
        )
        width = metrics.horizontalAdvance(title)

        collapsed = bool(index.data(_COLLAPSED_ROLE))
        if count is not None and count > 0:
            # the chevron, painted only when the group holds at least one task;
            # empty groups keep the reserved cell but show no glyph
            self._paint_chevron(painter, option.rect, collapsed)

        painter.save()
        painter.setFont(font)
        painter.setPen(_group_title_colour())
        painter.drawText(
            QRect(left, option.rect.top(), width, option.rect.height()),
            _CELL_ALIGNMENT,
            title,
        )
        painter.restore()

        # the count of the group's tasks in the current tab, in the muted
        # token and the same font as the title, to its right and before the
        # hairline; empty groups show 0
        count_x = left + width + _GROUP_TITLE_GAP
        count_metrics = QFontMetrics(font)
        count_width = count_metrics.horizontalAdvance(count_text)
        painter.save()
        painter.setFont(font)
        painter.setPen(current_tokens().color("text_muted"))
        painter.drawText(
            QRect(
                count_x, option.rect.top(), count_width, option.rect.height()
            ),
            _CELL_ALIGNMENT,
            count_text,
        )
        painter.restore()

        painter.fillRect(
            _group_hairline(option.rect, width, count_width, has_dot),
            _hairline_colour(),
        )

    def _paint_chevron_hover(
        self,
        painter: QPainter,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        """Paints the hover panel of a chevron cell, as the icon buttons do.

        The panel comes from the same primitive the style paints for the icon
        buttons of the window, with the same palette, so its shape, radius,
        line and colours are the style's own and no colour is written down.

        Args:
            painter: the painter the row is being drawn with.
            option: what the row is painted from, holding its rect, state and
                palette.
            index: the group row whose chevron cell is hovered.
        """
        panel = QStyleOptionToolButton()
        panel.rect = _group_chevron_cell(option.rect)
        panel.state = (
            QStyle.StateFlag.State_Enabled
            | QStyle.StateFlag.State_MouseOver
            | QStyle.StateFlag.State_Raised
        )
        panel.palette = option.palette
        widget = option.widget
        style = widget.style() if widget is not None else QApplication.style()
        style.drawPrimitive(
            QStyle.PrimitiveElement.PE_PanelButtonTool,
            panel,
            painter,
            widget,
        )

    def _paint_chevron(
        self,
        painter: QPainter,
        rect: QRect,
        collapsed: bool,
    ) -> None:
        """Paints the collapse chevron at the left of a group row.

        It points right when the group is collapsed and down when it is
        expanded, coloured from the `text_muted` token at the small icon size.

        Args:
            painter: the painter the row is being drawn with.
            rect: the group row rectangle.
            collapsed: whether the group is collapsed.
        """
        draw = _draw_chevron_right if collapsed else _draw_chevron_down
        color = current_tokens().color("text_muted")
        icon = _stroked_icon_at(color, draw, _SMALL_ICON_SIZE)
        pixmap = icon.pixmap(QSize(_SMALL_ICON_SIZE, _SMALL_ICON_SIZE))
        painter.drawPixmap(_group_chevron_box(rect), pixmap)

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        count = index.data(_COUNT_ROLE)
        # no row carries a background of its own: the fill is a no-op, so the
        # palette shows through under every row
        painter.fillRect(option.rect, _row_background(index))

        if count is None:
            # a separator is never selected and carries no bar, so it is painted
            # as an enabled row: both the fill and the text then come from the
            # palette group a task row uses, rather than the disabled grey a
            # non-selectable item would otherwise be drawn in
            separator_option = QStyleOptionViewItem(option)
            separator_option.state |= QStyle.StateFlag.State_Enabled
            group = _colour_group(separator_option.state)
            # the view fills the option's palette from the row it is about to
            # paint, and a non-selectable row reads its text from the Disabled
            # group; the state alone does not carry the style past that, so the
            # palette is pointed at the enabled group the fill comes from
            separator_option.palette.setCurrentColorGroup(group)
            if index.row() == self.drop_row:
                # the category a drop would move a task into, marked for as
                # long as the drag is over it
                painter.fillRect(
                    option.rect,
                    _blend(
                        option.palette.color(group, QPalette.ColorRole.Base),
                        option.palette.color(group, QPalette.ColorRole.Highlight),
                        _DROP_TINT_WEIGHT,
                    ),
                )
            # the base paint refills the text from the display role, so the
            # style is asked to paint the row directly: it draws no text, and
            # the title is painted here once in the mono uppercase style
            separator_option.text = ""
            widget = option.widget
            style = widget.style() if widget is not None else QApplication.style()
            style.drawControl(
                QStyle.ControlElement.CE_ItemViewItem,
                separator_option,
                painter,
                widget,
            )
            has_dot = self.destination is not None and (
                index.data(_CATEGORY_ROLE) == self.destination
            )
            group_count = index.data(_GROUP_COUNT_ROLE)
            if (
                index.row() == self.hover_row
                and group_count is not None
                and group_count > 0
            ):
                # the cell of a group that carries a chevron, under the pointer
                self._paint_chevron_hover(painter, separator_option, index)
            self._paint_group_title(painter, option, index, has_dot)
            if has_dot:
                # the destination marker, in the colour of the header icons
                painter.save()
                painter.setRenderHint(QPainter.RenderHint.Antialiasing)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(option.palette.color(QPalette.ColorRole.ButtonText))
                painter.drawEllipse(
                    QPointF(
                        option.rect.right() - _MARKER_INSET,
                        option.rect.center().y(),
                    ),
                    _MARKER_RADIUS,
                    _MARKER_RADIUS,
                )
                painter.restore()
            return

        selected = index.row() == self.inset_row
        cells = self.content_band(option.rect) if selected else option.rect
        # the style paints the row, then the delegate paints its own selection
        super().paint(painter, option, index)
        if option.state & QStyle.StateFlag.State_Selected:
            _paint_selection(painter, option)
            self._paint_row_lines(painter, option)

        padding = self.header.style().pixelMetric(QStyle.PixelMetric.PM_HeaderMargin)
        entry = index.data(_ENTRY_ROLE)

        painter.save()
        pen_colour = _cell_pen(option)
        painter.setPen(pen_colour)
        # the date, state, interventions and last activity cells are painted in
        # the mono metadata font; the task title keeps the application font,
        # grown by `TEXT_SIZE_DELTA_PT`
        mono = mono_font(QApplication.font())
        mono_metrics = QFontMetrics(mono)
        task = text_font(QApplication.font())
        task_metrics = QFontMetrics(task)

        date_cell = self.content_rect(cells, 0)
        # keep the first glyph clear of the selection rail
        date_cell.setLeft(date_cell.left() + max(padding, _DATE_TEXT_LEFT_PADDING))
        date_text = mono_metrics.elidedText(
            _date_cell(entry), Qt.TextElideMode.ElideRight, date_cell.width()
        )
        painter.setFont(mono)
        painter.drawText(
            date_cell,
            _CELL_ALIGNMENT,
            date_text,
        )

        task_cell = self.content_rect(cells, 1)
        task_text = task_metrics.elidedText(
            helpers.readable_title(entry.title),
            Qt.TextElideMode.ElideRight,
            task_cell.width(),
        )
        painter.save()
        painter.setFont(task)
        painter.drawText(
            task_cell,
            _CELL_ALIGNMENT,
            task_text,
        )
        painter.restore()

        # the paperclip and the count, only when the task has attachments
        clip_cell = self.content_rect(cells, 2)
        attachments = entry.attachments
        if attachments:
            painter.save()
            # rendered at the row icon size and coloured from the palette, so it
            # keeps the same style and stroke weight as the directory header
            # icons and follows a theme switch
            clip_colour = (
                pen_colour
                if selected
                else option.palette.color(QPalette.ColorRole.ButtonText)
            )
            clip_icon = _stroked_icon_at(clip_colour, _draw_clip, _ROW_ICON_SIZE)
            clip_pixmap = clip_icon.pixmap(
                QSize(_ROW_ICON_SIZE, _ROW_ICON_SIZE)
            )
            target = QRect(
                clip_cell.left() + _COLUMN_PADDING,
                clip_cell.top() + (clip_cell.height() - _ROW_ICON_SIZE) // 2,
                _ROW_ICON_SIZE,
                _ROW_ICON_SIZE,
            )
            painter.drawPixmap(target, clip_pixmap)
            painter.restore()
            clip_cell.setLeft(clip_cell.left() + _COLUMN_PADDING + _ROW_ICON_SIZE)
        clip_text = str(attachments) if attachments else ""
        painter.drawText(
            clip_cell,
            _CELL_ALIGNMENT,
            option.fontMetrics.elidedText(
                clip_text, Qt.TextElideMode.ElideRight, clip_cell.width()
            ),
        )

        state_cell = self.content_rect(cells, 3)
        state = index.data(_STATE_ROLE) or ""
        # the bracketed state tag is painted in its state colour, read live
        state_text = mono_metrics.elidedText(
            f"[{state}]", Qt.TextElideMode.ElideRight, state_cell.width()
        )
        painter.setFont(mono)
        if state in parsing.STATES:
            # the bracketed state tag is painted in its state colour, read live
            token = f"state_{state.replace('-', '_')}"
            painter.setPen(current_tokens().color(token))
        painter.drawText(
            state_cell,
            _CELL_ALIGNMENT,
            state_text,
        )
        painter.setPen(pen_colour)
        count_cell = self.content_rect(cells, 4)
        count_text = mono_metrics.elidedText(
            index.data(_COUNT_ROLE) or "",
            Qt.TextElideMode.ElideRight,
            count_cell.width(),
        )
        painter.setFont(mono)
        painter.drawText(
            count_cell,
            _COUNT_ALIGNMENT,
            count_text,
        )
        age_cell = self.content_rect(cells, 5)
        age_text = mono_metrics.elidedText(
            index.data(_AGE_ROLE) or "",
            Qt.TextElideMode.ElideRight,
            age_cell.width(),
        )
        painter.setFont(mono)
        painter.drawText(
            age_cell,
            _CELL_ALIGNMENT,
            age_text,
        )
        painter.restore()

    def sizeHint(
        self, option: QStyleOptionViewItem, index: QModelIndex | QPersistentModelIndex
    ) -> QSize:
        # measure the row with the task text font, so the style's padding
        # follows the larger text and the height never clips it
        sized = QStyleOptionViewItem(option)
        sized.font = text_font(QApplication.font())
        size = super().sizeHint(sized, index)
        size.setWidth(self.header.length())
        height = max(size.height(), self.min_height)
        if (
            index.isValid()
            and index.row() == self.inset_row
            and index.data(_ENTRY_ROLE) is not None
        ):
            height += self.accordion_height
        size.setHeight(height)
        return size
