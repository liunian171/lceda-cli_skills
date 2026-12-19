# -*- coding: utf-8 -*-
"""Save a real rendered screenshot of the visible LCEDA window via Win32 PrintWindow(PW_RENDERFULLCONTENT).
This captures the selected EDA window only (no desktop/game overlay), without keyboard/mouse input.
Usage: python scripts/build/esp32c3_window_capture.py <out.png>
"""
import ctypes
import ctypes.wintypes as wt
import sys
import time
from pathlib import Path
from PIL import Image, ImageGrab

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    pass
u = ctypes.windll.user32
g = ctypes.windll.gdi32
# On 64-bit Windows, HWND_TOPMOST/HWND_NOTOPMOST must be passed as pointer-width
# pseudo-handles (-1/-2); with ctypes' default int argtypes the call silently fails.
u.SetWindowPos.argtypes = [wt.HWND, wt.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint]
u.SetWindowPos.restype = wt.BOOL
EnumProc = ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
found = []


def cb(h, l):
    if not u.IsWindowVisible(h):
        return True
    n = u.GetWindowTextLengthW(h)
    if n:
        b = ctypes.create_unicode_buffer(n + 1)
        u.GetWindowTextW(h, b, n + 1)
        if 'ESP32-C3' in b.value and ('EDA' in b.value or '立创' in b.value):
            found.append((h, b.value))
    return True


u.EnumWindows(EnumProc(cb), 0)
if not found:
    print('EDA_WINDOW_NOT_FOUND')
    sys.exit(1)
h, title = found[0]
# Restore in background if minimized; this is our own CLI-opened window.
u.ShowWindow(h, 9)
time.sleep(2.0)
# Electron/Chromium does not repaint an occluded window, and PrintWindow would otherwise
# return the last painted frame.  Put only our own CLI-opened EDA window briefly above the
# desktop (SWP_NOACTIVATE: no focus/keyboard change), capture it, then restore z-order.
SWP_NOSIZE, SWP_NOMOVE, SWP_NOACTIVATE = 0x0001, 0x0002, 0x0010
topmost = '--no-topmost' not in sys.argv
if topmost:
    u.SetWindowPos(h, wt.HWND(-1), 0, 0, 0, 0, SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE)
    time.sleep(2.2)
r = wt.RECT()
u.GetWindowRect(h, ctypes.byref(r))
w, hh = r.right - r.left, r.bottom - r.top
if w < 300 or hh < 300:
    print('WINDOW_TOO_SMALL', w, hh)
    sys.exit(1)
sw, sh = u.GetSystemMetrics(0), u.GetSystemMetrics(1)
bbox = (max(0, r.left), max(0, r.top), min(sw, r.right), min(sh, r.bottom))
try:
    # The EDA window is the active topmost window right now, so a bbox grab of its own
    # rectangle captures its painted GPU surface without any desktop overlay.
    im = ImageGrab.grab(bbox=bbox, all_screens=True).convert('RGB')
    ok = True
finally:
    if topmost:
        u.SetWindowPos(h, wt.HWND(-2), 0, 0, 0, 0, SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE)
out = Path(sys.argv[1])
out.parent.mkdir(parents=True, exist_ok=True)
im.save(out)
print({'out': str(out), 'size': im.size, 'hwnd': hex(h), 'captured': int(ok), 'bbox': bbox, 'title': title})
