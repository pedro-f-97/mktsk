## GUI

- Entry point `mktsk-gui`; PySide6 comes in the optional `gui` extra; tests in
  `tests/test_gui_*.py`, one file per subject, with pytest-qt
- No Qt imports in the CLI or the business logic
- No Qt GUI objects at module level or in caches, so none outlives the `QApplication`
- A QProxyStyle must wrap a style of its own (QStyleFactory.create), never widget.style() or QApplication.style()
- One module per responsibility, and a widget never takes over from its neighbour: the
  window imports the widgets it is built from, and a widget only reports what it was
  asked for, so new code goes in the module that matches what it does. No module of
  the package takes the name of one in `mktsk/`, which is why the widget that lists
  tasks is `tasklist.py` and not `listing.py`
- Two panes in a `QSplitter`: a `QTreeWidget` on the left holding the current directory
  and its immediate subdirectories, so it shows where new tasks are created; a
  `QTabWidget` on the right holding one `QListWidget` per task category
- The left pane is a unit of its own, top to bottom: the `Directory` header, the path
  label, then the tree and, below it, the search panel. The header is a standalone
  `QHeaderView` above the path, so it
  keeps the native header look rather than a hand-painted row, and the tree's own header
  is hidden. It shares the tree's single section, so it carries the same `Directory`
  title and stays in step with `set_header_label`
- The path sits directly under the header, full width of the pane, elided in the middle
  to the room it has, and indented by the same padding the header gives its title, so the
  path and the title line up as one column
- The path label uses the `Base` background, like the tree, so the two share one fill
- The `Directory` header carries its title and, once a reminder scheduler is attached,
  the bell at its right end; no other buttons sit in it. The base folder, walking to the
  parent directory and creating a category are in the `Directory` submenu of the
  Settings menu (see Window frame and title bar). The bell shares the header, so the
  tree's minimum width is the label plus the room that button needs, and the label never
  runs under it
- The base folder lives in the config file the CLI also reads, never in `QSettings`, so
  a folder chosen in the GUI is the folder the CLI works in and the other way around
- Before the window opens, the first-run flow settles that folder through
  `ensure_base_folder`: a folder that is configured and still there opens the window at
  once; one that was never configured asks `mktsk is not configured yet. Start setup?`
  and goes to the setup on `Yes`; one that is gone names the path and offers `Retry`,
  `Choose another folder` and `Cancel`. A cancelled setup after a missing folder asks
  about the missing folder again, because the saved one is still gone, and only a
  configured-and-usable folder opens the window; anything else exits with code 1
- The setup dialog is plain Qt widgets: a `Base folder` line edit with `Browse...` (the
  native dialog, opened at the text it already holds), `Category 1 (optional)` and
  `Category 2 (optional)`, and `OK` and `Cancel`. `OK` calls `run_setup`, the same
  routine the CLI uses, so the folders are created and the config is written only after
  everything validates; a `ValueError` or `OSError` shows its message in a small label,
  keeps the dialog open and leaves the saved config untouched. Cancelling writes nothing
- The header title starts at the left padding the path is indented by, and the tree drops
  the title when the header is too narrow to hold it before the bell, restoring it as
  soon as there is room again, so the bell never sits over it
- A vertical splitter inside the left pane holds the Directory block (header, path row,
  and tree) in one container and the Search panel in the other, with stretch factors 3
  and 2 keeping the initial split and window-resize behaviour 3:2; `setChildrenCollapsible`
  is false, each child has a sane minimum height so neither can be dragged to nothing,
  and the search panel keeps at least its header and the field. Its split is saved
  with the other splitters, under `window/directory_splitter`. Under the tree the left
  pane holds a `Search` panel: its own header titled `Search`, a line edit with the
  `Search tasks` placeholder (changes to `Type and press Enter to search content` when
  Content is ON) and a clear button, and a results list below. The header is a standalone
  `QHeaderView` over the results' model, the way the `Directory` header sits over the
  tree's, with the other three sections hidden; both headers take the height of the tab
  bar, so they read as one set. A checkable icon toggle button labelled
  `Search in content` sits in the header row, right-aligned like the Directory
  header bell. Its icon is a small document with text lines drawn in code in
  `gui/icons.py`, reusing the helper, size and stroke of the other header icons.
  Default OFF; the checked state reuses the pressed look of the header bell.
  Toggling it clears the results list. The panel sits inside the pane and it
  collapses with the pane
- In Content mode the results list shows an empty-state message, painted on the
  viewport and never an item: `Press Enter to search content` when nothing has
  been searched yet or the text changed since the last Enter, `No results` after
  an Enter with zero hits, and no message when there are hits. Switching the
  toggle off clears the message and the live title search behaves exactly as
  today.
- The results hold the tasks the listings hold, closed ones included, and the query runs
  again over them on every reload, so a task created or closed since is reached the way
  the table now lists it; the result that was highlighted is highlighted again when it
  still matches. The query comes from `search_tasks` in title mode, so it matches the text the `Task`
  column shows, and an empty or whitespace-only query shows no results and no hint
- A result row carries the date in the `Date` column format, the title as the `Task`
  column spells it, and the category in the palette's `PlaceholderText`, so it is dimmed
  with no colour written down; the full path is its tooltip
- Only a click on a result or an activation on it (double click or `Enter` on a
  highlighted row) reaches the table, through `select_task`, so typing and a refill of
  the results never move the selection; `Return` in the field activates the first
  result, and `Esc` in the field clears it, which empties the results with it. Selecting
  a result never picks a category, so the destination a new task lands in stays where it
  was
