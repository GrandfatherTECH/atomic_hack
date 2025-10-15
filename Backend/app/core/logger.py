import logging
import sys
from datetime import datetime
import os


def setup_logger(name: str = __name__) -> logging.Logger:
    """
    Настройка логгера с форматированием времени и уровня
    
    Args:
        name: Имя логгера (по умолчанию - имя текущего модуля)
    
    Returns:
        logging.Logger: Настроенный экземпляр логгера
    """
    # Создаем логгер
    logger = logging.getLogger(name)
    
    # Устанавливаем уровень логирования из переменной окружения или по умолчанию
    log_level = os.getenv('LOG_LEVEL', 'INFO')
    logger.setLevel(getattr(logging, log_level.upper(), logging.INFO))
    
    # Проверяем, не был ли уже добавлен обработчик (чтобы избежать дублирования)
    if logger.handlers:
        return logger
    
    # Создаем форматтер с меткой времени и уровнем
    formatter = logging.Formatter(
        fmt='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # Создаем обработчик для вывода в консоль
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    
    # Создаем директорию для логов, если она не существует
    logs_dir = "logs"
    os.makedirs(logs_dir, exist_ok=True)
    
    # Создаем обработчик для записи в файл (опционально)
    file_handler = logging.FileHandler(f'{logs_dir}/app_{datetime.now().strftime("%Y%m%d")}.log')
    file_handler.setFormatter(formatter)
    
    # Добавляем обработчики к логгеру
    logger.addHandler(console_handler)
    logger.addHandler(file_handler)
    
    return logger


# Глобальный логгер по умолчанию
default_logger = setup_logger()

if __name__ == "__main__":
    # Пример использования логгера
    logger = setup_logger("test_logger")
    logger.debug("Это сообщение уровня DEBUG")
    logger.info("Это сообщение уровня INFO")
    logger.warning("Это сообщение уровня WARNING")
    logger.error("Это сообщение уровня ERROR")
    logger.critical("Это сообщение уровня CRITICAL")