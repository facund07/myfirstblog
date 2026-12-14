"""Натискання клавіш (SendInput зі скан-кодами — так їх «чує» GTA) і гарячі клавіші."""
import ctypes
import sys
import time

IS_WINDOWS = sys.platform == "win32"

# скан-коди; True — «розширена» клавіша (стрілки тощо)
SCAN_CODES = {
    "esc": (0x01, False), "backspace": (0x0E, False), "tab": (0x0F, False),
    "enter": (0x1C, False), "space": (0x39, False), "shift": (0x2A, False),
    "ctrl": (0x1D, False), "alt": (0x38, False),
    "up": (0x48, True), "down": (0x50, True), "left": (0x4B, True), "right": (0x4D, True),
    "1": (0x02, False), "2": (0x03, False), "3": (0x04, False), "4": (0x05, False),
    "5": (0x06, False), "6": (0x07, False), "7": (0x08, False), "8": (0x09, False),
    "9": (0x0A, False), "0": (0x0B, False),
    "q": (0x10, False), "w": (0x11, False), "e": (0x12, False), "r": (0x13, False),
    "t": (0x14, False), "y": (0x15, False), "u": (0x16, False), "i": (0x17, False),
    "o": (0x18, False), "p": (0x19, False), "a": (0x1E, False), "s": (0x1F, False),
    "d": (0x20, False), "f": (0x21, False), "g": (0x22, False), "h": (0x23, False),
    "j": (0x24, False), "k": (0x25, False), "l": (0x26, False), "z": (0x2C, False),
    "x": (0x2D, False), "c": (0x2E, False), "v": (0x2F, False), "b": (0x30, False),
    "n": (0x31, False), "m": (0x32, False),
}

VK_CODES = {"F6": 0x75, "F7": 0x76, "F8": 0x77, "F9": 0x78, "F10": 0x79, "F11": 0x7A, "F12": 0x7B}

if IS_WINDOWS:
    from ctypes import wintypes

    ULONG_PTR = ctypes.c_size_t

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                    ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                    ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]

    class HARDWAREINPUT(ctypes.Structure):
        _fields_ = [("uMsg", wintypes.DWORD), ("wParamL", wintypes.WORD), ("wParamH", wintypes.WORD)]

    class _INPUTUNION(ctypes.Union):
        _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT), ("hi", HARDWAREINPUT)]

    class INPUT(ctypes.Structure):
        _fields_ = [("type", wintypes.DWORD), ("u", _INPUTUNION)]

    _user32 = ctypes.WinDLL("user32", use_last_error=True)
    _user32.SendInput.argtypes = (wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int)
    _user32.SendInput.restype = wintypes.UINT
    _user32.GetAsyncKeyState.argtypes = (ctypes.c_int,)
    _user32.GetAsyncKeyState.restype = ctypes.c_short
    _user32.GetForegroundWindow.restype = wintypes.HWND
    _user32.GetWindowTextW.argtypes = (wintypes.HWND, wintypes.LPWSTR, ctypes.c_int)

    INPUT_KEYBOARD = 1
    KEYEVENTF_EXTENDEDKEY = 0x0001
    KEYEVENTF_KEYUP = 0x0002
    KEYEVENTF_SCANCODE = 0x0008


class Keyboard:
    """press('enter') — натиснути й відпустити клавішу."""

    def __init__(self, hold=(0.05, 0.12)):
        if not IS_WINDOWS:
            raise RuntimeError("натискання клавіш працює лише на Windows")
        self.hold = hold

    def _send(self, scan, extended, up):
        flags = KEYEVENTF_SCANCODE
        if extended:
            flags |= KEYEVENTF_EXTENDEDKEY
        if up:
            flags |= KEYEVENTF_KEYUP
        inp = INPUT()
        inp.type = INPUT_KEYBOARD
        inp.u.ki = KEYBDINPUT(0, scan, flags, 0, 0)
        sent = _user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))
        if sent != 1:
            raise OSError(
                "Windows не дав натиснути клавішу. Найчастіше це буває, коли GTA запущена "
                "від імені адміністратора — тоді запусти бота теж від імені адміністратора.")

    def press(self, name, hold_seconds=None):
        import random

        scan, extended = SCAN_CODES[name.lower()]
        self._send(scan, extended, up=False)
        time.sleep(hold_seconds if hold_seconds is not None else random.uniform(*self.hold))
        self._send(scan, extended, up=True)


class Hotkeys:
    """Глобальні гарячі клавіші (працюють, навіть коли активна гра)."""

    def __init__(self, names=("F8", "F9", "F10")):
        self.names = names
        self._down = {n: False for n in names}
        if IS_WINDOWS:
            for n in names:  # скинути «було натиснуто раніше»
                _user32.GetAsyncKeyState(VK_CODES[n])

    def poll(self):
        """Повертає список клавіш, які щойно натиснули."""
        if not IS_WINDOWS:
            return []
        pressed = []
        for n in self.names:
            state = _user32.GetAsyncKeyState(VK_CODES[n])
            down = bool(state & 0x8000) or bool(state & 0x0001)
            if down and not self._down[n]:
                pressed.append(n)
            self._down[n] = bool(state & 0x8000)
        return pressed


def foreground_title():
    if not IS_WINDOWS:
        return ""
    hwnd = _user32.GetForegroundWindow()
    buf = ctypes.create_unicode_buffer(512)
    _user32.GetWindowTextW(hwnd, buf, 512)
    return buf.value


def beep(freq=880, ms=120):
    if IS_WINDOWS:
        try:
            import winsound

            winsound.Beep(freq, ms)
        except Exception:
            pass