- OFF: exactly the previous behaviour (live title search as you type). Column order: Date, Title, Category. The Excerpt column is hidden.
- ON: typing does NOT search. The search runs only when the user presses Enter in the field. Show a wait cursor while it runs. The results list shows columns: Date, Title, Excerpt, Category (category last, after the excerpt). The Excerpt column title appears only in ON mode. The Title and Excerpt columns are resizable by dragging their header edges; the other columns keep their current behaviour. Content search scans every task of every category under the base directory, open and closed (reading closed tasks from their `.zip` files without extracting), matches case- and accent-insensitively with all words in any order anywhere in the file text, returns one hit per task with an excerpt of up to `SEARCH_CONTEXT_WORDS` (12) words before and after the first match using the original text and ellipsis at cut ends. The excerpt wraps to at most `SEARCH_EXCERPT_LINES` (3) lines, elided with an ellipsis after the third; the matched term is drawn bold in the `accent` token and the rest in the `text` token. When the match stands in a dated section, the section date (`dd/mm/yyyy`) is shown first in the mono font and the `text_muted` token, followed by a separator. Only the task's `.md` is searched; attachments are not. A corrupt or unreadable `.zip`/`.md` is skipped silently.
- Toggling the toggle clears the results list. Toggling back to OFF re-runs the live title search for the current text. Esc still clears the field.
- Empty field means no results, in both modes. Choosing a result behaves exactly as today.
- The right pane is a side rail beside the creation bar and the tabs: the rail is the
  first column, spans the full height of the pane and is exactly as wide as the `Refresh`
  button it carries at its top, with no padding beyond it, so the button no longer sits
  in the tab bar corner, which now carries the state filter. The rail takes one common
  background from the window palette (`Base`), matching the adjacent panels, so the
  `Refresh` button and the pane toggle read as a single strip, with centred controls and a gap between the rail and the panel to its right, and follow light or dark
  mode with no colour written down. The splitter handle beside the rail is a thin (2 px)
  transparent line, so it adds no visible gap next to the rail. The creation bar carries
  the same common palette background with inner padding, so the title field sits inside
  it with margin around. The title field has no frame and no fill of its own: only a
  1 px `hairline` runs under it, and the caret and the selection keep their native focus
  look. The title field, the hint and `Create` sit above the task table,
  in the pane and not across the window, to the right of the rail. The field takes the
  rest of the row and `Create` is a wide icon button inside the field, flush to its right
  edge, making the whole right end of the field an easy click target; `Enter` in the field
  also creates. A small gap sits between the bar and the panel below it.
- Below `Refresh` the rail carries the pane toggle, a flat `QToolButton` that fills the
  rest of the rail and is not in the tab order. It is transparent and paints no fill of
  its own, so only its stroke and chevron show over the rail. Clicking it while the pane
  is visible
  remembers the width the pane had and collapses it through the same splitter sizes a
  drag of the handle would set (`setSizes([0, total])`); clicking it while the pane is
  collapsed restores that remembered width, or the split the splitter opened with when
  the collapse came from a drag. Its tooltip is `Hide panel` while the pane is visible
  and `Show panel` while it is collapsed, and follows a drag through the splitter's
  `splitterMoved`
- The bar paints a single continuous vertical stroke spanning its height, with an
  integrated chevron in its exact centre pointing to the side the next click opens
  the pane, like a stylized bracket or splitter handle.
- The Directory header shares its top edge with the creation bar; the tab bar and the task
  table sit below the bar. Each pane keeps the window margin (`_MARGIN`) on its outer edge,
  so the two are separated by the splitter handle alone rather than by stacked margins
- The tree lists folders only, one level deep, and never task folders or hidden
  directories (`list_subdirectories`); double-clicking a subdirectory navigates to it
  and the root does nothing
- A directory that cannot be read holds nothing and is left out rather than raising, so
  `_tasks_in` and `list_subdirectories` both return nothing for one and `find_task_groups`
  lists the categories it can read; this is why `refresh` in the GUI needs no `try` around
  `_reload_tree`, and it is also why a locked directory disappears instead of complaining
- The `Directory` header carries no button of its own beyond the bell: creating a
  category is `New category...` in the `Directory` submenu of the Settings menu, and the
  tree places the bell from the right end of the header by arithmetic against the header
  size, because `QHeaderView.sectionViewportGeometry` is missing from the PySide6 stubs
- The bell is squared off to the header height, so it does not overflow the row, and
  carries an icon and a tooltip like every other button in the window
- A new category is left selected, so it becomes the creation target at once; a category
  that is already there is not an error, it is just selected
- A subdirectory selected in the tree is where a new task is created
  (`creation_directory`), so a task lands in a category without entering it; the root,
  or nothing selected, makes the current directory the target; selecting does not
  navigate and does not change the active tab
- The tree selection survives a refresh, so a second task lands in the same category; a
  selected category that is no longer there is dropped and the current directory takes
  over
- Lookup for a title runs in the target directory, not in the current one, so the same
  title in another directory is still a different task
- A hint beside the title field reads `New tasks in <category>`, shown only when the
  target is not the current directory; it sits beside the title field, in the same font
  and only the colour tells it apart, so it adds no height, and the full path is its
  tooltip
- The label carries a small flat `x` button at its right, shown exactly while
  the label is and hidden with it: clicking it clears the tree selection through
  the same path a selection change takes, so the line and the `x` go with it and
  the next task is created in the base folder. The `x` is two crossing strokes
  drawn like the other icons, in the colour the Directory header bell carries,
  smaller than its icon, out of the tab order and top-aligned in the row, so
  the bar keeps its height and its line with the Directory header
- Clicking a category heading in `Active` picks that folder as the destination just as
  clicking it in the tree does, so the label names it and the next task lands there; the
  heading drops the selected task first, through the same path `Esc` takes. A task row
  never changes the destination, and a `Closed` heading stands for no folder a task could
  land in, so clicking one does nothing. The heading of the current destination carries a
  small dot at its right end, drawn by the delegate in the colour the Directory header
  bell carries, which follows the tree however the selection moves and goes with it; a
  category with no heading to carry it, because its task still stands on disk though it is
  closed, shows no marker
- Clicking the heading of the base folder clears the destination, like the `x` on the
  label: the tree selection drops, the line, the `x` and the marker go with it, and the
  next task lands in the base folder
- The task list comes from `find_task_groups` and holds exactly two tabs: `Active`
  first, listing every task that is not closed under a heading per group, and `Closed`
  last, listing the closed tasks under a heading per group, appearing only when there
  is at least one; per-category tabs no longer exist
