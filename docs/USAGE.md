# mktsk user guide

The full reference for the CLI and the desktop app. The [README](../README.md) has the
overview.

## Usage

Run:

```bash
mktsk It's Alive!
```

Creates:

```text
260923 - ItsAlive/
└── ItsAlive.md
```

The Markdown file contains:

```markdown
# 23/09/2026

Your notes go here.

[mktsk:2026-09-23T00:00]: # "open"
```

A new task is `open`, and the event that says so sits under two blank lines, so a note
typed on the first one never runs into it.

The task folder is created in the base folder: the one saved in the shared config file, or
the folder given with `--folder`. The first time it runs from a terminal, `mktsk` asks for
that folder and up to two categories, and saves the choice in
`%APPDATA%\mktsk\config.json` on Windows and
`$XDG_CONFIG_HOME/mktsk/config.json` (or `~/.config/mktsk/config.json`) on Linux.
A folder saved by an older GUI is picked up once, so there is nothing to set up again; the
GUI itself writes the same file, so a folder chosen there is the one the CLI uses. Without a
terminal the command does not prompt: it prints one line to stderr and exits with code 3.

The Markdown file is then automatically opened with the system's default application.

Titles that normalize to an empty name, or to a Windows reserved name (`CON`, `PRN`, `AUX`,
`NUL`, `COM1-9`, `LPT1-9`), are rejected with an error.

## Returning to a task

The title is looked up before anything is created, on **any** date. Running the same
command again days later picks up the task you already have:

```bash
mktsk It's Alive!
```

```text
Opened: 260923 - ItsAlive (added # 30/09/2026) (state: in-progress)
```

No new folder is created. A first level heading with today's date is appended as a new
section to the existing Markdown file, so each day you work on a task keeps
its own notes, and coming back on a new day moves the task to `in-progress`:

```markdown
# 23/09/2026

Your notes go here.

# 30/09/2026



[mktsk:2026-09-30T00:00]: # "in-progress"
```

Running it twice on the same day does not add a second heading for that date and never
changes the state. Your text is never rewritten; only trailing whitespace is dropped.

The search stays in the base folder, so with this layout:

```text
tasks/
├── 260923 - ItsAlive/
├── Veritas/
│   └── 260925 - FSociety/
└── SteelMountain/
    └── 260924 - Everbind/
```

`mktsk It's Alive!` picks up `260923 - ItsAlive` in the base folder, while `mktsk F Society`
creates `tasks/260930 - FSociety`, because the Veritas one lives in another directory. To
resume a task, run the command in a folder that holds it with `--folder`, or move the task
to the base folder.

## Renaming a task

Pass `--rename` with the name of the task folder and the title you want instead:

```bash
mktsk --rename "260923 - ItsAlive" "It's Still Alive"
```

```text
Renamed: 260923 - ItsStillAlive
```

The date stays, so the task keeps its place in the history. Only the names move, the
file inside the folder and the folder itself: the file is never read and never written,
because the title of a task is not inside it. The file is not opened either, because
renaming is not working on the task.

Reminders of the task follow it to the new name.

The folder is named rather than looked up by title, so the task you name is the task you
rename. A name that is not a task folder is refused, as is a new title that is empty, a
Windows reserved name, or one another task already has.

A task title belongs to one task in a directory, so two tasks with the same title should not
be sitting in the same category, and renaming is refused rather than allowed to make it so.
The same title in a different category is a different task, and that is fine.

## Listing tasks

Pass `--list` to see what is there, without opening anything:

```bash
mktsk --list
```

```text
tasks/
  18/09/2026  Its Alive  (in-progress, 2 interventions, last activity 30/09/2026)
  23/09/2026  F Society  (open, 1 intervention, last activity 23/09/2026)
Able/
  19/09/2026  Foo  (open, 1 intervention, last activity 19/09/2026)
Veritas/
  25/09/2026  F Society Everbind  (open, 1 intervention, last activity 25/09/2026)
```

Each directory is a heading, the one you are in first, and the tasks under it read the
same way the GUI shows them: the date of the folder, two spaces, then the title read as
words (`FSocietyEverbind` shows as `F Society Everbind`). What the Markdown file knows
comes after it: the state the task is in, how many dated sections the file has, the one
the task was born with counted, and the date of the last of them.

Tasks come by last activity, so the one you worked on last is the first, whichever day it
was created, and coming back to a task moves it to the top. Tasks of the same last activity
are alphabetical, and the directories themselves are in alphabetical order.

