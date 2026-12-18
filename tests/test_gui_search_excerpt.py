"""Content search excerpts: segments, hit fields, and painted rows."""

import datetime

from PySide6.QtCore import QRect, QSettings, Qt
from PySide6.QtGui import QFontMetrics, QImage, QPainter, QPalette, QPicture
from PySide6.QtWidgets import (
    QApplication,
    QProxyStyle,
    QStyle,
    QStyleFactory,
    QStyleOptionViewItem,
)

from mktsk import listing
from mktsk.gui import MainWindow
from mktsk.gui.search import (
    _EXCERPT_COLUMN,
    _SECTION_DATE_ROLE,
    _SEGMENTS_ROLE,
    COLUMN_PADDING,
    SEARCH_CONTEXT_WORDS,
    SEARCH_EXCERPT_LINES,
    _excerpt_segments,
    _ExcerptDelegate,
)
from mktsk.gui.theme import Scheme, apply_theme_mode, current_tokens
from mktsk.listing import _make_excerpt, search_task_contents


def test_excerpt_segments_marks_matched_text():
    excerpt = "alpha beta gamma delta epsilon"
    spans = [(6, 10), (17, 22)]
    assert _excerpt_segments(excerpt, spans) == [
        ("alpha ", False),
        ("beta", True),
        (" gamma ", False),
        ("delta", True),
        (" epsilon", False),
    ]


def test_excerpt_segments_match_at_start_and_end():
    excerpt = "start middle end"
    spans = [(0, 5), (13, 16)]
    assert _excerpt_segments(excerpt, spans) == [
        ("start", True),
        (" middle ", False),
        ("end", True),
    ]


def test_excerpt_segments_several_matches_and_no_match():
    excerpt = "a b a b a"
    spans = [(0, 1), (4, 5), (8, 9)]
    assert _excerpt_segments(excerpt, spans) == [
        ("a", True),
        (" b ", False),
        ("a", True),
        (" b ", False),
        ("a", True),
    ]
    assert _excerpt_segments("nothing", []) == [("nothing", False)]


def test_hit_carries_spans_and_section_date(tmp_path):
    folder = tmp_path / "260918 - Alpha"
    folder.mkdir()
    md = folder / "Alpha.md"
    md.write_text("# 18/09/2026\n\nfindme here\n\n", encoding="utf-8")

    hits = search_task_contents(tmp_path, "findme")

    assert len(hits) == 1
    assert hits[0].spans
    assert "findme" == hits[0].excerpt[hits[0].spans[0][0]:hits[0].spans[0][1]]
    assert hits[0].section_date == datetime.date(2026, 9, 18)


def test_hit_section_date_none_without_dated_section(tmp_path):
    folder = tmp_path / "260918 - Alpha"
    folder.mkdir()
    md = folder / "Alpha.md"
    md.write_text("no dates here just words\n\n", encoding="utf-8")

    hits = search_task_contents(tmp_path, "words")

    assert len(hits) == 1
    assert hits[0].section_date is None


def test_hit_section_date_is_first_dated_section_before_match(tmp_path):
    folder = tmp_path / "260918 - Alpha"
    folder.mkdir()
    md = folder / "Alpha.md"
    md.write_text(
        "# 18/09/2026\n\nfirst section findme\n\n# 02/10/2026\n\nsecond section\n\n",
        encoding="utf-8",
    )

    hits = search_task_contents(tmp_path, "findme")

    assert len(hits) == 1
    assert hits[0].section_date == datetime.date(2026, 9, 18)


def test_spans_mark_original_case_and_accents(tmp_path):
    folder = tmp_path / "260918 - Alpha"
    folder.mkdir()
    md = folder / "Alpha.md"
    md.write_text("# 18/09/2026\n\nBjörk sings\n\n", encoding="utf-8")

    hits = search_task_contents(tmp_path, "bjork")

    assert len(hits) == 1
    assert hits[0].spans
    assert "Björk" == hits[0].excerpt[hits[0].spans[0][0]:hits[0].spans[0][1]]


def test_default_context_words_excerpt_unchanged(tmp_path):
    folder = tmp_path / "260918 - Alpha"
    folder.mkdir()
    md = folder / "Alpha.md"
    md.write_text(
        "# 18/09/2026\n\none two three four five six seven TARGET "
        "eight nine ten eleven twelve thirteen\n\n",
        encoding="utf-8",
    )

    hits = search_task_contents(tmp_path, "target")

    assert len(hits) == 1
    assert hits[0].excerpt.startswith("…")
    assert "TARGET" in hits[0].excerpt


def test_make_excerpt_empty_and_no_match():
    assert _make_excerpt("", ["a"], 6) == ("", [], -1)
    assert _make_excerpt("alpha beta gamma", ["zeta"], 6) == ("", [], -1)


