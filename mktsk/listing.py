import datetime
import os
import re
import stat
import zipfile
from pathlib import Path
from typing import NamedTuple

from . import helpers, parsing, standards, state


class TaskEntry(NamedTuple):
    """A task folder or archive found under a base directory.

    Attributes:
        date: the date in the name of the folder or archive, the day the task
            was created.
        title: the standardized title of the task.
        file: the .md that goes with the folder, or the archive that holds the
            whole task once it is closed.
        last_activity: the most recent intervention of the .md, or the date in
            the name when the file carries none or cannot be read.
        interventions: how many interventions the .md carries.
        state: what the .md says the task is in, `open` when nothing can be
            read out of it, and `closed` for an archive whatever it holds.
        attachments: how many entries the task folder carries besides its own
            .md, and 0 for an archive, which is never opened.
    """

    date: datetime.date
    title: str
    file: Path
    last_activity: datetime.date
    interventions: int
    state: str
    attachments: int = 0


class TaskGroup(NamedTuple):
    """Tasks found in the base directory or in one of its subdirectories.

    Attributes:
        category: the folder the tasks stand in, or None for the base
            directory itself.
        entries: the tasks of the folder, by last activity.
        divider: whether the folder stands as a divider of its own in the
            `All` tab, which is what a category that holds no task that
            stands does: one without any task, or one that holds nothing but
            closed tasks.
    """

    category: Path | None
    entries: list[TaskEntry]
    divider: bool = False


def find_task_folder(
    location: Path, title: str, exclude: Path | None = None
) -> Path | None:
    """Finds the task folder for a title in the given directory, on any date.

    The title of a task is unique within its directory, which is what makes a
    lookup unambiguous there. The date is ignored, so `260918 - Foo` is still
    the task `mktsk Foo` resumes months later. A task of the same title in
    another directory is a different task and is not considered.

    The comparison ignores the case, because `standardize_string` lowers the
    capitals inside a title and a folder renamed by hand keeps them, so anyone
    copying a folder name into the terminal has to reach the task it names
    rather than a second one.

    Should a directory hold more than one anyway, because a folder was copied
    by hand or restored from a backup, the most recent one wins rather than
    whichever came first out of `iterdir`.

    Args:
        location: the directory to look in.
        title: the standardized title to look for.
        exclude: a folder to leave out of the search, which is how `rename_task`
            keeps a task from clashing with itself when only the case changes.

    Returns:
        The task folder, or None if the directory holds none.
    """
    if not location.is_dir():
        return None

    matches = []

    for entry in location.iterdir():
        if exclude is not None and entry == exclude:
            continue

        if not entry.is_dir():
            continue

        parts = standards.split_date_and_title(entry.name)

        if parts is not None and parts[1].casefold() == title.casefold():
            matches.append((parts[0], entry))

    if not matches:
        return None

    # a folder copied in by hand leaves the date, so the newest wins
    return max(matches, key=lambda match: match[0])[1]


def find_task_archive(location: Path, title: str) -> Path | None:
    """Finds the archive of a task for a title in the given directory.

    An archive is looked up the way a task folder is: by title on any date,
    ignoring the case, so `mktsk Foo` reaches `260918 - Foo.zip` rather than
    making a second task beside it. Only files count, so a directory that
    happens to carry an archive name is left out.

    Args:
        location: the directory to look in.
        title: the standardized title to look for.

    Returns:
        The archive, or None if the directory holds none.
    """
    if not location.is_dir():
        return None

    matches = []

    for entry in location.iterdir():
        if not entry.is_file() or not standards.is_task_archive(entry.name):
            continue

        parts = standards.split_date_and_title(
            entry.name.removesuffix(standards.ARCHIVE_SUFFIX)
        )
        # is_task_archive already read the name as a task folder, so this holds
        assert parts is not None

        if parts[1].casefold() == title.casefold():
            matches.append((parts[0], entry))

    if not matches:
        return None

    # an archive copied in by hand leaves the date, so the newest wins
    return max(matches, key=lambda match: match[0])[1]


def _has_hidden_attribute(entry: os.DirEntry[str]) -> bool:
    """Tells whether the filesystem marks an entry hidden or as a system file.

    Only Windows carries these attributes; on any other platform the entry
    has none, so the check simply says no.

    Args:
        entry: the directory entry to check.

    Returns:
        True when the entry is a hidden or a system file.
    """
    attributes = getattr(
        entry.stat(follow_symlinks=False), "st_file_attributes", 0
    )

    return bool(
        attributes & (stat.FILE_ATTRIBUTE_HIDDEN | stat.FILE_ATTRIBUTE_SYSTEM)
    )