Pass `--only` with a state to keep only the tasks in it:

```bash
mktsk --list --only waiting
```

It takes `open`, `in-progress`, `waiting` and `closed`, since it filters what the files
carry rather than what the command can set. A category left without a task prints no
heading at all, and any other word is an error. On its own, without `--list`, it is
refused before anything is listed.

Closed tasks are left out of the plain listing, so what it shows is what still stands
as folders; `mktsk --list --only closed` lists the archives instead.

A task folder without its Markdown file is left out, since there is nothing to open. A
Markdown file that cannot be read keeps its task in the list, and so does one with no
dated section, or one still in the old format: the date of the folder stands in as its
last activity, since there is nothing in the file to read it from, and the state of such
a task is `open`, which is what a file with nothing in it is.

## Setting the state of a task

Pass `--state` with the title of the task and the state to give it:

```bash
mktsk --state "It's Alive!" waiting
```

```text
260923 - ItsAlive: waiting
```

The accepted states are `open`, `in-progress` and `waiting`. `closed` is a state a file
can carry, but this command does not set it. The title is found the same way as for
`mktsk <title>`, on any date and in the base folder, and a title that is not a
task there is an error that creates nothing. The file is not opened either, because
changing the state is not working on the task.

The state lives in the Markdown file as a line at the end of it, after a blank line, so
Markdown keeps it out of your notes:

```markdown
[mktsk:2026-10-02T09:40]: # "waiting"
```

Every change appends one line, stamped with the local time of the moment, and the last
line in the file is the state the task is in now. A section written by a resume lands in
front of those lines rather than after them, so the events stay at the end of the file.

You rarely have to run this command, because mktsk records the obvious changes by itself:
a new task starts `open`, and coming back to it on a new day moves it to `in-progress`
when it was `open`, `waiting` or `closed`. Coming back on the same day never changes the
state, with one exception: a task that is `closed` leaves it for `in-progress` as soon as
its folder stands again, section or no section. A task already `in-progress` stays as it
is: only a new section, a new day of work, counts. The message of the command says what
was recorded, for example `(state: in-progress)`, or that the state was not recorded when
writing it failed; the task is opened either way.

## Closing a task

Pass `--close` with the title of the task:

```bash
mktsk --close "It's Alive!"
```

```text
Closed: 260923 - ItsAlive.zip
```

The folder is compressed into a zip beside where it stood, named after the folder, and
only then deleted. The zip is written under a temporary name, checked to hold every file
of the folder with the right size, and moved into place before the folder goes, so a
close that fails or is interrupted never loses the task: anything short of the archive
being verified leaves the folder exactly as it was. If the folder cannot be deleted once
the archive is in place, both are kept and the error says the task is archived anyway.

The Markdown file inside the zip carries the `closed` event; the one in the folder is
never touched. The title is found the same way as for `mktsk <title>`, and a title that is
not a task in the base folder is an error that creates nothing. Nothing is
opened, because closing is the end of the task.

A title is unique in a directory whether it stands as a folder or as an archive, so
`mktsk <title>` with its zip there reopens the task, and renaming follows the same rule:
the rename of an archived task is still refused.

## Reopening a task

Run mktsk with the title of a closed task, or pick `Resume` on its row in the `Closed` tab
of the GUI:

```bash
mktsk "It's Alive!"
```

```text
Reopened: 260923 - ItsAlive (added # 06/10/2026) (state: in-progress)
```

The archive is extracted into a temporary directory beside where it stood, every member
checked so no path can escape the folder, and the extraction is verified against the zip,
every file present at the right size, before it is renamed into place. The task is then
resumed as usual, with a new dated section and the `in-progress` event, and only then is
the zip deleted. A failure anywhere before that leaves the archive exactly as it was and
takes the half-extracted folder away; a failure deleting the zip keeps both and says so.
Nothing is ever lost.

A folder and its archive left standing together, by an old failure, do not fix themselves:
the folder is the task that stands, so reopening refuses with an error naming both and
leaves the zip where it is.

## Creating a category

Pass `--new-category` with a name, and the folder is made in the base folder:

```bash
mktsk --new-category "Produção"
```

```text
Created: /home/you/tasks/Producao
```

A category is a plain folder for keeping tasks apart, not a task, so its name is stripped
of accents (`Produção` becomes `Producao`) and of surrounding whitespace, and is otherwise
left as you typed it, spaces and punctuation included. A name that repeats an existing
category, in any case, is refused: creating an existing category is an error.

