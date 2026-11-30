import sys
from unittest.mock import MagicMock, call

from PySide6.QtCore import QSettings

from mktsk.gui import windows_frame
from mktsk.gui.window import MainWindow


def _use_win32(monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32")


def test_not_windows_returns_false_and_calls_nothing(monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    corner = MagicMock()
    shadow = MagicMock(return_value=True)
    monkeypatch.setattr(windows_frame, "_set_corner_preference", corner)
    monkeypatch.setattr(windows_frame, "_extend_frame", shadow)
    assert windows_frame.apply_native_frame(1) is False
    corner.assert_not_called()
    shadow.assert_not_called()


def test_win32_calls_both_helpers_and_returns_true(monkeypatch):
    _use_win32(monkeypatch)
    corner = MagicMock()
    shadow = MagicMock(return_value=True)
    monkeypatch.setattr(windows_frame, "_set_corner_preference", corner)
    monkeypatch.setattr(windows_frame, "_extend_frame", shadow)

    assert windows_frame.apply_native_frame(123) is True
    corner.assert_called_once_with(123)
    shadow.assert_called_once_with(123)

    assert windows_frame.DWMWA_WINDOW_CORNER_PREFERENCE == 33
    assert windows_frame.DWMWCP_ROUND == 2
    margins = windows_frame.MARGINS(1, 1, 1, 1)
    assert (
        margins.cxLeftWidth,
        margins.cyTopHeight,
        margins.cxRightWidth,
        margins.cyBottomHeight,
    ) == (1, 1, 1, 1)


def test_win32_corner_fails_best_effort_shadow_still_called(monkeypatch):
    _use_win32(monkeypatch)
    corner = MagicMock(side_effect=OSError("boom"))
    shadow = MagicMock(return_value=True)
    monkeypatch.setattr(windows_frame, "_set_corner_preference", corner)
    monkeypatch.setattr(windows_frame, "_extend_frame", shadow)

    assert windows_frame.apply_native_frame(123) is True
    corner.assert_called_once()
    shadow.assert_called_once_with(123)


def test_win32_shadow_fails_returns_false(monkeypatch):
    _use_win32(monkeypatch)
    corner = MagicMock()
    shadow = MagicMock(side_effect=OSError("boom"))
    monkeypatch.setattr(windows_frame, "_set_corner_preference", corner)
    monkeypatch.setattr(windows_frame, "_extend_frame", shadow)

    assert windows_frame.apply_native_frame(123) is False
    corner.assert_called_once()
    shadow.assert_called_once_with(123)


def test_win32_shadow_attribute_error_returns_false(monkeypatch):
    _use_win32(monkeypatch)
    corner = MagicMock()
    shadow = MagicMock(side_effect=AttributeError("no dwmapi"))
    monkeypatch.setattr(windows_frame, "_set_corner_preference", corner)
    monkeypatch.setattr(windows_frame, "_extend_frame", shadow)

    assert windows_frame.apply_native_frame(123) is False


def test_window_calls_apply_native_frame_once(monkeypatch, qtbot, tmp_path):
    _use_win32(monkeypatch)
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    win = MainWindow(settings=settings)
    fake = MagicMock(return_value=True)
    monkeypatch.setattr("mktsk.gui.window.apply_native_frame", fake)
    # showEvent also calls enable_snap_styles, which reaches ctypes.windll on
    # Windows. That path is unrelated to the native-frame call under test and
    # cannot run on non-Windows platforms, so it is mocked out to keep the test
    # safe on Ubuntu while sys.platform is patched to "win32".
    monkeypatch.setattr("mktsk.gui.window.enable_snap_styles", MagicMock())
    win.show()
    qtbot.addWidget(win)
    win.hide()
    win.show()
    assert fake.call_args_list == [call(int(win.winId()))]


def test_window_never_calls_apply_native_frame_on_linux(monkeypatch, qtbot, tmp_path):
    monkeypatch.setattr(sys, "platform", "linux")
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    win = MainWindow(settings=settings)
    fake = MagicMock()
    monkeypatch.setattr("mktsk.gui.window.apply_native_frame", fake)
    win.show()
    qtbot.addWidget(win)
    win.hide()
    win.show()
    assert fake.call_args_list == []