def test_wrap_runs_with_no_runs_returns_empty(qapp):
    assert _ExcerptDelegate()._wrap_runs([], 100) == []


def _results(window):
    return [
        window.search_panel.search_results.topLevelItem(index)
        for index in range(window.search_panel.search_results.topLevelItemCount())
    ]


def test_content_search_passes_search_context_words(
    window, tmp_path, make_task, qtbot, monkeypatch
):
    file = make_task(tmp_path, "260918", "SocietyLaunch")
    file.write_text("# 18/09/2026\n\nfindsecret here\n\n", encoding="utf-8")
    window.navigate_to(tmp_path)
    window.search_panel.search_content_checkbox.setChecked(True)

    seen = []
    original = listing.search_groups_contents

    def capture(groups, query, *, context_words=6):
        seen.append(context_words)
        return original(groups, query, context_words=context_words)

    monkeypatch.setattr(listing, "search_groups_contents", capture)
    qtbot.keyClicks(window.search_panel.search_input, "findsecret")
    window.search_panel.search_input.setFocus()
    qtbot.keyClick(window.search_panel.search_input, Qt.Key.Key_Return)

    assert seen == [SEARCH_CONTEXT_WORDS]


def test_excerpt_row_height_grows_and_caps(window, tmp_path, make_task, qtbot):
    file = make_task(tmp_path, "260918", "SocietyLaunch")
    file.write_text(
        "# 18/09/2026\n\n" + "word " * 30 + "\n\n", encoding="utf-8"
    )
    window.navigate_to(tmp_path)
    window.search_panel.search_content_checkbox.setChecked(True)
    qtbot.keyClicks(window.search_panel.search_input, "word")
    window.search_panel.search_input.setFocus()
    qtbot.keyClick(window.search_panel.search_input, Qt.Key.Key_Return)

    rows = _results(window)
    assert len(rows) == 1
    results = window.search_panel.search_results
    row = rows[0]
    line = QFontMetrics(QApplication.font()).height()

    results.setColumnWidth(2, 500)
    results.doItemsLayout()
    wide = results.visualItemRect(row).height()

    results.setColumnWidth(2, 40)
    results.doItemsLayout()
    narrow = results.visualItemRect(row).height()

    assert wide <= SEARCH_EXCERPT_LINES * line + 2 * COLUMN_PADDING
    assert narrow == SEARCH_EXCERPT_LINES * line + 2 * COLUMN_PADDING
    assert narrow > wide


def _paint_excerpt_row(results, item, scheme):
    apply_theme_mode(QApplication.instance(), scheme)
    index = results.model().index(0, _EXCERPT_COLUMN)
    rect = results.visualItemRect(item)
    image = QImage(rect.size(), QImage.Format.Format_RGB32)
    image.fill(results.viewport().palette().color(QPalette.ColorRole.Base))
    option = QStyleOptionViewItem()
    results.itemDelegate().initStyleOption(option, index)
    option.rect = QRect(0, 0, rect.width(), rect.height())
    option.state = QStyle.StateFlag.State_Active
    option.palette = results.viewport().palette()
    option.widget = results
    painter = QPainter(image)
    results.itemDelegate().paint(painter, option, index)
    painter.end()
    return image


class _RecordingStyle(QProxyStyle):
    """Records the text and state of every item-view paint the style gets."""

    def __init__(self):
        super().__init__(QStyleFactory.create("Fusion"))
        self.calls: list[tuple[str, QStyle.StateFlag]] = []

    def drawControl(self, element, option, painter, widget=None):
        if element == QStyle.ControlElement.CE_ItemViewItem:
            self.calls.append((option.text, option.state))
        super().drawControl(element, option, painter, widget)


def _paint_result_cell(results, item, column, state):
    index = results.model().index(0, column)
    rect = results.visualItemRect(item)
    option = QStyleOptionViewItem()
    results.itemDelegate().initStyleOption(option, index)
    option.rect = QRect(0, 0, rect.width(), rect.height())
    option.state = state
    option.palette = results.viewport().palette()
    option.widget = results
    picture = QPicture()
    painter = QPainter(picture)
    results.itemDelegate().paint(painter, option, index)
    painter.end()


def test_painted_colours_follow_scheme(window, tmp_path, make_task, qtbot):
    file = make_task(tmp_path, "260918", "SocietyLaunch")
    file.write_text("findsecret here\n\n", encoding="utf-8")
    window.navigate_to(tmp_path)
    window.search_panel.search_content_checkbox.setChecked(True)
    qtbot.keyClicks(window.search_panel.search_input, "findsecret")
    window.search_panel.search_input.setFocus()
    qtbot.keyClick(window.search_panel.search_input, Qt.Key.Key_Return)

    results = window.search_panel.search_results
    row = _results(window)[0]
    results.setColumnWidth(2, 300)
    results.doItemsLayout()

    image = _paint_excerpt_row(results, row, Scheme.LIGHT)
    tokens = current_tokens()
    accent = tokens.color("accent").rgb()
    text = tokens.color("text").rgb()
    found_accent = found_text = False
    for y in range(image.height()):
        for x in range(image.width()):
            color = image.pixelColor(x, y).rgb()
            if color == accent:
                found_accent = True
            if color == text:
                found_text = True
    assert found_accent
    assert found_text
    assert accent != text