- Every group header shows the number of tasks of that group in the current tab,
  painted at paint time in the `text_muted` token, in the same font as the title, to
  the right of the title and before the hairline; empty groups show `0`. The text
  stored on the group item is left as written (it is the destination key for new
  tasks), and the count is kept in an item data role, so it is recounted on refresh,
  tab switch, sort and task creation, closing or reopening
- Every group row reserves a cell at its left for a collapse chevron, painted in the
  `text_muted` token at the small icon size: it points right when the group is
  collapsed and down when expanded. The glyph sits in a 12 px box centred within 0.5 px
  on both axes, with at least 1 px of its ink free on every side, so the 2.0 stroke is
  never cut. The cell around it is a square the height of the row minus a 2 px margin
  at its top and its bottom (21 px in a 25 px row), so the hover box stays fully inside
  the row, and the glyph is centred in it. Every title starts after that cell plus the
  `_GROUP_TITLE_GAP` that separates it from its count and its hairline, whether the
  group is collapsed or expanded, so the chevron never touches the title and the
  titles stay aligned. The chevron itself is painted
  only for groups that hold at least one task in the current tab; empty groups show no
  chevron and cannot collapse, though they keep the reserved cell. While the pointer is
  over the chevron cell of a group
  that has one, the cell paints the same hover panel as the icon buttons of the window,
  from the style's own primitive with no colour written down, and the pointer takes the
  hand cursor of the other inline buttons; the rest of the row and an empty group's
  cell are not marked, and the mark goes when the pointer leaves the viewport or the
  row is rebuilt. A click on the chevron cell, which is the whole hover box, toggles the
  group and does nothing else;
  a click anywhere else on the row chooses the destination exactly as today. Group rows
  stay non-selectable.
- Collapsing hides the group's task rows and expanding shows them again; the header
  count keeps showing the number of tasks of the group in the tab. Sorting, refresh,
  tab switch and task creation, closing or reopening keep the collapsed state. The
  state is shared by the Active and Closed tabs and is kept per group, keyed by the
  group's absolute destination path.
- Anything that selects or reveals a task (a search result, creating a task, moving a
  task by drop, resuming a task, restoring the selection on refresh) expands the
  task's group first; expanding this way is persisted too.
- The collapsed groups are persisted in the GUI settings as the list of their
  destination paths, under `groups/collapsed`. At start-up the state is applied;
  entries whose group no longer exists are ignored. Nothing else in the settings is
  touched.
- A category without tasks stands as a heading of its own in `Active`, with no task
  under it: it gets nothing in `Closed`. A category that holds nothing but closed
  tasks stands as a heading of its own as well, empty in `Active`, for the same
  reason: its tasks are gone into their archives, so what is left of them is the
  folder. Clicking it picks it as the destination and a task can be dropped on it, so
  a category can be filled without entering it. It goes last among the headings, in
  alphabetical order with the other empty ones, whether the tab is ordered by a
  column or not, because it carries no task to order by
- The active tab survives a refresh or a new task; when its category is gone, `Active`
  takes over again
- Within a category, by last activity, newest first, alphabetical for tasks of the same
  last activity. The date column shows the date of the folder and the last activity column
  says how long ago the last intervention was, so the date on a row and the order of the
  rows can disagree
- Clicking a column heading orders the rows of that tab by it, ascending on the first
  click and descending on the next; clicking another heading starts ascending on that one,
  and no click ever returns to the default order by itself; the clip heading carries no name
  and orders nothing when clicked. Each tab keeps the column and
  the direction it was last sorted by while it is open, and a refresh re-applies it. The
  tasks of a category reorder among themselves, and the categories of the `Active` and
  `Closed` tabs then reorder with them, by the first task under each heading, so the
  category holding the first record leads and two categories whose first tasks tie keep the
  order they had; a heading always stays above its own tasks. Ties keep the default order, the date is
  read from the folder name with a name that is not a task folder last, the task ignores
  case, the state follows the order of the domain, the interventions are counted as a
  number, and the last activity is read as the date it carries. Dragging a separator still
  resizes, and the native indicator marks the heading that is in force
- A task folder with no `.md` is not listed; a task two levels down is not found
- A task row is six columns, `Date`, `Task`, a clip column with no heading, `State`,
  `Interventions` and `Last activity`. The date is `dd/mm/yyyy`, read from the folder name
  or, for a closed task, the archive name; the task is `readable_title`, with the full path
  as tooltip; the clip column is blank until the folder carries an attachment, and then
  shows a paperclip and the number of them side by side; the state is
  `entry.state`, spelled as the file spells it; the interventions are the count from the
  `.md`, `0` when there are none; the activity is `_relative_age`, which says `today`,
  `yesterday` or `N days ago`, and reads a date that has not come yet as `today`
- The date and the task come from the `TaskEntry` the row carries, the same entry the
  attachments, the state, the count and the age come from, so the delegate reads the folder
  name without another import; `_date_cell` reads the date out of the name with
  `standards`, falling back to the raw prefix when the name is not a task folder
- `TaskPanel` is what a tab holds: `_ColumnHeader` over `TaskListing`. The header paints
  no vertical separators and no border: each section keeps its text, alignment, filter
  button and sort indicator and paints only a 1 px `hairline` under itself. The header is the
  only source of column geometry: the delegate reads each column's position and size from it
  (`sectionPosition` and `sectionSize`), so a heading never sits over a value of another
  column and dragging a separator moves the cells with it. Every named column is measured
  from the bold application font, the state column at least as wide as its widest state,
  the clip column from the paperclip and the two digits it
  may hold at once, and the date column from a date; the clip column is held at that fixed
  width and cannot be dragged; the task starts as the rest of the room a row has and is then
  widened to fit the longest visible description, up to `_TASK_MAX_WIDTH`, never below that
  start and never once a separator has been dragged by hand, so a long description reads in
  full until the cap and elides past it
- The width of every item is the header's `length()`, so a header wider than the viewport
  makes the list scroll horizontally, and the horizontal scrollbar's `valueChanged` moves
  the header's offset with it; `sectionResized` lays the cells out again and repaints the
  viewport, and a row without a count is a heading painted across the whole item width
