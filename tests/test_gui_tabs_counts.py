"""The Active and Closed tabs and the group counts they carry."""

from PySide6.QtCore import Qt

from mktsk.gui.taskrow import _ENTRY_ROLE, _GROUP_COUNT_ROLE
from mktsk.tasks import close_task
from tests.gui_helpers import (
    find_task,
    select_tab,
    tab_labels,
    tab_titles,
    task_listing,
)


def _open_file_do_nothing(monkeypatch):
    monkeypatch.setattr("mktsk.helpers.open_file", lambda path: None)


def _group_count(listing, title):
    """Returns the count carried by the group heading with the given name, or
    None when the group has no heading in the tab."""
    for index in range(listing.count()):
        item = listing.item(index)
        if item.data(_ENTRY_ROLE) is None and item.text() == title:
            return item.data(_GROUP_COUNT_ROLE)
    return None


def _create(window, tmp_path, monkeypatch, title):
    _open_file_do_nothing(monkeypatch)
    window.title_input.setText(title)
    window.create_task()


def test_the_two_tabs_are_active_and_closed(window, tmp_path, make_task):
    make_task(tmp_path, "260918", "Foo")
    window.navigate_to(tmp_path)

    assert tab_titles(window) == ["Active"]

    closed = make_task(tmp_path / "Archive", "260924", "Old")
    close_task(closed.parent, "Old")
    window.refresh()

    assert tab_titles(window) == ["Active", "Closed"]


def test_active_excludes_closed_tasks_and_spans_all_groups(window, tmp_path, make_task):
    make_task(tmp_path, "260918", "Foo")
    make_task(tmp_path / "Veritas", "260925", "Bar")
    closed = make_task(tmp_path / "Archive", "260924", "Old")
    close_task(closed.parent, "Old")
    window.navigate_to(tmp_path)

    # every open task of every group lists under Active, closed ones do not;
    # the category that holds nothing but closed tasks stands empty in Active
    assert tab_labels(window) == [
        tmp_path.name,
        "18/09/2026  Foo",
        "Veritas",
        "25/09/2026  Bar",
        "Archive",
    ]
    assert tab_labels(window, "Closed") == ["Archive", "24/09/2026  Old"]


def test_group_count_per_tab_including_zero(window, tmp_path, make_task):
    make_task(tmp_path, "260918", "Foo")
    make_task(tmp_path / "Veritas", "260925", "Bar")
    (tmp_path / "Empty").mkdir()
    closed = make_task(tmp_path / "Archive", "260924", "Old")
    close_task(closed.parent, "Old")
    window.navigate_to(tmp_path)

    listing = task_listing(window)
    assert _group_count(listing, tmp_path.name) == 1
    assert _group_count(listing, "Veritas") == 1
    # a category that holds nothing but closed tasks stands empty in Active
    assert _group_count(listing, "Archive") == 0
    # an empty category stands empty as well
    assert _group_count(listing, "Empty") == 0

    closed_listing = task_listing(window, "Closed")
    assert _group_count(closed_listing, "Archive") == 1


def test_group_item_text_is_unchanged_by_the_count(window, tmp_path, make_task):
    make_task(tmp_path / "Veritas", "260925", "Bar")
    window.navigate_to(tmp_path)

    listing = task_listing(window)
    heading = listing.item(0)
    assert heading.text() == "Veritas"
    assert heading.data(_ENTRY_ROLE) is None
    assert heading.data(_GROUP_COUNT_ROLE) == 1
    assert heading.flags() == Qt.ItemFlag.NoItemFlags


def test_count_updates_after_creating_a_task(window, tmp_path, make_task, monkeypatch):
    make_task(tmp_path / "Veritas", "260925", "Bar")
    window.navigate_to(tmp_path)

    listing = task_listing(window)
    assert _group_count(listing, "Veritas") == 1

    _create(window, tmp_path, monkeypatch, "New Task")

    assert _group_count(task_listing(window), "Veritas") == 1
    assert _group_count(task_listing(window), tmp_path.name) == 1


def test_count_updates_after_closing_a_task(window, tmp_path, make_task):
    file = make_task(tmp_path, "260918", "Foo")
    make_task(tmp_path / "Veritas", "260925", "Bar")
    window.navigate_to(tmp_path)

    listing = task_listing(window)
    assert _group_count(listing, tmp_path.name) == 1

    listing.setCurrentItem(find_task(window, file))
    listing.action_bar.close_button.click()
    window.refresh()

    listing = task_listing(window)
    # the closed task left the Active group, which now lists no heading for it
    assert _group_count(listing, tmp_path.name) is None
    # and the Closed group shows it
    assert _group_count(task_listing(window, "Closed"), tmp_path.name) == 1


def test_count_follows_the_tab_switch(window, tmp_path, make_task):
    make_task(tmp_path, "260918", "Foo")
    closed = make_task(tmp_path / "Veritas", "260925", "Bar")
    close_task(closed.parent, "Bar")
    window.navigate_to(tmp_path)

    assert _group_count(task_listing(window), tmp_path.name) == 1
    # Veritas holds nothing but a closed task, so it shows empty in Active
    assert _group_count(task_listing(window), "Veritas") == 0
    assert _group_count(task_listing(window, "Closed"), "Veritas") == 1

    select_tab(window, "Closed")
    assert _group_count(task_listing(window, "Closed"), "Veritas") == 1

    select_tab(window, "Active")
    assert _group_count(task_listing(window), tmp_path.name) == 1
    assert _group_count(task_listing(window), "Veritas") == 0
