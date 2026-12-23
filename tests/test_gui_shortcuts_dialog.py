"""The keyboard shortcuts configuration dialog."""

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QApplication, QLabel, QPushButton, QWidget

from mktsk.gui.shortcuts import ShortcutRegistry
from mktsk.gui.shortcuts_dialog import ShortcutsDialog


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


def _open_dialog(qtbot, registry):
    dialog = ShortcutsDialog(registry)
    qtbot.addWidget(dialog)
    return dialog


def _add_button(row):
    for button in row.findChildren(QPushButton):
        if button.text() == "Add sequence":
            return button
    raise AssertionError("row has no Add sequence button")


def _remove_buttons(row):
    return [
        button
        for button in row.findChildren(QPushButton)
        if button.toolTip() == "Remove this sequence"
    ]


def _sequences(dialog, identifier):
    return _texts([edit.keySequence() for edit in dialog._edits[identifier]])


def test_dialog_displays_registered_actions_and_sequences(qtbot, tmp_path):
    registry = _registry(tmp_path)
    close = QAction("Close")
    registry.register("task.close", close, _widget(), [QKeySequence("Ctrl+W")])
    resume = QAction("Resume")
    registry.register(
        "task.resume",
        resume,
        _widget(),
        [QKeySequence(Qt.Key.Key_Return), QKeySequence(Qt.Key.Key_Enter)],
    )

    dialog = _open_dialog(qtbot, registry)

    assert set(dialog._edits) == {"task.close", "task.resume"}
    assert _sequences(dialog, "task.close") == ["Ctrl+W"]
    assert _sequences(dialog, "task.resume") == ["Return", "Enter"]
    assert dialog.windowTitle() == "Keyboard shortcuts"


def test_dialog_shows_action_descriptions(qtbot, tmp_path):
    registry = _registry(tmp_path)
    registry.register(
        "task.close", QAction("Close"), _widget(), [QKeySequence("Ctrl+W")]
    )

    dialog = _open_dialog(qtbot, registry)

    row = dialog._row_widgets["task.close"]
    labels = [label.text() for label in row.findChildren(QLabel)]
    assert "Close" in labels


def test_editing_a_sequence(qtbot, tmp_path):
    registry = _registry(tmp_path)
    registry.register(
        "task.close", QAction("Close"), _widget(), [QKeySequence("Ctrl+W")]
    )

    dialog = _open_dialog(qtbot, registry)
    edit = dialog._edits["task.close"][0]
    edit.setKeySequence(QKeySequence("Ctrl+Q"))
    dialog._on_change()

    assert _sequences(dialog, "task.close") == ["Ctrl+Q"]
    assert dialog._ok_button.isEnabled()
    assert dialog._error.isHidden()


def test_adding_a_sequence(qtbot, tmp_path):
    registry = _registry(tmp_path)
    registry.register(
        "task.close", QAction("Close"), _widget(), [QKeySequence("Ctrl+W")]
    )

    dialog = _open_dialog(qtbot, registry)
    dialog.show()
    dialog.activateWindow()
    QApplication.processEvents()
    row = dialog._row_widgets["task.close"]
    _add_button(row).click()

    new_edit = dialog._edits["task.close"][1]
    assert len(dialog._edits["task.close"]) == 2
    # the newly created editor receives focus and is ready to capture a shortcut
    assert QApplication.focusWidget() is new_edit
    # the new sequence is empty, so the dialog is invalid until it is filled
    assert not dialog._ok_button.isEnabled()
    assert not dialog._error.isHidden()

    dialog._edits["task.close"][1].setKeySequence(QKeySequence("Ctrl+Q"))
    dialog._on_change()
    assert dialog._ok_button.isEnabled()
    assert _sequences(dialog, "task.close") == ["Ctrl+W", "Ctrl+Q"]


def test_removing_a_sequence(qtbot, tmp_path):
    registry = _registry(tmp_path)
    registry.register(
        "task.resume",
        QAction("Resume"),
        _widget(),
        [QKeySequence(Qt.Key.Key_Return), QKeySequence(Qt.Key.Key_Enter)],
    )

    dialog = _open_dialog(qtbot, registry)
    row = dialog._row_widgets["task.resume"]
    _remove_buttons(row)[0].click()

    assert _sequences(dialog, "task.resume") == ["Enter"]
    assert dialog._ok_button.isEnabled()