- The state, the count and the age reach the delegate in the item roles `_STATE_ROLE`,
  `_COUNT_ROLE` and `_AGE_ROLE`, and the clip column reads its number from that same entry
  rather than a role of its own, so painting reads no file and holds no date of its own.
  The window takes one day per reload and hands it to every row, so a refresh that runs as
  the date turns does not date half of the tasks to yesterday
- A row without those roles is a heading, which has no activity of its own and is painted
  where it stands, across the row
- A task row empties `option.text` in `initStyleOption`, not in `paint`, because the base
  class refills it from the display role on every paint; the style then draws only the row
  background, and the six cells are the whole text of the row, each inside its own column.
  The date is the first text after the room the indicator rail reserves on every row, so
  the date never moves when a row is selected; the bar of the selected row is indented
  past the rail rather than the cells being pushed right, and every row keeps the height
  the bar needs, or the list would shift as the selection moves. The date section is held
  at least as wide as the bar, so a separator cannot drag it under the bar and over the
  start of the task
- The selection of a task row is the delegate's own, painted over the one the style
  paints, so it looks the same under every style: a faint tint of the palette covers the
  whole selected area, the task row and the band it opens, so the two read as one and the
  band reads apart from the plain background, and a rail of the full `Highlight` sits at
  its left edge, wide enough to read and rounded at both ends. Both colours come from the
  palette group the state belongs to, the tint blending `Base` a little towards
  `Highlight`, so a light or dark mode and a new accent follow with no colour written
  down. The pen of a cell stays paired with the background it is drawn on: a selected row
  takes the `HighlightedText` or the `Text` of its group, whichever holds better against
  that same tint, and an unselected row reads `Text` of the group, which is what keeps
  tasks and folders apart as they were. Two lines of the same colour and thickness run
  along the top and the bottom edge of the selected row, from its left edge a short arm
  of the rail's thickness plus `_ROW_LINE_REACH`, so tuning how far they reach is one
  edit and the arm stays inside the first cell. The top line starts at the rail's first
  pixel row and the bottom line ends at its last, whatever the row height or the band the
  action bar opens, so the rail and the two lines read as a bracket around the whole
  row. They are filled on integer rectangles with no antialiasing, and only a selected
  task row gets them: an unselected row and a category separator are left as they were
- The task list is flat: task rows paint no background of their own, so no row is
  striped, and no hairline runs between task rows. The palette's `Base` shows through
  every row, and hover and the shared selection look stay on top. A category row paints
  no background band either. Its title is painted in the mono font, uppercase through
  `QFont.setCapitalization(AllUppercase)` at paint time, at normal weight and in the
  `text` token, with `GROUP_TITLE_LETTER_SPACING` as absolute letter spacing; the text
  stored on the item is left as written, because clicking the row still selects its
  category through the stored category role. The group's task count in the current tab
  is painted at paint time in the `text_muted` token, in the same font as the title,
  to the right of the title and before the hairline; empty groups show `0`. The count
  is kept in an item data role, never in the stored text. A 1 px `hairline` runs from
  the end of the count to the right edge of the row, stopping before the destination
  dot when that dot is shown. The dot, the row height, the non-selectable behaviour
  and the drop tint are
  unchanged. A separator is painted as an enabled row, so its text
  keeps the `Text` of a task row rather than the grey a non-selectable row would be drawn
  in; the enabled state alone does not carry a style that reads the disabled group the view
  hands a non-selectable row, so the separator's palette is pointed at the group a task row
  uses before the style paints it
- Selecting a task shows an action bar over that row, aligned to the left, with the
  `Open`, `Resume` and `Rename` buttons, the change-state one and `Close`; it moves with
  the selection and disappears with it
- `Return` or the keypad `Enter` in the task table resumes the selected task, the same
  request as its `+` button, and does nothing without a selection
- `Ctrl+W` in the task table closes the selected task into its archive, the same request
  as its archive button, and does nothing on a closed task
- The state filter is a funnel button in the top-right corner of the tab bar
  (`setCornerWidget`), so it takes no room of its own. Its menu offers `All states`,
  `open`, `in-progress` and `waiting`; a state hides the task rows of every other state in
  every tab but `Closed`, a heading left without a visible task hides with them, and a
  selected task that hides is deselected. The button shows as checked, and its tooltip
  names the state, while a state is filtered. The filter survives a refresh and a sort,
  and is not kept between sessions
- `Ctrl+N` (`QKeySequence.StandardKey.New`) puts the focus in the title field and `Ctrl+F`
  (`StandardKey.Find`) in the search field, with its text selected, from anywhere in the
  window
- `Esc` in the task table deselects the current task, so the bar goes with the
  selection, and clears the destination through the same handler the label's `x` calls
- `TaskListing.select_task(path)` selects the row whose entry carries `path` and scrolls it
  into view, answering `True`; a path no row of this listing or of another tab holds answers
  `False`, with the selection and the current tab left as they were. A row in another tab is
  reached by switching to that tab first, so the action bar and the preview follow the task
  as they would after a click. It never changes the destination: no category is picked and
  none is cleared, so a new task lands where it would have landed without it
- Below the task table a read-only preview of the selected task shares the pane through
  a vertical `QSplitter`, the table over the preview and the two resizable between
  them, the table keeping the larger share. On the left the raw text of the `.md`,
  shown as it stands with no Markdown rendering and read again on every selection, so a
  reload re-renders the task that is still selected, or hides the preview when it is
  gone; on the right the names of the other attachments the folder carries
  (`list_attachments`), subfolders with a trailing `/` and the list hidden when there
  are none, so the text takes the full width. The preview follows the selection through
  the same path the action bar takes, so no selection, a heading selected or `Esc`
  hides it and the table keeps the full height; a `.md` that cannot be read previews as
  empty and never raises. A closed task shows the same preview read from inside its
  archive (`read_archived_task`), with nothing extracted: the `.md` it holds on the left
  and the other entries it carries on the right, folders with a trailing `/`. The
  attachment list allows single-click selection, double-click activation, and `Enter` to
  open the selected attachment. Files open with the operating system's default
  application; folders open in the native file manager. An entry of a closed task opens
  the archive itself through `helpers.open_file`, with the list carrying the tooltip
  `Double-click opens the archive (.zip)`, so no member is extracted and no temporary
  file is made. If the selected file or folder no longer exists on disk, a warning is
  shown and the attachment list is refreshed to reflect the actual filesystem state. The
  attachment list stripes its rows through `setAlternatingRowColors`, so the colour
  comes from the palette and a light or dark mode follows with nothing written down
