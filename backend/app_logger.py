# 'app_logger.py' - класс конфигурации логера приложения.
import logging
from pathlib import Path
from core.program_codes import LogLevel as l


class AppLogger:
    def __init__(self):
        log_dir = Path('logs')
        log_file_path = log_dir / 'program_log.log'
        log_dir.mkdir(parents=True, exist_ok=True)

        logging.basicConfig(
            filename=log_file_path,
            level=logging.INFO,
            format=f'[ %(asctime)s - %(message)s ]',
            datefmt='%Y-%m-%d %H:%M:%S',
            encoding='utf-8'
        )
    # delete web code ??
    @staticmethod
    def create_log_line(internal_code, log_level, description = 'none', web_code = 'none'):
        message = f'{log_level.upper()} - {internal_code} - {description} - web_code: {web_code}'

        match log_level.upper():
            case l.INFO:
                logging.info(message)
            case l.WARNING:
                logging.warning(message)
            case l.ERROR:
                logging.error(message)
            case l.CRITICAL:
                logging.critical(message)
            case _:
                logging.error(f'Unknown log level "{log_level}": {message}')


app_logger = AppLogger()