def _ignored_name(name: str, hidden: bool = False) -> bool:
    """Tells whether a name is not an attachment of a task.

    A hidden entry, the two files the shell leaves behind and the lock file
    Office holds while a document is open are all part of the folder rather
    than work attached to the task, so none of them counts. An archive carries
    no attributes of its own, so its entries reach here without the hidden flag
    and only their names can tell them apart.

    Args:
        name: the name of the entry to check.
        hidden: whether the filesystem marks the entry hidden or as a system
            file, which only a folder on disk can say.

    Returns:
        True when the entry is left out of the count.
    """
    if name.startswith((".", "~$")):
        return True

    if name.casefold() in {"desktop.ini", "thumbs.db"}:
        return True

    return hidden


def _ignored(entry: os.DirEntry[str]) -> bool:
    """Tells whether an entry of a task folder is not an attachment.

    The name is read the same way an archive reads the name of a member, and
    the hidden attribute only a folder on disk carries is added here.

    Args:
        entry: the directory entry to check.

    Returns:
        True when the entry is left out of the count.
    """
    return _ignored_name(entry.name, _has_hidden_attribute(entry))


def list_attachments(folder: Path) -> list[str]:
    """Lists what a task folder carries besides its own .md.

    Everything directly inside the folder is one attachment, a subfolder
    included, whatever it holds: the folder is read one level deep and never
    walked into. A subfolder is named with a trailing `/` so it reads apart
    from a file of the same stem, and the names are sorted ignoring the case.
    The .md named after the task is the task itself rather than something
    attached to it, and hidden entries, the shell's own files and Office lock
    files are left out, the same way `list_subdirectories` leaves a hidden
    directory out of the tree. A folder that is missing or cannot be read
    carries nothing and never raises, like a directory that cannot be read
    anywhere else.

    `attachment_count` is the length of this list, so the two can never
    disagree about what counts.

    Args:
        folder: the task folder to read.

    Returns:
        The attachment names, subfolders with a trailing `/`, sorted
        case-insensitively, or nothing when the folder cannot be read.
    """
    title = standards.task_folder_title(folder.name)
    own_md = None if title is None else f"{title}.md"

    try:
        with os.scandir(folder) as entries:
            names = [
                entry.name + ("/" if entry.is_dir() else "")
                for entry in entries
                if entry.name != own_md and not _ignored(entry)
            ]
    except OSError:
        return []

    return sorted(names, key=str.casefold)


def attachment_count(folder: Path) -> int:
    """Counts what a task folder carries besides its own .md.

    It is the length of `list_attachments`, so the count on a row and the
    names the preview lists are read from one place and can never disagree.

    Args:
        folder: the task folder to read.

    Returns:
        How many attachments the folder carries.
    """
    return len(list_attachments(folder))


def _archive_task_member(
    archive_name: str, names: list[str]
) -> tuple[str, str | None]:
    """Finds the .md of a task inside its archive and the folder it stands in.

    The archive is written with the task folder as its root, so the .md sits at
    `<folder name>/<title>.md`, the name the file carries on disk. A zip that
    keeps its members flat holds it at `<title>.md` instead, and either layout
    is read with the zip name standing in for the folder name.

    Args:
        archive_name: the name of the archive, `.zip` included.
        names: the member names the archive carries.

    Returns:
        The root the task lives under, empty for the flat layout, and the
        member that holds its .md, or None when the archive holds none.
    """
    stem = archive_name.removesuffix(standards.ARCHIVE_SUFFIX)
    title = standards.task_folder_title(stem) or stem

    for root, member in (
        (stem, f"{stem}/{title}.md"),
        (stem, f"{stem}/{stem}.md"),
        ("", f"{stem}.md"),
        ("", f"{title}.md"),
    ):
        if member in names:
            return root, member

    return "", None


