"""运维观测接口：Prometheus 指标与面板聚合数据。

只暴露聚合计数，不含学生个人数据；设置 OPS_TOKEN 后需带 X-Ops-Token 头。
"""
from flask import Blueprint, Response, current_app, jsonify, request

from ..auth import json_error
from ..observability import prometheus_text, summary

bp = Blueprint("observability_api", __name__)


def _authorized():
    token = current_app.config.get("OPS_TOKEN") or ""
    if not token:
        return True
    return request.headers.get("X-Ops-Token") == token


@bp.get("/metrics")
def metrics():
    if not _authorized():
        return json_error("观测接口未授权", 401, "ops_unauthorized")
    return Response(
        prometheus_text(),
        mimetype="text/plain; version=0.0.4; charset=utf-8",
    )


@bp.get("/api/observability/summary")
def observability_summary():
    if not _authorized():
        return json_error("观测接口未授权", 401, "ops_unauthorized")
    try:
        minutes = int(request.args.get("minutes", 15))
    except ValueError:
        return json_error("时间窗参数不合法", 400, "invalid_window")
    if not 5 <= minutes <= 60:
        return json_error("时间窗需在 5—60 分钟之间", 400, "invalid_window")
    return jsonify(summary(minutes))
