import os
import time
from celery import Celery


REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

# создаем приложение селери с динамическим адресом
celery_app = Celery(
    "worker",
    broker=REDIS_URL,
    backend=REDIS_URL
)

@celery_app.task
def send_notification_task(task_title: str):
    time.sleep(5)  # имитация работы
    print(f"[CELERY] новая задача '{task_title}' создана")
    return "OK"