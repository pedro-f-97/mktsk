from freezegun import freeze_time

from tests.gui_helpers import answer_dialog


def test_the_new_category_action_creates_a_category(window, tmp_path, monkeypatch):
    window.navigate_to(tmp_path)
    answer_dialog(monkeypatch, ("Veritas", True))

    window.title_bar.new_category_action.trigger()

    assert (tmp_path / "Veritas").is_dir()


def test_the_new_category_action_makes_the_new_category_the_destination(
    window, tmp_path, monkeypatch
):
    window.navigate_to(tmp_path)
    answer_dialog(monkeypatch, ("Veritas", True))

    window.title_bar.new_category_action.trigger()

    category = (tmp_path / "Veritas").resolve()
    assert window.creation_directory() == category
    assert window.target_label.text() == "New tasks in Veritas"


def test_the_new_category_action_creates_in_the_current_directory(
    window, tmp_path, monkeypatch
):
    (tmp_path / "Veritas").mkdir()
    window.navigate_to(tmp_path / "Veritas")
    answer_dialog(monkeypatch, ("SteelMountain", True))

    window.title_bar.new_category_action.trigger()

    assert (tmp_path / "Veritas" / "SteelMountain").is_dir()
    assert not (tmp_path / "SteelMountain").exists()


def test_the_new_category_action_creates_the_category_cancelled(
    window, tmp_path, monkeypatch
):
    window.navigate_to(tmp_path)
    answer_dialog(monkeypatch, ("Veritas", False))

    window.title_bar.new_category_action.trigger()

    assert not (tmp_path / "Veritas").exists()


def test_the_new_category_action_creates_nothing_for_a_blank_name(
    window, tmp_path, monkeypatch
):
    window.navigate_to(tmp_path)
    answer_dialog(monkeypatch, ("   ", True))

    window.title_bar.new_category_action.trigger()

    assert list(tmp_path.iterdir()) == []


def test_the_new_category_action_reports_a_reserved_name(
    window, tmp_path, fake_messages, monkeypatch
):
    window.navigate_to(tmp_path)
    answer_dialog(monkeypatch, ("con", True))

    window.title_bar.new_category_action.trigger()

    assert fake_messages["critical"] == ["'con' is a reserved name"]
    assert list(tmp_path.iterdir()) == []


def test_the_new_category_action_reports_a_task_folder_name(
    window, tmp_path, fake_messages, monkeypatch
):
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


def test_the_new_category_action_refuses_an_existing_category(
    window, tmp_path, fake_messages, monkeypatch
):
    (tmp_path / "Veritas").mkdir()
    window.navigate_to(tmp_path)
    answer_dialog(monkeypatch, ("Veritas", True))

    window.title_bar.new_category_action.trigger()

    assert fake_messages["critical"] == ["'Veritas' is already a category"]
    assert window.creation_directory() == tmp_path.resolve()


def test_the_new_category_action_refuses_a_name_starting_with_an_underscore(
    window, tmp_path, fake_messages, monkeypatch
):
    window.navigate_to(tmp_path)
    answer_dialog(monkeypatch, ("_Work", True))

    window.title_bar.new_category_action.trigger()

    assert fake_messages["critical"] == [
        "category name must not start with a dot or an underscore"
    ]
    assert not (tmp_path / "_Work").exists()
    assert window.creation_directory() == tmp_path.resolve()


def test_the_new_category_action_strips_the_name(window, tmp_path, monkeypatch):
    window.navigate_to(tmp_path)
    answer_dialog(monkeypatch, (" Veritas", True))

    window.title_bar.new_category_action.trigger()

    assert (tmp_path / "Veritas").is_dir()
    category = (tmp_path / "Veritas").resolve()
    assert window.creation_directory() == category
    assert window.target_label.text() == "New tasks in Veritas"


def test_the_new_category_action_reports_a_failure_to_create(
    window, tmp_path, fake_messages, monkeypatch
):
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


def test_the_new_category_action_is_available_without_any_subdirectory(
    window, tmp_path
):
    window.navigate_to(tmp_path)

    assert window.title_bar.new_category_action.isEnabled() is True
