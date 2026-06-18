from logging import Logger
import random
import time

from modules.window import Window, send_click

# Порог для детекта кружка №1, по которому стартует проход
START_THRESHOLD = 0.8
# Порог для поиска координат всех кружков
LOCATE_THRESHOLD = 0.8
# Диапазон случайной задержки между кликами (сек)
CLICK_DELAY = (0.1, 0.3)


class Embroidery:
    def __init__(self, logger: Logger, window: Window, templates: dict):
        self.logger = logger
        self.window = window
        self.templates: dict = templates

    def build_click_order(self) -> list[str]:
        """Порядок кликов: 1,2, 2,3, 3,4, ... 19,20 -> 1,2,2,3,3,...,19,20."""
        keys = sorted(self.templates, key=int)

        order: list[str] = []
        for i in range(len(keys) - 1):
            order.append(keys[i])
            order.append(keys[i + 1])
        return order

    def locate_all(self) -> dict | None:
        """Находит координаты всех кружков один раз. Возвращает {key: (x, y)}
        или None, если хотя бы один кружок не найден."""
        positions: dict[str, tuple[int, int]] = {}

        for key in sorted(self.templates, key=int):
            x, y = self.window.find_template(self.templates[key], threshold=LOCATE_THRESHOLD)
            if x is None:
                self.logger.warning(f"Кружок {key} не найден (threshold={LOCATE_THRESHOLD})")
                return None
            positions[key] = (x, y)

        return positions

    def run_round(self) -> bool:
        """Один проход мини-игры. True, если проход выполнен."""
        # 1. Стартуем, только если виден кружок №1
        start_x, _ = self.window.find_template(self.templates["1"], threshold=START_THRESHOLD)
        if start_x is None:
            return False

        # 2. Кэшируем координаты всех кружков ДО кликов (после клика игра рисует
        # линию поверх кружка, и повторный поиск был бы ненадёжен)
        positions = self.locate_all()
        if positions is None:
            return False

        self.logger.info("Кружок 1 найден — начинаю проход")

        # 3. Фокус на окне игры один раз
        self.window.set_focus()

        # 4. Кликаем по порядку
        for key in self.build_click_order():
            x, y = positions[key]
            self.window.move_to(x, y, duration=0.08, steps=10)
            send_click()
            time.sleep(random.uniform(*CLICK_DELAY))

        self.logger.info("Проход завершён")
        return True