import threading
import time

import utils
from modules.window import Window
from modules.embroidery import Embroidery
from modules.overlay import StatusOverlay
from modules.hotkey import hotkey_listener

# Имя процесса игры — окно ищется по нему (заголовок RAGE MP ненадёжен).
# Можно указать и обычный заголовок окна, если оканчивается не на .exe.
WINDOW_TITLE = "GTA5.exe"


def worker(logger, active: threading.Event, stop: threading.Event):
    """Пока активен — непрерывно ждёт кружок 1 и прогоняет проход.
    Окно ищется лениво. Деактивация — повторным Insert."""
    window = None
    embroidery = None
    was_active = False
    last_heartbeat = 0.0

    while not stop.is_set():
        if not active.is_set():
            if was_active:
                logger.info("Деактивирован")
                was_active = False
            time.sleep(0.1)
            continue

        if not was_active:
            logger.info("Активирован — жду кружок 1...")
            was_active = True
            last_heartbeat = time.time()

        try:
            # Лениво находим окно игры при первой активации
            if window is None:
                logger.info(f"Ищу окно {WINDOW_TITLE!r}...")
                window = Window(logger, utils.TEMPLATES, WINDOW_TITLE, timeout=30)
                embroidery = Embroidery(logger, window, utils.TEMPLATES)
                logger.info("Окно найдено")

            # run_round вернёт False, если кружок 1 не виден — просто ждём дальше
            if not embroidery.run_round():
                if time.time() - last_heartbeat > 5:
                    logger.info("Активен, жду кружок 1...")
                    last_heartbeat = time.time()
        except Exception as e:
            logger.error(f"Ошибка в воркере: {e}")
            # Сбрасываем окно — на следующей итерации найдём заново
            window = None
            embroidery = None
            time.sleep(0.5)

        time.sleep(0.05)


def main():
    logger = utils.get_logger("AutoDemorgan", file=False)

    active = threading.Event()
    stop = threading.Event()

    threading.Thread(
        target=hotkey_listener, args=(active, stop), daemon=True
    ).start()
    threading.Thread(
        target=worker, args=(logger, active, stop), daemon=True
    ).start()

    logger.info("AutoDemorgan запущен. Insert — вкл/выкл.")

    StatusOverlay(active, stop).run()

    stop.set()


if __name__ == "__main__":
    main()