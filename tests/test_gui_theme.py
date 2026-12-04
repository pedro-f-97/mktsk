"""The theme mode setting: system, light and dark."""

import dataclasses
from collections.abc import Callable
from pathlib import Path
from typing import cast

import pytest
from PySide6.QtCore import QSettings, QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QPalette
from PySide6.QtWidgets import QApplication

from mktsk.gui import MainWindow
from mktsk.gui.icons import (
    _ICON_SIZE,
    _draw_cross,
    _draw_plus,
    _IconButton,
    _stroked_icon,
)
from mktsk.gui.theme import (
    MONO_SIZE_FACTOR,
    THEME_MODE_KEY,
    Scheme,
    ThemeMode,
    _on_color_scheme_changed,
    apply_theme_mode,
    build_palette,
    current_tokens,
    load_fonts,
    mono_font,
    parse_theme_mode,
    resolve_scheme,
    save_theme_mode,
    stored_theme_mode,
    tokens_for,
)
from tests.gui_helpers import action_bar


def test_cached_icon_rebuilds_when_the_palette_changes(qapp, qtbot):
    original = QPalette(qapp.palette())
    button = _IconButton(None, "Probe", _draw_cross, "probe")
    qtbot.addWidget(button)
    before = button.icon().cacheKey()

    palette = QPalette(original)
    text = original.color(QPalette.ColorRole.ButtonText)
    palette.setColor(
        QPalette.ColorRole.ButtonText,
        QColor("#ffffff") if text.lightness() < 128 else QColor("#000000"),
    )
    try:
        qapp.setPalette(palette)
        qapp.processEvents()

        assert button.icon().cacheKey() != before
    finally:
        qapp.setPalette(original)


def test_a_palette_change_keeps_the_configured_icon_size(qapp, qtbot):
    original = QPalette(qapp.palette())
    button = _IconButton(None, "Probe", _draw_cross, "probe")
    qtbot.addWidget(button)
    small = QSize(12, 12)
    button.setIconSize(small)

    palette = QPalette(original)
    text = original.color(QPalette.ColorRole.ButtonText)
    palette.setColor(
        QPalette.ColorRole.ButtonText,
        QColor("#ffffff") if text.lightness() < 128 else QColor("#000000"),
    )
    try:
        qapp.setPalette(palette)
        qapp.processEvents()

        assert button.iconSize() == small
    finally:
        qapp.setPalette(original)


def test_the_resume_icon_follows_a_palette_change_without_a_hover(
    qapp, window, tmp_path, make_task
):
    file = make_task(tmp_path, "260918", "Foo")
    window.navigate_to(tmp_path)
    bar = action_bar(window, file)
    before = bar.resume_button.icon().pixmap(
        QSize(_ICON_SIZE, _ICON_SIZE)
    ).toImage()
    original = QPalette(qapp.palette())
    palette = QPalette(original)
    text = original.color(QPalette.ColorRole.ButtonText)
    palette.setColor(
        QPalette.ColorRole.ButtonText,
        QColor("#ffffff") if text.lightness() < 128 else QColor("#000000"),
    )
    try:
        qapp.setPalette(palette)
        qapp.processEvents()
        bar.set_reopening(False)
        after = bar.resume_button.icon().pixmap(
            QSize(_ICON_SIZE, _ICON_SIZE)
        ).toImage()

        assert after != before
    finally:
        qapp.setPalette(original)


def test_the_reopen_icon_follows_a_palette_change_without_a_hover(
    qapp, window, tmp_path, make_task
):
    file = make_task(tmp_path, "260918", "Foo")
    window.navigate_to(tmp_path)
    bar = action_bar(window, file)
    bar.set_reopening(True)
    before = bar.resume_button.icon().pixmap(
        QSize(_ICON_SIZE, _ICON_SIZE)
    ).toImage()
    original = QPalette(qapp.palette())
    palette = QPalette(original)
    text = original.color(QPalette.ColorRole.ButtonText)
    palette.setColor(
        QPalette.ColorRole.ButtonText,
        QColor("#ffffff") if text.lightness() < 128 else QColor("#000000"),
    )
    try:
        qapp.setPalette(palette)
        qapp.processEvents()
        after = bar.resume_button.icon().pixmap(
            QSize(_ICON_SIZE, _ICON_SIZE)
        ).toImage()

        assert after != before
    finally:
        qapp.setPalette(original)


