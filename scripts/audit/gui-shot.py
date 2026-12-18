# -*- coding: utf-8 -*-
"""抓取当前桌面真实画面（含 EDA 图框/标题栏）——renderRegion 不画图框与明细表。
用法: python scripts/audit/gui-shot.py <out.png> [--no-focus]
依赖: Pillow (ImageGrab)。会尝试把标题含“嘉立创EDA”的可见窗口恢复并置前。
"""
import ctypes, ctypes.wintypes as wt, sys, time
from PIL import ImageGrab

out = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('--') else 'design/shots/gui.png'
focus = '--no-focus' not in sys.argv

u = ctypes.windll.user32
EnumProc = ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
found = []

def cb(h, l):
    if not u.IsWindowVisible(h):
        return True
    n = u.GetWindowTextLengthW(h)
    if n:
        buf = ctypes.create_unicode_buffer(n + 1)
        u.GetWindowTextW(h, buf, n + 1)
        t = buf.value
        if '嘉立创EDA' in t or 'LCEDA' in t:
            found.append((h, t))
    return True

u.EnumWindows(EnumProc(cb), 0)
if focus and found:
    h = found[0][0]
    if u.IsIconic(h):
        u.ShowWindow(h, 9)  # SW_RESTORE
    u.ShowWindow(h, 3)      # SW_MAXIMIZE
    try:
        u.SetForegroundWindow(h)
    except Exception:
        pass
    time.sleep(2.5)

im = ImageGrab.grab(all_screens=True)
im.save(out)
print({'out': out, 'size': im.size, 'focus': focus, 'window': found[0][1] if found else None})