- Each panel of the preview opens with a title at its top, inside it: `Details` over
  the raw text and `Attachments` over the list. A closed task reads `Details (archived)`
  instead, and selecting an open task brings `Details` back. Both are standalone
  `QHeaderView`s carrying their title the way the `Directory` and `Search` headers do,
  so they take the tab bar height and the palette with nothing written down, and neither
  takes a click, a sort or the focus. The titles show and hide with the preview itself,
  so they appear only while a task is selected, and the `Attachments` title hides with
  its panel when the task carries none, leaving `Details` the full width
- The buttons carry an icon and a tooltip, never a text label; the icons are a folder for
  `Open`, a plus for `Resume`, a pencil for `Rename`, a ring with a dot for the state and
  an archive box for `Close`, all drawn with `QPainter` in `gui/icons.py`, so no image
  file has to be collected for a frozen build. `Refresh` is drawn the same way, and
  `_icon_button` also gives each icon a faded copy for the disabled
  state and the tooltip as its accessible name
- The window icon is drawn by `mktsk/gui/app_icon.py`, in code over the same 100-unit
  grid, with thicker strokes at small sizes so it stays legible, and centered on the
  grid by a translation. The main window sets it as its own icon.
  `assets/app.ico` and `assets/app.png` are generated by hand with
  `python tools/make_icon.py`, only when the drawing changes, and committed; the
  runtime icon never reads those files
- The taskbar shows the app by the identity `mktsk/gui/app_icon.py` sets: on Windows,
  when it runs from Python, it sets the `AppUserModelID` to `mktsk.app`, so the taskbar
  shows the app icon and its windows group together; the frozen executable keeps the
  identity Windows derives from the exe, and the pinned shortcut groups with the window.
  On Linux the desktop file name is set to `mktsk`, which only matters when a
  `mktsk.desktop` file is installed
- The bar only ever sits on a task row; a heading is not selectable, and `TaskListing`
  checks the item holds a `TaskEntry` before showing or placing the bar. A row in the
  `Closed` tab gets a bar with only the reopen button, and room for it, because reopening
  is the one action that reaches an archive; `set_reopening` takes the other four buttons
  out until the folder stands again, and gives the resume button the reopen icon and
  tooltip while it stands for one, putting them back afterwards
- The buttons pack to the bar's left edge, a stretch at the bar's end keeping the
  surplus away from them, so the reopen button of a closed row starts where the first
  button of the bar starts on a selected active row rather than centered in it
- The date cell is drawn after the room the bar reserves on every row, so the date never
  moves when a row is selected; only the selected row hands the style a rect narrowed from
  the left, so the space for the buttons appears when the row is clicked and is given back
  when the selection goes. Every row keeps the height the bar needs, or the list would shift
  as the selection moves. The date section is held at least as wide as the bar, so a
  separator cannot drag it under the bar and over the start of the task
- `Open` replaces the double click on a task; `Open` reveals the task folder in the file
  manager and touches nothing, `Resume` opens the `.md`, `Rename` does not open it, it
  just refreshes the list
- The change-state button carries a menu of `_OFFERED_STATES`, the states of
  `parsing.STATES` without `closed`, which only arrives by closing the task; the list of
  the three is never written down a second time. Picking one emits `state_requested` with
  the entry and the state, the window calls `set_state` on the `.md` of that task and
  refreshes the list, and a failure is shown in a `QMessageBox` like every other action,
  never left to crash the window. Nothing is opened, and with no selection nothing
  changes. The menu opens from `clicked` rather than from the press, because a menu that
  opens while the button is down makes the click wait for it to close
- `Resume` is the only browse action that appends a date, and it appends it to the task
  it was asked for, not to one looked up in the current directory. On a row that holds an
  archive the window reopens it instead, through `reopen_task`, and refreshes the listing
  as well, because the row carries the count and the age that the new intervention has
  changed
- `Close` emits `close_requested` with the entry, and the window calls `close_task` on
  the folder the entry points at, showing a failure in a `QMessageBox.critical` like every
  other action and refreshing the list on success, so the task moves to the `Closed` tab.
  Nothing is opened either way, and with no selection nothing changes
- A task is dragged onto a category to move it there. The drag carries the folder of the
  task in a mime type of its own, `application/x-mktsk-task`, so a drag from elsewhere is
  never taken for one of ours, and it carries no picture of its own
- Only a task that stands as a folder is dragged. A heading is not a task, and a closed
  task stands as an archive, which is not a folder to move, so its row carries no
  `ItemIsDragEnabled` and a drag started on it carries nothing
- A press on a row that carries no drag moves nothing: the mouse moving with the button
  down leaves the selection and the action bar that belongs to it where the press put
  them, so a closed task keeps the bar it was given
- A category is the target of a drop in two ways: the heading of the category in `Active`,
  and any task row under it, which stands for the category it is in. `Active` holds no
  per-category tabs, so a task row there stands for the category of its group. The base
  folder is a category of its own, with a heading in `Active` like any other. A category
  without tasks has no task row under its heading, so the heading alone is the target
- The empty area below the rows and the category the task already stands in are not
  targets, and a drop there is refused, so the cursor says the task cannot go there. The
  drag is taken in wherever it enters, because a drag starts over the task it carries
  and the category of that task is not a target
- The heading of the category a drop would land in is marked while the drag is over it,
  tinted towards the `Highlight` of the palette, and the mark goes when the drag leaves
  or the task is dropped. A tab of a category holds no heading, so there is nothing to
  mark in it
- The listing reports the move with `move_requested`, carrying the folder and the
  category, and the window calls `move_task` on them, refreshes the list and keeps the
  task selected in the category it now stands in. A failure is shown in a
  `QMessageBox.critical` like every other action, and the list is left as it was. The
  destination a new task lands in is not touched by a move
