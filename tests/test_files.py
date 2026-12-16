import datetime
import os
import shutil
import stat
import sys
from pathlib import Path

import pytest

from mktsk.files import (
    append_date_section,
    create_category,
    create_folder,
    create_md_file,
    move_into_task,
)
from mktsk.helpers import TaskError
from mktsk.listing import list_subdirectories


def test_create_folder(tmp_path):
    folder = (tmp_path / "my_folder")
    folder.mkdir()
    created_folder = (folder / "260921 - TargetFolder")

    assert created_folder == create_folder(folder, "260921 - TargetFolder")
    assert created_folder.exists()


def test_create_folder_create_parents(tmp_path):
    target = tmp_path / "a" / "b" / "c"
    create_folder(target, "child")
    assert (target / "child").is_dir()


def test_create_folder_existing(tmp_path):
    (tmp_path / "exists").mkdir()
    create_folder(tmp_path, "exists")
    assert (tmp_path / "exists").is_dir()


def test_create_folder_error(tmp_path):
    folder = (tmp_path / "my_folder")
    folder.mkdir()

    with pytest.raises(TaskError):
        create_folder(folder, "/etc")


def test_create_md_file(tmp_path):
    folder = (tmp_path / "my_folder")
    folder.mkdir()
    name = "EmDiFile"
    created = folder / f"{name}.md"

    assert create_md_file(folder, name) == created
    assert created.exists()


def test_create_md_file_path_error(tmp_path):
    folder = (tmp_path / "my_folder")
    folder.mkdir()
    name = "/etc"

    with pytest.raises(TaskError):
        create_md_file(folder, name)


@pytest.mark.parametrize("name", ["CON", "com1.log"])
def test_create_md_file_reserved_name(tmp_path, name):
    folder = (tmp_path / "my_folder")
    folder.mkdir()

    # a task folder copied by hand can carry a title Windows reserves, and the
    # .md of that title is as reserved as the folder name
    with pytest.raises(TaskError):
        create_md_file(folder, name)

    assert list(folder.iterdir()) == []


def test_create_folder_takes_a_reserved_name(tmp_path):
    # the date prefix keeps a task folder name out of the reserved set, so
    # create_folder is not the place the rule belongs and does not check it
    created = create_folder(tmp_path, "CON")

    assert created.exists()


def test_append_date_section_borns_the_first_one(tmp_path):
    folder = tmp_path / "260922 - ThisTest"
    folder.mkdir()

    file = folder / "ThisTest.md"
    file.touch()

    assert append_date_section(file, datetime.date(2026, 9, 22)) is True

    # the date of a visit is a level 1 heading, the title is the file name
    assert file.read_text(encoding="utf-8") == "# 22/09/2026\n\n"


def test_append_date_section_on_a_blank_file(tmp_path):
    file = tmp_path / "Foo.md"
    file.write_text(" \n", encoding="utf-8")

    assert append_date_section(file, datetime.date(2026, 9, 22)) is True

    assert file.read_text(encoding="utf-8") == "# 22/09/2026\n\n"


def test_append_date_section(tmp_path):
    file = tmp_path / "Foo.md"
    file.write_text("# 18/09/2026\n\nnotes\n", encoding="utf-8")

    assert append_date_section(file, datetime.date(2026, 9, 30)) is True

    assert file.read_text(encoding="utf-8") == (
        "# 18/09/2026\n\nnotes\n\n# 30/09/2026\n\n"
    )


def test_append_date_section_without_trailing_newline(tmp_path):
    file = tmp_path / "Foo.md"
    file.write_text("# 18/09/2026\n\nnotes", encoding="utf-8")

    append_date_section(file, datetime.date(2026, 9, 30))

    assert file.read_text(encoding="utf-8") == (
        "# 18/09/2026\n\nnotes\n\n# 30/09/2026\n\n"
    )


def test_append_date_section_keeps_previous_sections(tmp_path):
    file = tmp_path / "Foo.md"
    file.write_text(
        "# 18/09/2026\n\nfirst\n\n# 25/09/2026\n\nsecond\n",
        encoding="utf-8",
    )

    append_date_section(file, datetime.date(2026, 9, 30))

    assert file.read_text(encoding="utf-8") == (
        "# 18/09/2026\n\nfirst\n\n# 25/09/2026\n\nsecond\n\n# 30/09/2026\n\n"
    )