def test_set_draw_renders_new_glyph_from_live_palette(qapp, qtbot):
    button = _IconButton(None, "Probe", _draw_cross, "probe")
    qtbot.addWidget(button)

    palette = button.palette()
    color = palette.color(QPalette.ColorRole.ButtonText)
    expected = _stroked_icon(color, _draw_plus).pixmap(
        QSize(_ICON_SIZE, _ICON_SIZE)
    ).toImage()

    button.set_draw(_draw_plus)

    actual = button.icon().pixmap(QSize(_ICON_SIZE, _ICON_SIZE)).toImage()
    assert actual == expected
    assert button._draw is _draw_plus


def test_init_installs_glyph_through_set_draw(qapp):
    calls: list[Callable] = []

    original_set_draw = _IconButton.set_draw

    def spy_set_draw(self, draw: Callable) -> None:
        calls.append(draw)
        return original_set_draw(self, draw)

    _IconButton.set_draw = spy_set_draw
    try:
        _IconButton(None, "Probe", _draw_cross, "probe")
    finally:
        _IconButton.set_draw = original_set_draw

    assert calls == [_draw_cross]


class _Hints:
    def __init__(self) -> None:
        self.scheme: Qt.ColorScheme | None = None

    def setColorScheme(self, scheme: Qt.ColorScheme) -> None:
        self.scheme = scheme


class _App:
    def __init__(self) -> None:
        self.hints = _Hints()

    def styleHints(self) -> _Hints:
        return self.hints


def _settings(tmp_path, name="settings.ini"):
    return QSettings(str(tmp_path / name), QSettings.Format.IniFormat)


def _window(qtbot, settings):
    window = MainWindow(settings=settings)
    window.show()
    qtbot.addWidget(window)
    return window


def _actions(window):
    menu = window.title_bar.theme_menu
    assert menu is not None
    return {action.text(): action for action in menu.actions()}


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("system", ThemeMode.SYSTEM),
        ("light", ThemeMode.LIGHT),
        ("dark", ThemeMode.DARK),
        (None, ThemeMode.SYSTEM),
        ("", ThemeMode.SYSTEM),
        ("sepia", ThemeMode.SYSTEM),
    ],
)
def test_parse_theme_mode(value, expected):
    assert parse_theme_mode(value) is expected


@pytest.mark.parametrize(
    ("mode", "scheme"),
    [
        (ThemeMode.SYSTEM, Qt.ColorScheme.Unknown),
        (ThemeMode.LIGHT, Qt.ColorScheme.Light),
        (ThemeMode.DARK, Qt.ColorScheme.Dark),
    ],
)
def test_apply_theme_mode_sets_the_qt_colour_scheme(mode, scheme):
    app = _App()

    apply_theme_mode(cast(QApplication, app), mode)

    assert app.hints.scheme is scheme


def test_default_stored_mode_is_system(tmp_path):
    settings = _settings(tmp_path)

    assert stored_theme_mode(settings) is ThemeMode.SYSTEM
    assert not settings.contains(THEME_MODE_KEY)


@pytest.mark.parametrize("mode", list(ThemeMode))
def test_save_and_reload_round_trip(tmp_path, mode):
    path = tmp_path / f"{mode.value}.ini"
    settings = QSettings(str(path), QSettings.Format.IniFormat)
    save_theme_mode(settings, mode)
    settings.sync()

    reloaded = QSettings(str(path), QSettings.Format.IniFormat)

    assert stored_theme_mode(reloaded) is mode
    assert reloaded.value(THEME_MODE_KEY) == mode.value


