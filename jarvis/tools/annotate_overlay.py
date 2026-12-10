# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L41-44 def pixel_box: [ymin, xmin, ymax, xmax] on the 0-1000 grid -> (left, top, right, botto…
# L47-52 def label_spot: Where the label's centre goes (x, y, above): above the box, or below it…
# L55-63 def _font
# L66-101 def render: The overlay picture: transparent everywhere except the glowing marks, l…
# L104 --- Win32: a layered, click-through, never-activated window ---
# L106-108 class _BLEND
# L111-115 class _BITMAPINFOHEADER
# L121-125 class _WNDCLASSEXW
# L128-135 def _dpi_aware
# L138-215 def show
# L218-227 def main
# ==== END FILE MAP ====
"""The screen-annotation overlay (D157): a see-through, click-through, always-on-top window over the primary screen
that draws a glowing cyan outline, an arrow and a short label around each thing Jarvis was asked to point at, then
fades out by itself.

It runs as its own small process (started by jarvis/tools/annotate.py), so it never shares a thread with Jarvis and
can be replaced by killing the process. The picture is drawn with Pillow (real soft glow, per-pixel transparency)
and shown with a Win32 layered window made with WS_EX_NOACTIVATE and SW_SHOWNOACTIVATE, so it never takes the focus
(a Tk window did, when Tk mapped it). Run:
    pythonw -m jarvis.tools.annotate_overlay '{"boxes": [{"box": [ymin, xmin, ymax, xmax], "label": "Save"}], "seconds": 8}'
Boxes are on a 0-1000 grid over the primary screen (the way Gemini gives them); this process is DPI aware, so the
grid is mapped onto real pixels whatever the display scaling is.
"""

from __future__ import annotations

import ctypes
import json
import sys
import time
from ctypes import wintypes

CORE = (63, 227, 240)  # Jarvis's HUD cyan
GLOW = (20, 163, 176)
TEXT = (232, 253, 255)
LABEL_BG = (5, 22, 26, 225)


def pixel_box(box, width: int, height: int) -> tuple[int, int, int, int]:
    """[ymin, xmin, ymax, xmax] on the 0-1000 grid -> (left, top, right, bottom) in screen pixels."""
    ymin, xmin, ymax, xmax = (max(0.0, min(1000.0, float(v))) for v in box)
    return round(xmin * width / 1000), round(ymin * height / 1000), round(xmax * width / 1000), round(ymax * height / 1000)