- Files and folders dragged in from the file manager land in the folder of the selected
  task. The window takes the drag in only when it carries files of this machine
  (`hasUrls` and a local file for each) and an open task is selected; anything else is
  left to the widget it belongs to
- A closed task stands as an archive, whose folder is gone, so it takes nothing: the
  drag is refused with a closed task selected, and so is one with no task selected at
  all, or with the window showing no task
- The files land in the task that was already selected, and the selection does not move:
  a drop never changes it. The task is read again afterwards, so the row counts the
  attachment the drop brought and the panel lists it
- The tree and the search list take no drop of their own, so a file dropped on them
  reaches the window. The tree folders and the category headings are not targets: the
  destination is always the folder of the selected task
- The files that were not moved are named in a `QMessageBox.warning`, at most ten of
  them, each with the reason it was left out, and the rest are counted in a line of
  their own
- `QSettings` keeps only the visual state: the base folder is in the shared config file,
  and the window, the panel sizes and the collapsed groups are the only things saved
  between sessions. On `closeEvent` the window writes `saveGeometry()` under
  `window/geometry`, `saveState()` of each `QSplitter` of the window under
  `window/main_splitter` (the two panes), `window/directory_splitter` (Directory over
  Search), `window/table_splitter` (table over preview) and `window/preview_splitter`
  (Details beside Attachments), and the collapsed groups as their destination paths
  under `groups/collapsed`. They are read back once the widgets exist, and a value that
  is missing or does not read back is ignored, so the window opens with the defaults it
  always had. The saved sizes never override the rules of the content: a preview split
  saved with both panels in view still hides Attachments when the task has none,
  leaving Details the full width, and a Directory pane collapsed through the rail comes
  back collapsed, with the rail reading `Show panel` and its chevron pointing right
- Show `TaskError` in a `QMessageBox`; if opening the file fails, warn but never delete
  what was created; the warning carries the error as it is, `helpers.open_file` already
  words it, so the path is never hidden behind a duplicated prefix
- Keep the window open and clear the title field after creating

## Theme

- `mktsk/gui/theme.py` holds the theme setting and both app palettes: `ThemeMode` with the stable values `system`, `light` and `dark`, `parse_theme_mode`, which reads any missing or invalid value as `system`, `Scheme` with `LIGHT` and `DARK`, and `apply_theme_mode`
- `Tokens` is a frozen dataclass holding `bg`, `panel`, `selection`, `hairline`, `text`, `text_secondary`, `text_muted`, `accent` and the four state colours, each a hex string; `Tokens.color` returns its `QColor`. The `hairline` token paints the column-header line, the group underline and the title-field underline; group titles read `text`. Both are read at paint time, so a theme change recolours them without rebuilding a list
- `_TOKENS` is the single colour table at the top of `theme.py`, one row for the light mint palette and one for the dark moss one, which is provisional until judged on screen. Editing a colour is editing that table, never a widget
- `state_in_progress` is the accent and `state_closed` is the muted text in both schemes
- `tokens_for(scheme)` reads a row and `current_tokens()` returns the tokens of the scheme applied last, light before anything is applied
- `build_palette(tokens)` maps `Window` and `Base` to `bg`; `AlternateBase`, `Button` and `ToolTipBase` to `panel`; `WindowText`, `Text`, `ButtonText`, `BrightText` and `ToolTipText` to `text`; `PlaceholderText` to `text_muted`; `Highlight` to `selection`; `HighlightedText` to `text`; and `Link`, `LinkVisited` and `Accent` to `accent`. `Light`, `Dark` and `Shadow` come from `bg` as `lighter(110)`, `darker(120)` and black
- `Mid` and `Midlight` are the hover and pressed fills of the drawn buttons in `icons.py`; `Midlight` maps to `selection` and `Mid` to `hairline`, so hover stays the softer of the two in both schemes
- The disabled group takes `text_muted` for `WindowText`, `Text`, `ButtonText` and `HighlightedText`, and `selection` for `Highlight`, so the drawn icons still have a meaningful enabled and disabled colour
- `resolve_scheme(mode, os_scheme)` is pure: `light` and `dark` give their own scheme, `system` gives the OS scheme, and an unknown OS scheme falls back to the lightness of the default palette's `Window` colour
- `apply_theme_mode` first calls `setColorScheme` so native chrome follows, then resolves the scheme from `styleHints().colorScheme()` in system mode, then installs the tokens and `build_palette` with `app.setPalette`
- Qt 6.12 keeps a custom palette after `setColorScheme` and a custom palette decouples the app from the OS scheme, so system mode also connects `styleHints().colorSchemeChanged` once; its handler re-resolves and re-installs the palette only while the stored mode is `system`, and `light` and `dark` ignore the OS
- Some platforms report no scheme but still hand the app a palette of their own. System mode keeps that palette as the OS look, recognisable because it is neither an app palette nor the style's standard palette; otherwise it installs the resolved app palette
- No colour literal lives outside `theme.py`; every icon colour comes from a palette token, and the close button's hover colour is the `danger` token
- Icons are drawn on one 18 unit grid with one 2.0 stroke, and their colour comes from a palette token read at paint time. The single exception is the clip icon in the task row: it is rendered at `_ROW_ICON_SIZE` (16 px) on the same grid with the same 2.0 stroke because 16 px fits the row line height, so it is the one size that breaks the uniform 18 px grid rule.
- The mode is stored with the other GUI settings in `QSettings`, under `theme/mode`. The default is `system`, so an empty settings file keeps the OS-following look
- The window reads the stored mode and applies it once in its constructor, before it is shown
- Picking `System`, `Light` or `Dark` in the settings dropdown applies the mode at once, saves it and checks that action
- Everything painted from the palette follows the new scheme without a restart, including the task list delegates, the directory tree and the drawn icons, which rebuild from the new palette through their `PaletteChange` handling and keep the icon size each button was given. The dimmed category cells of the search results and the dimmed reminder rows re-apply their `PlaceholderText` brush on the same event, without rebuilding either list