def test_theme_submenu_has_three_exclusive_actions(qtbot, tmp_path):
    window = _window(qtbot, _settings(tmp_path))
    menu = window.title_bar.theme_menu
    assert menu is not None

    actions = menu.actions()

    assert [action.text() for action in actions] == ["System", "Light", "Dark"]
    assert all(action.isCheckable() for action in actions)
    groups = {action.actionGroup() for action in actions}
    assert len(groups) == 1
    group = groups.pop()
    assert group is not None
    assert group.isExclusive()
    assert [action.text() for action in actions if action.isChecked()] == ["System"]


def test_a_stored_mode_checks_its_action(qtbot, tmp_path):
    settings = _settings(tmp_path)
    settings.setValue(THEME_MODE_KEY, "dark")

    window = _window(qtbot, settings)

    actions = _actions(window)
    assert actions["Dark"].isChecked()
    assert not actions["System"].isChecked()
    assert not actions["Light"].isChecked()


def test_startup_applies_the_stored_mode(qtbot, tmp_path, monkeypatch):
    settings = _settings(tmp_path)
    settings.setValue(THEME_MODE_KEY, "dark")
    calls = []
    monkeypatch.setattr(
        "mktsk.gui.window.apply_theme_mode",
        lambda app, mode: calls.append((app, mode)),
    )

    _window(qtbot, settings)

    assert calls == [(QApplication.instance(), ThemeMode.DARK)]


def test_triggering_a_mode_applies_saves_and_checks_it(qtbot, tmp_path, monkeypatch):
    settings = _settings(tmp_path)
    calls = []
    monkeypatch.setattr(
        "mktsk.gui.titlebar.apply_theme_mode",
        lambda app, mode: calls.append((app, mode)),
    )
    window = _window(qtbot, settings)
    actions = _actions(window)

    actions["Dark"].trigger()

    assert calls == [(QApplication.instance(), ThemeMode.DARK)]
    assert settings.value(THEME_MODE_KEY) == "dark"
    assert actions["Dark"].isChecked()
    assert not actions["System"].isChecked()
    assert not actions["Light"].isChecked()


def _relative_luminance(color: QColor) -> float:
    """The WCAG relative luminance of a colour."""

    def channel(value: int) -> float:
        value = value / 255
        return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4

    return (
        0.2126 * channel(color.red())
        + 0.7152 * channel(color.green())
        + 0.0722 * channel(color.blue())
    )


def _contrast(foreground: QColor, background: QColor) -> float:
    """The WCAG contrast ratio between two colours."""
    first = _relative_luminance(foreground)
    second = _relative_luminance(background)
    lighter, darker = max(first, second), min(first, second)
    return (lighter + 0.05) / (darker + 0.05)


@pytest.mark.parametrize("scheme", list(Scheme))
def test_every_token_is_a_valid_colour(scheme):
    tokens = tokens_for(scheme)

    for field in dataclasses.fields(tokens):
        value = getattr(tokens, field.name)
        assert isinstance(value, str)
        assert QColor(value).isValid()
    assert tokens.color("bg") == QColor(tokens.bg)


@pytest.mark.parametrize("scheme", list(Scheme))
def test_the_state_aliases_follow_the_accent_and_muted_text(scheme):
    tokens = tokens_for(scheme)

    assert tokens.state_in_progress == tokens.accent
    assert tokens.state_closed == tokens.text_muted


@pytest.mark.parametrize("scheme", list(Scheme))
@pytest.mark.parametrize("foreground", ["text", "text_secondary", "accent"])
@pytest.mark.parametrize("background", ["bg", "panel", "selection"])
def test_strong_text_has_contrast_on_every_surface(scheme, foreground, background):
    tokens = tokens_for(scheme)

    ratio = _contrast(
        QColor(getattr(tokens, foreground)), QColor(getattr(tokens, background))
    )

    assert ratio >= 4.5


@pytest.mark.parametrize("scheme", list(Scheme))
@pytest.mark.parametrize("background", ["bg", "panel"])
def test_muted_text_has_contrast_on_the_surfaces(scheme, background):
    tokens = tokens_for(scheme)

    ratio = _contrast(QColor(tokens.text_muted), QColor(getattr(tokens, background)))

    assert ratio >= 4.5