def test_cannot_remove_the_last_sequence(qtbot, tmp_path):
    registry = _registry(tmp_path)
    registry.register(
        "task.close", QAction("Close"), _widget(), [QKeySequence("Ctrl+W")]
    )

    dialog = _open_dialog(qtbot, registry)
    row = dialog._row_widgets["task.close"]
    _remove_buttons(row)[0].click()

    assert _sequences(dialog, "task.close") == ["Ctrl+W"]
    assert not _remove_buttons(row)[0].isEnabled()


def test_empty_sequence_is_rejected(qtbot, tmp_path):
    registry = _registry(tmp_path)
    registry.register(
        "task.close", QAction("Close"), _widget(), [QKeySequence("Ctrl+W")]
    )

    dialog = _open_dialog(qtbot, registry)
    dialog._edits["task.close"][0].setKeySequence(QKeySequence())
    dialog._on_change()

    assert not dialog._ok_button.isEnabled()
    assert not dialog._error.isHidden()


def test_duplicate_sequence_within_an_action_is_rejected(qtbot, tmp_path):
    registry = _registry(tmp_path)
    registry.register(
        "task.close", QAction("Close"), _widget(), [QKeySequence("Ctrl+W")]
    )

    dialog = _open_dialog(qtbot, registry)
    row = dialog._row_widgets["task.close"]
    _add_button(row).click()
    dialog._edits["task.close"][1].setKeySequence(QKeySequence("Ctrl+W"))
    dialog._on_change()

    assert not dialog._ok_button.isEnabled()
    assert "duplicate" in dialog._error.text().lower()


def test_conflict_with_another_action_is_rejected(qtbot, tmp_path):
    registry = _registry(tmp_path)
    registry.register(
        "task.close", QAction("Close"), _widget(), [QKeySequence("Ctrl+W")]
    )
    registry.register("task.new", QAction("New"), _widget(), [QKeySequence("Ctrl+N")])

    dialog = _open_dialog(qtbot, registry)
    dialog._edits["task.new"][0].setKeySequence(QKeySequence("Ctrl+W"))
    dialog._on_change()

    assert not dialog._ok_button.isEnabled()
    assert "already assigned" in dialog._error.text()


def test_conflict_rejection_regardless_of_context(qtbot, tmp_path):
    registry = _registry(tmp_path)
    registry.register(
        "task.close",
        QAction("Close"),
        _widget(),
        [QKeySequence("Ctrl+W")],
        Qt.ShortcutContext.WidgetShortcut,
    )
    registry.register(
        "task.new",
        QAction("New"),
        _widget(),
        [QKeySequence("Ctrl+N")],
        Qt.ShortcutContext.WindowShortcut,
    )

    dialog = _open_dialog(qtbot, registry)
    dialog._edits["task.new"][0].setKeySequence(QKeySequence("Ctrl+W"))
    dialog._on_change()

    assert not dialog._ok_button.isEnabled()


def test_restore_defaults(qtbot, tmp_path):
    registry = _registry(tmp_path)
    registry.register(
        "task.close", QAction("Close"), _widget(), [QKeySequence("Ctrl+W")]
    )

    dialog = _open_dialog(qtbot, registry)
    dialog._edits["task.close"][0].setKeySequence(QKeySequence("Ctrl+Q"))
    dialog._on_change()
    assert _sequences(dialog, "task.close") == ["Ctrl+Q"]

    dialog._restore.click()

    assert _sequences(dialog, "task.close") == ["Ctrl+W"]
    assert dialog._ok_button.isEnabled()


def test_accept_applies_and_persists_changes(qtbot, tmp_path):
    settings = _settings(tmp_path)
    registry = _registry(tmp_path)
    registry.register(
        "task.close", QAction("Close"), _widget(), [QKeySequence("Ctrl+W")]
    )

    dialog = _open_dialog(qtbot, registry)
    dialog._edits["task.close"][0].setKeySequence(QKeySequence("Ctrl+Q"))
    dialog._on_change()

    dialog._accept()

    assert registry.sequences_for("task.close") == [QKeySequence("Ctrl+Q")]
    settings.beginGroup("shortcuts")
    assert settings.value("task.close") == ["Ctrl+Q"]
    settings.endGroup()


