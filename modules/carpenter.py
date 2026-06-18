from logging import Logger
import threading
import math
import time

import cv2
import numpy as np

from modules.window import Window

# Диапазон цвета дерева (HSV). Заготовка — крупный бежево-оранжевый прямоугольник;
# берём его как опорную область, внутри которой ищем кружок.
WOOD_HSV_LOW = np.array([10, 90, 150], dtype=np.uint8)
WOOD_HSV_HIGH = np.array([20, 205, 255], dtype=np.uint8)
# Минимальная площадь блоба, чтобы считать его деревом (а не мелким оранжевым шумом)
WOOD_MIN_AREA = 30000

# Площадь кружка в пикселях (~50x50 на текущем размере окна 1920x1080)
DOT_MIN_AREA = 800
DOT_MAX_AREA = 4000
# Круглость блоба 4*pi*area/perimeter^2 (у идеального круга = 1.0). Главный признак,
# отделяющий кружок (~0.9) от прямоугольной стамески (~0.76) и прочих объектов.
DOT_MIN_CIRCULARITY = 0.8
# Допустимое отношение сторон bbox — дешёвый пред-фильтр перед расчётом круглости
DOT_ASPECT_MIN = 0.7
DOT_ASPECT_MAX = 1.5
# Кружок — это "не дерево" внутри области дерева. Минимальная яркость, чтобы не ловить тени.
DOT_MIN_VALUE = 60

# Сколько кадров подряд без кружка считаем за окончание раунда
TRACK_MISS_LIMIT = 25
# Пауза между кадрами трекинга (сек)
TRACK_SLEEP = 0.02


class Carpenter:
    def __init__(self, logger: Logger, window: Window):
        self.logger = logger
        self.window = window

    def find_wood_region(self, screenshot) -> tuple | None:
        """Находит область деревянной заготовки по цвету. Возвращает bbox
        (x1, y1, x2, y2) в координатах скриншота (= client-координатах окна),
        либо None, если дерева на экране нет."""
        hsv = cv2.cvtColor(screenshot, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, WOOD_HSV_LOW, WOOD_HSV_HIGH)

        n, _, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
        if n <= 1:
            return None

        # Крупнейший блоб (без фона, индекс 0)
        idx = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
        area = stats[idx, cv2.CC_STAT_AREA]
        if area < WOOD_MIN_AREA:
            return None

        x = stats[idx, cv2.CC_STAT_LEFT]
        y = stats[idx, cv2.CC_STAT_TOP]
        w = stats[idx, cv2.CC_STAT_WIDTH]
        h = stats[idx, cv2.CC_STAT_HEIGHT]
        return int(x), int(y), int(x + w), int(y + h)

    def find_dot(self, screenshot, region: tuple) -> tuple | None:
        """Внутри области дерева ищет кружок — круглый блоб, цвет которого
        отличается от дерева (ловит красный/серый/зелёный). Возвращает центр
        (x, y) в координатах скриншота или None."""
        x1, y1, x2, y2 = region
        roi = screenshot[y1:y2, x1:x2]
        if roi.size == 0:
            return None

        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
        wood = cv2.inRange(hsv, WOOD_HSV_LOW, WOOD_HSV_HIGH)
        # "Не дерево" и при этом достаточно яркое (не тень)
        bright = cv2.inRange(hsv, np.array([0, 0, DOT_MIN_VALUE], dtype=np.uint8),
                             np.array([179, 255, 255], dtype=np.uint8))
        mask = cv2.bitwise_and(cv2.bitwise_not(wood), bright)

        # Убираем мелкий шум и замыкаем кружок
        kernel = np.ones((3, 3), np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)

        n, labels, stats, centroids = cv2.connectedComponentsWithStats(mask, 8)

        best = None
        best_circ = DOT_MIN_CIRCULARITY
        for i in range(1, n):
            area = stats[i, cv2.CC_STAT_AREA]
            if area < DOT_MIN_AREA or area > DOT_MAX_AREA:
                continue

            w = stats[i, cv2.CC_STAT_WIDTH]
            h = stats[i, cv2.CC_STAT_HEIGHT]
            if h == 0:
                continue

            aspect = w / h
            if aspect < DOT_ASPECT_MIN or aspect > DOT_ASPECT_MAX:
                continue

            # Круглость по контуру блоба — отделяет кружок от стамески/прочего
            comp = (labels == i).astype(np.uint8)
            contours, _ = cv2.findContours(comp, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            if not contours:
                continue
            cnt = max(contours, key=cv2.contourArea)
            perimeter = cv2.arcLength(cnt, True)
            if perimeter == 0:
                continue
            circularity = 4 * math.pi * cv2.contourArea(cnt) / (perimeter * perimeter)

            if circularity > best_circ:
                best_circ = circularity
                cx, cy = centroids[i]
                best = (int(x1 + cx), int(y1 + cy))

        return best

    def run_round(self, active: threading.Event, stop: threading.Event) -> bool:
        """Если на экране токарка — ведёт курсор за кружком, пока тот не пропадёт.
        Возвращает True, если токарка была активна (дерево найдено), иначе False."""
        screenshot = self.window.capture_window()
        region = self.find_wood_region(screenshot)
        if region is None:
            return False

        self.logger.info("Дерево найдено — начинаю трекинг кружка")
        self.window.set_focus()

        misses = 0
        while active.is_set() and not stop.is_set():
            screenshot = self.window.capture_window()
            dot = self.find_dot(screenshot, region)

            if dot is not None:
                misses = 0
                self.window.move_to(dot[0], dot[1], duration=0.05, steps=6)
            else:
                misses += 1
                if misses > TRACK_MISS_LIMIT:
                    break

            time.sleep(TRACK_SLEEP)

        self.logger.info("Трекинг кружка завершён")
        return True