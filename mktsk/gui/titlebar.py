"""The window title bar: the settings button, the window icon and the three
window buttons.

The settings button sits at the far left, the three window buttons at the far
right, and the window icon is centered over the whole bar.
"""

from collections.abc import Callable
from typing import cast

from PySide6.QtCore import QEvent, QObject, QRectF, QSettings, QSize, Qt
from PySide6.QtGui import (
    QAction,
    QActionGroup,
    QMouseEvent,
    QPainter,
    QResizeEvent,
)
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QMenu,
    QSizePolicy,
    QWidget,
)

from .icons import (
    _draw_maximize,
    _draw_menu,
    _draw_minimize,
    _draw_restore,
    _draw_window_close,
    _FlatIconButton,
)
from .theme import (
    ThemeMode,
    apply_theme_mode,
    current_tokens,
    save_theme_mode,
    stored_theme_mode,
)

TITLEBAR_HEIGHT = 32


class TitleBar(QWidget):
    """Horizontal bar showing the settings button, the window icon and the
    three window buttons.

    The bar has a fixed height. The settings button sits at the far left, the
    minimize, maximize and close buttons at the far right, and the window icon
    is centered over the full width of the bar. The settings menu carries the
    Directory submenu first, then Reminders, then Keyboard shortcuts and Theme.

    Args:
        window: the top-level window whose icon the bar shows.
        parent: the parent widget of the bar, or None.
        settings: the GUI settings that hold the theme mode; when it is None,
            the settings dropdown carries no theme entry.
    """

    def __init__(
        self,
        window: QWidget,
        parent: QWidget | None = None,
        settings: QSettings | None = None,
    ) -> None:
        super().__init__(parent)
        self.setFixedHeight(TITLEBAR_HEIGHT)
        self._settings = settings

        layout = QHBoxLayout(self)
        # small left margin, none on the right, no space between the buttons
        layout.setContentsMargins(4, 0, 0, 0)
        layout.setSpacing(0)

        self.settings_button = _FlatIconButton(
            self, "Settings", _draw_menu, "titlebar-settings"
        )
        self.settings_button.setObjectName("titlebar-settings")
        self.settings_button.setSizePolicy(
            QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding
        )
        layout.addWidget(self.settings_button)

        self.settings_menu = QMenu(self.settings_button)
        self.directory_menu = self.settings_menu.addMenu("Directory")
        self.base_folder_action = self.directory_menu.addAction("Base folder...")
        self.new_category_action = self.directory_menu.addAction("New category...")
        self.reminders_action = self.settings_menu.addAction("Reminders...")
        self.shortcuts_action = self.settings_menu.addAction("Keyboard shortcuts...")
        self.theme_menu: QMenu | None = None
        self.theme_actions: dict[ThemeMode, QAction] = {}
        if settings is not None:
            self._build_theme_menu(settings)
        self.settings_button.clicked.connect(self._open_settings_menu)

        # the stretch pushes the window buttons to the right edge; the icon is
        # placed over the whole width in resizeEvent rather than between the
        # settings button and the buttons, so it keeps the window's centre
        layout.addStretch()

        self.icon_label = QLabel(self)
        self.icon_label.setObjectName("titlebar-icon")
        self.icon_label.setPixmap(window.windowIcon().pixmap(QSize(16, 16)))

        self._window = window
        self._drag_pending = False
        window.installEventFilter(self)

        self.minimize_button = _FlatIconButton(
            self, "Minimize", _draw_minimize, "titlebar-minimize"
        )
        self.minimize_button.setObjectName("titlebar-minimize")
        self.minimize_button.clicked.connect(window.showMinimized)
        self.minimize_button.setSizePolicy(
            QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding
        )
        layout.addWidget(self.minimize_button)

        self.maximize_button = _FlatIconButton(
            self, "Maximize", _draw_maximize, "titlebar-maximize"
        )
        self.maximize_button.setObjectName("titlebar-maximize")
        self.maximize_button.clicked.connect(self._on_maximize_clicked)
        self.maximize_button.setSizePolicy(
            QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding
        )
        layout.addWidget(self.maximize_button)

        self.close_button = _FlatIconButton(
            self,
            "Close",
            _draw_window_close,
            "titlebar-close",
            hover_color=current_tokens().color("danger"),
        )
        self.close_button.setObjectName("titlebar-close")
        self.close_button.clicked.connect(window.close)
        self.close_button.setSizePolicy(
            QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding
        )
        layout.addWidget(self.close_button)

        self._sync_maximize_button()
        self._center_icon()

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        """React to window state changes without swallowing any event."""
        if event.type() == QEvent.Type.WindowStateChange:
            self._sync_maximize_button()
        return False

    def _on_maximize_clicked(self) -> None:
        """Toggles between maximized and normal, following the window state."""
        self._toggle_maximize()

    def _toggle_maximize(self) -> None:
        """Toggles between maximized and normal, following the window state."""
        if self._window.isMaximized():
            self._window.showNormal()
        else:
            self._window.showMaximized()

    def resizeEvent(self, event: QResizeEvent) -> None:
        """Centers the icon over the full width of the bar."""
        super().resizeEvent(event)
        self._center_icon()

    def _center_icon(self) -> None:
        """Places the icon at the horizontal center of the whole bar.

        The icon is not part of the layout flow: equal stretches on either side
        would center it in the room left between the settings button and the
        window buttons, which is not the middle of the window when the two ends
        differ in width. Placing it over the full width keeps it at the true
        center at any size.
        """
        icon_size = self.icon_label.sizeHint()
        x = (self.width() - icon_size.width()) // 2
        y = (self.height() - icon_size.height()) // 2
        self.icon_label.setGeometry(x, y, icon_size.width(), icon_size.height())

    def _open_settings_menu(self) -> None:
        """Opens the settings dropdown menu under the settings button."""
        self.settings_menu.popup(
            self.settings_button.mapToGlobal(self.settings_button.rect().bottomLeft())
        )

    def _build_theme_menu(self, settings: QSettings) -> None:
        """Adds the Theme submenu with one checked action per mode."""
        current = stored_theme_mode(settings)
        self.theme_menu = self.settings_menu.addMenu("Theme")
        group = QActionGroup(self.theme_menu)
        group.setExclusive(True)
        for mode, label in (
            (ThemeMode.SYSTEM, "System"),
            (ThemeMode.LIGHT, "Light"),
            (ThemeMode.DARK, "Dark"),
        ):
            action = QAction(label, group)
            action.setCheckable(True)
            action.setChecked(mode is current)
            action.triggered.connect(
                lambda _checked=False, chosen=mode: self._select_theme_mode(chosen)
            )
            self.theme_menu.addAction(action)
            self.theme_actions[mode] = action

    def _select_theme_mode(self, mode: ThemeMode) -> None:
        """Applies and saves a mode, and checks its action."""
        apply_theme_mode(cast(QApplication, QApplication.instance()), mode)
        save_theme_mode(cast(QSettings, self._settings), mode)
        self.theme_actions[mode].setChecked(True)

    def _sync_maximize_button(self) -> None:
        """Sets the maximize button's icon and tooltip to match the window."""
        if self._window.isMaximized():
            self._set_maximize_button(_draw_restore, "Restore")
        else:
            self._set_maximize_button(_draw_maximize, "Maximize")

    def _set_maximize_button(
        self, draw: Callable[[QPainter, QRectF], None], tooltip: str
    ) -> None:
        """Swaps the maximize button's drawer and redraws it for the palette.

        Updating the drawer via :meth:`_IconButton.set_draw` keeps
        palette-change redraw working: :meth:`_IconButton.changeEvent`
        re-uses the drawer whenever the theme switches.
        """
        button = self.maximize_button
        button.set_draw(draw)
        button.setToolTip(tooltip)
        button.setAccessibleName(tooltip)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        """Records a drag started with the left button and accepts it."""
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pending = True
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        """Delegates the move to the operating system, once per press."""
        if self._drag_pending and event.buttons() & Qt.MouseButton.LeftButton:
            self._drag_pending = False
            handle = self._window.windowHandle()
            if handle is not None:
                handle.startSystemMove()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        """Cancels a pending drag when the button is released."""
        self._drag_pending = False
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        """Toggles maximized/normal on a left-button double click."""
        if event.button() == Qt.MouseButton.LeftButton:
            self._toggle_maximize()
            event.accept()
        else:
            super().mouseDoubleClickEvent(event)
