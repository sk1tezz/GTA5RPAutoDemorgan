from logging import Formatter


class ColoredFormatter(Formatter):
    COLORS = {
        'DEBUG': '\033[94m', 'INFO': '\033[92m', 'WARNING': '\033[93m',
        'ERROR': '\033[91m', 'CRITICAL': '\033[95m'
    }

    def format(self, record):
        log_fmt = (f"{self.COLORS.get(record.levelname, '')}[%(asctime)s] %(levelname)s "
                   f"[%(name)s]: %(message)s\033[0m")
        formatter = Formatter(log_fmt, datefmt='%Y-%m-%d %H:%M:%S')
        return formatter.format(record)