def test_excerpt_size_falls_back_to_the_cell_width_without_a_view(
    window, tmp_path, make_task, qtbot
):
    file = make_task(tmp_path, "260918", "SocietyLaunch")
    file.write_text(
        "# 18/09/2026\n\n" + "word " * 30 + "\n\n", encoding="utf-8"
    )
    window.navigate_to(tmp_path)
    window.search_panel.search_content_checkbox.setChecked(True)
    qtbot.keyClicks(window.search_panel.search_input, "word")
    window.search_panel.search_input.setFocus()
    qtbot.keyClick(window.search_panel.search_input, Qt.Key.Key_Return)

    results = window.search_panel.search_results
    index = results.model().index(0, _EXCERPT_COLUMN)
    option = QStyleOptionViewItem()
    results.itemDelegate().initStyleOption(option, index)
    option.rect = QRect(0, 0, 120, 0)

    hint = results.itemDelegate().sizeHint(option, index)

    assert hint.width() == 120
    line = QFontMetrics(QApplication.font()).height()
    assert hint.height() == SEARCH_EXCERPT_LINES * line + 2 * COLUMN_PADDING


def test_excerpt_paint_skips_a_row_without_excerpt_data(
    window, tmp_path, make_task, qtbot
):
    make_task(tmp_path, "260918", "SocietyLaunch")
    window.navigate_to(tmp_path)
    qtbot.keyClicks(window.search_panel.search_input, "society")

    results = window.search_panel.search_results
    row = _results(window)[0]
    assert row.data(_EXCERPT_COLUMN, _SECTION_DATE_ROLE) is None
    assert row.data(_EXCERPT_COLUMN, _SEGMENTS_ROLE) == []

    index = results.model().index(0, _EXCERPT_COLUMN)
    option = QStyleOptionViewItem()
    results.itemDelegate().initStyleOption(option, index)
    option.rect = QRect(0, 0, 200, 40)
    option.palette = results.viewport().palette()
    picture = QPicture()
    painter = QPainter(picture)
    results.itemDelegate().paint(painter, option, index)
    painter.end()

    assert picture.boundingRect().isEmpty()


def test_result_row_remeasures_when_the_results_are_shown(
    tmp_path, make_task, qtbot
):
    file = make_task(tmp_path, "260918", "SocietyLaunch")
    file.write_text(
        "# 18/09/2026\n\nTARGET " + "abcdefghijkl " * 3 + "\n\n",
        encoding="utf-8",
    )
    settings = QSettings(
        str(tmp_path / "settings.ini"), QSettings.Format.IniFormat
    )
    window = MainWindow(settings=settings, base_folder=tmp_path)
    qtbot.addWidget(window)
    window.navigate_to(tmp_path)
    panel = window.search_panel
    panel.search_content_checkbox.setChecked(True)
    qtbot.keyClicks(panel.search_input, "target")
    panel.search_input.setFocus()
    qtbot.keyClick(panel.search_input, Qt.Key.Key_Return)

    results = panel.search_results
    row = results.topLevelItem(0)

    window.show()
    qtbot.wait(100)

    index = results.model().index(0, _EXCERPT_COLUMN)
    option = QStyleOptionViewItem()
    results.itemDelegate().initStyleOption(option, index)
    option.widget = results
    assert (
        results.visualItemRect(row).height()
        == results.itemDelegate().sizeHint(option, index).height()
    )


def test_content_search_real_flow(window, tmp_path, make_task, qtbot):
    file = make_task(tmp_path, "260918", "SocietyLaunch")
    words = [f"word{index:02d}" for index in range(1, 41)]
    file.write_text(
        "# 18/09/2026\n\n" + " ".join(words) + "\n\n", encoding="utf-8"
    )
    window.navigate_to(tmp_path)
    window.search_panel.search_content_checkbox.setChecked(True)
    qtbot.keyClicks(window.search_panel.search_input, "word20")
    window.search_panel.search_input.setFocus()
    qtbot.keyClick(window.search_panel.search_input, Qt.Key.Key_Return)

    rows = _results(window)
    assert len(rows) == 1
    row = rows[0]
    excerpt = row.text(_EXCERPT_COLUMN)
    segments = row.data(_EXCERPT_COLUMN, _SEGMENTS_ROLE)

    # twelve words before and after the match, cut with an ellipsis
    assert "word20" in excerpt
    assert excerpt.startswith("…word08 word09 ")
    assert excerpt.endswith(" word31 word32…")
    assert ("word20", True) in segments
    assert row.data(_EXCERPT_COLUMN, _SECTION_DATE_ROLE) == "18/09/2026"

    results = window.search_panel.search_results
    line = QFontMetrics(QApplication.font()).height()
    assert results.visualItemRect(row).height() == (
        SEARCH_EXCERPT_LINES * line + 2 * COLUMN_PADDING
    )


