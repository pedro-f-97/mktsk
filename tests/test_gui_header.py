from freezegun import freeze_time
from PySide6.QtWidgets import QApplication

from tests.gui_helpers import answer_dialog, directory_header, tree_child_labels


def _set_pane_width(window, width):
    """Sizes the left pane to the width, letting it go below its own minimum."""
    window.directory_tree.setMinimumWidth(0)
    QApplication.processEvents()
    window.splitter.setSizes([width, window.splitter.width() - width])
    QApplication.processEvents()


def test_the_header_label_shows_when_there_is_room(window):
    assert window.directory_tree.headerItem().text(0) == "Directory"


def test_the_header_label_hides_when_it_does_not_fit(window):
    window.directory_tree.show_bell()
    _set_pane_width(window, 40)
    header = directory_header(window)
    bell = window.directory_tree.bell_button

    assert window.directory_tree.headerItem().text(0) == ""
    assert bell.isVisible()
    assert bell.x() >= 0
    assert bell.x() + bell.width() <= header.width()


def test_the_header_label_stays_clear_at_the_narrowest_pane(window):
    window.directory_tree.show_bell()
    window.splitter.setSizes([1, window.splitter.width()])
    QApplication.processEvents()
    tree = window.directory_tree
    text = tree.headerItem().text(0)

    assert text == "Directory"
    text_right = tree.header_text_indent() + tree.header_view.fontMetrics().horizontalAdvance(
        text
    )
    assert text_right <= tree.bell_button.x()


def test_the_header_label_returns_when_the_room_does(window):
    window.directory_tree.show_bell()
    _set_pane_width(window, 40)
    assert window.directory_tree.headerItem().text(0) == ""

    _set_pane_width(window, 300)

    assert window.directory_tree.headerItem().text(0) == "Directory"


def test_the_new_category_action_creates_a_category(window, tmp_path, monkeypatch):
    window.navigate_to(tmp_path)
    answer_dialog(monkeypatch, ("Veritas", True))

    window.title_bar.new_category_action.trigger()

    assert (tmp_path / "Veritas").is_dir()
    assert tree_child_labels(window) == ["Veritas"]


def test_the_new_category_action_leaves_the_new_category_selected(window, tmp_path, monkeypatch):
    window.navigate_to(tmp_path)
    answer_dialog(monkeypatch, ("Veritas", True))

    window.title_bar.new_category_action.trigger()

    category = (tmp_path / "Veritas").resolve()
    assert window.creation_directory() == category
    assert window.target_label.text() == "New tasks in Veritas"


def test_the_new_category_action_creates_in_the_current_directory(window, tmp_path, monkeypatch):
    (tmp_path / "Veritas").mkdir()
    window.navigate_to(tmp_path / "Veritas")
    answer_dialog(monkeypatch, ("SteelMountain", True))

    window.title_bar.new_category_action.trigger()

    assert (tmp_path / "Veritas" / "SteelMountain").is_dir()
    assert not (tmp_path / "SteelMountain").exists()


def test_the_new_category_action_creates_the_category_cancelled(window, tmp_path, monkeypatch):
    window.navigate_to(tmp_path)
    answer_dialog(monkeypatch, ("Veritas", False))

    window.title_bar.new_category_action.trigger()

    assert not (tmp_path / "Veritas").exists()


def test_the_new_category_action_creates_nothing_for_a_blank_name(window, tmp_path, monkeypatch):
    window.navigate_to(tmp_path)
    answer_dialog(monkeypatch, ("   ", True))

    window.title_bar.new_category_action.trigger()

    assert list(tmp_path.iterdir()) == []


def test_the_new_category_action_reports_a_reserved_name(window, tmp_path, fake_messages, monkeypatch):
    window.navigate_to(tmp_path)
    answer_dialog(monkeypatch, ("con", True))

    window.title_bar.new_category_action.trigger()

    assert fake_messages["critical"] == ["'con' is a reserved name"]
    assert list(tmp_path.iterdir()) == []


def test_the_new_category_action_reports_a_task_folder_name(window, tmp_path, fake_messages, monkeypatch):
    window.navigate_to(tmp_path)
    answer_dialog(monkeypatch, ("260918 - Foo", True))

    window.title_bar.new_category_action.trigger()

    assert fake_messages["critical"] == ["invalid category name"]
    assert list(tmp_path.iterdir()) == []


def test_the_new_category_action_strips_the_accents(window, tmp_path, monkeypatch):
    window.navigate_to(tmp_path)
    answer_dialog(monkeypatch, ("Produção", True))

    window.title_bar.new_category_action.trigger()

    assert (tmp_path / "Producao").is_dir()
    assert tree_child_labels(window) == ["Producao"]


def test_the_new_category_action_takes_the_folder_that_is_already_there(
    window, tmp_path, fake_messages, monkeypatch
):
    (tmp_path / "Veritas").mkdir()
    window.navigate_to(tmp_path)
    answer_dialog(monkeypatch, ("Veritas", True))

    window.title_bar.new_category_action.trigger()

    # an existing category is not an error, it is simply selected
    assert fake_messages["critical"] == []
    assert window.creation_directory() == (tmp_path / "Veritas").resolve()


def test_the_new_category_action_reports_a_failure_to_create(window, tmp_path, fake_messages, monkeypatch):
    def raise_error(location, name):
        raise OSError("boom")

    monkeypatch.setattr("mktsk.files.create_category", raise_error)
    window.navigate_to(tmp_path)
    answer_dialog(monkeypatch, ("Veritas", True))

    window.title_bar.new_category_action.trigger()

    assert fake_messages["critical"] == ["boom"]
    assert window.creation_directory() == tmp_path.resolve()


@freeze_time("2026-09-30")
def test_a_new_category_can_hold_a_task(window, tmp_path, fake_open, monkeypatch):
    window.navigate_to(tmp_path)
    answer_dialog(monkeypatch, ("Veritas", True))
    window.title_bar.new_category_action.trigger()
    window.title_input.setText("Test Task")

    window.create_task()

    assert (tmp_path / "Veritas" / "260930 - TestTask" / "TestTask.md").is_file()
    assert not (tmp_path / "260930 - TestTask").exists()
    assert fake_open == [tmp_path / "Veritas" / "260930 - TestTask" / "TestTask.md"]


def test_the_new_category_action_is_available_without_any_subdirectory(window, tmp_path):
    window.navigate_to(tmp_path)

    assert window.title_bar.new_category_action.isEnabled() is True
