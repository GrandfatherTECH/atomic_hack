from urllib.parse import urljoin

import requests
from opensearchpy import OpenSearch

from .config import Config
from .logger import setup_logger


class OpenSearchClient:
    """
    Класс для подключения и работы с OpenSearch
    """
    
    def __init__(self):
        self.logger = setup_logger(self.__class__.__name__)
        self.client = None
        self._connect()
    
    def _connect(self):
        """
        Подключение к OpenSearch
        """
        import time

        max_retries = Config.OPENSEARCH_MAX_RETRIES
        retry_delay = Config.OPENSEARCH_RETRY_DELAY

        endpoints = []
        primary_url = Config.OPENSEARCH_URL.strip()
        if primary_url:
            endpoints.append(primary_url.rstrip('/'))

        fallback_url = Config.OPENSEARCH_FALLBACK_URL
        if fallback_url:
            normalized_fallback = fallback_url.rstrip('/')
            if normalized_fallback not in endpoints:
                endpoints.append(normalized_fallback)

        for base_url in endpoints:
            healthcheck_url = urljoin(
                base_url.rstrip('/') + '/',
                Config.OPENSEARCH_HEALTHCHECK_PATH.lstrip('/')
            )
            self.logger.info(f"Attempting OpenSearch connection at {base_url}")

            for attempt in range(1, max_retries + 1):
                try:
                    health_response = requests.get(healthcheck_url, timeout=max(retry_delay, 5))
                    health_response.raise_for_status()
                    status = health_response.json().get('status')

                    if status not in {'yellow', 'green'}:
                        self.logger.warning(
                            f"Attempt {attempt}: OpenSearch cluster not ready yet (status={status})."
                        )
                    else:
                        self.client = OpenSearch(
                            hosts=[base_url],
                            use_ssl=False,  # В продакшене лучше использовать SSL
                            verify_certs=False,  # Для тестирования, в продакшене включить
                            ssl_assert_hostname=False,
                            ssl_show_warn=False,
                            timeout=30
                        )

                        if self.client.ping():
                            self.logger.info(f"Successfully connected to OpenSearch at {base_url}")
                            return

                        self.logger.warning(
                            f"Attempt {attempt}: Ping to OpenSearch at {base_url} returned False."
                        )
                        self.client = None

                except requests.RequestException as health_error:
                    self.logger.warning(
                        f"Attempt {attempt}: Health check request to {healthcheck_url} failed: {health_error}"
                    )
                    if self._is_host_resolution_error(health_error):
                        break
                except Exception as connect_error:
                    self.logger.warning(
                        f"Attempt {attempt}: Error connecting to OpenSearch: {connect_error}"
                    )
                    if self._is_host_resolution_error(connect_error):
                        break

                if attempt < max_retries:
                    time.sleep(retry_delay)

            else:
                continue

            self.logger.info(f"Switching to next configured OpenSearch endpoint after failures with {base_url}")

        self.logger.error(
            "Failed to connect to any configured OpenSearch endpoints. Service will continue but with limited functionality."
        )
        # We don't raise an exception here to allow the app to start even if OpenSearch is temporarily unavailable

    @staticmethod
    def _is_host_resolution_error(error: Exception) -> bool:
        message = str(error).lower()
        for marker in (
            'name or service not known',
            'nodename nor servname provided',
            'getaddrinfo failed',
            'temporary failure in name resolution'
        ):
            if marker in message:
                return True
        return False
    
    def get_client(self):
        """
        Возвращает клиент OpenSearch
        """
        if not self.client:
            self._connect()
        return self.client
    
    def create_index(self, index_name: str, mappings: dict = None, settings: dict = None):
        """
        Создание индекса в OpenSearch
        
        Args:
            index_name: Название индекса
            mappings: Схема индекса (опционально)
            settings: Настройки индекса (опционально)
        """
        try:
            client = self.get_client()
            
            index_body = {}
            if settings:
                index_body['settings'] = settings
            if mappings:
                index_body['mappings'] = mappings
            
            if client.indices.exists(index=index_name):
                self.logger.warning(f"Index {index_name} already exists")
                return False
            
            response = client.indices.create(index=index_name, body=index_body)
            self.logger.info(f"Index {index_name} created successfully")
            return response
        except Exception as e:
            self.logger.error(f"Error creating index {index_name}: {str(e)}")
            raise
    
    def insert_document(self, index_name: str, document: dict, doc_id: str = None):
        """
        Вставка документа в индекс
        
        Args:
            index_name: Название индекса
            document: Документ для вставки
            doc_id: ID документа (опционально)
        """
        try:
            client = self.get_client()
            
            response = client.index(
                index=index_name,
                body=document,
                id=doc_id,
                refresh=True  # Обновляем индекс сразу
            )
            
            self.logger.info(f"Document inserted with ID: {response['_id']}")
            return response
        except Exception as e:
            self.logger.error(f"Error inserting document: {str(e)}")
            raise
    
    def search(self, index_name: str, query: dict):
        """
        Поиск по индексу
        
        Args:
            index_name: Название индекса
            query: Поисковый запрос в формате OpenSearch
        """
        try:
            client = self.get_client()
            
            response = client.search(
                index=index_name,
                body=query
            )
            
            self.logger.info(f"Search completed, found {response['hits']['total']['value']} documents")
            return response
        except Exception as e:
            self.logger.error(f"Error searching in index {index_name}: {str(e)}")
            raise


# Глобальный экземпляр клиента OpenSearch
opensearch_client = OpenSearchClient()