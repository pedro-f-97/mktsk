"""A modal dialog to configure the registered keyboard shortcuts.

Changes stay in a local copy while the dialog is open and are applied to the
registry (and persisted) only when the user confirms.
"""

from typing import cast

from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QKeySequenceEdit,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from mktsk.gui.shortcuts import ShortcutRegistry


class ShortcutsDialog(QDialog):
    """Configure the key sequences of every registered shortcut.

    Each registered action gets one row showing its description and its
    current sequences.  Sequences can be edited, added and removed, but every
    action keeps at least one sequence.  Empty sequences, duplicates within an
    action and sequences already assigned to another action are rejected.
    The registry is only touched when the user confirms.
    """

    def __init__(
        self, registry: ShortcutRegistry, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Keyboard shortcuts")
        self.setModal(True)

        self._registry = registry
        # proposed sequences per identifier; starts as a copy of the live state
        self._pending: dict[str, list[QKeySequence]] = {}
        for binding in registry.shortcuts():
            self._pending[binding.identifier] = list(binding.sequences)

        self._edits: dict[str, list[QKeySequenceEdit]] = {}
        self._row_widgets: dict[str, QWidget] = {}

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        container = QWidget()
        self._rows = QVBoxLayout(container)

        self._build_rows()

        scroll.setWidget(container)

        self._error = QLabel()
        self._error.setWordWrap(True)
        self._error.hide()

        self._restore = QPushButton("Restore Defaults")
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self._ok_button = buttons.button(QDialogButtonBox.StandardButton.Ok)

        layout = QVBoxLayout(self)
        layout.addWidget(scroll)
        layout.addWidget(self._error)

        button_row = QHBoxLayout()
        button_row.addWidget(self._restore)
        button_row.addStretch()
        button_row.addWidget(buttons)
        layout.addLayout(button_row)

        self._restore.clicked.connect(self._restore_defaults)
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)

        self._refresh()

    # --- building rows -------------------------------------------------

    def _build_rows(self) -> None:
        while self._rows.count():
            child = self._rows.takeAt(0)
            if child is None:
                continue
            widget = child.widget()
            if widget is not None:
                widget.deleteLater()
        self._edits = {}
        self._row_widgets = {}
        for binding in self._registry.shortcuts():
            self._add_row(binding)

    def _add_row(self, binding) -> None:
        row = QWidget()
        row_layout = QVBoxLayout(row)
        row_layout.setContentsMargins(0, 0, 0, 0)
        row_layout.setSpacing(4)

        header = QHBoxLayout()
        name = QLabel(binding.action.text() or binding.identifier)
        font = name.font()
        font.setBold(True)
        name.setFont(font)
        header.addWidget(name)
        header.addStretch()
        row_layout.addLayout(header)

        self._edits[binding.identifier] = []
        for sequence in self._pending[binding.identifier]:
            self._add_sequence_row(row_layout, binding.identifier, sequence)

        add_button = QPushButton("Add sequence")
        add_button.clicked.connect(
            lambda checked=False, identifier=binding.identifier: self._add_sequence(
                identifier
            )
        )
        row_layout.addWidget(add_button)

        self._row_widgets[binding.identifier] = row
        self._rows.addWidget(row)

    def _add_sequence_row(
        self, row_layout: QVBoxLayout, identifier: str, sequence: QKeySequence
    ) -> None:
        container = QWidget()
        line = QHBoxLayout(container)
        line.setContentsMargins(0, 0, 0, 0)
        line.setSpacing(6)

        edit = QKeySequenceEdit(sequence)
        edit.keySequenceChanged.connect(self._on_change)
        self._edits[identifier].append(edit)
        line.addWidget(edit, 1)

        remove = QPushButton("×")
        remove.setFixedSize(22, 22)
        remove.setToolTip("Remove this sequence")
        remove.clicked.connect(
            lambda checked=False, identifier=identifier, edit=edit: (
                self._remove_sequence(identifier, edit)
            )
        )
        line.addWidget(remove)

        row_layout.addWidget(container)

    # --- editing -------------------------------------------------------

    def _on_change(self) -> None:
        self._pending = {}
        for binding in self._registry.shortcuts():
            identifier = binding.identifier
            self._pending[identifier] = [
                edit.keySequence() for edit in self._edits[identifier]
            ]
        self._refresh()

    def _add_sequence(self, identifier: str) -> None:
        edit = QKeySequenceEdit()
        edit.keySequenceChanged.connect(self._on_change)
        self._edits[identifier].append(edit)

        row = self._row_widgets[identifier]
        row_layout = cast(QVBoxLayout, row.layout())

        container = QWidget()
        line = QHBoxLayout(container)
        line.setContentsMargins(0, 0, 0, 0)
        line.setSpacing(6)
        line.addWidget(edit, 1)

        remove = QPushButton("×")
        remove.setFixedSize(22, 22)
        remove.setToolTip("Remove this sequence")
        remove.clicked.connect(
            lambda checked=False, identifier=identifier, edit=edit: (
                self._remove_sequence(identifier, edit)
            )
        )
        line.addWidget(remove)

        row_layout.insertWidget(row_layout.count() - 1, container)
        # the widget is now visible in the dialog: give it focus so the next
        # key combination is captured immediately
        edit.setFocus()
        self._on_change()

    def _remove_sequence(self, identifier: str, edit: QKeySequenceEdit) -> None:
        if len(self._edits[identifier]) <= 1:
            return
        self._edits[identifier].remove(edit)
        edit.deleteLater()
        row = self._row_widgets[identifier]
        row_layout = cast(QVBoxLayout, row.layout())
        for index in range(row_layout.count() - 1):
            item = row_layout.itemAt(index)
            if item is None:
                continue
            widget = item.widget()
            if widget is not None and self._widget_holds_edit(widget, edit):
                row_layout.removeWidget(widget)
                widget.deleteLater()
                break
        self._on_change()

    @staticmethod
    def _widget_holds_edit(widget: QWidget, edit: QKeySequenceEdit) -> bool:
        return any(child is edit for child in widget.findChildren(QKeySequenceEdit))

    # --- validation ----------------------------------------------------

    def _validate(self) -> str | None:
        proposed: dict[str, list[QKeySequence]] = {}
        for identifier, edits in self._edits.items():
            sequences = [edit.keySequence() for edit in edits]
            if not sequences:
                return f"{identifier} must keep at least one sequence"
            if any(sequence.isEmpty() for sequence in sequences):
                return "empty sequences are not allowed"
            texts = [
                sequence.toString(QKeySequence.SequenceFormat.PortableText)
                for sequence in sequences
            ]
            if len(set(texts)) != len(texts):
                return "duplicate sequences are not allowed within an action"
            proposed[identifier] = sequences

        for identifier, sequences in proposed.items():
            for other, other_sequences in proposed.items():
                if other == identifier:
                    continue
                for sequence in sequences:
                    if self._contains_text(
                        sequence,
                        [
                            s.toString(QKeySequence.SequenceFormat.PortableText)
                            for s in other_sequences
                        ],
                    ):
                        return (
                            f"'{self._text(sequence)}' is already assigned to {other}"
                        )
        return None

    @staticmethod
    def _contains_text(needle: QKeySequence, haystack: list[str]) -> bool:
        text = needle.toString(QKeySequence.SequenceFormat.PortableText)
        return text in haystack

    @staticmethod
    def _text(sequence: QKeySequence) -> str:
        return sequence.toString(QKeySequence.SequenceFormat.PortableText)

    def _refresh(self) -> None:
        error = self._validate()
        if error is None:
            self._error.hide()
            self._ok_button.setEnabled(True)
        else:
            self._error.setText(error)
            self._error.show()
            self._ok_button.setEnabled(False)

        for identifier in self._edits:
            can_remove = len(self._edits[identifier]) > 1
            row = self._row_widgets[identifier]
            for child in row.findChildren(QPushButton):
                if child.toolTip() == "Remove this sequence":
                    child.setEnabled(can_remove)

    # --- actions -------------------------------------------------------

    def _restore_defaults(self) -> None:
        self._pending = {}
        for binding in self._registry.shortcuts():
            self._pending[binding.identifier] = list(binding.default_sequences)
        self._build_rows()
        self._refresh()

    def _accept(self) -> None:
        changes = {}
        for binding in self._registry.shortcuts():
            identifier = binding.identifier
            current = list(binding.sequences)
            if self._pending[identifier] != current:
                changes[identifier] = self._pending[identifier]
        if changes:
            self._registry.set_many(changes)
        self.accept()