def _archive_attachments(
    names: list[str], root: str, task_member: str | None
) -> list[str]:
    """Lists what a task archive carries besides its own .md.

    Only the direct children of the task root count, and a folder counts once
    whatever it holds: the first path segment of a member says which entry it
    belongs to, so a folder is read from its files even when the archive holds
    no entry for the folder itself. The task .md is the task rather than an
    attachment, and the names are filtered and named the way
    `list_attachments` does, subfolders with a trailing `/` and the list sorted
    ignoring the case.

    Args:
        names: the member names the archive carries.
        root: the folder the task lives under, empty for the flat layout.
        task_member: the member that holds the .md of the task, or None.

    Returns:
        The attachment names, subfolders with a trailing `/`, sorted
        case-insensitively.
    """
    prefix = f"{root}/" if root else ""
    found = set()

    for name in names:
        if name == task_member or not name.startswith(prefix):
            continue

        relative = name[len(prefix) :]

        relative = relative.removesuffix("/")

        if not relative:
            continue

        first, separator, _ = relative.partition("/")
        is_folder = bool(separator) or name.endswith("/")

        if _ignored_name(first):
            continue

        found.add(first + ("/" if is_folder else ""))

    return sorted(found, key=str.casefold)


def read_archived_task(zip_path: Path) -> tuple[str, list[str]]:
    """Reads the text and the attachments of a task out of its archive.

    The .md travels into the archive with the closed event written into it,
    and it is read from there rather than from a folder that no longer exists.
    Both layouts are accepted: the nested one the closing writes, with the task
    folder as the root of every member, and a flat one with the members at the
    top of the zip. Nothing is extracted to disk.

    An archive that cannot be read, does not hold the .md, or holds a member
    that cannot be read answers with no text rather than raising, the same way
    a task folder that cannot be read previews as empty. The attachments that
    can still be named are listed with the empty text, and a byte of the .md
    that is not valid utf-8 is replaced rather than failing the read.

    Args:
        zip_path: the archive of the closed task.

    Returns:
        The raw text of the .md and the names of the other attachments,
        subfolders with a trailing `/`, sorted case-insensitively.
    """
    try:
        with zipfile.ZipFile(zip_path) as archive:
            names = archive.namelist()
            root, member = _archive_task_member(zip_path.name, names)

            if member is None:
                return "", []

            try:
                text = archive.read(member).decode("utf-8-sig", errors="replace")
            except (OSError, RuntimeError, NotImplementedError, zipfile.BadZipFile):
                text = ""

            return text, _archive_attachments(names, root, member)
    except (OSError, zipfile.BadZipFile):
        return "", []


def _activity(file: Path, date: datetime.date) -> tuple[datetime.date, int, str]:
    """Reads the activity and the state of a task out of its .md.

    The date of the folder stands in for the last activity when the file is in
    the old format, when it carries no intervention, and when it cannot be read:
    a task is still a task when nothing can be read out of it, and one file that
    cannot be read never brings the listing down. An old file is not read as the
    new one, because the dated heading a conversion left behind is content of a
    file mktsk refuses to touch rather than a visit to the task. The state is
    `open` in those same cases, which is what a file with nothing in it is.

    Args:
        file: the .md of the task.
        date: the date in the name of the folder, as a last resort.

    Returns:
        The last activity of the task, how many interventions it carries, and
        the state its .md says it is in.
    """
    try:
        content = file.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return date, 0, "open"

    if parsing.is_legacy(content):
        return date, 0, "open"

    parsed = parsing.parse_task(content)
    task_state = state.current_state(content)

    if parsed.last_activity is None:
        return date, 0, task_state

    return parsed.last_activity, len(parsed.interventions), task_state


def _archive_activity(
    archive: Path, date: datetime.date, title: str
) -> tuple[datetime.date, int]:
    """Reads the activity of the .md an archive holds.

    The .md of a closed task travels into the archive carrying the closed
    event, so its interventions and its last activity are read from there.
    An archive that cannot be read, holds no .md, or holds one in the old
    format says nothing about its task, and never brings the listing down:
    the date in the name stands in, with no interventions, the same fallback
    a folder gets. The state is not read here: an archive is the task closed
    whatever the file inside it says.

    Args:
        archive: the task archive.
        date: the date in the name of the archive, as a last resort.
        title: the standardized title of the task.

    Returns:
        The last activity of the task and how many interventions it carries.
    """
    root = archive.name.removesuffix(standards.ARCHIVE_SUFFIX)

    try:
        with zipfile.ZipFile(archive) as handle:
            content = handle.read(f"{root}/{title}.md").decode("utf-8")
    except (OSError, KeyError, UnicodeDecodeError, zipfile.BadZipFile):
        return date, 0

    if parsing.is_legacy(content):
        return date, 0

    parsed = parsing.parse_task(content)

    if parsed.last_activity is None:
        return date, 0

    return parsed.last_activity, len(parsed.interventions)


