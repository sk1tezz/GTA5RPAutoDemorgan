import mss
import cv2
import numpy as np
import psutil

import win32gui
import win32con
import win32api
import win32process

import utils

from logging import Logger
import base64
import time
import ctypes
import math

PUL = ctypes.POINTER(ctypes.c_ulong)


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", ctypes.c_long),
        ("dy", ctypes.c_long),
        ("mouseData", ctypes.c_ulong),
        ("dwFlags", ctypes.c_ulong),
        ("time", ctypes.c_ulong),
        ("dwExtraInfo", PUL),
    ]


class INPUT_union(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", ctypes.c_ulong),
                ("union", INPUT_union)]


SendInput = ctypes.windll.user32.SendInput

MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_ABSOLUTE = 0x8000
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004


def screen_size():
    w = ctypes.windll.user32.GetSystemMetrics(0)
    h = ctypes.windll.user32.GetSystemMetrics(1)
    return w, h


def to_absolute(x, y):
    w, h = screen_size()
    abs_x = int(x * 65535 / (w - 1))
    abs_y = int(y * 65535 / (h - 1))
    return abs_x, abs_y


def send_mouse_move_abs(abs_x, abs_y):
    ii = INPUT()
    ii.type = 0
    ii.union.mi = MOUSEINPUT(abs_x, abs_y, 0,
                             MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE,
                             0, None)
    SendInput(1, ctypes.byref(ii), ctypes.sizeof(ii))


def send_click():
    down = INPUT()
    down.type = 0
    down.union.mi = MOUSEINPUT(0, 0, 0, MOUSEEVENTF_LEFTDOWN, 0, None)
    SendInput(1, ctypes.byref(down), ctypes.sizeof(down))

    time.sleep(0.01)

    up = INPUT()
    up.type = 0
    up.union.mi = MOUSEINPUT(0, 0, 0, MOUSEEVENTF_LEFTUP, 0, None)
    SendInput(1, ctypes.byref(up), ctypes.sizeof(up))