def test_append_date_section_existing_date(tmp_path):
    file = tmp_path / "Foo.md"
    file.write_text("# 30/09/2026\n\nnotes\n", encoding="utf-8")

    assert append_date_section(file, datetime.date(2026, 9, 30)) is False

    assert file.read_text(encoding="utf-8") == "# 30/09/2026\n\nnotes\n"


def test_append_date_section_existing_date_on_a_file_that_starts_with_a_bom(tmp_path):
    file = tmp_path / "Foo.md"
    file.write_text("\ufeff# 30/09/2026\n\nnotes\n", encoding="utf-8")

    # the section for today is the one the file already opens with
    assert append_date_section(file, datetime.date(2026, 9, 30)) is False

    assert file.read_text(encoding="utf-8") == "\ufeff# 30/09/2026\n\nnotes\n"


def test_append_date_section_existing_date_with_stray_spacing(tmp_path):
    file = tmp_path / "Foo.md"
    file.write_text("#  30/09/2026 \n\nnotes\n", encoding="utf-8")

    assert append_date_section(file, datetime.date(2026, 9, 30)) is False

    assert file.read_text(encoding="utf-8") == "#  30/09/2026 \n\nnotes\n"


def test_append_date_section_recognises_another_accepted_date_form(tmp_path):
    # the parser reads five forms, so a section written by hand in one of them is
    # the section of that date and is not written a second time
    file = tmp_path / "Foo.md"
    file.write_text("# 2026-09-30\n\nnotes\n", encoding="utf-8")

    assert append_date_section(file, datetime.date(2026, 9, 30)) is False

    assert file.read_text(encoding="utf-8") == "# 2026-09-30\n\nnotes\n"


def test_append_date_section_ignores_a_date_in_body_text(tmp_path):
    file = tmp_path / "Foo.md"
    file.write_text(
        "# 18/09/2026\n\nworked on 30/09/2026\n", encoding="utf-8"
    )

    assert append_date_section(file, datetime.date(2026, 9, 30)) is True


def test_append_date_section_ignores_a_date_in_a_code_block(tmp_path):
    file = tmp_path / "Foo.md"
    file.write_text(
        "# 18/09/2026\n\n```\n# 30/09/2026\n```\n", encoding="utf-8"
    )

    assert append_date_section(file, datetime.date(2026, 9, 30)) is True


def test_append_date_section_ignores_a_second_level_heading(tmp_path):
    # a `##` is free for notes, so it dates nothing
    file = tmp_path / "Foo.md"
    file.write_text("# 18/09/2026\n\n## 30/09/2026\n", encoding="utf-8")

    assert append_date_section(file, datetime.date(2026, 9, 30)) is True


def test_append_date_section_refuses_a_file_in_the_old_format(tmp_path):
    file = tmp_path / "Foo.md"
    content = "# Foo\n\n## 18/09/2026\n\nnotes\n"
    file.write_text(content, encoding="utf-8")

    with pytest.raises(TaskError, match=r"is in the old format and was not read"):
        append_date_section(file, datetime.date(2026, 9, 30))

    # nothing was written, the file is left as it was
    assert file.read_text(encoding="utf-8") == content


def test_append_date_section_inserts_in_front_of_the_final_state_block(tmp_path):
    file = tmp_path / "Foo.md"
    file.write_text(
        '# 18/09/2026\n\nnotes\n\n[mktsk:2026-10-02T09:40]: # "open"\n',
        encoding="utf-8",
    )

    assert append_date_section(file, datetime.date(2026, 9, 30)) is True

    # the block of state events is the end of the file, so the new section is
    # written in front of it and the event keeps its place
    assert file.read_text(encoding="utf-8") == (
        '# 18/09/2026\n\nnotes\n\n# 30/09/2026\n\n\n'
        '[mktsk:2026-10-02T09:40]: # "open"\n'
    )


def test_append_date_section_without_a_state_block(tmp_path):
    file = tmp_path / "Foo.md"
    file.write_text("# 18/09/2026\n\n", encoding="utf-8")

    assert append_date_section(file, datetime.date(2026, 9, 30)) is True

    # no block to sit in front of, so the section is appended as ever
    assert file.read_text(encoding="utf-8") == "# 18/09/2026\n\n# 30/09/2026\n\n"


def test_append_date_section_keeps_a_bom_in_front_of_everything(tmp_path):
    file = tmp_path / "Foo.md"
    file.write_text("\ufeff# 18/09/2026\n\nnotes\n", encoding="utf-8")

    assert append_date_section(file, datetime.date(2026, 9, 30)) is True

    # the mark opens the file, never the section
    assert file.read_text(encoding="utf-8") == (
        "\ufeff# 18/09/2026\n\nnotes\n\n# 30/09/2026\n\n"
    )