def _tasks_in(directory: Path) -> list[TaskEntry] | None:
    """Collects the task folders and archives of a directory, by last activity.

    A task folder is listed only when it holds the .md file that goes with it,
    so a folder left without one is never offered to open. An archive is
    listed with the state `closed`, read as the folder would be apart from
    its state, so the two sort into one list by the work they carry. A
    directory that cannot be read holds no task that is known, and says so
    rather than raising, which is what tells a directory that is empty from
    one that cannot be read.

    Args:
        directory: the directory to look in.

    Returns:
        One entry per task folder or archive, by last activity, newest first
        and alphabetical for tasks of the same last activity, or None when the
        directory cannot be read.
    """
    try:
        on_disk = list(directory.iterdir())
    except OSError:
        return None

    entries = []

    for entry in on_disk:
        if entry.is_dir():
            parts = standards.split_date_and_title(entry.name)
            if parts is None:
                continue

            date, title = parts
            file = entry / f"{title}.md"
            if file.is_file():
                last_activity, interventions, task_state = _activity(file, date)
                entries.append(
                    TaskEntry(
                        date,
                        title,
                        file,
                        last_activity,
                        interventions,
                        task_state,
                        attachment_count(entry),
                    )
                )
        elif standards.is_task_archive(entry.name):
            parts = standards.split_date_and_title(
                entry.name.removesuffix(standards.ARCHIVE_SUFFIX)
            )
            # is_task_archive already read the name as a task folder
            assert parts is not None

            date, title = parts
            last_activity, interventions = _archive_activity(entry, date, title)
            entries.append(
                TaskEntry(date, title, entry, last_activity, interventions, "closed")
            )

    return sorted(
        entries,
        key=lambda entry: (-entry.last_activity.toordinal(), entry.title),
    )


def _subdirectories(location: Path) -> list[os.DirEntry[str]]:
    """Lists the immediate subdirectories that are not task folders.

    The entries are read one level deep, so a subdirectory of a subdirectory is
    never a category. The hidden ones are left out, so a listing does not walk
    into `.git` and friends. A directory that cannot be read holds no
    subdirectories, and is left out rather than raising, which is what
    `_tasks_in` does with the same problem.

    Args:
        location: the directory to look in.

    Returns:
        The entries of the subdirectories, in alphabetical order, or nothing
        when the directory cannot be read.
    """
    try:
        with os.scandir(location) as entries:
            found = [
                entry
                for entry in entries
                if entry.is_dir()
                and not entry.name.startswith(".")
                and not standards.is_task_folder(entry.name)
            ]
    except OSError:
        return []

    return sorted(found, key=lambda entry: entry.name.lower())


def list_subdirectories(location: Path) -> list[Path]:
    """Lists the immediate subdirectories that are not task folders.

    Hidden directories are left out, so a listing does not walk into `.git` and
    friends. The list stays one level deep, so a subdirectory of a
    subdirectory is never a category. A directory that cannot be read holds no
    subdirectories, and is left out rather than raising, which is what
    `_tasks_in` does with the same problem.

    Args:
        location: the directory to look in.

    Returns:
        The subdirectories, in alphabetical order, or nothing when the
        directory cannot be read.
    """
    return [Path(entry.path) for entry in _subdirectories(location)]


def _is_category(entry: os.DirEntry[str]) -> bool:
    """Tells whether a subdirectory can stand as a category of its own.

    A folder whose name starts with `_` is a working folder rather than a
    category, and one Windows marks hidden or as a system file is left out the
    same way the attachments of a task leave those out. A name starting with
    `.` never reaches here: the subdirectories are read without those.

    Args:
        entry: the directory entry to check.

    Returns:
        True when the folder can stand as a category of its own.
    """
    if entry.name.startswith("_"):
        return False

    return not _has_hidden_attribute(entry)