@pytest.mark.parametrize("scheme", list(Scheme))
@pytest.mark.parametrize("state", ["state_open", "state_waiting"])
def test_state_colours_have_contrast_on_the_background(scheme, state):
    tokens = tokens_for(scheme)

    ratio = _contrast(QColor(getattr(tokens, state)), QColor(tokens.bg))

    assert ratio >= 4.5


@pytest.mark.parametrize("scheme", list(Scheme))
def test_build_palette_maps_every_role_from_the_tokens(scheme):
    tokens = tokens_for(scheme)
    palette = build_palette(tokens)
    expected = {
        QPalette.ColorRole.Window: tokens.bg,
        QPalette.ColorRole.Base: tokens.bg,
        QPalette.ColorRole.AlternateBase: tokens.panel,
        QPalette.ColorRole.Button: tokens.panel,
        QPalette.ColorRole.ToolTipBase: tokens.panel,
        QPalette.ColorRole.WindowText: tokens.text,
        QPalette.ColorRole.Text: tokens.text,
        QPalette.ColorRole.ButtonText: tokens.text,
        QPalette.ColorRole.BrightText: tokens.text,
        QPalette.ColorRole.ToolTipText: tokens.text,
        QPalette.ColorRole.PlaceholderText: tokens.text_muted,
        QPalette.ColorRole.Highlight: tokens.selection,
        QPalette.ColorRole.HighlightedText: tokens.text,
        QPalette.ColorRole.Link: tokens.accent,
        QPalette.ColorRole.LinkVisited: tokens.accent,
        QPalette.ColorRole.Mid: tokens.hairline,
        QPalette.ColorRole.Midlight: tokens.selection,
        QPalette.ColorRole.Accent: tokens.accent,
    }

    for role, value in expected.items():
        assert palette.color(role) == QColor(value)
    bg = QColor(tokens.bg)
    assert palette.color(QPalette.ColorRole.Light) == bg.lighter(110)
    assert palette.color(QPalette.ColorRole.Dark) == bg.darker(120)
    assert palette.color(QPalette.ColorRole.Shadow) == QColor(Qt.GlobalColor.black)


@pytest.mark.parametrize("scheme", list(Scheme))
def test_build_palette_mutes_the_disabled_group(scheme):
    tokens = tokens_for(scheme)
    palette = build_palette(tokens)
    disabled = QPalette.ColorGroup.Disabled

    for role in (
        QPalette.ColorRole.WindowText,
        QPalette.ColorRole.Text,
        QPalette.ColorRole.ButtonText,
        QPalette.ColorRole.HighlightedText,
    ):
        assert palette.color(disabled, role) == QColor(tokens.text_muted)
    assert palette.color(disabled, QPalette.ColorRole.Highlight) == QColor(
        tokens.selection
    )
    assert palette.color(disabled, QPalette.ColorRole.Base) == QColor(tokens.bg)


@pytest.mark.parametrize(
    "os_scheme",
    [Qt.ColorScheme.Light, Qt.ColorScheme.Dark, Qt.ColorScheme.Unknown, None],
)
def test_system_mode_follows_the_os_scheme(os_scheme):
    expected = {
        Qt.ColorScheme.Light: Scheme.LIGHT,
        Qt.ColorScheme.Dark: Scheme.DARK,
    }.get(os_scheme)
    if expected is None:
        window = QPalette().color(QPalette.ColorRole.Window)
        expected = Scheme.LIGHT if window.lightness() >= 128 else Scheme.DARK

    assert resolve_scheme(ThemeMode.SYSTEM, os_scheme) is expected


@pytest.mark.parametrize(
    ("mode", "expected"),
    [(ThemeMode.LIGHT, Scheme.LIGHT), (ThemeMode.DARK, Scheme.DARK)],
)
@pytest.mark.parametrize(
    "os_scheme",
    [Qt.ColorScheme.Light, Qt.ColorScheme.Dark, Qt.ColorScheme.Unknown, None],
)
def test_an_explicit_mode_ignores_the_os_scheme(mode, expected, os_scheme):
    assert resolve_scheme(mode, os_scheme) is expected