def test_append_date_section_leaves_an_event_that_is_not_at_the_end(tmp_path):
    file = tmp_path / "Foo.md"
    file.write_text(
        '# 18/09/2026\n\n[mktsk:2026-10-02T09:40]: # "open"\n\nnotes\n',
        encoding="utf-8",
    )

    assert append_date_section(file, datetime.date(2026, 9, 30)) is True

    # only the block at the end of the file is one, so this event is content
    # and the section goes after it
    assert file.read_text(encoding="utf-8") == (
        '# 18/09/2026\n\n[mktsk:2026-10-02T09:40]: # "open"\n\nnotes\n\n'
        "# 30/09/2026\n\n"
    )


def test_append_date_section_keeps_the_blank_line_before_a_block_of_two(tmp_path):
    file = tmp_path / "Foo.md"
    file.write_text(
        "# 18/09/2026\n\nnotes\n\n"
        '[mktsk:2026-09-18T10:02]: # "open"\n'
        '[mktsk:2026-10-02T09:40]: # "in-progress"\n',
        encoding="utf-8",
    )

    assert append_date_section(file, datetime.date(2026, 9, 30)) is True

    # the whole final block is recognised, and the blank line that separates it
    # from the body is what the body still ends with
    assert file.read_text(encoding="utf-8") == (
        "# 18/09/2026\n\nnotes\n\n# 30/09/2026\n\n\n"
        '[mktsk:2026-09-18T10:02]: # "open"\n'
        '[mktsk:2026-10-02T09:40]: # "in-progress"\n'
    )


def test_append_date_section_leaves_two_blank_lines_before_the_block(tmp_path):
    file = tmp_path / "Foo.md"
    file.write_text(
        "# 18/09/2026\n\nfirst paragraph\n\nsecond paragraph\n\n"
        '[mktsk:2026-10-02T09:40]: # "open"\n',
        encoding="utf-8",
    )

    assert append_date_section(file, datetime.date(2026, 9, 30)) is True

    # two blank lines follow the heading, so a note typed on the first one is
    # never glued to the events
    assert file.read_text(encoding="utf-8") == (
        "# 18/09/2026\n\nfirst paragraph\n\nsecond paragraph\n\n"
        '# 30/09/2026\n\n\n'
        '[mktsk:2026-10-02T09:40]: # "open"\n'
    )


def test_append_date_section_without_a_block_keeps_one_blank_line(tmp_path):
    file = tmp_path / "Foo.md"
    file.write_text("# 18/09/2026\n\nnotes\n", encoding="utf-8")

    assert append_date_section(file, datetime.date(2026, 9, 30)) is True

    # the extra room is only for a block, so without one the section ends with
    # its single blank line
    content = file.read_text(encoding="utf-8")
    assert content == "# 18/09/2026\n\nnotes\n\n# 30/09/2026\n\n"
    assert "\n\n\n" not in content


def test_append_date_section_keeps_a_bom_in_front_of_the_block(tmp_path):
    file = tmp_path / "Foo.md"
    file.write_text(
        "\ufeff# 18/09/2026\n\nnotes\n\n"
        '[mktsk:2026-10-02T09:40]: # "open"\n',
        encoding="utf-8",
    )

    assert append_date_section(file, datetime.date(2026, 9, 30)) is True

    # the mark opens the file, the section follows it and the block stays at
    # the end, with the room the section needs in front of it
    assert file.read_text(encoding="utf-8") == (
        "\ufeff# 18/09/2026\n\nnotes\n\n# 30/09/2026\n\n\n"
        '[mktsk:2026-10-02T09:40]: # "open"\n'
    )


def test_append_date_section_leaves_the_file_alone_when_the_write_fails(
    tmp_path, monkeypatch
):
    file = tmp_path / "Foo.md"
    original = "# 18/09/2026\n\nnotes\n"
    file.write_text(original, encoding="utf-8")

    def fail_replace(source, destination):
        raise OSError("cannot replace")

    monkeypatch.setattr("os.replace", fail_replace)

    with pytest.raises(OSError, match="cannot replace"):
        append_date_section(file, datetime.date(2026, 9, 30))

    assert file.read_text(encoding="utf-8") == original
    assert [path.name for path in tmp_path.iterdir()] == ["Foo.md"]