## Fonts

- The Commit Mono font is bundled with the application: `mktsk/gui/fonts/CommitMono-400-Regular.otf` under the SIL Open Font License 1.1, copied to `mktsk/gui/fonts/OFL-CommitMono.txt`. The IBM Plex Mono SemiBold face is bundled as `mktsk/gui/fonts/IBMPlexMono-SemiBold.ttf` under the SIL Open Font License 1.1, copied to `mktsk/gui/fonts/OFL-IBMPlexMono.txt`. `load_fonts()` in `theme.py` registers both once with `QFontDatabase.addApplicationFont` before any widget is built and returns the Commit Mono family name; if a file is missing or fails to load it returns the system fixed-pitch family and never raises.
- `mono_font(app_font)` builds a `QFont` in the Commit Mono family at `MONO_SIZE_FACTOR` (0.9) times the application font's point size, in normal weight.
- `TEXT_SIZE_DELTA_PT` (1.0 pt) is the one place to tune the size of the task title. `text_font(app_font)` adds it to the application font's point size; a category heading is sized against the application font with `GROUP_TITLE_SIZE_DELTA_PT` (1.5 pt), so group titles are a bit bigger than task titles. The application font and the metadata fonts are unchanged by either delta.
- `GROUP_TITLE_WEIGHT` (`QFont.Weight.DemiBold`) is the one place to tune the weight of a group title. The bundled IBM Plex Mono SemiBold face resolves to this weight without synthesis, so no bold is synthesised by Qt.
- The Date, Interventions and Last activity columns, and the state text, are painted with `mono_font(...)`. The task title and the column headers stay in the application font, the title at `TEXT_SIZE_DELTA_PT` above it. A category heading is painted in the IBM Plex Mono family too, at `TEXT_SIZE_DELTA_PT` above the mono size, uppercase, at `GROUP_TITLE_WEIGHT`, with `GROUP_TITLE_LETTER_SPACING` (1.4 px) as absolute letter spacing. Row heights come from the task text font, with the same padding as before.
- The state text is painted as `[open]`, `[in-progress]`, `[waiting]` or `[closed]`, in the colour of the matching token from `current_tokens()` (`state_open`, `state_in_progress`, `state_waiting`, `state_closed`), read at paint time so a theme change recolours live. The State column is wide enough for `[in-progress]` in the mono font.
- No colour literal lives outside `theme.py`; every icon colour comes from a palette token, and the close button's hover colour is the `danger` token.

## System tray, close-to-tray and single instance

- When the platform offers a system tray, the window icon is also shown in the
  tray with a tooltip of `mktsk` and a menu holding exactly `Open` and `Quit`.
  Clicking or double-clicking the tray icon, or choosing `Open`, shows and
  raises the window. `Quit` is a real quit: it saves the layout and exits the
  application.
- Closing the window with the `X` hides it to the tray instead of quitting,
  saving the geometry and splitter states under the same `QSettings` keys as a
  real quit. When the session is being saved, or a real quit has been requested,
  the close is accepted and the application exits. When no tray is available the
  `X` closes the application exactly as before, with no change in behaviour.
- `mktsk` runs as a single instance: a `QLockFile` named `mktsk.lock` is taken
  beside the shared config file before the window opens. When another instance
  already holds it, a message tells the user to look for the mktsk icon in the
  system tray and the GUI exits with code 0 without opening a window. The lock
  stays alive for the whole run and is released on a real quit. The guard
  applies to the GUI only, never to the CLI, and regardless of tray availability.

## Window frame and title bar

- The window has no native frame: `MainWindow` sets `FramelessWindowHint` on Windows and Linux alike, with no macOS support and no per-platform branch
- The central widget is a container whose `QVBoxLayout` holds the title bar above the splitter: `TitleBar` (`mktsk/gui/titlebar.py`) first, then the `QSplitter` of the two panes, with no margins or spacing between them
- `TitleBar` has a fixed height, the `TITLEBAR_HEIGHT` constant (32 pixels), not the platform title-bar height
- A settings button with a three-bar icon sits at the far left of the bar. It is styled like the window buttons (flat `_FlatIconButton`, full bar height, palette-coloured hover fill) and opens a dropdown menu. The menu holds a `Directory` submenu first, with `Base folder...`, `Up one level` and `New category...` in that order: `Base folder...` opens the native dialog (`choose_directory`), saves the folder it picks to the shared config file and navigates there; `Up one level` walks to the parent directory (`go_up`), enabled whenever the current directory has a parent, a state refreshed whenever the Settings menu or the submenu is about to show; `New category...` asks for a name and creates the category in the current directory (`new_category`), leaving it selected. After the submenu the menu holds `Keyboard shortcuts...`, which opens the existing `ShortcutsDialog` with the window's `ShortcutRegistry`; changes are applied only on confirmation. It also holds a `Theme` submenu with `System`, `Light` and `Dark`, the current mode checked.
- The window icon, a 16×16 pixmap of the app icon, is centered over the full width of the bar, vertically centered in it. It is placed by the bar's `resizeEvent` rather than by the layout, because equal stretches on either side would center it in the room left between the settings button and the window buttons, which is not the middle of the window when the two ends differ in width; the window title is not shown in the bar.
- An expandable stretch pushes the three buttons to the right: minimize, maximize/restore and close. The buttons span the full bar height and are flush with the window's top and right edges, so the extreme top-right corner of the monitor (window maximized) is still over a button.
- The buttons are flat: on hover and while pressed the fill covers the whole button, with no rounding, no inset and no gap between neighbours.
- The buttons reuse the drawn icons of `mktsk/gui/icons.py` (`_draw_minimize`, `_draw_maximize`, `_draw_restore`, `_draw_window_close`) and are painted by `_FlatIconButton`, so their colours come from the palette and follow light and dark mode; no colour is written down
- The close button turns the `danger` token on hover, so it follows light and dark mode; its idle colour stays the palette's `ButtonText`
- Minimize calls `showMinimized`; maximize toggles between `showMaximized` and `showNormal`, and the button's icon and tooltip switch to match (`Restore` when maximized), re-synced on every window state change
- Close calls `window.close()`, so close-to-tray still applies: with a tray the window hides to the tray and only a real quit exits
- A click on the last pixel column of the title bar band, and the close button's hover highlight on it, are forwarded to the close button, since Qt otherwise delivers both to the window itself
- Dragging the bar with the left button held calls `startSystemMove` on the window handle once, on the first move after the press — not on the press itself, so a double click still works; releasing the button cancels a pending drag
- A double click on the bar with the left button toggles maximized and normal
- The eight edge and corner grips live in `mktsk/gui/resize_grips.py`: `GRIP_THICKNESS` is 5 and `GRIP_CORNER` is 10, each grip is an invisible widget showing the resize cursor of its edge, and a left-button press starts a system resize at once with `startSystemResize`
- `ResizeGrips` places one grip on each of the four edges and four corners of the container, repositions them on resize and hides them all while the window is maximized; the right edge starts below the title bar and the top-right corner gives way to the window buttons, so the close button keeps the right edge
- Move and resize are delegated to the operating system, so behaviour is the same on Windows and Linux; there is no macOS support
- On Windows the main window gets the native thick-frame, caption, minimize and maximize styles once, after its first show, through `mktsk/gui/windows_snap.py`, which is what enables Aero Snap on the frameless window; `nativeEvent` answers `WM_NCCALCSIZE` there, including the size correction while maximized, so the native frame stays invisible
- Once, after the first show and only on Windows, the window also asks the Desktop Window Manager for rounded corners (`DwmSetWindowAttribute`) and the native drop shadow (`DwmExtendFrameIntoClientArea`); other platforms are unchanged
- The helpers in `mktsk/gui/windows_snap.py` are inert on Linux, so behaviour there is unchanged

