"""The light and dark app palettes and the theme mode setting.

The tokens in one table at the top of this module build every application
colour. Widgets read the palette and write no colour of their own, so the two
schemes switch without touching a widget. The mode picks a scheme, and system
mode follows the operating system while it is active.
"""

import enum
import weakref
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QPalette, QStyleHints
from PySide6.QtWidgets import QApplication

THEME_MODE_KEY = "theme/mode"

# the destination paths of the groups the user collapsed, shared by the
# Active and Closed tabs and kept between sessions
COLLAPSED_GROUPS_KEY = "groups/collapsed"

# the bundled monospace fonts, shipped with the application
_FONT_DIR = Path(__file__).resolve().parent / "fonts"
_FONT_FILE = _FONT_DIR / "CommitMono-400-Regular.otf"
_IBM_PLEX_FILE = _FONT_DIR / "IBMPlexMono-SemiBold.ttf"
# the family names the fonts register under, once loaded
_MONO_FAMILY: str | None = None
_IBM_PLEX_FAMILY: str | None = None
# how small the metadata text is next to the application font
MONO_SIZE_FACTOR = 0.9

# how much larger the task text is than the application font
TEXT_SIZE_DELTA_PT = 1.0

# how much larger a group title is than the application font; group titles are
# painted a bit bigger than task titles
GROUP_TITLE_SIZE_DELTA_PT = 1.5

# the absolute letter spacing of the uppercase mono group titles, in pixels
GROUP_TITLE_LETTER_SPACING = 1.4

# the weight of the uppercase mono group titles; the bundled IBM Plex Mono
# SemiBold face resolves to this weight without synthesis
GROUP_TITLE_WEIGHT = QFont.Weight.DemiBold


class ThemeMode(enum.StrEnum):
    """The colour scheme the user picked for the interface."""

    SYSTEM = "system"
    LIGHT = "light"
    DARK = "dark"


class Scheme(enum.StrEnum):
    """One of the two app palettes."""

    LIGHT = "light"
    DARK = "dark"


@dataclass(frozen=True)
class Tokens:
    """The colours of one app palette, each a hex string.

    The values live in :data:`_TOKENS`, which is the one place to edit a
    colour. `state_in_progress` is the accent and `state_closed` the muted
    text, so the state colours stay in step with them. `danger` is the
    hover colour of the close button, drawn red-like in both schemes.
    """

    bg: str
    panel: str
    selection: str
    hairline: str
    text: str
    text_secondary: str
    text_muted: str
    accent: str
    danger: str
    state_open: str
    state_in_progress: str
    state_waiting: str
    state_closed: str

    def color(self, role: str) -> QColor:
        """Returns the colour of one token.

        Args:
            role: the name of a field of this dataclass, such as `bg`.

        Returns:
            The colour the token names.
        """
        return QColor(getattr(self, role))


_TOKENS = {
    Scheme.LIGHT: Tokens(
        bg="#F3F7F4",
        panel="#EAF0EB",
        selection="#DEE6DF",
        hairline="#D5DDD6",
        text="#121816",
        text_secondary="#48524C",
        text_muted="#5E6A63",
        accent="#1F6B45",
        danger="#B3261E",
        state_open="#56707F",
        state_in_progress="#1F6B45",
        state_waiting="#7A6590",
        state_closed="#5E6A63",
    ),
    # provisional until the user judges the dark look on screen
    Scheme.DARK: Tokens(
        bg="#0C130F",
        panel="#131C16",
        selection="#1D2A21",
        hairline="#25322A",
        text="#E6EEE8",
        text_secondary="#A9B5AD",
        text_muted="#84928A",
        accent="#7FD6A0",
        danger="#E5383B",
        state_open="#8FA7B8",
        state_in_progress="#7FD6A0",
        state_waiting="#B2A0CC",
        state_closed="#84928A",
    ),
}

_COLOR_SCHEMES = {
    ThemeMode.SYSTEM: Qt.ColorScheme.Unknown,
    ThemeMode.LIGHT: Qt.ColorScheme.Light,
    ThemeMode.DARK: Qt.ColorScheme.Dark,
}

_current_mode = ThemeMode.SYSTEM
_current_scheme = Scheme.LIGHT
_connected_hints: weakref.WeakSet[QStyleHints] = weakref.WeakSet()


def tokens_for(scheme: Scheme) -> Tokens:
    """Returns the token table of a scheme.

    Args:
        scheme: the scheme to read.

    Returns:
        The tokens of that scheme.
    """
    return _TOKENS[scheme]


def current_tokens() -> Tokens:
    """Returns the tokens of the scheme applied last, light before any apply."""
    return tokens_for(_current_scheme)


def _fallback_family() -> str:
    """Returns the system fixed-pitch family used when the bundled font fails."""
    return QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont).family()


