"""The theme mode setting: system, light or dark.

The mode only picks the Qt colour scheme. No palette and no stylesheet is
defined here, so system mode keeps the look the platform already gives the
application.
"""

import enum

from PySide6.QtCore import QSettings, Qt
from PySide6.QtWidgets import QApplication

THEME_MODE_KEY = "theme/mode"


class ThemeMode(enum.StrEnum):
    """The colour scheme the user picked for the interface."""

    SYSTEM = "system"
    LIGHT = "light"
    DARK = "dark"


_COLOR_SCHEMES = {
    ThemeMode.SYSTEM: Qt.ColorScheme.Unknown,
    ThemeMode.LIGHT: Qt.ColorScheme.Light,
    ThemeMode.DARK: Qt.ColorScheme.Dark,
}


def parse_theme_mode(value: object) -> ThemeMode:
    """Reads a stored theme mode, falling back to the system mode.

    Args:
        value: the value read from the settings, or anything else.

    Returns:
        The matching mode, or :attr:`ThemeMode.SYSTEM` when the value is
        missing or not one of the three modes.
    """
    try:
        return ThemeMode(value)
    except (TypeError, ValueError):
        return ThemeMode.SYSTEM


def apply_theme_mode(app: QApplication, mode: ThemeMode) -> None:
    """Applies the mode to the application through the Qt colour scheme.

    Args:
        app: the application whose scheme changes.
        mode: the mode to apply.
    """
    app.styleHints().setColorScheme(_COLOR_SCHEMES[mode])


def stored_theme_mode(settings: QSettings) -> ThemeMode:
    """Reads the theme mode stored in the GUI settings.

    Args:
        settings: the settings the GUI already uses.

    Returns:
        The stored mode, or :attr:`ThemeMode.SYSTEM` when nothing valid is
        stored.
    """
    return parse_theme_mode(settings.value(THEME_MODE_KEY))


def save_theme_mode(settings: QSettings, mode: ThemeMode) -> None:
    """Stores the theme mode in the GUI settings.

    Args:
        settings: the settings the GUI already uses.
        mode: the mode to store.
    """
    settings.setValue(THEME_MODE_KEY, mode.value)
