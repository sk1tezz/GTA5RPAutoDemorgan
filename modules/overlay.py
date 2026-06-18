import threading
import tkinter as tk

import win32con
import win32gui

# Цвет, который делаем прозрачным (фон окна). Берём почти чёрный, чтобы не
# конфликтовать с реальными цветами текста.
TRANSPARENT_BG = "#010101"
COLOR_ACTIVE = "#00ff00"
COLOR_INACTIVE = "#ff3030"


class StatusOverlay:
    """Оверлей статуса поверх игры. Работает в главном потоке (tkinter)."""

    def __init__(self, active: threading.Event, stop: threading.Event):
        self.active = active
        self.stop = stop

        self.root = tk.Tk()
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.attributes("-transparentcolor", TRANSPARENT_BG)
        self.root.configure(bg=TRANSPARENT_BG)

        self.label = tk.Label(
            self.root,
            text="AutoDemorgan: Deactivate",
            font=("Consolas", 16, "bold"),
            fg=COLOR_INACTIVE,
            bg=TRANSPARENT_BG,
        )
        self.label.pack()

        # Позиция в правом верхнем углу
        self.root.update_idletasks()
        screen_w = self.root.winfo_screenwidth()
        width = self.label.winfo_reqwidth()
        self.root.geometry(f"+{screen_w - width - 20}+12")

        self.hwnd = None
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _make_click_through(self):
        """Делает окно прозрачным для кликов, чтобы не мешать игре."""
        self.hwnd = win32gui.GetParent(self.root.winfo_id())
        ex_style = win32gui.GetWindowLong(self.hwnd, win32con.GWL_EXSTYLE)
        ex_style |= win32con.WS_EX_LAYERED | win32con.WS_EX_TRANSPARENT
        win32gui.SetWindowLong(self.hwnd, win32con.GWL_EXSTYLE, ex_style)

    def _assert_topmost(self):
        """Переустанавливает окно поверх всех — игра постоянно перехватывает
        topmost, поэтому делаем это на каждом тике."""
        if self.hwnd:
            win32gui.SetWindowPos(
                self.hwnd, win32con.HWND_TOPMOST, 0, 0, 0, 0,
                win32con.SWP_NOMOVE | win32con.SWP_NOSIZE | win32con.SWP_NOACTIVATE,
            )

    def _on_close(self):
        self.stop.set()

    def _poll(self):
        if self.stop.is_set():
            self.root.destroy()
            return

        if self.active.is_set():
            self.label.config(text="AutoDemorgan: Activate", fg=COLOR_ACTIVE)
        else:
            self.label.config(text="AutoDemorgan: Deactivate", fg=COLOR_INACTIVE)

        self._assert_topmost()
        self.root.after(100, self._poll)

    def run(self):
        self.root.after(50, self._make_click_through)
        self.root.after(100, self._poll)
        self.root.mainloop()