def load_fonts() -> str:
    """Registers the bundled fonts and returns the Commit Mono family name.

    The fonts are loaded once; a second call is a no-op. If a file is missing
    or fails to load, returns the system fixed-pitch family for Commit Mono
    and never raises.
    """
    global _MONO_FAMILY, _IBM_PLEX_FAMILY
    if _MONO_FAMILY is None:
        if not _FONT_FILE.exists():
            _MONO_FAMILY = _fallback_family()
        else:
            font_id = QFontDatabase.addApplicationFont(str(_FONT_FILE))
            if font_id == -1:
                _MONO_FAMILY = _fallback_family()
            else:
                families = QFontDatabase.applicationFontFamilies(font_id)
                _MONO_FAMILY = families[0] if families else _fallback_family()
    if _IBM_PLEX_FAMILY is None and _IBM_PLEX_FILE.exists():
        ibm_id = QFontDatabase.addApplicationFont(str(_IBM_PLEX_FILE))
        if ibm_id != -1:
            ibm_families = QFontDatabase.applicationFontFamilies(ibm_id)
            if ibm_families:
                _IBM_PLEX_FAMILY = ibm_families[0]
    return _MONO_FAMILY


def group_title_family() -> str:
    """Returns the family name of the bundled IBM Plex Mono SemiBold face.

    The name is taken from what :func:`addApplicationFont` returned for the
    bundled TTF, so it always matches the real registered face. If the font
    could not be loaded, falls back to the Commit Mono family.

    Returns:
        The IBM Plex Mono family name, or the Commit Mono family as fallback.
    """
    load_fonts()
    if _IBM_PLEX_FAMILY is not None:
        return _IBM_PLEX_FAMILY
    return load_fonts()


def mono_font(app_font: QFont) -> QFont:
    """Returns the monospace metadata font.

    It carries the bundled Commit Mono family at 0.9 times the size of the
    application font, in normal weight.

    Args:
        app_font: the application font to size the metadata font against.

    Returns:
        A QFont in the Commit Mono family, smaller than the application font.
    """
    font = QFont(load_fonts())
    point = app_font.pointSize()
    if point <= 0:
        point = QFontDatabase.systemFont(
            QFontDatabase.SystemFont.GeneralFont
        ).pointSize()
    font.setPointSizeF(point * MONO_SIZE_FACTOR)
    font.setWeight(QFont.Weight.Normal)
    return font


def text_font(app_font: QFont) -> QFont:
    """Returns the font a task title is painted in.

    It carries the application font at its point size plus
    :data:`TEXT_SIZE_DELTA_PT`, so the task text grows without changing the
    application font itself.

    Args:
        app_font: the application font to size the task text against.

    Returns:
        A QFont of the application font's family, larger by the delta.
    """
    font = QFont(app_font)
    point = app_font.pointSizeF()
    if point <= 0:
        point = QFontDatabase.systemFont(
            QFontDatabase.SystemFont.GeneralFont
        ).pointSizeF()
    font.setPointSizeF(point + TEXT_SIZE_DELTA_PT)
    return font


def build_palette(tokens: Tokens) -> QPalette:
    """Builds the application palette from one token table.

    Args:
        tokens: the token table of the scheme.

    Returns:
        A palette carrying the surfaces, text, accent and state colours of the
        tokens, with a muted disabled group.
    """
    bg = QColor(tokens.bg)
    panel = QColor(tokens.panel)
    selection = QColor(tokens.selection)
    hairline = QColor(tokens.hairline)
    text = QColor(tokens.text)
    text_muted = QColor(tokens.text_muted)
    accent = QColor(tokens.accent)

    palette = QPalette()
    for role in (QPalette.ColorRole.Window, QPalette.ColorRole.Base):
        palette.setColor(role, bg)
    for role in (
        QPalette.ColorRole.AlternateBase,
        QPalette.ColorRole.Button,
        QPalette.ColorRole.ToolTipBase,
    ):
        palette.setColor(role, panel)
    for role in (
        QPalette.ColorRole.WindowText,
        QPalette.ColorRole.Text,
        QPalette.ColorRole.ButtonText,
        QPalette.ColorRole.BrightText,
        QPalette.ColorRole.ToolTipText,
    ):
        palette.setColor(role, text)
    palette.setColor(QPalette.ColorRole.PlaceholderText, text_muted)
    palette.setColor(QPalette.ColorRole.Highlight, selection)
    palette.setColor(QPalette.ColorRole.HighlightedText, text)
    for role in (QPalette.ColorRole.Link, QPalette.ColorRole.LinkVisited):
        palette.setColor(role, accent)
    palette.setColor(QPalette.ColorRole.Light, bg.lighter(110))
    palette.setColor(QPalette.ColorRole.Dark, bg.darker(120))
    palette.setColor(QPalette.ColorRole.Shadow, QColor(Qt.GlobalColor.black))
    # the hover and pressed fills of the drawn buttons
    palette.setColor(QPalette.ColorRole.Midlight, selection)
    palette.setColor(QPalette.ColorRole.Mid, hairline)

    disabled = QPalette.ColorGroup.Disabled
    for role in (
        QPalette.ColorRole.WindowText,
        QPalette.ColorRole.Text,
        QPalette.ColorRole.ButtonText,
        QPalette.ColorRole.HighlightedText,
    ):
        palette.setColor(disabled, role, text_muted)
    palette.setColor(disabled, QPalette.ColorRole.Highlight, selection)

    palette.setColor(QPalette.ColorRole.Accent, accent)
    # the two-arg call above fills every group, including Disabled, but only
    # disabled, checked controls read the disabled Accent, so it stays muted
    # instead of flashing the accent colour
    palette.setColor(disabled, QPalette.ColorRole.Accent, text_muted)
    return palette


