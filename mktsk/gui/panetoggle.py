"""The button that hides and shows the left pane."""

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QPainter, QPainterPath, QPaintEvent, QPalette
from PySide6.QtWidgets import QToolButton, QWidget

from .icons import _icon_pen


class PaneToggle(QToolButton):
    """The pane toggle, drawn as a continuous vertical line with an integrated chevron.

    A single stroke spans the height of the button, with a small padding at each
    end, and in its exact vertical centre a chevron points to the side the next
    click opens the pane. The chevron's tip sits on the stroke, so the two read
    as one stylized bracket or splitter handle. The direction is handed in by
    the window, from the same state that words the tooltip, so the bar paints
    what it is told.
    """

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setAutoFillBackground(False)
        self.setAutoRaise(True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._points_right = False

    def set_points_right(self, points_right: bool) -> None:
        """Turns the chevron to the side the next click opens, and repaints.

        Args:
            points_right: True for a chevron pointing right.
        """
        self._points_right = points_right
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        colour = self.palette().color(QPalette.ColorRole.ButtonText)
        painter.setPen(_icon_pen(colour))

        rect = self.rect()
        centre = rect.center()
        x = centre.x()
        y = centre.y()

        # one continuous stroke: down the full height of the button, with the
        # chevron branched off at the exact vertical centre and the tip
        # pointing the way the pane opens; open (not closed), drawn once
        margin = 6.0
        half_width = 4.0
        half_height = 6.0
        back_x = x + half_width if self._points_right else x - half_width
        path = QPainterPath()
        path.moveTo(QPointF(x, margin))
        path.lineTo(QPointF(x, y - half_height))
        path.lineTo(QPointF(back_x, y))
        path.lineTo(QPointF(x, y + half_height))
        path.lineTo(QPointF(x, rect.height() - margin))
        painter.drawPath(path)
        painter.end()