def label_spot(left: int, top: int, right: int, bottom: int, width: int, height: int, gap: int = 56) -> tuple[int, int, bool]:
    """Where the label's centre goes (x, y, above): above the box, or below it when the box touches the top."""
    x = min(max((left + right) // 2, 160), width - 160)
    if top > gap + 40:
        return x, top - gap, True
    return x, min(bottom + gap, height - 30), False


def _font(size: int):
    from PIL import ImageFont

    for name in ("segoeuib.ttf", "segoeui.ttf", "arialbd.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def render(boxes: list[dict], width: int, height: int):
    """The overlay picture: transparent everywhere except the glowing marks, labels and arrows."""
    from PIL import Image, ImageDraw, ImageFilter

    scale = max(0.75, height / 1080)
    glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    sharp = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    g, s = ImageDraw.Draw(glow), ImageDraw.Draw(sharp)
    font = _font(round(20 * scale))
    pad, line = round(8 * scale), max(2, round(3 * scale))
    for item in boxes[:5]:
        left, top, right, bottom = pixel_box(item["box"], width, height)
        left, top, right, bottom = max(0, left - pad), max(0, top - pad), min(width - 1, right + pad), min(height - 1, bottom + pad)
        g.rounded_rectangle((left, top, right, bottom), radius=round(10 * scale), outline=GLOW + (255,), width=line * 4)
        s.rounded_rectangle((left, top, right, bottom), radius=round(10 * scale), outline=CORE + (255,), width=line)
        label = str(item.get("label") or "").strip()[:60]
        if not label:
            continue
        x, y, above = label_spot(left, top, right, bottom, width, height, round(56 * scale))
        x1, y1, x2, y2 = s.textbbox((x, y), label, font=font, anchor="mm")
        margin = round(12 * scale)
        card = (x1 - margin, y1 - margin // 2 - 2, x2 + margin, y2 + margin // 2 + 2)
        g.rounded_rectangle(card, radius=round(8 * scale), outline=GLOW + (255,), width=line * 3)
        s.rounded_rectangle(card, radius=round(8 * scale), fill=LABEL_BG, outline=CORE + (255,), width=max(1, line - 1))
        s.text((x, y), label, font=font, fill=TEXT + (255,), anchor="mm")
        start = (x, card[3] if above else card[1])
        end = (min(max(x, left + 4), right - 4), top - line * 2 if above else bottom + line * 2)
        g.line((start, end), fill=GLOW + (255,), width=line * 3)
        s.line((start, end), fill=CORE + (255,), width=line)
        head = round(12 * scale)
        dy = 1 if above else -1  # the arrow head points at the box
        s.polygon([(end[0], end[1]), (end[0] - head * 0.6, end[1] - dy * head), (end[0] + head * 0.6, end[1] - dy * head)],
                  fill=CORE + (255,))
    picture = glow.filter(ImageFilter.GaussianBlur(round(7 * scale)))
    picture.alpha_composite(sharp)
    return picture


# --- Win32: a layered, click-through, never-activated window ------------------------------------------------------

class _BLEND(ctypes.Structure):
    _fields_ = [("BlendOp", ctypes.c_ubyte), ("BlendFlags", ctypes.c_ubyte), ("SourceConstantAlpha", ctypes.c_ubyte),
                ("AlphaFormat", ctypes.c_ubyte)]


class _BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", wintypes.DWORD), ("biWidth", ctypes.c_long), ("biHeight", ctypes.c_long),
                ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", ctypes.c_long), ("biYPelsPerMeter", ctypes.c_long),
                ("biClrUsed", wintypes.DWORD), ("biClrImportant", wintypes.DWORD)]


_WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)


class _WNDCLASSEXW(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.UINT), ("style", wintypes.UINT), ("lpfnWndProc", _WNDPROC),
                ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int), ("hInstance", wintypes.HINSTANCE),
                ("hIcon", wintypes.HICON), ("hCursor", wintypes.HANDLE), ("hbrBackground", wintypes.HBRUSH),
                ("lpszMenuName", wintypes.LPCWSTR), ("lpszClassName", wintypes.LPCWSTR), ("hIconSm", wintypes.HICON)]


