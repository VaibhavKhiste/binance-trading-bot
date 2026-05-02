"""
logging_config.py
Centralised logging: rotating file handler + coloured console output.
"""
import logging
import logging.handlers
from pathlib import Path

LOG_DIR  = Path(__file__).parent.parent / "logs"
LOG_FILE = LOG_DIR / "trading_bot.log"
LOG_FMT  = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
DATE_FMT = "%Y-%m-%d %H:%M:%S"


class _ColourFormatter(logging.Formatter):
    COLOURS = {
        logging.DEBUG:    "\033[36m",
        logging.INFO:     "\033[32m",
        logging.WARNING:  "\033[33m",
        logging.ERROR:    "\033[31m",
        logging.CRITICAL: "\033[35m",
    }
    RESET = "\033[0m"

    def format(self, record):
        colour = self.COLOURS.get(record.levelno, self.RESET)
        record.levelname = f"{colour}{record.levelname}{self.RESET}"
        return super().format(record)


def setup_logging(level: str = "INFO") -> logging.Logger:
    """Configure root logger. Safe to call multiple times."""
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    numeric = getattr(logging, level.upper(), logging.INFO)
    root = logging.getLogger()
    root.setLevel(numeric)

    if root.handlers:
        return root

    # Rotating file — plain text
    fh = logging.handlers.RotatingFileHandler(
        LOG_FILE, maxBytes=5*1024*1024, backupCount=3, encoding="utf-8"
    )
    fh.setLevel(numeric)
    fh.setFormatter(logging.Formatter(LOG_FMT, datefmt=DATE_FMT))
    root.addHandler(fh)

    # Console — coloured
    ch = logging.StreamHandler()
    ch.setLevel(numeric)
    ch.setFormatter(_ColourFormatter(LOG_FMT, datefmt=DATE_FMT))
    root.addHandler(ch)

    return root
