import os
from pathlib import Path

from dotenv import load_dotenv


# Загрузка переменных окружения из .env файла
load_dotenv()


class Config:
    """Класс для хранения конфигурационных переменных"""
    
    # Data directory - use absolute path based on working directory
    DATA_DIR = Path(os.getenv('DATA_DIR', '/app/data')).resolve()
    PROJECTS_DIR = DATA_DIR / "projects"
    
    # Подключение к OpenSearch
    OPENSEARCH_URL = os.getenv('OPENSEARCH_URL', 'http://localhost:9200')
    OPENSEARCH_MAX_RETRIES = int(os.getenv('OPENSEARCH_MAX_RETRIES', '30'))
    OPENSEARCH_RETRY_DELAY = float(os.getenv('OPENSEARCH_RETRY_DELAY', '5'))
    OPENSEARCH_HEALTHCHECK_PATH = os.getenv('OPENSEARCH_HEALTHCHECK_PATH', '/_cluster/health?wait_for_status=yellow&timeout=30s')
    OPENSEARCH_FALLBACK_URL = os.getenv('OPENSEARCH_FALLBACK_URL', '').strip()
    
    # Подключение к Redis
    REDIS_URL = os.getenv('REDIS_URL', 'redis://localhost:6379/0')
    
    # Ключ для Viberouter
    VIBEROUTER_KEY = os.getenv('VIBEROUTER_KEY', '')
    
    # Доступные модели для генерации
    AVAILABLE_MODELS = [
        'deepseek-r1t2-chimera',  # Reasoning модель (основная)
        'llama-3.1-8b-instruct-fp8',  # Быстрая модель (фоллбэк)
        'qwen2.5-72b-instruct-fp8',  # Мощная модель (альтернатива)
    ]
    
    # Модель по умолчанию
    DEFAULT_MODEL = os.getenv('DEFAULT_MODEL', 'llama-3.1-8b-instruct-fp8')
    FALLBACK_MODEL = os.getenv('FALLBACK_MODEL', 'llama-3.1-8b-instruct-fp8')
    
    # Дополнительные конфигурационные параметры
    DEBUG = os.getenv('DEBUG', 'False').lower() == 'true'
    LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')
    
    # Проверка обязательных переменных
    @classmethod
    def validate(cls):
        """Проверяет наличие обязательных переменных окружения"""
        # VIBEROUTER_KEY is optional for local/dev environments; requiring it
        # prevents the API from starting when users don't need Viber integration.
        required_vars = ['OPENSEARCH_URL', 'REDIS_URL']
        missing_vars = []
        
        for var in required_vars:
            if not getattr(cls, var):
                missing_vars.append(var)
        
        if missing_vars:
            raise ValueError(f"Отсутствуют обязательные переменные окружения: {', '.join(missing_vars)}")


# Валидация конфигурации при импорте
Config.validate()
