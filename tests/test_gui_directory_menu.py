"""The Directory actions in the Settings menu of the title bar."""

from mktsk import config
from tests.gui_helpers import answer_dialog, tree_child_labels


def test_the_directory_submenu_is_the_first_settings_entry(window):
    texts = [action.text() for action in window.title_bar.settings_menu.actions()]

    assert texts == ["Directory", "Reminders...", "Keyboard shortcuts...", "Theme"]
    assert window.title_bar.settings_menu.actions()[0].menu() is (
        window.title_bar.directory_menu
    )


def test_the_directory_submenu_holds_its_two_actions_in_order(window):
    texts = [action.text() for action in window.title_bar.directory_menu.actions()]

    assert texts == ["Base folder...", "New category..."]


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
