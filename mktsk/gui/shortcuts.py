"""A central registry of the GUI's configurable keyboard shortcuts.

Widgets create and own their ``QAction`` objects.  The registry keeps only
references to the registered actions and decides which key sequences are bound
to which action, so a shortcut can be changed or persisted without touching the
widget that owns it.
"""

from dataclasses import dataclass

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QWidget

_GROUP = "shortcuts"


class ShortcutConflictError(ValueError):
    """A proposed sequence is already bound to another registered action."""


@dataclass
class ShortcutBinding:
    """The registered state of one configurable shortcut.

    ``default_sequences`` never changes after registration; ``sequences`` is the
    currently active list, which :meth:`load` and :meth:`set_sequences`
    replace.
    """

    identifier: str
    action: QAction
    widget: QWidget
    context: Qt.ShortcutContext
    default_sequences: list[QKeySequence]
    sequences: list[QKeySequence]


class ShortcutRegistry:
    """Owns every configurable action shortcut of the GUI.

    Widgets create and own their actions; the registry stores only references
    and updates them in place with ``QAction.setShortcuts()``.  It never
    creates or recreates actions.

    Args:
        settings: the ``QSettings`` the window already uses; shortcuts are
            stored under the ``shortcuts`` group.
    """

    def __init__(self, settings: QSettings) -> None:
        self._settings = settings
        self._bindings: dict[str, ShortcutBinding] = {}
        self.repaired: list[str] = []

    def register(
        self,
        identifier: str,
        action: QAction,
        widget: QWidget,
        default_sequences: list[QKeySequence] | None = None,
        context: Qt.ShortcutContext = Qt.ShortcutContext.WidgetWithChildrenShortcut,
    ) -> None:
        """Register an action and its default sequences.

        Call this for every shortcut before :meth:`load`.  The widget owns the
        action and is responsible for associating it (for example with
        ``addAction()``); the registry only keeps a reference.

        Args:
            identifier: the stable name of the shortcut, used as the settings
                key.
            action: the widget-owned action the sequences activate.
            widget: the widget the action is associated with, used for the
                shortcut context.
            default_sequences: the sequences to use when nothing is stored;
                defaults to an empty list.
            context: the Qt shortcut context the action runs in.

        Raises:
            ValueError: when the identifier is already registered, or the
                default sequences contain a duplicate.
        """
        if identifier in self._bindings:
            raise ValueError(f"shortcut {identifier!r} is already registered")
        sequences = list(default_sequences or [])
        if _has_duplicates(sequences):
            raise ValueError(
                f"default sequences for {identifier!r} contain a duplicate"
            )
        action.setShortcutContext(context)
        action.setShortcuts(sequences)
        self._bindings[identifier] = ShortcutBinding(
            identifier=identifier,
            action=action,
            widget=widget,
            context=context,
            default_sequences=sequences,
            sequences=sequences,
        )

    def load(self) -> list[str]:
        """Apply the stored sequences to every registered action.

        Must be called after all actions have been registered.  Missing stored
        values keep the defaults and are not reported.  Invalid, empty or
        conflicting stored values fall back to the defaults and the identifier
        is reported as repaired.

        Returns:
            the identifiers that were repaired because their stored value was
            invalid, empty or in conflict.
        """
        self.repaired = []
        for identifier in self._bindings:
            self._load_one(identifier)
        return list(self.repaired)

    def sequences_for(self, identifier: str) -> list[QKeySequence]:
        """Returns the active sequences of a registered shortcut."""
        return list(self._bindings[identifier].sequences)

    def shortcuts(self) -> list[ShortcutBinding]:
        """The registered shortcuts, in registration order."""
        return list(self._bindings.values())

    def set_many(
        self, changes: dict[str, list[QKeySequence]]
    ) -> None:
        """Replace the active sequences of several shortcuts at once.

        The whole set is validated together (no duplicate within an action and
        no sequence assigned to two actions) before anything is applied, so
        actions can swap sequences without a transient conflict.

        Args:
            changes: the new active sequences per identifier.

        Raises:
            KeyError: when an identifier is not registered.
            ValueError: when the sequences contain a duplicate or conflict.
        """
        proposed: dict[str, list[QKeySequence]] = {}
        for identifier, sequences in changes.items():
            binding = self._bindings[identifier]
            sequences = list(sequences)
            if _has_duplicates(sequences):
                raise ValueError(
                    f"sequences for {identifier!r} contain a duplicate"
                )
            proposed[identifier] = sequences

        for identifier, sequences in proposed.items():
            for other, other_sequences in proposed.items():
                if other == identifier:
                    continue
                for sequence in sequences:
                    if _contains(sequence, other_sequences):
                        raise ShortcutConflictError(
                            f"sequences for {identifier!r} conflict with {other!r}"
                        )
            for other, binding in self._bindings.items():
                if other in proposed:
                    continue
                for sequence in sequences:
                    if _contains(sequence, binding.sequences):
                        raise ShortcutConflictError(
                            f"sequences for {identifier!r} conflict with {other!r}"
                        )

        for identifier, sequences in proposed.items():
            binding = self._bindings[identifier]
            binding.sequences = sequences
            binding.action.setShortcuts(sequences)
            self._persist(identifier, sequences)

    def set_sequences(
        self, identifier: str, sequences: list[QKeySequence]
    ) -> None:
        """Replace the active sequences of a shortcut.

        The existing action is updated in place with ``setShortcuts()`` and the
        new value is persisted.  Duplicate sequences within the action, or a
        sequence already bound to a different registered action, are rejected
        regardless of widget or shortcut context.

        Args:
            identifier: the shortcut to change.
            sequences: the new active sequences.

        Raises:
            KeyError: when the identifier is not registered.
            ValueError: when the sequences contain a duplicate or conflict with
                another registered action.
        """
        binding = self._bindings[identifier]
        sequences = list(sequences)
        if _has_duplicates(sequences):
            raise ValueError(
                f"sequences for {identifier!r} contain a duplicate"
            )
        conflict = self._conflicting_owner(identifier, sequences)
        if conflict is not None:
            raise ShortcutConflictError(
                f"sequences for {identifier!r} conflict with {conflict!r}"
            )
        binding.sequences = sequences
        binding.action.setShortcuts(sequences)
        self._persist(identifier, sequences)

    # --- internals -----------------------------------------------------

    def _load_one(self, identifier: str) -> None:
        binding = self._bindings[identifier]
        self._settings.beginGroup(_GROUP)
        raw = self._settings.value(identifier)
        self._settings.endGroup()

        if raw is None:
            # nothing stored yet: keep the defaults
            return
        sequences = self._parse_stored(raw)
        if sequences is None:
            self._repair(identifier, binding.default_sequences)
            return
        conflict = self._conflicting_owner(identifier, sequences)
        if conflict is not None:
            self._repair(identifier, binding.default_sequences)
            return
        binding.sequences = sequences
        binding.action.setShortcuts(sequences)

    def _parse_stored(self, raw) -> list[QKeySequence] | None:
        """Returns the parsed sequences, or None when the stored value is not
        usable."""
        if not isinstance(raw, (list, tuple)):
            return None
        sequences: list[QKeySequence] = []
        for item in raw:
            if not isinstance(item, str):
                return None
            sequence = QKeySequence.fromString(item, QKeySequence.SequenceFormat.PortableText)
            if sequence.isEmpty() or not _text(sequence):
                return None
            sequences.append(sequence)
        if not sequences or _has_duplicates(sequences):
            return None
        return sequences

    def _conflicting_owner(
        self, identifier: str, sequences: list[QKeySequence]
    ) -> str | None:
        """Returns another registered action that owns one of the sequences."""
        for other, binding in self._bindings.items():
            if other == identifier:
                continue
            for sequence in sequences:
                if _contains(sequence, binding.sequences):
                    return other
        return None

    def _repair(self, identifier: str, sequences: list[QKeySequence]) -> None:
        binding = self._bindings[identifier]
        binding.sequences = list(sequences)
        binding.action.setShortcuts(sequences)
        self._persist(identifier, sequences)
        self.repaired.append(identifier)

    def _persist(self, identifier: str, sequences: list[QKeySequence]) -> None:
        self._settings.beginGroup(_GROUP)
        self._settings.setValue(identifier, [_text(s) for s in sequences])
        self._settings.endGroup()
        self._settings.sync()


def _text(sequence: QKeySequence) -> str:
    """The portable text of one sequence."""
    return sequence.toString(QKeySequence.SequenceFormat.PortableText)


def _contains(needle: QKeySequence, haystack: list[QKeySequence]) -> bool:
    return any(_text(needle) == _text(item) for item in haystack)


def _has_duplicates(sequences: list[QKeySequence]) -> bool:
    seen: set[str] = set()
    for sequence in sequences:
        text = _text(sequence)
        if text in seen:
            return True
        seen.add(text)
    return False