The name is refused when it is empty, starts with `.` or `_`, looks like a task folder
(`260918 - Foo`), or carries anything Windows refuses in a name. That last rule is checked on every platform,
not just Windows, so a category you create on Linux is still one you can open on Windows.
It covers a Windows reserved name (`con`, and also `con.txt`, because Windows reserves the
name before the extension), a path separator, a character from `<>:"/\|?*`, and a name
ending in a dot or a space, which Windows drops.

Then create tasks inside it by running `mktsk` from there, and `--list` will show them
under its own heading.

## Desktop GUI

Launch with:

```bash
mktsk-gui
```

Or as a module:

```bash
python -m mktsk
```

Opens a window where you can:

* pick a base folder with the native file dialog or navigate inside the window;
* see on the left the current folder and its subfolders;
* create a subfolder with the `+` at the right of the `Directory` heading. The name has no
  accents (`Produção` becomes `Producao`), and a folder that is already there is opened
  rather than refused. The new folder is left selected, so the task you type next lands
  inside it;
* create a task in a subfolder by selecting it on the left, without opening it. A quiet
  note beside the title field says which subfolder the task will land in, and stays on it
  until you select another one;
* see on the right every existing task, including the ones in subfolders. Each category
  gets its own tab, the current folder included, plus an `All` tab that lists everything
  still standing under a heading per category, and a `Closed` tab with the archives,
  which appears only when there is at least one. By last activity, so the task you worked
  on last comes first. Every second task row is subtly striped, restarting under each
  category heading, so the list is easier to follow. The title column widens to fit the
  longest one it shows. Click a column heading to sort by it, once for ascending and again
  for descending, so the categories move with their rows and each tab keeps its own column
  and direction;
* read each task as five columns under their headings: the date of the folder as
  `dd/mm/yyyy`, the title read as words, the state the task is in, the number of
  interventions, and how long ago the last of them was, as `today`, `yesterday` or
  `N days ago`. So `260923 - FSocietyEverbind` shows a date of `23/09/2026` and a task
  of `F Society Everbind`, and the date and the title sit in columns of their own;
* create a task with the same rules as the CLI, opening the resulting Markdown file with
  the default application;
* act on an existing task by selecting it, which brings a bar of buttons over its row.
  The room for the buttons appears only on the row you clicked:
  * `Open` reveals the task folder in the file manager, without touching the task;
  * `Resume` adds a section for today, wherever the task lives, and opens it. On a row in
    the `Closed` tab it reopens the task from its archive instead, and the list refreshes
    as well;
  * `Rename` asks for a new title and renames the folder and the file, keeping the date.
    The content is left exactly as it was, and a title another task already has is
    refused.
  * the state button carries a menu with `open`, `in-progress` and `waiting`: pick one and
    the state of the task changes where it lives, a line at the end of its Markdown file,
    and the list shows the new state at once. A file can carry `closed` too, but this
    menu does not set it.
  * `Close` compresses the folder into a zip beside where it
    stood, verified before the folder is deleted, and the task moves to the `Closed` tab.
    Nothing is opened, because the task is over.

  The buttons show an icon each, and the name of the action on hover. A task in the
  `Closed` tab offers a reopen button, with an icon and a hover text of its own, since
  reopening is the one action that reaches an archive.

* select a task to preview it under the list: the raw text of its Markdown file on the
  left, and the names of the other files and folders the task carries on the right,
  subfolders with a trailing `/`. The preview is read-only, hides again when nothing is
  selected (`Esc` drops it too), and its two halves can be resized between them.
  Attachments can be opened by double-clicking them or pressing `Enter`; files open
  with the default application, folders in the file manager. If an attachment no longer
  exists, a warning appears and the list refreshes.

* drop files and folders from the file manager on the window and they land in the folder
  of the task that is selected, so the attachments of a task are gathered where they
  belong. Nothing is overwritten: a file whose name the task folder already carries is
  left where it is and named in a warning, with the reason why.

Keyboard shortcuts: `Ctrl+N` jumps to the title of a new task, `Ctrl+F` to the search
field, `F5` refreshes the task list, and in the task list `Enter` resumes the selected
task, `Ctrl+W` closes it into its archive and `Esc` drops the selection.

The funnel at the right end of the tabs filters the tasks by state, in every tab but
`Closed`.

The GUI and the CLI share one config file, so a base folder chosen in either is the
folder both work in. The size and position of the window and the sizes of the panels
inside it are remembered between sessions.

