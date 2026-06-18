import mss.tools
import mss
import cv2

from states import ColoredFormatter

from datetime import datetime
import logging
import base64
import json

with open("data/templates.json", "r") as json_file:
    TEMPLATES = json.load(json_file)


def get_logger(name: str, stream: bool = True, file: bool = True):
    handlers = []

    if stream:
        stream_handler = logging.StreamHandler()
        stream_handler.setFormatter(ColoredFormatter())
        handlers.append(stream_handler)

    if file:
        file_handler = logging.FileHandler(f'logs/{datetime.now().strftime("%d-%m-%Y-%H-%M-%S")}.log', encoding='utf-8')
        file_handler.setFormatter(logging.Formatter("[%(asctime)s] %(levelname)s [%(name)s]: %(message)s", datefmt='%Y-%m-%d %H:%M:%S'))
        handlers.append(file_handler)

    logging.basicConfig(level=logging.INFO, handlers=handlers)
    return logging.getLogger(name)


def get_template_name_from_base64(template_base64: str) -> str | None:
    for template_name, template_img in TEMPLATES.items():
        if template_img == template_base64:
            return template_name
    return None


def img_to_base64(img) -> str:
    _, buffer = cv2.imencode(".png", img)

    b64 = base64.b64encode(buffer).decode("utf-8")
    return b64


def take_screenshot(file_path: str) -> bool:
    try:
        with mss.mss() as sct:
            monitor = sct.monitors[1]
            sct_img = sct.grab(monitor)
            mss.tools.to_png(sct_img.rgb, sct_img.size, output=file_path)
            return True
    except Exception:
        return False