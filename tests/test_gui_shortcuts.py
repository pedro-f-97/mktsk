"""The centralized shortcut registry."""

import pytest
from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QWidget

from mktsk.gui.shortcuts import ShortcutRegistry


def _settings(tmp_path, name="settings.ini"):
    return QSettings(str(tmp_path / name), QSettings.Format.IniFormat)


def _registry(tmp_path):
    return ShortcutRegistry(_settings(tmp_path))


def _widget():
    return QWidget()


def _texts(sequences):
    return [
        sequence.toString(QKeySequence.SequenceFormat.PortableText)
        for sequence in sequences
    ]


def test_register_keeps_defaults_as_active_sequences(tmp_path, qtbot):
    registry = _registry(tmp_path)
    action = QAction("resume")
    registry.register(
        "task.resume",
        action,
        _widget(),
        [QKeySequence(Qt.Key.Key_Return), QKeySequence(Qt.Key.Key_Enter)],
    )

    assert _texts(registry.sequences_for("task.resume")) == ["Return", "Enter"]
    assert _texts(action.shortcuts()) == ["Return", "Enter"]


def test_register_rejects_duplicate_identifier(tmp_path, qtbot):
    registry = _registry(tmp_path)
    registry.register(
        "task.close", QAction("close"), _widget(), [QKeySequence("Ctrl+W")]
    )
    with pytest.raises(ValueError, match="already registered"):
        registry.register(
            "task.close", QAction("close"), _widget(), [QKeySequence("Ctrl+W")]
        )


def test_register_rejects_duplicate_default_sequences(tmp_path, qtbot):
    registry = _registry(tmp_path)
    with pytest.raises(ValueError, match="duplicate"):
        registry.register(
            "task.close",
            QAction("close"),
            _widget(),
            [QKeySequence("Ctrl+W"), QKeySequence("Ctrl+W")],
        )


def test_missing_settings_use_defaults_and_are_not_repaired(tmp_path, qtbot):
    registry = _registry(tmp_path)
    action = QAction("close")
    registry.register("task.close", action, _widget(), [QKeySequence("Ctrl+W")])

    repaired = registry.load()

    assert repaired == []
    assert _texts(registry.sequences_for("task.close")) == ["Ctrl+W"]
    assert _texts(action.shortcuts()) == ["Ctrl+W"]


def test_stored_sequences_are_loaded(tmp_path, qtbot):
    settings = _settings(tmp_path)
    settings.beginGroup("shortcuts")
    settings.setValue("task.close", ["Ctrl+W"])
    settings.endGroup()
    settings.sync()

    registry = _registry(tmp_path)
    action = QAction("close")
    registry.register("task.close", action, _widget(), [QKeySequence("Ctrl+Q")])

    repaired = registry.load()

    assert repaired == []
    assert _texts(registry.sequences_for("task.close")) == ["Ctrl+W"]
    assert _texts(action.shortcuts()) == ["Ctrl+W"]


def test_invalid_stored_value_falls_back_to_defaults_and_is_repaired(tmp_path, qtbot):
    settings = _settings(tmp_path)
    settings.beginGroup("shortcuts")
    settings.setValue("task.close", "not a list")
    settings.endGroup()
    settings.sync()

    registry = _registry(tmp_path)
    action = QAction("close")
    registry.register("task.close", action, _widget(), [QKeySequence("Ctrl+W")])

    repaired = registry.load()

    assert repaired == ["task.close"]
    assert _texts(registry.sequences_for("task.close")) == ["Ctrl+W"]


def test_empty_stored_value_falls_back_to_defaults_and_is_repaired(tmp_path, qtbot):
    settings = _settings(tmp_path)
    settings.beginGroup("shortcuts")
    settings.setValue("task.close", [])
    settings.endGroup()
    settings.sync()

    registry = _registry(tmp_path)
    action = QAction("close")
    registry.register("task.close", action, _widget(), [QKeySequence("Ctrl+W")])

    repaired = registry.load()

    assert repaired == ["task.close"]


def test_unparseable_stored_sequence_falls_back_to_defaults_and_is_repaired(
    tmp_path, qtbot
):
    settings = _settings(tmp_path)
    settings.beginGroup("shortcuts")
    settings.setValue("task.close", ["NotAValidSequence"])
    settings.endGroup()
    settings.sync()

    registry = _registry(tmp_path)
    action = QAction("close")
    registry.register("task.close", action, _widget(), [QKeySequence("Ctrl+W")])

    repaired = registry.load()

    assert repaired == ["task.close"]


