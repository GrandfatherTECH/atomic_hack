import json
from datetime import datetime, timedelta

import redis
from rq import Queue
from .config import Config
from .logger import setup_logger


class TaskQueue:
    """
    Класс для инициализации и работы с очередью задач Redis + RQ
    """
    
    def __init__(self):
        self.logger = setup_logger(self.__class__.__name__)
        self.redis_conn = None
        self.queue = None
        self._connect()
    
    def _connect(self):
        """
        Подключение к Redis и инициализация очереди
        """
        try:
            # Подключение к Redis
            self.redis_conn = redis.from_url(Config.REDIS_URL)
            
            # Создание очереди
            self.queue = Queue(connection=self.redis_conn)
            
            self.logger.info(f"Successfully connected to Redis at {Config.REDIS_URL} and initialized task queue")
            
        except Exception as e:
            self.logger.error(f"Error connecting to Redis or initializing queue: {str(e)}")
            raise
    
    def get_redis_connection(self):
        """
        Возвращает соединение с Redis
        """
        if not self.redis_conn:
            self._connect()
        return self.redis_conn
    
    def get_queue(self):
        """
        Возвращает объект очереди
        """
        if not self.queue:
            self._connect()
        return self.queue
    
    def enqueue_task(self, func, *args, **kwargs):
        """
        Добавить задачу в очередь
        
        Args:
            func: Функция для выполнения
            *args: Аргументы функции
            **kwargs: Ключевые аргументы функции
        
        Returns:
            rq.job.Job: Объект задачи
        """
        try:
            queue = self.get_queue()
            
            # Добавляем задачу в очередь
            job = queue.enqueue(func, *args, **kwargs)
            
            self.logger.info(f"Task {func.__name__} enqueued with job ID: {job.id}")
            return job
        except Exception as e:
            self.logger.error(f"Error enqueuing task: {str(e)}")
            raise

    def enqueue_task_in(self, time_delta: timedelta, func, *args, **kwargs):
        """Schedule a task to run after a specific timedelta."""
        try:
            queue = self.get_queue()
            job = queue.enqueue_in(time_delta, func, *args, **kwargs)
            eta = datetime.utcnow() + time_delta
            self.logger.info(
                "Task %s scheduled in %s (executes at %s) with job ID: %s",
                func.__name__,
                time_delta,
                eta.isoformat(),
                job.id,
            )
            return job
        except Exception as e:
            self.logger.error(f"Error scheduling task in {time_delta}: {str(e)}")
            raise

    def enqueue_task_at(self, run_at: datetime, func, *args, **kwargs):
        """Schedule a task to run at an absolute datetime."""
        try:
            queue = self.get_queue()
            job = queue.enqueue_at(run_at, func, *args, **kwargs)
            self.logger.info(
                "Task %s scheduled at %s with job ID: %s",
                func.__name__,
                run_at.isoformat(),
                job.id,
            )
            return job
        except Exception as e:
            self.logger.error(f"Error scheduling task at {run_at}: {str(e)}")
            raise

    def fetch_task_state(self, job_id: str):
        """Получить подробный статус задачи с учетом данных Redis и RQ"""
        try:
            redis_conn = self.get_redis_connection()
            raw_state = redis_conn.get(f"task:{job_id}")

            if raw_state:
                try:
                    state = json.loads(raw_state)
                except json.JSONDecodeError:
                    self.logger.warning(f"Invalid task status payload for {job_id}, falling back to queue state")
                else:
                    state.setdefault("task_id", job_id)
                    return state

            job = self.get_queue().fetch_job(job_id)
            if job:
                status = job.get_status()
                meta_message = None
                error_message = None
                
                try:
                    meta_message = job.meta.get("message") if job.meta else None
                except Exception:
                    meta_message = None
                
                # If the job failed, get the exception info
                if status == "failed":
                    try:
                        error_message = job.exc_info
                    except Exception:
                        error_message = "Job failed but exception info not available"

                return {
                    "task_id": job_id,
                    "status": status,
                    "progress": 0.0,
                    "stage": "queued" if status == "queued" else "unknown",
                    "message": meta_message or "Task found but no detailed status available",
                    "error": error_message if status == "failed" else None,
                    "updated_at": datetime.utcnow().isoformat(),
                }

            return None
        except Exception as e:
            self.logger.error(f"Error fetching task state for {job_id}: {str(e)}")
            raise
    
    def get_job_status(self, job_id):
        """
        Получить статус задачи по ID
        
        Args:
            job_id: ID задачи
        
        Returns:
            str: Статус задачи (started, finished, failed, deferred, scheduled, queued)
        """
        try:
            queue = self.get_queue()
            job = queue.fetch_job(job_id)
            
            if job:
                return job.get_status()
            else:
                self.logger.warning(f"Job with ID {job_id} not found")
                return None
        except Exception as e:
            self.logger.error(f"Error getting job status: {str(e)}")
            raise
    
    def get_job_result(self, job_id):
        """
        Получить результат выполнения задачи
        
        Args:
            job_id: ID задачи
        
        Returns:
            Результат выполнения задачи
        """
        try:
            queue = self.get_queue()
            job = queue.fetch_job(job_id)
            
            if job:
                return job.result
            else:
                self.logger.warning(f"Job with ID {job_id} not found")
                return None
        except Exception as e:
            self.logger.error(f"Error getting job result: {str(e)}")
            raise


# Глобальный экземпляр очереди задач
task_queue = TaskQueue()