class Window:
    def __init__(self, logger: Logger, templates: dict, title: str, timeout: int = 60):
        self.logger = logger
        self.title = title
        self.templates = templates
        self.hwnd = self.get_hwnd_with_wait(timeout)

    def get_hwnd_with_wait(self, timeout: int = 60):
        start = time.time()
        while True:
            if self.title.lower() == "storeexperiencehost.exe":
                hwnd = self.get_store_hwnd()
                if hwnd and hwnd != 0:
                    return hwnd
            elif self.title.lower().endswith(".exe"):
                hwnd = self.get_hwnd_by_process(self.title)
                if hwnd and hwnd != 0:
                    return hwnd
            else:
                hwnd = win32gui.FindWindow(None, self.title)
                if hwnd != 0:
                    return hwnd

            if timeout and time.time() - start > timeout:
                raise RuntimeError("HWND невалиден")

            time.sleep(0.1)

    @staticmethod
    def get_hwnd_by_process(process_name: str):
        """Находит видимое top-level окно процесса по его имени (напр. 'GTA5.exe').
        Возвращает окно с наибольшей площадью (главное окно игры)."""
        process_name = process_name.lower()
        candidates = []

        def enum_windows(hwnd, _):
            if not win32gui.IsWindowVisible(hwnd):
                return

            try:
                _, pid = win32process.GetWindowThreadProcessId(hwnd)
                if psutil.Process(pid).name().lower() != process_name:
                    return
            except Exception:
                return

            left, top, right, bottom = win32gui.GetWindowRect(hwnd)
            area = (right - left) * (bottom - top)
            if area > 0:
                candidates.append((area, hwnd))

        win32gui.EnumWindows(enum_windows, None)

        if not candidates:
            return None

        candidates.sort(reverse=True)
        return candidates[0][1]

    @staticmethod
    def get_store_hwnd():
        result = []

        def enum_windows(hwnd, _):
            if not win32gui.IsWindowVisible(hwnd):
                return

            class_name = win32gui.GetClassName(hwnd)

            if class_name != "ApplicationFrameWindow":
                return

            try:
                _, pid = win32process.GetWindowThreadProcessId(hwnd)
                proc = psutil.Process(pid)

                children = []

                def enum_child(ch, _):
                    try:
                        _, cpid = win32process.GetWindowThreadProcessId(ch)
                        if psutil.Process(cpid).name().lower() == "storeexperiencehost.exe":
                            children.append(ch)
                    except:
                        pass

                win32gui.EnumChildWindows(hwnd, enum_child, None)

                if children:
                    result.append(hwnd)

            except:
                pass

        win32gui.EnumWindows(enum_windows, None)

        return result[0] if result else None

    def disable_fullscreen(self) -> bool:
        hwnd = self.hwnd

        try:
            style = win32gui.GetWindowLong(hwnd, win32con.GWL_STYLE)
            style |= win32con.WS_OVERLAPPEDWINDOW
            style &= ~win32con.WS_POPUP
            win32gui.SetWindowLong(hwnd, win32con.GWL_STYLE, style)
        except Exception:
            return False
        return True

    def set_window_pos(self, x: int, y: int, width: int, height: int):
        hwnd = self.hwnd

        if hwnd == 0:
            return False

        try:
            win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
            win32gui.MoveWindow(hwnd, x, y, width, height, True)
        except Exception:
            return False

        return True

    def capture_window(self):
        hwnd = self.hwnd

        left, top, right, bottom = win32gui.GetClientRect(hwnd)
        left, top = win32gui.ClientToScreen(hwnd, (0, 0))
        right, bottom = win32gui.ClientToScreen(hwnd, (right, bottom))

        width = right - left
        height = bottom - top

        with mss.mss() as sct:
            img = sct.grab({"top": top, "left": left, "width": width, "height": height})
            img = np.array(img)
            img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
            return img

    def capture_region(self, x1: int, y1: int, x2: int, y2: int):
        hwnd = self.hwnd

        screen_x1, screen_y1 = win32gui.ClientToScreen(hwnd, (x1, y1))
        screen_x2, screen_y2 = win32gui.ClientToScreen(hwnd, (x2, y2))

        width = screen_x2 - screen_x1
        height = screen_y2 - screen_y1

        if width <= 0 or height <= 0:
            raise ValueError("Ширина или высота получились отрицательные. Проверяй координаты.")

        with mss.mss() as sct:
            img = sct.grab({
                "top": screen_y1,
                "left": screen_x1,
                "width": width,
                "height": height
            })
            img = np.array(img)
            img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
            return img

    def find_template(self, template_base64: str, threshold: float = 0.65) -> tuple:
        screenshot = self.capture_window()

        template_bytes = base64.b64decode(template_base64)
        template_array = np.frombuffer(template_bytes, dtype=np.uint8)
        template = cv2.imdecode(template_array, cv2.IMREAD_COLOR)

        res = cv2.matchTemplate(screenshot, template, cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(res)

        if max_val < threshold:
            return None, None

        x, y = max_loc
        h, w = template.shape[:2]
        center_x, center_y = x + w // 2, y + h // 2

        return center_x, center_y

    def wait_for_template(self, templates_list: list[str], timeout: int = 60, threshold: float = 0.65):
        start_time = time.time()
        while time.time() - start_time < timeout:
            for template_base64 in templates_list:
                if self.find_template(template_base64, threshold)[0]:
                    return utils.get_template_name_from_base64(template_base64)
            time.sleep(0.1)
        return None

    def move_to(self, x: int, y: int, duration=0.25, steps=40):
        hwnd = self.hwnd

        sx, sy = win32gui.ClientToScreen(hwnd, (x, y))

        cx, cy = win32api.GetCursorPos()

        for i in range(1, steps + 1):
            t = i / steps
            t_s = 0.5 - 0.5 * math.cos(math.pi * t)

            nx = int(cx + (sx - cx) * t_s)
            ny = int(cy + (sy - cy) * t_s)

            ax, ay = to_absolute(nx, ny)
            send_mouse_move_abs(ax, ay)

            time.sleep(duration / steps)

        time.sleep(0.02)

    def move_at(self, template_base64: str, duration=0.25, steps=40, threshold: float = 0.65):
        x, y = self.find_template(template_base64, threshold=threshold)

        if x is not None:
            self.move_to(x, y, duration, steps)
        else:
            raise Exception("No template found")

    def set_focus(self):
        hwnd = self.hwnd

        try:
            win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
            win32gui.SetForegroundWindow(hwnd)
            time.sleep(0.05)
        except:
            pass

    def click(self, x: int, y: int, duration=0.25, steps=40):
        self.set_focus()
        self.move_to(x, y, duration, steps)
        send_click()

    def click_at(self, template_base64: str, threshold: float = 0.65):
        x, y = self.find_template(template_base64, threshold=threshold)

        if x is not None:
            self.click(x, y)
        else:
            raise Exception("No template found")

    @staticmethod
    def scroll(amount: int):
        win32api.mouse_event(win32con.MOUSEEVENTF_WHEEL, 0, 0, amount, 0)

    def scroll_at(self, template_base64: str, direction: str = "down", step: int = -120, max_scrolls: int = 50, threshold: float = 0.65):
        if direction not in ["down", "up"]:
            raise ValueError("Invalid direction")

        if direction == "up":
            step = abs(step)
        else:
            step = -abs(step)

        for i in range(max_scrolls):
            x, y = self.find_template(template_base64, threshold=threshold)
            if x is not None:
                return x, y

            win32api.mouse_event(
                win32con.MOUSEEVENTF_WHEEL,
                0,
                0,
                step,
                0
            )

            time.sleep(0.05)

        return None, None

    def scroll_at_elements(self, templates_list: list, direction: str = "down", step: int = -120, max_scrolls: int = 50, threshold: float = 0.65):
        if direction not in ["down", "up"]:
            raise ValueError("Invalid direction")

        if direction == "up":
            step = abs(step)
        else:
            step = -abs(step)

        for i in range(max_scrolls):
            template = self.wait_for_template(templates_list, threshold=threshold, timeout=1)
            if template:
                x, y = self.find_template(self.templates[template], threshold=threshold)
                return x, y

            win32api.mouse_event(
                win32con.MOUSEEVENTF_WHEEL,
                0,
                0,
                step,
                0
            )

            time.sleep(0.05)

        return None, None