def test_excerpt_column_sends_no_text_to_the_style(window, tmp_path, make_task, qtbot):
    file = make_task(tmp_path, "260918", "SocietyLaunch")
    file.write_text("findsecret here\n\n", encoding="utf-8")
    window.navigate_to(tmp_path)
    window.search_panel.search_content_checkbox.setChecked(True)
    qtbot.keyClicks(window.search_panel.search_input, "findsecret")
    window.search_panel.search_input.setFocus()
    qtbot.keyClick(window.search_panel.search_input, Qt.Key.Key_Return)

    results = window.search_panel.search_results
    results.setColumnWidth(_EXCERPT_COLUMN, 300)
    results.doItemsLayout()
    row = _results(window)[0]
    style = _RecordingStyle()
    results.setStyle(style)
    active = QStyle.StateFlag.State_Active

    _paint_result_cell(results, row, _EXCERPT_COLUMN, active)
    assert style.calls
    assert all(not text for text, _state in style.calls)

    for column in (0, 1, 3):
        style.calls.clear()
        _paint_result_cell(results, row, column, active)
        assert any(text for text, _state in style.calls)


def test_content_search_reuses_the_groups_of_the_reload(
    window, tmp_path, make_task, qtbot, monkeypatch
):
    first = make_task(tmp_path, "260918", "SocietyLaunch")
    first.write_text("# 18/09/2026\n\nfindsecret here\n\n", encoding="utf-8")
    second = make_task(tmp_path / "Veritas", "260917", "SocietyEcho")
    second.write_text("# 17/09/2026\n\nfindsecret there\n\n", encoding="utf-8")

    calls = []
    original = listing.find_task_groups

    def spy(location):
        calls.append(location)
        return original(location)

    monkeypatch.setattr(listing, "find_task_groups", spy)
    window.navigate_to(tmp_path)
    after_navigation = len(calls)
    window.search_panel.search_content_checkbox.setChecked(True)
    qtbot.keyClicks(window.search_panel.search_input, "findsecret")
    window.search_panel.search_input.setFocus()
    qtbot.keyClick(window.search_panel.search_input, Qt.Key.Key_Return)

    assert after_navigation >= 1
    assert len(calls) == after_navigation
    assert len(_results(window)) == 2


def test_content_search_without_groups_reads_the_directory(
    window, tmp_path, make_task, qtbot
):
    window.navigate_to(tmp_path)
    window.search_panel.set_entries([], tmp_path, tmp_path.name)
    file = make_task(tmp_path, "260918", "LateTask")
    file.write_text("# 18/09/2026\n\nlateword here\n\n", encoding="utf-8")
    window.search_panel.search_content_checkbox.setChecked(True)
    qtbot.keyClicks(window.search_panel.search_input, "lateword")
    window.search_panel.search_input.setFocus()
    qtbot.keyClick(window.search_panel.search_input, Qt.Key.Key_Return)

    rows = _results(window)
    assert len(rows) == 1
    assert "lateword" in rows[0].text(_EXCERPT_COLUMN)


def test_selected_and_hovered_excerpt_rows_keep_their_chrome(
    window, tmp_path, make_task, qtbot
):
    file = make_task(tmp_path, "260918", "SocietyLaunch")
    file.write_text("findsecret here\n\n", encoding="utf-8")
    window.navigate_to(tmp_path)
    window.search_panel.search_content_checkbox.setChecked(True)
    qtbot.keyClicks(window.search_panel.search_input, "findsecret")
    window.search_panel.search_input.setFocus()
    qtbot.keyClick(window.search_panel.search_input, Qt.Key.Key_Return)

    results = window.search_panel.search_results
    results.setColumnWidth(_EXCERPT_COLUMN, 300)
    results.doItemsLayout()
    row = _results(window)[0]
    active = QStyle.StateFlag.State_Active

    for scheme in (Scheme.LIGHT, Scheme.DARK):
        apply_theme_mode(QApplication.instance(), scheme)
        style = _RecordingStyle()
        results.setStyle(style)
        for flag in (
            QStyle.StateFlag.State_Selected,
            QStyle.StateFlag.State_MouseOver,
        ):
            style.calls.clear()
            _paint_result_cell(results, row, _EXCERPT_COLUMN, active | flag)
            states = [state for _text, state in style.calls]
            assert any(state & flag for state in states)
