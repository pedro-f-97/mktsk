"""The theme mode setting: system, light and dark."""

from collections.abc import Callable
from typing import cast

import pytest
from PySide6.QtCore import QSettings, QSize, Qt
from PySide6.QtGui import QColor, QPalette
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
    THEME_MODE_KEY,
    ThemeMode,
    apply_theme_mode,
    parse_theme_mode,
    save_theme_mode,
    stored_theme_mode,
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