### Known limitations

- No Windows 11 snap layouts when hovering the maximize button
- No system menu: not from a right click on the bar, not from a click on the icon, not from Alt+Space
- No minimize or restore animation
- On Linux, move and resize rely on the compositor

## Reminders and notifications

- `TrayController.notify(title, message)` shows a notification through
  `QSystemTrayIcon.showMessage` with the information icon and a 10 second timeout.
- `ReminderScheduler` (a `QObject`) polls the reminders store every 30 seconds:
  `start()` activates the timer and `stop()` deactivates it.
- At startup, only when a tray controller exists, the scheduler is created, `check()`
  runs once right after the window is shown, and then `start()` is called. Without a tray
  no scheduler is created and the reminders file is never touched, so reminders stay
  pending.
- `check(now=None)` (default `datetime.now()`) pops the due reminders (`due <= now`,
  `due == now` counts as due) and fires them through `tray.notify("mktsk", ...)`. The
  body is `"<title>: <message>"`, or just `"<title>"` when the message is empty. The first
  notification is immediate; the following ones are staggered 1500 ms apart with
  `QTimer.singleShot`. `changed` is emitted only when at least one reminder was fired.
- `add` and `remove` persist through the reminders core and emit `changed`;
  `reminders()` returns all reminders and `for_task(task)` returns those of one task.
- Fired reminders are deleted from the file before being returned, so each fires at most
  once.
- The bar of a selected open task carries one more icon button after the change-state one,
  `Reminders`, drawn as a bell with a dropdown arrow like the change-state button. `Close`
  stands last, after it. It stands only while the window carries a reminder scheduler, so a
  run without a tray offers none, and it goes with the rest of the bar on a closed task.
- `Reminders` opens a menu holding `Add reminder...` and `Reminders...`, in that order.
  `Add reminder...` opens `AddReminderDialog`: a `QDateTimeEdit` with a calendar popup that
  starts at the next whole hour, a message field with the `Message (optional)` placeholder,
  and `OK` and `Cancel`. `OK` stands enabled only while the chosen minute is in the future,
  and accepting calls `scheduler.add` with the folder name of the task, its readable title
  and the stripped message.
- `Reminders` opens `RemindersDialog`, titled `Reminders - <readable title>` and modal,
  holding the reminders of that task and a `Close` button.
- `RemindersList` is the widget both show: a `When` column (`DD/MM/YYYY HH:MM`), a
  `Message` column that falls back to the title of the reminder when the message is empty,
  a `Task` column only when no task is given, and a last narrow column with a `×` whose
  tooltip is `Delete`. Rows are sorted by due. A click on the `×` removes that reminder at
  once through `scheduler.remove`; a click on any other cell does nothing. The list follows
  `scheduler.changed`, and an empty list is simply empty.
- The `Directory` header carries a `Reminders` bell button at its right end, drawn with
  the same bell and sized like the header icons, with the tooltip `Reminders`. It stays
  hidden until a reminder scheduler is attached (`attach_reminder_scheduler`), so a run
  without a tray offers no bell. The bell is checkable.
- Clicking the bell swaps the left panel between the Directory tree and a reminders panel.
  The header stays in place: only its title changes. Checked shows the reminders panel and
  sets the header title to `Reminders`; the bell stays visible. Unchecked shows the tree
  and restores the title to `Directory`. The tree is only hidden, never destroyed, so its
  selection and the destination a new task lands in are untouched by the toggle. The search
  panel below stays visible in both modes. The app always starts in Directory mode and the
  mode is not saved in `QSettings`; collapsing and restoring the left panel through the rail
  keeps the current mode.
- The reminders panel holds an unfiltered `RemindersList` (all reminders, with the `Task`
  column and the `Message` column stretching). It refreshes on `scheduler.changed` and
  every time the panel is shown.
- A click on a reminder cell other than `×` selects its task in the right panel through the
  same path a search result uses: it switches to the tab that holds the task, selects the
  row and scrolls it into view, without changing the new-task destination. It works for
  open tasks and for archived ones (switching to the `Closed` tab). The task is resolved
  from the reminder's folder name: the folder name for a task that stands, the zip stem for
  an archived one, the first match when several share a name, and `None` when there is none.
- A reminder whose task can no longer be reached is shown dimmed (the palette's
  `PlaceholderText` colour, the same one the search `Category` column uses) and does not
  select anything when clicked. Without a resolver nothing is dimmed and every row selects.