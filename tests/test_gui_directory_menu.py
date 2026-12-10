"""The Directory actions in the Settings menu of the title bar."""

from pathlib import Path

from PySide6.QtCore import Qt

from mktsk import config
from mktsk.gui.reminders_scheduler import ReminderScheduler
from tests.gui_helpers import answer_dialog, directory_header, tree_child_labels


class _NoTray:
    """A tray that never notifies, enough to attach a scheduler."""

    def notify(self, title, message):
        pass


def test_the_directory_submenu_is_the_first_settings_entry(window):
    texts = [action.text() for action in window.title_bar.settings_menu.actions()]

    assert texts == ["Directory", "Keyboard shortcuts...", "Theme"]
    assert window.title_bar.settings_menu.actions()[0].menu() is (
        window.title_bar.directory_menu
    )


def test_the_directory_submenu_holds_its_three_actions_in_order(window):
    texts = [action.text() for action in window.title_bar.directory_menu.actions()]

    assert texts == ["Base folder...", "Up one level", "New category..."]


def test_base_folder_action_saves_the_folder_and_navigates(window, tmp_path, monkeypatch):
    chosen = tmp_path / "chosen"
    chosen.mkdir()
    monkeypatch.setattr(
        "PySide6.QtWidgets.QFileDialog.getExistingDirectory",
        lambda *args, **kwargs: str(chosen),
    )

    window.title_bar.base_folder_action.trigger()

    assert window.current_directory == chosen.resolve()
    assert config.load_config() == chosen.resolve()


def test_base_folder_action_cancelled_changes_nothing(window, monkeypatch):
    monkeypatch.setattr(
        "PySide6.QtWidgets.QFileDialog.getExistingDirectory",
        lambda *args, **kwargs: "",
    )
    before = window.current_directory

    window.title_bar.base_folder_action.trigger()

    assert window.current_directory == before
    assert config.load_config() is None


def test_up_action_moves_to_the_parent(window, tmp_path):
    sub = tmp_path / "sub"
    sub.mkdir()
    window.navigate_to(sub)

    window.title_bar.up_action.trigger()

    assert window.current_directory == tmp_path.resolve()


def test_up_action_follows_the_directory_while_the_menu_is_closed(window, tmp_path):
    sub = tmp_path / "sub"
    sub.mkdir()
    window.navigate_to(sub)

    window.title_bar.settings_menu.aboutToShow.emit()
    assert window.title_bar.up_action.isEnabled() is True

    window.current_directory = Path(window.current_directory.anchor)
    window.title_bar.directory_menu.aboutToShow.emit()
    assert window.title_bar.up_action.isEnabled() is False

    window.navigate_to(sub)
    window.title_bar.settings_menu.aboutToShow.emit()
    assert window.title_bar.up_action.isEnabled() is True


def test_new_category_action_creates_and_selects_the_category(
    window, tmp_path, monkeypatch
):
    window.navigate_to(tmp_path)
    answer_dialog(monkeypatch, ("Veritas", True))

    window.title_bar.new_category_action.trigger()

    category = (tmp_path / "Veritas").resolve()
    assert category.is_dir()
    assert tree_child_labels(window) == ["Veritas"]
    assert window.creation_directory() == category


def test_new_category_action_cancelled_creates_nothing(window, tmp_path, monkeypatch):
    window.navigate_to(tmp_path)
    answer_dialog(monkeypatch, ("Veritas", False))

    window.title_bar.new_category_action.trigger()

    assert not (tmp_path / "Veritas").exists()


def test_the_directory_header_has_no_action_buttons(window):
    assert not hasattr(window, "choose_button")
    assert not hasattr(window, "up_button")
    assert not hasattr(window.directory_tree, "header_button")
    assert window.directory_tree.headerItem().text(0) == "Directory"
    assert window.directory_tree.bell_button.parent() is directory_header(window)


def test_the_bell_still_opens_the_reminders_panel(window, tmp_path, qtbot):
    window.attach_reminder_scheduler(
        ReminderScheduler(_NoTray(), tmp_path / "reminders.json")
    )
    bell = window.directory_tree.bell_button

    assert bell.isVisible() is True
    qtbot.mouseClick(bell, Qt.MouseButton.LeftButton)

    assert window.directory_stack.currentWidget() is window.reminders_panel
    assert window.directory_tree.headerItem().text(0) == "Reminders"