def _dpi_aware() -> None:
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)  # per-monitor: sizes and positions in real pixels
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def show(boxes: list[dict], seconds: float = 8.0) -> None:
    _dpi_aware()
    import numpy as np

    user32, gdi32, kernel32 = ctypes.windll.user32, ctypes.windll.gdi32, ctypes.windll.kernel32
    user32.DefWindowProcW.restype = ctypes.c_ssize_t
    user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.CreateWindowExW.restype = wintypes.HWND
    user32.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD, ctypes.c_int,
                                       ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.HWND, wintypes.HMENU,
                                       wintypes.HINSTANCE, wintypes.LPVOID]
    user32.UpdateLayeredWindow.argtypes = [wintypes.HWND, wintypes.HDC, ctypes.POINTER(wintypes.POINT),
                                           ctypes.POINTER(wintypes.SIZE), wintypes.HDC, ctypes.POINTER(wintypes.POINT),
                                           wintypes.COLORREF, ctypes.POINTER(_BLEND), wintypes.DWORD]
    user32.GetDC.restype = wintypes.HDC
    user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
    user32.DestroyWindow.argtypes = [wintypes.HWND]
    user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    gdi32.CreateCompatibleDC.restype = wintypes.HDC
    gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
    gdi32.CreateDIBSection.restype = wintypes.HBITMAP
    gdi32.CreateDIBSection.argtypes = [wintypes.HDC, ctypes.c_void_p, wintypes.UINT, ctypes.POINTER(ctypes.c_void_p),
                                       wintypes.HANDLE, wintypes.DWORD]
    gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
    gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
    gdi32.DeleteDC.argtypes = [wintypes.HDC]
    kernel32.GetModuleHandleW.restype = wintypes.HMODULE

    width, height = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)  # the primary screen, real pixels
    pixels = np.asarray(render(boxes, width, height), dtype=np.uint16)
    alpha = pixels[..., 3:4]
    premultiplied = (pixels[..., :3] * alpha // 255).astype(np.uint8)  # layered windows want premultiplied BGRA
    bgra = np.dstack([premultiplied[..., ::-1], alpha.astype(np.uint8)]).tobytes()

    procedure = _WNDPROC(lambda hwnd, msg, wparam, lparam: user32.DefWindowProcW(hwnd, msg, wparam, lparam))
    instance = kernel32.GetModuleHandleW(None)
    window_class = _WNDCLASSEXW(cbSize=ctypes.sizeof(_WNDCLASSEXW), lpfnWndProc=procedure, hInstance=instance,
                                lpszClassName="JarvisAnnotation")
    user32.RegisterClassExW(ctypes.byref(window_class))
    WS_EX = 0x80000 | 0x20 | 0x80 | 0x08000000 | 0x8  # layered, transparent to clicks, tool window, no-activate, topmost
    hwnd = user32.CreateWindowExW(WS_EX, "JarvisAnnotation", "Jarvis annotation", 0x80000000,  # WS_POPUP
                                  0, 0, width, height, None, None, instance, None)
    screen_dc = user32.GetDC(None)
    memory_dc = gdi32.CreateCompatibleDC(screen_dc)
    header = _BITMAPINFOHEADER(biSize=ctypes.sizeof(_BITMAPINFOHEADER), biWidth=width, biHeight=-height, biPlanes=1,
                               biBitCount=32, biCompression=0)
    bits = ctypes.c_void_p()
    bitmap = gdi32.CreateDIBSection(memory_dc, ctypes.byref(header), 0, ctypes.byref(bits), None, 0)
    old = gdi32.SelectObject(memory_dc, bitmap)
    ctypes.memmove(bits, bgra, len(bgra))
    origin, size = wintypes.POINT(0, 0), wintypes.SIZE(width, height)

    def paint(opacity: int) -> None:
        blend = _BLEND(0, 0, max(0, min(255, opacity)), 1)  # AC_SRC_OVER, AC_SRC_ALPHA
        user32.UpdateLayeredWindow(hwnd, screen_dc, ctypes.byref(origin), ctypes.byref(size), memory_dc,
                                   ctypes.byref(wintypes.POINT(0, 0)), 0, ctypes.byref(blend), 2)  # ULW_ALPHA

    paint(255)
    user32.ShowWindow(hwnd, 4)  # SW_SHOWNOACTIVATE
    message = wintypes.MSG()
    started, total, fade = time.monotonic(), max(1.0, float(seconds)), 0.7
    try:
        while True:
            while user32.PeekMessageW(ctypes.byref(message), None, 0, 0, 1):  # PM_REMOVE
                user32.TranslateMessage(ctypes.byref(message))
                user32.DispatchMessageW(ctypes.byref(message))
            elapsed = time.monotonic() - started
            if elapsed >= total:
                break
            if elapsed > total - fade:
                paint(round(255 * (total - elapsed) / fade))
            time.sleep(0.04)
    finally:
        user32.DestroyWindow(hwnd)
        gdi32.SelectObject(memory_dc, old)
        gdi32.DeleteObject(bitmap)
        gdi32.DeleteDC(memory_dc)
        user32.ReleaseDC(None, screen_dc)


def main(argv: list[str]) -> int:
    try:
        settings = json.loads(argv[1]) if len(argv) > 1 else {}
        boxes = [b for b in settings.get("boxes", []) if isinstance(b, dict) and len(b.get("box", [])) == 4]
    except (ValueError, TypeError, AttributeError):
        return 2
    if not boxes:
        return 2
    show(boxes, float(settings.get("seconds", 8)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
