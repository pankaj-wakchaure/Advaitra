import json
import os

import psycopg
from redis import Redis

from workers.celery_worker.celery_app import celery_app
from workers.celery_worker.groww_executor import GrowwExecutor

executor = GrowwExecutor()


def _db_conn():
    raw = os.getenv("DATABASE_URL", "postgresql+psycopg://advaitra:advaitra@localhost:5432/advaitra")
    dsn = raw.replace("postgresql+psycopg://", "postgresql://")
    return psycopg.connect(dsn)


def _redis():
    return Redis.from_url(os.getenv("REDIS_URL", "redis://localhost:6379/0"), decode_responses=True)


@celery_app.task(bind=True, max_retries=3)
def dispatch_order_task(self, order_id: int):
    try:
        with _db_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT symbol, side, qty FROM orders WHERE id=%s", (order_id,))
                row = cur.fetchone()
                if not row:
                    return {"order_id": order_id, "status": "missing"}

                symbol, side, qty = row
                status, broker_ref = executor.execute(symbol, side, qty)

                cur.execute("UPDATE orders SET status=%s WHERE id=%s", (status, order_id))
                cur.execute(
                    "INSERT INTO audit_logs (actor, action, details, created_at) VALUES (%s, %s, %s, NOW())",
                    ("system", "ORDER_DISPATCH", f"order_id={order_id}, status={status}, broker_ref={broker_ref}, broker=GROWW"),
                )
                conn.commit()

        _redis().publish(
            "exec.orders.status.global",
            json.dumps({"event_type": "order.status.v1", "order_id": order_id, "status": status, "broker": "GROWW"}),
        )
        return {"order_id": order_id, "status": status}
    except Exception as exc:
        raise self.retry(exc=exc, countdown=3)