def test_multiple_distinct_sequences_per_action_are_allowed(tmp_path, qtbot):
    registry = _registry(tmp_path)
    action = QAction("resume")
    registry.register(
        "task.resume",
        action,
        _widget(),
        [QKeySequence(Qt.Key.Key_Return), QKeySequence(Qt.Key.Key_Enter)],
    )

    registry.set_sequences(
        "task.resume",
        [QKeySequence(Qt.Key.Key_Return), QKeySequence(Qt.Key.Key_Enter)],
    )

    assert _texts(registry.sequences_for("task.resume")) == ["Return", "Enter"]


def test_duplicate_sequences_within_an_action_are_rejected(tmp_path, qtbot):
    registry = _registry(tmp_path)
    registry.register(
        "task.close", QAction("close"), _widget(), [QKeySequence("Ctrl+W")]
    )

    with pytest.raises(ValueError, match="duplicate"):
        registry.set_sequences(
            "task.close",
            [QKeySequence("Ctrl+W"), QKeySequence("Ctrl+W")],
        )


def test_conflict_with_another_action_is_rejected(tmp_path, qtbot):
    registry = _registry(tmp_path)
    registry.register(
        "task.close", QAction("close"), _widget(), [QKeySequence("Ctrl+W")]
    )
    registry.register("task.new", QAction("new"), _widget(), [QKeySequence("Ctrl+N")])

    with pytest.raises(ValueError):
        registry.set_sequences("task.new", [QKeySequence("Ctrl+W")])


def test_global_conflict_rejection_regardless_of_widget_and_context(tmp_path, qtbot):
    registry = _registry(tmp_path)
    registry.register(
        "task.close",
        QAction("close"),
        _widget(),
        [QKeySequence("Ctrl+W")],
        Qt.ShortcutContext.WidgetShortcut,
    )
    registry.register(
        "task.new",
        QAction("new"),
        _widget(),
        [QKeySequence("Ctrl+N")],
        Qt.ShortcutContext.WindowShortcut,
    )

    with pytest.raises(ValueError):
        registry.set_sequences("task.new", [QKeySequence("Ctrl+W")])


def test_load_conflicting_stored_settings_fall_back_to_defaults_and_are_repaired(
    tmp_path, qtbot
):
    settings = _settings(tmp_path)
    settings.beginGroup("shortcuts")
    settings.setValue("task.close", ["Ctrl+W"])
    settings.setValue("task.new", ["Ctrl+W"])
    settings.endGroup()
    settings.sync()

    registry = _registry(tmp_path)
    registry.register(
        "task.close", QAction("close"), _widget(), [QKeySequence("Ctrl+W")]
    )
    registry.register("task.new", QAction("new"), _widget(), [QKeySequence("Ctrl+N")])

    repaired = registry.load()

    assert repaired == ["task.new"]
    assert _texts(registry.sequences_for("task.new")) == ["Ctrl+N"]


def test_set_sequences_persists_portable_text_list(tmp_path, qtbot):
    settings = _settings(tmp_path)
    registry = _registry(tmp_path)
    registry.register(
        "task.close", QAction("close"), _widget(), [QKeySequence("Ctrl+Q")]
    )

    registry.set_sequences("task.close", [QKeySequence("Ctrl+W")])

    settings.beginGroup("shortcuts")
    stored = settings.value("task.close")
    settings.endGroup()

    assert stored == ["Ctrl+W"]


def test_set_sequences_updates_existing_action_in_place(tmp_path, qtbot):
    registry = _registry(tmp_path)
    action = QAction("close")
    registry.register("task.close", action, _widget(), [QKeySequence("Ctrl+Q")])

    registry.set_sequences("task.close", [QKeySequence("Ctrl+W")])

    assert _texts(action.shortcuts()) == ["Ctrl+W"]


def test_set_sequences_on_unknown_identifier_raises(tmp_path, qtbot):
    registry = _registry(tmp_path)
    with pytest.raises(KeyError):
        registry.set_sequences("task.unknown", [QKeySequence("Ctrl+W")])
