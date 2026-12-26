from celery import Celery
from pydantic_settings import BaseSettings, SettingsConfigDict


class WorkerSettings(BaseSettings):
    redis_url: str = "redis://localhost:6379/0"
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = WorkerSettings()

celery_app = Celery("advaitra_worker", broker=settings.redis_url, backend=settings.redis_url)
celery_app.conf.task_acks_late = True
celery_app.conf.task_default_retry_delay = 5
celery_app.conf.task_routes = {"workers.celery_worker.tasks.dispatch_order_task": {"queue": "orders"}}
