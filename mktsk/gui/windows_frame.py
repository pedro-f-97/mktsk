"""Native frame polish on Windows: rounded corners and the DWM shadow.

Asks the Desktop Window Manager for rounded corners and the native drop
shadow on the frameless window. The window keeps no native frame and no
translucent background; the DWM draws both. On other platforms this module
does nothing.
"""

import contextlib
import ctypes
import sys
from ctypes import wintypes

DWMWA_WINDOW_CORNER_PREFERENCE = 33
DWMWCP_ROUND = 2


class MARGINS(ctypes.Structure):
    """The margins DwmExtendFrameIntoClientArea extends the frame by."""

    _fields_ = [
        ("cxLeftWidth", ctypes.c_int),
        ("cyTopHeight", ctypes.c_int),
        ("cxRightWidth", ctypes.c_int),
        ("cyBottomHeight", ctypes.c_int),
    ]


def _set_corner_preference(hwnd: int) -> None:  # pragma: no cover  # Windows only
    dwmapi = getattr(ctypes, "windll").dwmapi  # noqa: B009
    dwmapi.DwmSetWindowAttribute.argtypes = [
        wintypes.HWND,
        ctypes.c_uint,
        ctypes.POINTER(ctypes.c_int),
        ctypes.c_uint,
    ]
    dwmapi.DwmSetWindowAttribute.restype = ctypes.c_long
    preference = ctypes.c_int(DWMWCP_ROUND)
    dwmapi.DwmSetWindowAttribute(
        hwnd,
        DWMWA_WINDOW_CORNER_PREFERENCE,
        ctypes.byref(preference),
        ctypes.sizeof(preference),
    )


def _extend_frame(hwnd: int) -> bool:  # pragma: no cover  # Windows only
    dwmapi = getattr(ctypes, "windll").dwmapi  # noqa: B009
    dwmapi.DwmExtendFrameIntoClientArea.argtypes = [
        wintypes.HWND,
        ctypes.POINTER(MARGINS),
    ]
    dwmapi.DwmExtendFrameIntoClientArea.restype = ctypes.c_long
    margins = MARGINS(1, 1, 1, 1)
    return dwmapi.DwmExtendFrameIntoClientArea(hwnd, ctypes.byref(margins)) == 0


def apply_native_frame(hwnd: int) -> bool:
    """Asks the DWM for rounded corners and the native shadow on Windows.

    Returns True when the shadow call succeeded. On non-Windows platforms, or
    when any call fails, returns False without raising.
    """
    if sys.platform != "win32":
        return False
    with contextlib.suppress(OSError, AttributeError):
        _set_corner_preference(hwnd)
    try:
        return _extend_frame(hwnd)
    except (OSError, AttributeError):
        return False