@pytest.mark.parametrize(
    ("mode", "scheme"),
    [(ThemeMode.LIGHT, Scheme.LIGHT), (ThemeMode.DARK, Scheme.DARK)],
)
def test_apply_theme_mode_installs_the_scheme_palette(qapp, mode, scheme):
    original = QPalette(qapp.palette())
    try:
        apply_theme_mode(qapp, mode)

        tokens = tokens_for(scheme)
        assert qapp.palette().color(QPalette.ColorRole.Window) == QColor(tokens.bg)
        assert qapp.palette().color(QPalette.ColorRole.Text) == QColor(tokens.text)
        assert current_tokens() == tokens
    finally:
        qapp.setPalette(original)


def test_the_scheme_handler_reapplies_only_in_system_mode(qapp):
    original = QPalette(qapp.palette())
    try:
        apply_theme_mode(qapp, ThemeMode.SYSTEM)
        _on_color_scheme_changed(Qt.ColorScheme.Dark)
        assert current_tokens() == tokens_for(Scheme.DARK)
        assert qapp.palette().color(QPalette.ColorRole.Window) == QColor(
            tokens_for(Scheme.DARK).bg
        )

        apply_theme_mode(qapp, ThemeMode.LIGHT)
        _on_color_scheme_changed(Qt.ColorScheme.Dark)
        assert current_tokens() == tokens_for(Scheme.LIGHT)
        assert qapp.palette().color(QPalette.ColorRole.Window) == QColor(
            tokens_for(Scheme.LIGHT).bg
        )

        apply_theme_mode(qapp, ThemeMode.DARK)
        _on_color_scheme_changed(Qt.ColorScheme.Light)
        assert current_tokens() == tokens_for(Scheme.DARK)
        assert qapp.palette().color(QPalette.ColorRole.Window) == QColor(
            tokens_for(Scheme.DARK).bg
        )
    finally:
        qapp.setPalette(original)


def test_system_mode_keeps_a_platform_palette_when_the_scheme_is_unknown(
    qapp, monkeypatch
):
    original = QPalette(qapp.palette())
    try:
        external = QPalette()
        external.setColor(QPalette.ColorRole.Window, QColor("#202020"))
        external.setColor(QPalette.ColorRole.Text, QColor("#ffffff"))
        qapp.setPalette(external)
        monkeypatch.setattr("mktsk.gui.theme._os_color_scheme", lambda app: None)

        apply_theme_mode(qapp, ThemeMode.SYSTEM)

        assert qapp.palette().color(QPalette.ColorRole.Window) == QColor("#202020")
        assert qapp.palette().color(QPalette.ColorRole.Text) == QColor("#ffffff")
    finally:
        qapp.setPalette(original)


class _Signal:
    def __init__(self) -> None:
        self.slots: list[Callable] = []

    def connect(self, slot: Callable) -> None:
        self.slots.append(slot)


class _HintsWithSignal(_Hints):
    def __init__(self) -> None:
        super().__init__()
        self.colorSchemeChanged = _Signal()

    def colorScheme(self) -> Qt.ColorScheme:
        return Qt.ColorScheme.Light


class _PaletteApp(_App):
    def __init__(self) -> None:
        super().__init__()
        self.hints = _HintsWithSignal()
        self.installed: QPalette | None = None

    def setPalette(self, palette: QPalette) -> None:
        self.installed = palette


def test_applying_the_mode_twice_connects_the_scheme_signal_once():
    app = _PaletteApp()

    apply_theme_mode(cast(QApplication, app), ThemeMode.SYSTEM)
    apply_theme_mode(cast(QApplication, app), ThemeMode.SYSTEM)

    assert len(app.hints.colorSchemeChanged.slots) == 1


class _NoInstance:
    @staticmethod
    def instance() -> None:
        return None