def resolve_scheme(mode: ThemeMode, os_scheme: Qt.ColorScheme | None) -> Scheme:
    """Picks the app scheme for a mode and the scheme the OS reports.

    Args:
        mode: the mode the user picked.
        os_scheme: the colour scheme the OS reports, or None when unknown.

    Returns:
        The scheme to apply. An unknown OS scheme falls back to the lightness
        of the default palette's window colour.
    """
    if mode is ThemeMode.LIGHT:
        return Scheme.LIGHT
    if mode is ThemeMode.DARK:
        return Scheme.DARK
    if os_scheme is Qt.ColorScheme.Light:
        return Scheme.LIGHT
    if os_scheme is Qt.ColorScheme.Dark:
        return Scheme.DARK
    window = QPalette().color(QPalette.ColorRole.Window)
    return Scheme.LIGHT if window.lightness() >= 128 else Scheme.DARK


def apply_theme_mode(app: QApplication, mode: ThemeMode) -> None:
    """Applies the mode to the application and its app palette.

    Args:
        app: the application whose scheme and palette change.
        mode: the mode to apply.
    """
    global _current_mode
    _current_mode = mode
    hints = app.styleHints()
    hints.setColorScheme(_COLOR_SCHEMES[mode])
    _apply_scheme(app, _os_color_scheme(app))
    _connect_color_scheme_changed(hints)


def _os_color_scheme(app: QApplication) -> Qt.ColorScheme | None:
    """Reads the scheme the platform reports, or None when it cannot."""
    color_scheme = getattr(app.styleHints(), "colorScheme", None)
    if color_scheme is None:
        return None
    return color_scheme()


def _apply_scheme(app: QApplication, os_scheme: Qt.ColorScheme | None) -> None:
    """Resolves and applies the palette of the stored mode."""
    global _current_scheme
    _current_scheme = resolve_scheme(_current_mode, os_scheme)
    if _keeps_platform_palette(app, os_scheme):
        return
    set_palette = getattr(app, "setPalette", None)
    if set_palette is not None:
        set_palette(build_palette(tokens_for(_current_scheme)))


def _keeps_platform_palette(
    app: QApplication, os_scheme: Qt.ColorScheme | None
) -> bool:
    """Tells whether system mode should keep the palette the platform set.

    Some platforms report no colour scheme but still hand the application a
    palette of their own. That palette is the OS look, so system mode keeps it
    rather than guessing; the app's own palettes are always replaced.
    """
    if _current_mode is not ThemeMode.SYSTEM:
        return False
    if os_scheme not in (None, Qt.ColorScheme.Unknown):
        return False
    palette = getattr(app, "palette", None)
    if palette is None:
        return False
    current = palette()
    if any(current == build_palette(tokens) for tokens in _TOKENS.values()):
        return False
    return current != QApplication.style().standardPalette()


def _connect_color_scheme_changed(hints: QStyleHints) -> None:
    """Connects the OS scheme signal once per style hints object."""
    changed = getattr(hints, "colorSchemeChanged", None)
    if changed is None or hints in _connected_hints:
        return
    _connected_hints.add(hints)
    changed.connect(_on_color_scheme_changed)


def _on_color_scheme_changed(os_scheme: Qt.ColorScheme) -> None:
    """Follows the OS scheme while system mode is the stored mode."""
    if _current_mode is not ThemeMode.SYSTEM:
        return
    app = QApplication.instance()
    if app is None:
        return
    _apply_scheme(cast(QApplication, app), os_scheme)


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
    except TypeError, ValueError:
        return ThemeMode.SYSTEM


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


def stored_collapsed_groups(settings: QSettings) -> list[str]:
    """Returns the destination paths of the collapsed groups.

    Entries whose group no longer exists are left here; the window drops them
    when it applies the state at start-up.

    Args:
        settings: the settings the GUI already uses.

    Returns:
        The stored destination paths, or an empty list when none is stored.
    """
    value = settings.value(COLLAPSED_GROUPS_KEY)
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    return [str(path) for path in value]


def save_collapsed_groups(settings: QSettings, paths: list[str]) -> None:
    """Stores the destination paths of the collapsed groups.

    Args:
        settings: the settings the GUI already uses.
        paths: the destination paths of the groups that are collapsed.
    """
    settings.setValue(COLLAPSED_GROUPS_KEY, paths)
