import os

from celery import Celery

from .services.submissions import run_grading

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

celery_app = Celery("campusclaw", broker=REDIS_URL, backend=REDIS_URL)
celery_app.conf.update(
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_track_started=True,
    broker_connection_retry_on_startup=True,
)

_WORKER_APP = None


def _worker_app():
    """每个 Celery 子进程只建一次 Flask app，避免每次任务新建引擎耗尽数据库连接。"""
    global _WORKER_APP
    if _WORKER_APP is None:
        from . import create_app

        _WORKER_APP = create_app()
    return _WORKER_APP


@celery_app.task(bind=True, max_retries=2, name="campusclaw.grade_submission")
def grade_submission_task(self, submission_id):
    app = _worker_app()
    with app.app_context():
        try:
            run_grading(submission_id)
        except Exception as exc:  # noqa: BLE001
            if self.request.retries < 2:
                countdown = 5 if self.request.retries == 0 else 20
                raise self.retry(exc=exc, countdown=countdown)
            from .extensions import db
            from .models import Submission

            submission = db.session.get(Submission, submission_id)
            if submission is not None and submission.status in {"pending", "grading"}:
                submission.status = "failed"
                submission.error_message = str(exc)[:500]
                db.session.commit()
            raise
