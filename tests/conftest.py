import datetime
import os
from pathlib import Path

import pytest
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QMessageBox, QStyleFactory

from mktsk.config import BaseFolder, BaseFolderState
from mktsk.gui import MainWindow
from tests.gui_helpers import NoSelectionStyle, restore_style

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

# the first-run tests drive the shared config themselves
_CONFIG_TESTS = {"test_config.py", "test_cli_first_run.py"}


@pytest.fixture(autouse=True)
def configured_base(monkeypatch, request, tmp_path):
    """Keeps the tests on their own directory and their own config file."""
    monkeypatch.setattr(
        "mktsk.config.config_path", lambda: tmp_path / "config.json"
    )

    if request.path.name in _CONFIG_TESTS:
        return

    monkeypatch.setattr(
        "mktsk.config.resolve_base_folder",
        lambda: BaseFolder(BaseFolderState.OK, Path.cwd()),
    )


@pytest.fixture
def make_task():
    """Creates a task folder with its .md file, as mktsk would.

    The .md is born with the section that dates the visit, and carries no
    title, so `date` is the `yymmdd` of the folder name.
    """

    def create(directory, date, title):
        folder = directory / f"{date} - {title}"
        folder.mkdir(parents=True)
        file = folder / f"{title}.md"
        visit = datetime.date(2000 + int(date[:2]), int(date[2:4]), int(date[4:]))
        file.write_text(f"# {visit.strftime('%d/%m/%Y')}\n\n", encoding="utf-8")
        return file

    return create


@pytest.fixture
def window(qtbot, tmp_path, tmp_path_factory):
    """The main window, pointed at a directory of its own and already shown."""
    # the folder stands beside `tmp_path` rather than inside it, so a test that
    # checks what it wrote there sees only its own files
    base_folder = tmp_path_factory.mktemp("window")
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    win = MainWindow(settings=settings, base_folder=base_folder)
    win.show()
    qtbot.addWidget(win)
    return win


@pytest.fixture
def no_selection_style(qapp):
    """Puts a style that paints no selection on the application."""
    name = qapp.style().objectName()
    qapp.setStyle(NoSelectionStyle(QStyleFactory.create(name)))
    yield
    restore_style(qapp, name)


@pytest.fixture
def fake_open(monkeypatch):
    """Records what would have been opened, instead of opening it."""
    opened = []

    def fake_open_file(path):
        opened.append(path)

    monkeypatch.setattr("mktsk.helpers.open_file", fake_open_file)
    return opened


@pytest.fixture
def fake_messages(monkeypatch):
    """Records the message boxes that would have been shown."""
    messages = {"critical": [], "warning": []}
    monkeypatch.setattr(
        QMessageBox, "critical", lambda *args: messages["critical"].append(args[2])
    )
    monkeypatch.setattr(
        QMessageBox, "warning", lambda *args: messages["warning"].append(args[2])
    )
    return messages