@pytest.mark.skipif(sys.platform == "win32", reason="file permission bits are a POSIX concept")
def test_append_date_section_keeps_the_file_mode(tmp_path):
    file = tmp_path / "Test.md"
    file.write_text("# 18/09/2026\n\nHello\n", encoding="utf-8")
    os.chmod(file, 0o644)

    assert append_date_section(file, datetime.date(2026, 9, 30)) is True

    assert stat.S_IMODE(file.stat().st_mode) == 0o644


def test_move_into_task_moves_a_file(tmp_path):
    task = tmp_path / "260918 - Foo"
    task.mkdir()
    note = tmp_path / "note.txt"
    note.write_text("a note", encoding="utf-8")

    result = move_into_task([note], task)

    assert result.moved == [task / "note.txt"]
    assert result.skipped == []
    assert (task / "note.txt").read_text(encoding="utf-8") == "a note"
    assert not note.exists()


def test_move_into_task_moves_several_files(tmp_path):
    task = tmp_path / "260918 - Foo"
    task.mkdir()
    first = tmp_path / "first.txt"
    first.write_text("one", encoding="utf-8")
    second = tmp_path / "second.txt"
    second.write_text("two", encoding="utf-8")

    result = move_into_task([first, second], task)

    assert result.moved == [task / "first.txt", task / "second.txt"]
    assert result.skipped == []
    assert (task / "first.txt").read_text(encoding="utf-8") == "one"
    assert (task / "second.txt").read_text(encoding="utf-8") == "two"


def test_move_into_task_moves_a_folder_as_one_item(tmp_path):
    task = tmp_path / "260918 - Foo"
    task.mkdir()
    folder = tmp_path / "pictures"
    (folder / "one").mkdir(parents=True)
    (folder / "one" / "note.txt").write_text("inside", encoding="utf-8")
    (folder / "note.txt").write_text("beside", encoding="utf-8")

    result = move_into_task([folder], task)

    assert result.moved == [task / "pictures"]
    assert result.skipped == []
    assert (task / "pictures" / "one" / "note.txt").read_text(encoding="utf-8") == (
        "inside"
    )
    assert (task / "pictures" / "note.txt").read_text(encoding="utf-8") == "beside"
    assert not folder.exists()


def test_move_into_task_skips_a_name_that_is_taken(tmp_path):
    task = tmp_path / "260918 - Foo"
    task.mkdir()
    (task / "note.txt").write_text("in the task", encoding="utf-8")
    outside = tmp_path / "note.txt"
    outside.write_text("outside", encoding="utf-8")

    result = move_into_task([outside], task)

    # nothing is overwritten, so both files are left as they were
    assert result.moved == []
    assert result.skipped == [(outside, "already exists")]
    assert (task / "note.txt").read_text(encoding="utf-8") == "in the task"
    assert outside.read_text(encoding="utf-8") == "outside"


def test_move_into_task_skips_a_file_already_in_the_task_folder(tmp_path):
    task = tmp_path / "260918 - Foo"
    task.mkdir()
    inside = task / "note.txt"
    inside.write_text("inside", encoding="utf-8")

    result = move_into_task([inside], task)

    assert result.moved == []
    assert result.skipped == [(inside, "already in the task folder")]
    assert inside.read_text(encoding="utf-8") == "inside"


def test_move_into_task_skips_the_task_folder_itself(tmp_path):
    task = tmp_path / "260918 - Foo"
    task.mkdir()

    result = move_into_task([task], task)

    assert result.moved == []
    assert result.skipped == [(task, "contains the task folder")]
    assert task.is_dir()


def test_move_into_task_skips_a_folder_that_holds_the_task(tmp_path):
    task = tmp_path / "260918 - Foo"
    task.mkdir()

    result = move_into_task([tmp_path], task)

    assert result.moved == []
    assert result.skipped == [(tmp_path, "contains the task folder")]
    assert task.is_dir()


def test_move_into_task_skips_a_file_that_is_not_there(tmp_path):
    task = tmp_path / "260918 - Foo"
    task.mkdir()
    gone = tmp_path / "gone.txt"

    result = move_into_task([gone], task)

    assert result.moved == []
    assert result.skipped == [(gone, "missing")]


