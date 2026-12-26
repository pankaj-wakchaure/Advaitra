from celery import Celery

from app.config import settings

celery_client = Celery("advaitra_client", broker=settings.redis_url, backend=settings.redis_url)


def queue_order_dispatch(order_id: int) -> None:
    celery_client.send_task("workers.celery_worker.tasks.dispatch_order_task", args=[order_id])
