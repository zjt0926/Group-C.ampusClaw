"""运行观测：技能调用量、错误率、接口 P95 与任务队列深度。

指标从 audit_logs 与 submissions 聚合，跨 gunicorn 多 worker 仍然一致；
错误率不单独上报，由调用量与失败量在面板上现算。
"""
from datetime import datetime, timedelta

from sqlalchemy import func, or_

from .extensions import db
from .models import AuditLog, Submission

SKILL_ORDER = ["tutor_hint", "homework_grade", "wrong_explain", "care_chat"]
SKILL_LABELS = {
    "tutor_hint": "解题引导",
    "homework_grade": "作业批改",
    "wrong_explain": "错题讲解",
    "care_chat": "关怀式对话",
    "learning_profile": "学习画像",
}
FAILURE_STATUSES = {"failed", "error", "timeout"}
API_PREFIXES = ("GET /api/", "POST /api/", "PUT /api/", "PATCH /api/", "DELETE /api/")


def _window_start(minutes):
    return datetime.utcnow() - timedelta(minutes=max(1, int(minutes)))


def _skill_row(skill):
    return {
        "skill": skill,
        "label": SKILL_LABELS.get(skill, skill),
        "total": 0,
        "failures": 0,
        "error_rate": None,
    }


def skill_summary(minutes=15):
    rows = (
        db.session.query(AuditLog.skill, AuditLog.status, func.count(AuditLog.id))
        .filter(AuditLog.created_at >= _window_start(minutes), AuditLog.skill.isnot(None))
        .group_by(AuditLog.skill, AuditLog.status)
        .all()
    )
    data = {skill: _skill_row(skill) for skill in SKILL_ORDER}
    for skill, status, count in rows:
        entry = data.setdefault(skill, _skill_row(skill))
        entry["total"] += int(count or 0)
        if status in FAILURE_STATUSES:
            entry["failures"] += int(count or 0)
    for entry in data.values():
        if entry["total"]:
            entry["error_rate"] = round(entry["failures"] / entry["total"], 4)
    return sorted(data.values(), key=lambda item: item["skill"])


def skill_series(minutes=15):
    minutes = max(1, int(minutes))
    now = datetime.utcnow().replace(second=0, microsecond=0)
    buckets = [now - timedelta(minutes=offset) for offset in range(minutes - 1, -1, -1)]
    rows = (
        db.session.query(AuditLog.skill, AuditLog.status, AuditLog.created_at)
        .filter(AuditLog.created_at >= buckets[0], AuditLog.skill.isnot(None))
        .all()
    )
    data = {
        skill: {
            "skill": skill,
            "label": SKILL_LABELS.get(skill, skill),
            "points": [
                {"time": bucket.strftime("%H:%M"), "count": 0, "failures": 0, "error_rate": None}
                for bucket in buckets
            ],
        }
        for skill in SKILL_ORDER
    }
    index = {bucket.replace(second=0, microsecond=0): pos for pos, bucket in enumerate(buckets)}
    for skill, status, created_at in rows:
        pos = index.get(created_at.replace(second=0, microsecond=0))
        if pos is None:
            continue
        point = data.setdefault(skill, {"skill": skill, "label": skill, "points": [
            {"time": bucket.strftime("%H:%M"), "count": 0, "failures": 0, "error_rate": None}
            for bucket in buckets
        ]})["points"][pos]
        point["count"] += 1
        if status in FAILURE_STATUSES:
            point["failures"] += 1
    for entry in data.values():
        for point in entry["points"]:
            if point["count"]:
                point["error_rate"] = round(point["failures"] / point["count"], 4)
    return [data[skill] for skill in SKILL_ORDER]


def _p95(values):
    if not values:
        return None
    ordered = sorted(values)
    index = min(len(ordered) - 1, int(round(0.95 * (len(ordered) - 1))))
    return int(ordered[index])


def api_latency(minutes=15):
    minutes = max(1, int(minutes))
    rows = (
        db.session.query(AuditLog.action, AuditLog.duration_ms, AuditLog.created_at)
        .filter(AuditLog.created_at >= _window_start(minutes))
        .filter(or_(*[AuditLog.action.like(f"{prefix}%") for prefix in API_PREFIXES]))
        .all()
    )
    now = datetime.utcnow().replace(second=0, microsecond=0)
    buckets = [now - timedelta(minutes=offset) for offset in range(minutes - 1, -1, -1)]
    grouped = {bucket: [] for bucket in buckets}
    for _action, duration, created_at in rows:
        key = created_at.replace(second=0, microsecond=0)
        if key in grouped:
            grouped[key].append(int(duration or 0))
    series = [
        {"time": bucket.strftime("%H:%M"), "p95_ms": _p95(grouped[bucket])}
        for bucket in buckets
    ]
    return {"p95_ms": _p95([int(row[1] or 0) for row in rows]), "series": series, "samples": len(rows)}


def queue_depth():
    pending = Submission.query.filter(Submission.status.in_(("pending", "grading"))).count()
    redis_len = None
    try:
        import redis
        from flask import current_app

        client = redis.Redis.from_url(
            current_app.config["REDIS_URL"], socket_connect_timeout=1, socket_timeout=1
        )
        redis_len = int(client.llen("celery"))
    except Exception:  # noqa: BLE001
        redis_len = None
    return {
        "pending_submissions": int(pending),
        "redis_queue": redis_len,
        "depth": redis_len if redis_len is not None else int(pending),
    }


def summary(minutes=15):
    minutes = max(1, int(minutes))
    return {
        "window_minutes": minutes,
        "skills": skill_summary(minutes),
        "skill_series": skill_series(minutes),
        "api": api_latency(minutes),
        "queue": queue_depth(),
        "generated_at": datetime.utcnow().isoformat() + "Z",
    }


def prometheus_text():
    lines = [
        "# HELP skill_invocations_total 技能调用次数（按技能与状态）",
        "# TYPE skill_invocations_total counter",
    ]
    rows = (
        db.session.query(AuditLog.skill, AuditLog.status, func.count(AuditLog.id))
        .filter(AuditLog.skill.isnot(None))
        .group_by(AuditLog.skill, AuditLog.status)
        .all()
    )
    for skill, status, count in rows:
        lines.append(
            f'skill_invocations_total{{skill="{skill}",status="{status}"}} {int(count or 0)}'
        )

    durations = [
        int(row[0] or 0)
        for row in db.session.query(AuditLog.duration_ms)
        .filter(or_(*[AuditLog.action.like(f"{prefix}%") for prefix in API_PREFIXES]))
        .all()
    ]
    bounds = [50, 100, 200, 400, 800, 1600, 3200]
    lines.extend(
        [
            "# HELP api_request_duration_ms 接口耗时直方图",
            "# TYPE api_request_duration_ms histogram",
        ]
    )
    for bound in bounds:
        count = sum(1 for value in durations if value <= bound)
        lines.append(f'api_request_duration_ms_bucket{{le="{bound}"}} {count}')
    lines.append(f'api_request_duration_ms_bucket{{le="+Inf"}} {len(durations)}')
    lines.append(f"api_request_duration_ms_sum {sum(durations)}")
    lines.append(f"api_request_duration_ms_count {len(durations)}")

    queue = queue_depth()
    lines.extend(
        [
            "# HELP task_queue_depth 批改任务队列深度",
            "# TYPE task_queue_depth gauge",
            f"task_queue_depth {queue['depth']}",
            "# HELP pending_submissions 未完成批改的提交数",
            "# TYPE pending_submissions gauge",
            f"pending_submissions {queue['pending_submissions']}",
        ]
    )
    return "\n".join(lines) + "\n"
