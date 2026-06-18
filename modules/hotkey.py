import threading
import time

import win32api

VK_INSERT = 0x2D
POLL_INTERVAL = 0.03


def hotkey_listener(active: threading.Event, stop: threading.Event, vk: int = VK_INSERT):
    """Опрашивает клавишу и тогглит active по фронту нажатия. Завершается по stop."""
    was_pressed = False

    while not stop.is_set():
        pressed = bool(win32api.GetAsyncKeyState(vk) & 0x8000)

        # Фронт нажатия (был отпущен -> нажат)
        if pressed and not was_pressed:
            if active.is_set():
                active.clear()
            else:
                active.set()

        was_pressed = pressed
        time.sleep(POLL_INTERVAL)