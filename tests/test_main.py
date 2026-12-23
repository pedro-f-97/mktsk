import importlib.metadata

import pytest
from freezegun import freeze_time

from mktsk.main import main, parse_arguments


def test_main(monkeypatch, tmp_path):
    folder = tmp_path / "my_folder"
    folder.mkdir()
    monkeypatch.chdir(folder)
    monkeypatch.setattr(
        "sys.argv",
        ["mktsk", "Test", "Main"],
    )

    opened_files = []

    def fake_open_file(file):
        opened_files.append(file)

    monkeypatch.setattr("mktsk.helpers.open_file", fake_open_file)

    with freeze_time("2026-09-22"):
        result = main()

    final_folder = folder / "260922 - TestMain"
    final_file = final_folder / "TestMain.md"

    assert result == 0
    assert final_file.is_file()
    assert final_file.read_text(encoding="utf-8") == (
        '# 22/09/2026\n\n\n[mktsk:2026-09-22T00:00]: # "open"\n'
    )
    assert opened_files == [final_file]


def test_main_empty_title(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.argv", ["mktsk", "   "])

    result = main()

    assert result == 1
    assert list(tmp_path.iterdir()) == []


def test_main_invalid_title(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.argv", ["mktsk", "!!!"])

    result = main()

    assert result == 1
    assert list(tmp_path.iterdir()) == []


def test_main_reserved_name(monkeypatch, tmp_path, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.argv", ["mktsk", "con"])

    result = main()

    assert result == 1
    assert "reserved" in capsys.readouterr().err
    assert list(tmp_path.iterdir()) == []


def test_main_resumes_existing_task(monkeypatch, tmp_path):
    folder = tmp_path / "my_folder"
    folder.mkdir()
    monkeypatch.chdir(folder)
    monkeypatch.setattr("sys.argv", ["mktsk", "Test", "Main"])

    existing_folder = folder / "260922 - TestMain"
    existing_folder.mkdir()
    existing_file = existing_folder / "TestMain.md"
    # a file with nothing in it is dated, so the visit has a section of its own
    existing_file.write_text("", encoding="utf-8")

    opened_files = []

    def fake_open_file(file):
        opened_files.append(file)

    monkeypatch.setattr("mktsk.helpers.open_file", fake_open_file)

    with freeze_time("2026-09-22"):
        result = main()

    assert result == 0
    assert existing_file.read_text(encoding="utf-8") == (
        '# 22/09/2026\n\n\n[mktsk:2026-09-22T00:00]: # "in-progress"\n'
    )
    assert opened_files == [existing_file]


def test_main_finds_existing_task_by_title(monkeypatch, tmp_path, capsys):
    folder = tmp_path / "260918 - TestMain"
    folder.mkdir()
    file = folder / "TestMain.md"
    file.write_text("# 18/09/2026\n\nnotes\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.argv", ["mktsk", "Test", "Main"])

    opened_files = []
    monkeypatch.setattr("mktsk.helpers.open_file", opened_files.append)

    with freeze_time("2026-09-30"):
        result = main()

    assert result == 0
    assert opened_files == [file]
    assert file.read_text(encoding="utf-8") == (
        "# 18/09/2026\n\nnotes\n\n# 30/09/2026\n\n\n"
        '[mktsk:2026-09-30T00:00]: # "in-progress"\n'
    )
    assert "Opened: 260918 - TestMain" in capsys.readouterr().out
    assert not (tmp_path / "260930 - TestMain").exists()


def test_main_creates_when_task_is_in_a_subdirectory(monkeypatch, tmp_path):
    subdirectory = tmp_path / "Veritas"
    subdirectory.mkdir()
    folder = subdirectory / "260918 - TestMain"
    folder.mkdir()
    existing = folder / "TestMain.md"
    existing.write_text("# 18/09/2026\n\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.argv", ["mktsk", "Test", "Main"])

    opened_files = []
    monkeypatch.setattr("mktsk.helpers.open_file", opened_files.append)

    with freeze_time("2026-09-30"):
        result = main()

    created = tmp_path / "260930 - TestMain" / "TestMain.md"

    assert result == 0
    assert opened_files == [created]
    assert existing.read_text(encoding="utf-8") == "# 18/09/2026\n\n"


def test_main_open_failure_warns(monkeypatch, tmp_path, capsys):
    folder = tmp_path / "my_folder"
    folder.mkdir()
    monkeypatch.chdir(folder)
    monkeypatch.setattr("sys.argv", ["mktsk", "Test", "Main"])

    def raise_error(file):
        raise OSError("test open error")

    monkeypatch.setattr("mktsk.helpers.open_file", raise_error)

    with freeze_time("2026-09-22"):
        result = main()

    final_file = folder / "260922 - TestMain" / "TestMain.md"

    assert result == 0
    assert final_file.is_file()
    assert "Warning" in capsys.readouterr().err


def test_main_error(monkeypatch, tmp_path, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        "sys.argv",
        ["mktsk", "Test", "Main", "Error"],
    )

    def raise_error(*args):
        raise OSError("test error")

    monkeypatch.setattr("mktsk.files.create_folder", raise_error)

    result = main()

    assert result == 1
    assert "Error: test error" in capsys.readouterr().err


def test_parse_arguments(monkeypatch):
    monkeypatch.setattr(
        "sys.argv",
        ["mktsk", "Back", "to", "the", "Future"],
    )

    args = parse_arguments()

    assert args.title == ["Back", "to", "the", "Future"]
    assert args.rename is False


def test_parse_arguments_without_title(monkeypatch):
    monkeypatch.setattr("sys.argv", ["mktsk"])

    with pytest.raises(SystemExit) as failure:
        parse_arguments()

    assert failure.value.code == 2


def test_parse_arguments_for_rename(monkeypatch):
    monkeypatch.setattr("sys.argv", ["mktsk", "--rename", "260918 - Foo", "Bar"])

    args = parse_arguments()

    assert args.rename is True
    assert args.title == ["260918 - Foo", "Bar"]


def test_parse_arguments_for_rename_without_a_new_title(monkeypatch):
    monkeypatch.setattr("sys.argv", ["mktsk", "--rename", "260918 - Foo"])

    with pytest.raises(SystemExit) as failure:
        parse_arguments()

    assert failure.value.code == 2


def test_parse_arguments_for_rename_keeps_a_new_title_of_several_words(monkeypatch):
    monkeypatch.setattr(
        "sys.argv", ["mktsk", "--rename", "260918 - Foo", "Back", "to", "the", "Future"]
    )

    args = parse_arguments()

    assert args.title == ["260918 - Foo", "Back", "to", "the", "Future"]


def test_parse_arguments_for_list(monkeypatch):
    monkeypatch.setattr("sys.argv", ["mktsk", "--list"])

    args = parse_arguments()

    assert args.list is True
    assert args.title == []


def test_parse_arguments_for_list_with_a_title(monkeypatch):
    monkeypatch.setattr("sys.argv", ["mktsk", "--list", "Foo"])

    with pytest.raises(SystemExit) as failure:
        parse_arguments()

    assert failure.value.code == 2


def test_parse_arguments_for_list_and_rename(monkeypatch):
    monkeypatch.setattr(
        "sys.argv", ["mktsk", "--list", "--rename", "260918 - Foo", "Bar"]
    )

    with pytest.raises(SystemExit) as failure:
        parse_arguments()

    assert failure.value.code == 2


def test_parse_arguments_for_new_category(monkeypatch):
    monkeypatch.setattr("sys.argv", ["mktsk", "--new-category", "My Category"])

    args = parse_arguments()

    assert args.new_category == "My Category"
    assert args.title == []


def test_parse_arguments_for_new_category_with_a_title(monkeypatch):
    monkeypatch.setattr("sys.argv", ["mktsk", "--new-category", "My", "Category"])

    with pytest.raises(SystemExit) as failure:
        parse_arguments()

    assert failure.value.code == 2


def test_parse_arguments_for_new_category_without_a_name(monkeypatch):
    monkeypatch.setattr("sys.argv", ["mktsk", "--new-category"])

    with pytest.raises(SystemExit) as failure:
        parse_arguments()

    assert failure.value.code == 2


def test_parse_arguments_for_new_category_and_list(monkeypatch):
    monkeypatch.setattr("sys.argv", ["mktsk", "--new-category", "Foo", "--list"])

    with pytest.raises(SystemExit) as failure:
        parse_arguments()

    assert failure.value.code == 2


def test_parse_arguments_for_new_category_and_rename(monkeypatch):
    monkeypatch.setattr(
        "sys.argv", ["mktsk", "--new-category", "Foo", "--rename", "260918 - A", "B"]
    )

    with pytest.raises(SystemExit) as failure:
        parse_arguments()

    assert failure.value.code == 2


def test_main_new_category(monkeypatch, tmp_path, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.argv", ["mktsk", "--new-category", "Veritas"])

    opened = []
    monkeypatch.setattr("mktsk.helpers.open_file", opened.append)

    result = main()

    assert result == 0
    assert (tmp_path / "Veritas").is_dir()
    assert capsys.readouterr().out == f"Created: {tmp_path / 'Veritas'}\n"
    # making somewhere to put tasks is not working on one
    assert opened == []


def test_main_new_category_keeps_the_case_and_the_spaces(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.argv", ["mktsk", "--new-category", "My Clients"])

    result = main()

    assert result == 0
    assert (tmp_path / "My Clients").is_dir()


def test_main_new_category_strips_the_accents(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.argv", ["mktsk", "--new-category", "Produção"])

    result = main()

    assert result == 0
    assert (tmp_path / "Producao").is_dir()


def test_main_new_category_refuses_an_existing_category(monkeypatch, tmp_path, capsys):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "Veritas").mkdir()
    monkeypatch.setattr("sys.argv", ["mktsk", "--new-category", "Veritas"])

    result = main()

    assert result == 1
    assert "Error: 'Veritas' is already a category" in capsys.readouterr().err
    assert (tmp_path / "Veritas").is_dir()


@pytest.mark.parametrize(
    "name",
    ["  ", "con", "260918 - Foo", ".hidden", "a/b"],
)
def test_main_new_category_refuses_a_name_it_cannot_use(
    monkeypatch, tmp_path, capsys, name
):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.argv", ["mktsk", "--new-category", name])

    result = main()

    assert result == 1
    assert "Error:" in capsys.readouterr().err
    assert list(tmp_path.iterdir()) == []


def test_main_new_category_strips_the_name(monkeypatch, tmp_path, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.argv", ["mktsk", "--new-category", " Veritas"])

    result = main()

    assert result == 0
    assert (tmp_path / "Veritas").is_dir()
    assert capsys.readouterr().out == f"Created: {tmp_path / 'Veritas'}\n"


def test_main_new_category_refuses_a_name_starting_with_an_underscore(
    monkeypatch, tmp_path, capsys
):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.argv", ["mktsk", "--new-category", "_Work"])

    result = main()

    assert result == 1
    assert "Error:" in capsys.readouterr().err
    assert list(tmp_path.iterdir()) == []


def test_main_new_category_keeps_the_punctuation(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.argv", ["mktsk", "--new-category", "Its-Alive!"])

    result = main()

    # a category is not a task, so its name is not standardized
    assert result == 0
    assert (tmp_path / "Its-Alive!").is_dir()


@freeze_time("2026-09-30")
def test_main_new_category_can_hold_a_task(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.argv", ["mktsk", "--new-category", "Veritas"])

    assert main() == 0

    # the task lands inside the category, not beside it
    category = tmp_path / "Veritas"
    monkeypatch.chdir(category)
    monkeypatch.setattr("sys.argv", ["mktsk", "New", "Task"])

    opened = []
    monkeypatch.setattr("mktsk.helpers.open_file", opened.append)

    assert main() == 0
    assert (category / "260930 - NewTask" / "NewTask.md").is_file()
    assert not (tmp_path / "260930 - NewTask").exists()
    assert opened == [category / "260930 - NewTask" / "NewTask.md"]


def test_main_new_category_reports_a_failure_to_create(monkeypatch, tmp_path, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.argv", ["mktsk", "--new-category", "Veritas"])

    def raise_error(*args):
        raise OSError("test error")

    monkeypatch.setattr("mktsk.files.create_category", raise_error)

    result = main()

    assert result == 1
    assert "Error: test error" in capsys.readouterr().err


def test_main_list(monkeypatch, tmp_path, capsys, make_task):
    make_task(tmp_path, "260918", "Foo")
    make_task(tmp_path, "260923", "ItsAlive")
    make_task(tmp_path / "Veritas", "260924", "FSocietyEverbind")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.argv", ["mktsk", "--list"])

    opened = []
    monkeypatch.setattr("mktsk.helpers.open_file", opened.append)

    result = main()

    assert result == 0
    assert capsys.readouterr().out == (
        f"{tmp_path.name}/\n"
        "  23/09/2026  Its Alive  (open, 1 intervention, last activity 23/09/2026)\n"
        "  18/09/2026  Foo  (open, 1 intervention, last activity 18/09/2026)\n"
        "Veritas/\n"
        "  24/09/2026  F Society Everbind  (open, 1 intervention, last activity 24/09/2026)\n"
    )
    assert opened == []


def test_main_list_shows_the_interventions_and_the_last_activity(
    monkeypatch, tmp_path, capsys, make_task
):
    file = make_task(tmp_path, "260918", "Foo")
    file.write_text("# 18/09/2026\n\n# 30/09/2026\n\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.argv", ["mktsk", "--list"])

    main()

    # the date of the folder stays, and what the .md says comes after it
    assert capsys.readouterr().out == (
        f"{tmp_path.name}/\n"
        "  18/09/2026  Foo  (in-progress, 2 interventions, last activity 30/09/2026)\n"
    )


def test_main_list_shows_a_task_with_no_interventions(monkeypatch, tmp_path, capsys):
    folder = tmp_path / "260918 - Foo"
    folder.mkdir()
    (folder / "Foo.md").write_text("just notes\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.argv", ["mktsk", "--list"])

    main()

    # nothing to read out of the file, so the date of the folder stands in
    assert capsys.readouterr().out == (
        f"{tmp_path.name}/\n"
        "  18/09/2026  Foo  (open, 0 interventions, last activity 18/09/2026)\n"
    )


def test_main_list_sorts_by_the_last_activity(monkeypatch, tmp_path, capsys, make_task):
    resumed = make_task(tmp_path, "260918", "Foo")
    resumed.write_text("# 18/09/2026\n\n# 05/10/2026\n\n", encoding="utf-8")
    make_task(tmp_path, "260930", "Bar")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.argv", ["mktsk", "--list"])

    main()

    assert capsys.readouterr().out.splitlines()[1:] == [
        "  18/09/2026  Foo  (in-progress, 2 interventions, last activity 05/10/2026)",
        "  30/09/2026  Bar  (open, 1 intervention, last activity 30/09/2026)",
    ]


def test_main_list_reads_the_title_as_words(monkeypatch, tmp_path, capsys, make_task):
    make_task(tmp_path, "260923", "Task2")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.argv", ["mktsk", "--list"])

    main()

    assert "  23/09/2026  Task 2  (open, 1 intervention" in capsys.readouterr().out


def test_main_list_keeps_the_categories_apart(monkeypatch, tmp_path, capsys, make_task):
    make_task(tmp_path, "260918", "Foo")
    make_task(tmp_path / "Able", "260919", "Foo")
    make_task(tmp_path / "Veritas", "260920", "Foo")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.argv", ["mktsk", "--list"])

    main()

    # the same title is a different task in each directory, and each gets its own
    assert capsys.readouterr().out == (
        f"{tmp_path.name}/\n"
        "  18/09/2026  Foo  (open, 1 intervention, last activity 18/09/2026)\n"
        "Able/\n"
        "  19/09/2026  Foo  (open, 1 intervention, last activity 19/09/2026)\n"
        "Veritas/\n"
        "  20/09/2026  Foo  (open, 1 intervention, last activity 20/09/2026)\n"
    )


def test_main_list_of_a_directory_without_tasks(monkeypatch, tmp_path, capsys):
    (tmp_path / "Veritas").mkdir()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.argv", ["mktsk", "--list"])

    result = main()

    assert result == 0
    assert capsys.readouterr().out == ""


def test_main_list_skips_a_task_folder_without_md(
    monkeypatch, tmp_path, capsys, make_task
):
    make_task(tmp_path, "260918", "Foo")
    (tmp_path / "260919 - Bar").mkdir()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.argv", ["mktsk", "--list"])

    main()

    assert "Bar" not in capsys.readouterr().out


def test_main_rename(monkeypatch, tmp_path, capsys):
    monkeypatch.chdir(tmp_path)
    folder = tmp_path / "260918 - OldTitle"
    folder.mkdir()
    file = folder / "OldTitle.md"
    file.write_text("# 18/09/2026\n\nnotes\n", encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["mktsk", "--rename", folder.name, "New Title"])

    opened = []
    monkeypatch.setattr("mktsk.helpers.open_file", opened.append)

    result = main()

    renamed_folder = tmp_path / "260918 - NewTitle"
    renamed_file = renamed_folder / "NewTitle.md"

    assert result == 0
    assert renamed_file.is_file()
    assert not folder.exists()
    # renaming moves the names and never touches the content
    assert renamed_file.read_text(encoding="utf-8") == "# 18/09/2026\n\nnotes\n"
    assert capsys.readouterr().out == f"Renamed: {renamed_folder.name}\n"
    # renaming is not working on the task, so nothing is opened
    assert opened == []


def test_main_rename_joins_a_new_title_given_in_words(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    folder = tmp_path / "260918 - OldTitle"
    folder.mkdir()
    (folder / "OldTitle.md").write_text("# 18/09/2026\n\n", encoding="utf-8")
    monkeypatch.setattr(
        "sys.argv", ["mktsk", "--rename", folder.name, "Back", "to", "the", "Future"]
    )

    result = main()

    assert result == 0
    assert (tmp_path / "260918 - BackToTheFuture" / "BackToTheFuture.md").is_file()


def test_main_rename_to_the_title_it_already_has(monkeypatch, tmp_path, capsys):
    monkeypatch.chdir(tmp_path)
    folder = tmp_path / "260918 - OldTitle"
    folder.mkdir()
    file = folder / "OldTitle.md"
    file.write_text("# 18/09/2026\n\n", encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["mktsk", "--rename", folder.name, "Old Title"])

    result = main()

    assert result == 0
    assert file.is_file()
    assert capsys.readouterr().out == f"Renamed: {folder.name}\n"


def test_main_rename_refuses_a_name_that_is_not_a_task_folder(
    monkeypatch, tmp_path, capsys
):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "Veritas").mkdir()
    monkeypatch.setattr("sys.argv", ["mktsk", "--rename", "Veritas", "Foo"])

    result = main()

    assert result == 1
    assert "Error: 'Veritas' is not a task folder" in capsys.readouterr().err


def test_main_rename_refuses_an_invalid_date_prefix(monkeypatch, tmp_path, capsys):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "261318 - Foo").mkdir()
    monkeypatch.setattr("sys.argv", ["mktsk", "--rename", "261318 - Foo", "Bar"])

    result = main()

    assert result == 1
    assert "is not a task folder" in capsys.readouterr().err


def test_main_rename_refuses_a_folder_that_is_not_there(monkeypatch, tmp_path, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.argv", ["mktsk", "--rename", "260918 - Missing", "Foo"])

    result = main()

    assert result == 1
    assert "Error: '260918 - Missing' is not there" in capsys.readouterr().err


def test_main_rename_refuses_a_collision(monkeypatch, tmp_path, capsys):
    monkeypatch.chdir(tmp_path)
    folder = tmp_path / "260918 - Foo"
    folder.mkdir()
    (folder / "Foo.md").write_text("# 18/09/2026\n\n", encoding="utf-8")
    taken = tmp_path / "260901 - Bar"
    taken.mkdir()
    (taken / "Bar.md").write_text("# 18/09/2026\n\n", encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["mktsk", "--rename", folder.name, "Bar"])

    result = main()

    assert result == 1
    assert "'Bar' is already a task here" in capsys.readouterr().err
    assert (folder / "Foo.md").is_file()


def test_main_rename_refuses_a_blank_new_title(monkeypatch, tmp_path, capsys):
    monkeypatch.chdir(tmp_path)
    folder = tmp_path / "260918 - Foo"
    folder.mkdir()
    (folder / "Foo.md").write_text("# 18/09/2026\n\n", encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["mktsk", "--rename", folder.name, "!!!"])

    result = main()

    assert result == 1
    assert "invalid task description" in capsys.readouterr().err


def test_main_rename_refuses_a_reserved_new_title(monkeypatch, tmp_path, capsys):
    monkeypatch.chdir(tmp_path)
    folder = tmp_path / "260918 - Foo"
    folder.mkdir()
    (folder / "Foo.md").write_text("# 18/09/2026\n\n", encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["mktsk", "--rename", folder.name, "con"])

    result = main()

    assert result == 1
    assert "'Con' is a reserved name" in capsys.readouterr().err


def test_main_rename_refuses_a_task_without_markdown(monkeypatch, tmp_path, capsys):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "260918 - Foo").mkdir()
    monkeypatch.setattr("sys.argv", ["mktsk", "--rename", "260918 - Foo", "Bar"])

    result = main()

    assert result == 1
    assert "'Foo' has no Markdown file" in capsys.readouterr().err


def test_main_rename_reports_a_failure_to_rename(monkeypatch, tmp_path, capsys):
    monkeypatch.chdir(tmp_path)
    folder = tmp_path / "260918 - Foo"
    folder.mkdir()
    (folder / "Foo.md").write_text("# 18/09/2026\n\n", encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["mktsk", "--rename", folder.name, "Bar"])

    def raise_error(*args):
        raise OSError("test error")

    monkeypatch.setattr("mktsk.tasks.rename_task", raise_error)

    result = main()

    assert result == 1
    assert "Error: test error" in capsys.readouterr().err


def test_main_invalid_arguments_writes_error_to_stderr(monkeypatch, tmp_path, capsys):
    """Invalid arguments (bad title) leave stdout empty and write to stderr."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.argv", ["mktsk", "!!!"])

    result = main()

    assert result == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "Error:" in captured.err


def test_main_unknown_task_writes_error_to_stderr(monkeypatch, tmp_path, capsys):
    """Unknown task leaves stdout empty and writes to stderr."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.argv", ["mktsk", "--close", "Missing"])

    result = main()

    assert result == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "Error:" in captured.err
    assert "Missing" in captured.err


def test_main_not_configured_writes_error_to_stderr(monkeypatch, tmp_path, capsys):
    """Missing configuration leaves stdout empty and writes to stderr."""
    import mktsk.main as cli
    from mktsk import config

    config_path = tmp_path / "config.json"
    monkeypatch.setattr(config, "config_path", lambda: config_path)
    monkeypatch.setattr(config, "_read_last_path", lambda: None)
    monkeypatch.setattr(
        config,
        "resolve_base_folder",
        lambda: config.BaseFolder(config.BaseFolderState.NOT_CONFIGURED, None),
    )

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.argv", ["mktsk", "Foo"])
    monkeypatch.setattr(cli, "_interactive", lambda: False)

    result = cli.main()

    assert result == 3
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "not configured" in captured.err


def test_main_category_rule_failure_writes_error_to_stderr(
    monkeypatch, tmp_path, capsys
):
    """Category validation failure leaves stdout empty and writes to stderr."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.argv", ["mktsk", "--new-category", "260918 - Foo"])

    result = main()

    assert result == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "Error:" in captured.err


def test_main_informational_listing_writes_to_stdout(
    monkeypatch, tmp_path, capsys, make_task
):
    """Empty listing writes to stdout and nothing to stderr."""
    make_task(tmp_path, "260918", "Foo")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.argv", ["mktsk", "--list", "--only", "closed"])

    result = main()

    assert result == 0
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""


def test_main_version(monkeypatch, capsys):
    """--version prints the version to stdout and exits with code 0."""
    monkeypatch.setattr("sys.argv", ["mktsk", "--version"])

    with pytest.raises(SystemExit) as failure:
        main()

    assert failure.value.code == 0
    captured = capsys.readouterr()
    assert captured.out == f"mktsk {importlib.metadata.version('mktsk')}\n"
    assert captured.err == ""


def test_main_version_with_other_flags(monkeypatch, tmp_path, capsys):
    """--version prints the version alongside other flags and touches nothing."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.argv", ["mktsk", "--version", "--list"])

    with pytest.raises(SystemExit) as failure:
        main()

    assert failure.value.code == 0
    captured = capsys.readouterr()
    assert captured.out == f"mktsk {importlib.metadata.version('mktsk')}\n"
    assert captured.err == ""
    assert list(tmp_path.iterdir()) == []


def test_main_version_unknown_when_package_is_not_found(monkeypatch, capsys):
    """A missing package version falls back to "unknown"."""
    import mktsk.main as cli

    def raise_not_found(distribution):
        raise importlib.metadata.PackageNotFoundError("mktsk")

    monkeypatch.setattr(importlib.metadata, "version", raise_not_found)

    # the version string is built when the parser is built, so build the
    # parser after patching
    cli.build_parser()

    monkeypatch.setattr("sys.argv", ["mktsk", "--version"])

    with pytest.raises(SystemExit) as failure:
        main()

    assert failure.value.code == 0
    captured = capsys.readouterr()
    assert captured.out == "mktsk unknown\n"
    assert captured.err == ""