def test_accept_applies_changes_to_multiple_actions(qtbot, tmp_path):
    registry = _registry(tmp_path)
    registry.register(
        "task.close", QAction("Close"), _widget(), [QKeySequence("Ctrl+W")]
    )
    registry.register("task.new", QAction("New"), _widget(), [QKeySequence("Ctrl+N")])

    dialog = _open_dialog(qtbot, registry)
    dialog._edits["task.close"][0].setKeySequence(QKeySequence("Ctrl+Q"))
    dialog._edits["task.new"][0].setKeySequence(QKeySequence("Ctrl+S"))
    dialog._on_change()

    dialog._accept()

    assert registry.sequences_for("task.close") == [QKeySequence("Ctrl+Q")]
    assert registry.sequences_for("task.new") == [QKeySequence("Ctrl+S")]


def test_accept_swap_sequences_between_actions(qtbot, tmp_path):
    registry = _registry(tmp_path)
    registry.register(
        "task.close", QAction("Close"), _widget(), [QKeySequence("Ctrl+W")]
    )
    registry.register("task.new", QAction("New"), _widget(), [QKeySequence("Ctrl+N")])

    dialog = _open_dialog(qtbot, registry)
    dialog._edits["task.close"][0].setKeySequence(QKeySequence("Ctrl+N"))
    dialog._edits["task.new"][0].setKeySequence(QKeySequence("Ctrl+W"))
    dialog._on_change()

    assert dialog._ok_button.isEnabled()
    dialog._accept()

    assert registry.sequences_for("task.close") == [QKeySequence("Ctrl+N")]
    assert registry.sequences_for("task.new") == [QKeySequence("Ctrl+W")]


def test_cancel_discards_changes(qtbot, tmp_path):
    settings = _settings(tmp_path)
    registry = _registry(tmp_path)
    registry.register(
        "task.close", QAction("Close"), _widget(), [QKeySequence("Ctrl+W")]
    )
    registry.register("task.new", QAction("New"), _widget(), [QKeySequence("Ctrl+N")])

    dialog = _open_dialog(qtbot, registry)
    dialog._edits["task.close"][0].setKeySequence(QKeySequence("Ctrl+Q"))
    dialog._edits["task.new"][0].setKeySequence(QKeySequence("Ctrl+S"))
    dialog._on_change()

    dialog.reject()

    assert registry.sequences_for("task.close") == [QKeySequence("Ctrl+W")]
    assert registry.sequences_for("task.new") == [QKeySequence("Ctrl+N")]
    settings.beginGroup("shortcuts")
    assert settings.value("task.close") is None
    assert settings.value("task.new") is None
    settings.endGroup()


def test_cancel_leaves_registry_and_actions_unchanged(qtbot, tmp_path):
    registry = _registry(tmp_path)
    close = QAction("Close")
    registry.register("task.close", close, _widget(), [QKeySequence("Ctrl+W")])
    before_shortcuts = _texts(close.shortcuts())
    before_sequences = _texts(registry.sequences_for("task.close"))

    dialog = _open_dialog(qtbot, registry)
    dialog._edits["task.close"][0].setKeySequence(QKeySequence("Ctrl+Q"))
    dialog._on_change()
    dialog.reject()

    assert _texts(close.shortcuts()) == before_shortcuts
    assert _texts(registry.sequences_for("task.close")) == before_sequences


def test_dialog_opens_with_ok_enabled_when_nothing_customized(qtbot, tmp_path):
    registry = _registry(tmp_path)
    registry.register(
        "task.close", QAction("Close"), _widget(), [QKeySequence("Ctrl+W")]
    )
    registry.register(
        "task.resume",
        QAction("Resume"),
        _widget(),
        [QKeySequence(Qt.Key.Key_Return), QKeySequence(Qt.Key.Key_Enter)],
    )
    registry.register(
        "task.escape", QAction("Escape"), _widget(), [QKeySequence(Qt.Key.Key_Escape)]
    )
    registry.register(
        "window.new_task",
        QAction("New task"),
        _widget(),
        [QKeySequence(QKeySequence.StandardKey.New)],
    )
    registry.register(
        "window.find",
        QAction("Find"),
        _widget(),
        [QKeySequence(QKeySequence.StandardKey.Find)],
    )

    dialog = _open_dialog(qtbot, registry)

    assert dialog._ok_button.isEnabled()
    assert dialog._error.isHidden()
