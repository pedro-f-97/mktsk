"""The funnel button that filters the task list by state."""

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QAction, QActionGroup
from PySide6.QtWidgets import QMenu, QWidget

from .actionbar import OFFERED_STATES
from .icons import SMALL_ICON_SIZE, IconButton, draw_filter


class StateFilterButton(IconButton):
    """The funnel button that filters the task list by state.

    It owns its menu of `All states` plus the states a task can be put in, and
    reports the state chosen from it through `state_chosen`. Its checked state
    and tooltip follow the chosen state, and a click opens the menu below it.

    Args:
        parent: the widget the button belongs to.
    """

    state_chosen = Signal(object)

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent, "Filter by state", draw_filter, "StateFilter")
        # the header icons are small; match them so the filter button
        # reads as part of the same icon set rather than standing out larger
        self.setIconSize(QSize(SMALL_ICON_SIZE, SMALL_ICON_SIZE))
        self.setCheckable(True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._chosen_state: str | None = None
        self.filter_menu = QMenu(self)
        group = QActionGroup(self.filter_menu)
        for offered in (None, *OFFERED_STATES):
            action = QAction(offered or "All states", group)
            action.setCheckable(True)
            action.setChecked(offered is None)
            action.triggered.connect(
                lambda _checked=False, chosen=offered: self.state_chosen.emit(chosen)
            )
            self.filter_menu.addAction(action)
        self.clicked.connect(self._open_menu)

    @property
    def chosen_state(self) -> str | None:
        """Returns the state the button filters by, or None for every state."""
        return self._chosen_state

    def set_chosen_state(self, state: str | None) -> None:
        """Sets the state the button filters by and updates its look.

        Args:
            state: the state to show, or None for every state.
        """
        self._chosen_state = state
        self.setChecked(state is not None)
        self.setToolTip(
            f"Filter by state: {state}" if state else "Filter by state"
        )

    def _open_menu(self) -> None:
        """Opens the state menu below the button.

        A click toggles a checkable button, so its check is put back to what
        the filter says before the menu opens.
        """
        self.setChecked(self._chosen_state is not None)
        self.filter_menu.popup(self.mapToGlobal(self.rect().bottomLeft()))