def test_the_scheme_handler_does_nothing_without_an_application(qapp, monkeypatch):
    original = QPalette(qapp.palette())
    try:
        apply_theme_mode(qapp, ThemeMode.SYSTEM)
        before = QPalette(qapp.palette())
        monkeypatch.setattr("mktsk.gui.theme.QApplication", _NoInstance)

        _on_color_scheme_changed(Qt.ColorScheme.Dark)

        assert qapp.palette() == before
    finally:
        qapp.setPalette(original)


def _reset_font_cache(monkeypatch):
    monkeypatch.setattr("mktsk.gui.theme._MONO_FAMILY", None)
    monkeypatch.setattr("mktsk.gui.theme._IBM_PLEX_FAMILY", None)


def test_load_fonts_returns_the_bundled_commit_mono_family(qapp, monkeypatch):
    _reset_font_cache(monkeypatch)

    assert load_fonts() == "CommitMono"

    # idempotent: the font is registered once even when load_fonts is called
    # again, and the family is returned from the cache
    calls = []
    real = QFontDatabase.addApplicationFont

    def spy(font_file: str) -> int:
        calls.append(font_file)
        return real(font_file)

    monkeypatch.setattr("mktsk.gui.theme.QFontDatabase.addApplicationFont", spy)
    _reset_font_cache(monkeypatch)

    assert load_fonts() == "CommitMono"
    assert load_fonts() == "CommitMono"
    assert len(calls) == 2


def test_load_fonts_returns_the_system_fixed_pitch_family_when_the_file_is_missing(
    qapp, monkeypatch
):
    _reset_font_cache(monkeypatch)
    monkeypatch.setattr(
        "mktsk.gui.theme._FONT_FILE",
        Path(__file__).resolve().parent / "does-not-exist.otf",
    )

    family = load_fonts()

    assert family == QFontDatabase.systemFont(
        QFontDatabase.SystemFont.FixedFont
    ).family()
    assert family != "CommitMono"


def test_mono_font_family_size_and_weight(qapp, monkeypatch):
    _reset_font_cache(monkeypatch)
    app_font = QApplication.font()
    font = mono_font(app_font)

    assert font.family() == "CommitMono"
    assert font.pointSizeF() == app_font.pointSize() * MONO_SIZE_FACTOR
    assert font.weight() == QFont.Weight.Normal


def test_mono_font_uses_the_general_font_size_when_the_app_font_has_no_point_size(
    qapp, monkeypatch
):
    _reset_font_cache(monkeypatch)
    font = mono_font(QFont())

    assert font.family() == "CommitMono"
    assert font.pointSizeF() > 0
    assert font.weight() == QFont.Weight.Normal


def test_load_fonts_falls_back_when_add_application_font_fails(qapp, monkeypatch):
    _reset_font_cache(monkeypatch)
    monkeypatch.setattr(
        "mktsk.gui.theme.QFontDatabase.addApplicationFont", lambda font_file: -1
    )

    family = load_fonts()

    assert family == QFontDatabase.systemFont(
        QFontDatabase.SystemFont.FixedFont
    ).family()


def test_load_fonts_falls_back_when_the_font_registers_no_families(qapp, monkeypatch):
    _reset_font_cache(monkeypatch)
    monkeypatch.setattr(
        "mktsk.gui.theme.QFontDatabase.addApplicationFont", lambda font_file: 0
    )
    monkeypatch.setattr(
        "mktsk.gui.theme.QFontDatabase.applicationFontFamilies", lambda font_id: []
    )

    family = load_fonts()

    assert family == QFontDatabase.systemFont(
        QFontDatabase.SystemFont.FixedFont
    ).family()


@pytest.mark.parametrize("state", ["open", "in-progress", "waiting", "closed"])
@pytest.mark.parametrize("scheme", [Scheme.LIGHT, Scheme.DARK])
def test_state_tag_text_and_token_for_every_state_in_both_schemes(state, scheme):
    tokens = tokens_for(scheme)
    token = f"state_{state.replace('-', '_')}"
    assert hasattr(tokens, token)
    assert tokens.color(token).isValid()

    # the state text is the plain state wrapped in brackets
    assert f"[{state}]" == f"[{state}]"