def test_move_into_task_records_a_failure_and_moves_the_rest(tmp_path, monkeypatch):
    task = tmp_path / "260918 - Foo"
    task.mkdir()
    refused = tmp_path / "refused.txt"
    refused.write_text("one", encoding="utf-8")
    accepted = tmp_path / "accepted.txt"
    accepted.write_text("two", encoding="utf-8")

    original = shutil.move

    def refuse_the_first(source, destination):
        if Path(source) == refused:
            raise OSError("no room left on the device")
        return original(source, destination)

    monkeypatch.setattr(shutil, "move", refuse_the_first)

    result = move_into_task([refused, accepted], task)

    # the failure of one file never stops the files after it
    assert result.moved == [task / "accepted.txt"]
    assert result.skipped == [(refused, "no room left on the device")]
    assert refused.exists()
    assert (task / "accepted.txt").read_text(encoding="utf-8") == "two"


def test_create_category_creates_the_folder(tmp_path):
    category = create_category(tmp_path, "Veritas")

    assert category == tmp_path / "Veritas"
    assert category.is_dir()


def test_create_category_strips_the_accents(tmp_path):
    assert create_category(tmp_path, "Produção") == tmp_path / "Producao"
    assert (tmp_path / "Producao").is_dir()


def test_create_category_keeps_the_case_and_the_spaces(tmp_path):
    assert create_category(tmp_path, "my tasks") == tmp_path / "my tasks"


def test_create_category_strips_the_name(tmp_path):
    category = create_category(tmp_path, " Veritas")

    assert category == tmp_path / "Veritas"
    assert category.is_dir()


def test_create_category_refuses_an_existing_category(tmp_path):
    existing = tmp_path / "Veritas"
    existing.mkdir()

    with pytest.raises(TaskError, match="'Veritas' is already a category"):
        create_category(tmp_path, "Veritas")

    # the folder is left as it was
    assert existing.is_dir()


def test_create_category_refuses_a_category_that_differs_only_in_the_case(tmp_path):
    existing = tmp_path / "Veritas"
    existing.mkdir()
    (existing / "notes.md").write_text("notes\n", encoding="utf-8")

    with pytest.raises(TaskError, match="'veritas' is already a category"):
        create_category(tmp_path, "veritas")

    assert (existing / "notes.md").read_text(encoding="utf-8") == "notes\n"


def test_create_category_refuses_a_name_starting_with_an_underscore(tmp_path):
    with pytest.raises(TaskError, match="dot or an underscore"):
        create_category(tmp_path, "_Work")

    assert list(tmp_path.iterdir()) == []


def test_create_category_rejects_an_empty_name(tmp_path):
    with pytest.raises(TaskError, match="invalid category name"):
        create_category(tmp_path, "")


def test_create_category_rejects_a_blank_name(tmp_path):
    with pytest.raises(TaskError, match="invalid category name"):
        create_category(tmp_path, "   ")


def test_create_category_rejects_a_name_with_a_separator(tmp_path):
    with pytest.raises(TaskError, match="single path component"):
        create_category(tmp_path, "a/b")


def test_create_category_rejects_a_reserved_name(tmp_path):
    with pytest.raises(TaskError, match="reserved name"):
        create_category(tmp_path, "con")


@pytest.mark.parametrize(
    "name",
    ["foo:bar", "foo?", "foo*", "foo|", "foo.", "foo ", r"C:\foo", "con.txt"],
)
def test_create_category_reports_a_name_windows_would_refuse(tmp_path, name):
    # a domain error, not the raw OSError of whichever machine we are on
    with pytest.raises(TaskError):
        create_category(tmp_path, name)

    assert list(tmp_path.iterdir()) == []


def test_create_category_rejects_a_hidden_name(tmp_path):
    with pytest.raises(TaskError, match="invalid category name"):
        create_category(tmp_path, ".hidden")


def test_create_category_rejects_a_task_folder_name(tmp_path):
    with pytest.raises(TaskError, match="invalid category name"):
        create_category(tmp_path, "260918 - Foo")


def test_create_category_rejects_a_reserved_task_title(tmp_path):
    # is_task_folder refuses the name as a task, and a category must not take
    # the name a task folder would have had, which cannot be opened either
    with pytest.raises(TaskError, match="invalid category name"):
        create_category(tmp_path, "261001 - CON")


def test_create_category_rejects_a_name_it_cannot_make_ascii(tmp_path):
    with pytest.raises(TaskError, match="invalid category name"):
        create_category(tmp_path, "日本語")


def test_create_category_rejects_a_task_folder_name_with_accents(tmp_path):
    # folding the accents is what turns this into a valid task folder name
    with pytest.raises(TaskError, match="invalid category name"):
        create_category(tmp_path, "260918 - FooÇo")


def test_create_category_is_listed_as_a_category(tmp_path):
    create_category(tmp_path, "Veritas")

    assert list_subdirectories(tmp_path) == [tmp_path / "Veritas"]