def _stands_alone(entry: os.DirEntry[str], entries: list[TaskEntry]) -> bool:
    """Tells whether a category holds no task that stands.

    A folder that holds nothing stands on its own, and so does one that holds
    only archives: its tasks are closed, so what is left of them is the
    archive, and the folder is a category all the same. A task folder whose
    .md says the task is closed is a task that still stands on disk, so it
    keeps the folder with it and the folder does not stand alone.

    A working folder, and one Windows marks hidden or as a system file, never
    stands on its own: it is no category of its own.

    Args:
        entry: the directory entry of the category.
        entries: the tasks the category holds.

    Returns:
        True when the category stands as a divider of its own.
    """
    if not _is_category(entry):
        return False

    return all(standards.is_task_archive(task.file.name) for task in entries)


def find_task_groups(location: Path) -> list[TaskGroup]:
    """Finds the tasks in a directory and in its immediate subdirectories.

    Every subdirectory that is not a task folder becomes a category named after
    it, so tasks kept apart in a subdirectory are still told apart in the list.
    A subdirectory without tasks is a category all the same and comes with no
    task, so it can still be told apart from a folder that is not a category
    at all. A subdirectory that holds nothing but closed tasks is a category as
    well, and stands as a divider of its own: its tasks are gone into their
    archives, so what is left of them is the folder. The search stops one level
    down, so a task inside a subdirectory of a subdirectory is not found.

    Args:
        location: the directory to look in.

    Returns:
        The tasks of `location` first, with a category of None, then the tasks
        of each subdirectory in alphabetical order. A category without tasks
        comes with no entry, a subdirectory that cannot be read is left out,
        and each group says whether its category stands as a divider of its own.
    """
    if not location.is_dir():
        return []

    groups: list[TaskGroup] = []

    root_entries = _tasks_in(location)
    if root_entries:
        groups.append(TaskGroup(None, root_entries))

    for entry in _subdirectories(location):
        category = Path(entry.path)
        entries = _tasks_in(category)
        if entries is None:
            # a folder that cannot be read is not an empty category: it may
            # well hold tasks that are only out of reach
            continue

        if entries or _is_category(entry):
            groups.append(TaskGroup(category, entries, _stands_alone(entry, entries)))

    return groups


def _folded(text: str) -> str:
    """Folds the case and the accents of a string for a comparison.

    Args:
        text: the string to fold.

    Returns:
        The string with its accents removed and its letters lowercased.
    """
    return standards.without_accents(text).casefold()


class ContentHit(NamedTuple):
    """A task found by searching its content.

    Attributes:
        date: the date in the name of the folder or archive.
        title: the standardized title of the task.
        category: the category path or None for the base directory.
        task_path: the path to the task file or archive.
        excerpt: a short excerpt around the match.
        spans: the spans of the matched text inside `excerpt`, as
            `(start, end)` character pairs, computed with the same match rule
            the search uses.
        section_date: the date of the section the match stands in, or None
            when the text carries no dated section before it.
    """

    date: datetime.date
    title: str
    category: Path | None
    task_path: Path
    excerpt: str
    spans: list[tuple[int, int]]
    section_date: datetime.date | None


def _read_task_content_for_search(entry: TaskEntry) -> str:
    """Reads the text of a task for content search."""
    if standards.is_task_archive(entry.file.name):
        try:
            with zipfile.ZipFile(entry.file) as archive:
                names = archive.namelist()
                _root, member = _archive_task_member(entry.file.name, names)
                if member is None:
                    return ""
                try:
                    return archive.read(member).decode("utf-8", errors="replace")
                except (OSError, RuntimeError, NotImplementedError, zipfile.BadZipFile):
                    return ""
        except (OSError, zipfile.BadZipFile):
            return ""
    else:
        try:
            return entry.file.read_text(encoding="utf-8", errors="replace")
        except (OSError, UnicodeDecodeError):
            return ""


def _word_spans(text: str) -> list[tuple[str, int, int]]:
    """Returns each non-whitespace run of `text` with its character span."""
    return [(match.group(), match.start(), match.end()) for match in re.finditer(r"\S+", text)]


def _make_excerpt(
    text: str, query_words_folded: list[str], context_words: int
) -> tuple[str, list[tuple[int, int]], int]:
    """Builds an excerpt around the first word containing any query word.

    Returns the excerpt, the spans of the matched words inside it as
    `(start, end)` character pairs, and the index of the first matched word.
    """
    words = _word_spans(text)
    if not words:
        return "", [], -1

    folded_words = [_folded(word) for word, _start, _end in words]
    first_index = -1
    for i, folded_word in enumerate(folded_words):
        for query_word in query_words_folded:
            if query_word and query_word in folded_word:
                first_index = i
                break
        if first_index != -1:
            break

    if first_index == -1:
        return "", [], -1

    start = max(0, first_index - context_words)
    end = min(len(words), first_index + context_words + 1)

    parts: list[str] = []
    pos = 0
    spans: list[tuple[int, int]] = []
    if start > 0:
        parts.append("…")
        pos += 1
    for index in range(start, end):
        word, _word_start, _word_end = words[index]
        if index > start:
            parts.append(" ")
            pos += 1
        folded = folded_words[index]
        is_match = any(
            query_word and query_word in folded for query_word in query_words_folded
        )
        parts.append(word)
        if is_match:
            spans.append((pos, pos + len(word)))
        pos += len(word)
    if end < len(words):
        parts.append("…")
        pos += 1

    return "".join(parts), spans, first_index


def _line_of(text: str, offset: int) -> int:
    """Returns the line number, counting from 1, that holds `offset`."""
    return text.count("\n", 0, offset) + 1


def _section_date_at(text: str, line: int) -> datetime.date | None:
    """Returns the date of the section that holds `line`, or None.

    The section is the last dated level-1 heading at or before `line`.
    """
    parsed = parsing.parse_task(text)
    date: datetime.date | None = None
    for intervention in parsed.interventions:
        if intervention.line <= line:
            date = intervention.date
        else:
            break
    return date


def search_groups_contents(
    groups: list[TaskGroup], query: str, *, context_words: int = 6
) -> list[ContentHit]:
    """Searches the full text of every task in the given groups, open and closed.

    Args:
        groups: the task groups to search, as returned by `find_task_groups`.
        query: the words to look for in the text of every task.
        context_words: how many words before and after the first match the
            excerpt keeps.

    Returns:
        One hit per task whose text holds every word of the query, in the
        order the groups and their entries come in.
    """
    query_words = query.split()
    query_words_folded = [_folded(word) for word in query_words]

    if not query_words_folded or not all(query_words_folded):
        return []

    hits: list[ContentHit] = []

    for group in groups:
        for entry in group.entries:
            text = _read_task_content_for_search(entry)
            if not text:
                continue

            folded_text = _folded(text)
            if not all(word in folded_text for word in query_words_folded):
                continue

            excerpt, spans, first_index = _make_excerpt(
                text, query_words_folded, context_words
            )
            # the search only reaches the excerpt when a word matched, so
            # `first_index` always points at a matched word here
            first_match_offset = _word_spans(text)[first_index][1]
            section_date = _section_date_at(text, _line_of(text, first_match_offset))
            hits.append(
                ContentHit(
                    date=entry.date,
                    title=entry.title,
                    category=group.category,
                    task_path=entry.file,
                    excerpt=excerpt,
                    spans=spans,
                    section_date=section_date,
                )
            )

    return hits


def search_task_contents(
    base: Path, query: str, *, context_words: int = 6
) -> list[ContentHit]:
    """Searches the full text of every task, open and closed."""
    query_words = query.split()
    query_words_folded = [_folded(word) for word in query_words]

    if not query_words_folded or not all(query_words_folded):
        return []

    try:
        groups = find_task_groups(base)
    except (OSError, ValueError, AttributeError):
        return []

    return search_groups_contents(groups, query, context_words=context_words)


def search_tasks(entries: list[TaskEntry], query: str) -> list[TaskEntry]:
    """Filters the entries whose title holds every word of a query.

    The words are matched against the same text the Task column shows, so a
    search reaches a task the way a reader of the table spells it. Case and
    accents are folded on both sides, so `SOCIETY` finds `F Society` and
    `björk` finds `Bjork Naive`. The query is split on whitespace and a task
    matches when every word is a substring of its title, in any order, so
    `everbind society` and `society everbind` both reach `F Society Everbind`.
    An empty or whitespace-only query matches nothing, the input order is
    kept, and closed entries are matched the same way as open ones, exactly as
    the table lists them.

    Args:
        entries: the tasks to filter, in the order they are listed.
        query: the words to look for in the titles.

    Returns:
        The entries whose title holds every word of the query, or an empty
        list when the query carries no word or no title holds them all.
    """
    words = [_folded(word) for word in query.split()]

    if not words:
        return []

    found = []
    for entry in entries:
        title = _folded(helpers.readable_title(entry.title))
        if all(word in title for word in words):
            found.append(entry)

    return found
