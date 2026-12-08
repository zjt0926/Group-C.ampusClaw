# 观测面板与指标口径 · 交付验证阶段

> 记录日期：2026-12-08
> 入口：教师端「审计与统计」页 `/teacher/audit` 顶部三张图；指标 `/metrics`；面板数据 `/api/observability/summary?minutes=15`

## 一、指标命名与口径

| 指标 | 维度 | 来源 | 说明 |
| --- | --- | --- | --- |
| `skill_invocations_total` | `skill`、`status` | `audit_logs` 聚合 | 技能调用次数；`status=success` 之外计入失败 |
| 错误率 | 面板现算 | `failures / total` | 不单独上报错误率，避免口径漂移 |
| `api_request_duration_ms` | `le` 直方图 | `audit_logs.duration_ms` | 仅统计 `/api/` 请求；面板展示近 15 分钟 P95 |
| `task_queue_depth` | 无 | Redis `llen celery`；不可用时回退未完成提交数 | 与 P95 并排展示 |
| `pending_submissions` | 无 | `submissions.status in (pending, grading)` | 批改积压 |

技能命名沿用前序阶段日志口径：`tutor_hint` / `homework_grade` / `wrong_explain` / `care_chat`。

## 二、面板三张图

1. **三个技能调用量**：按分钟分线的 `tutor_hint`、`homework_grade`、`wrong_explain` 调用量。
2. **每技能错误率**：三根柱状图，超过 1% 标红。
3. **接口 P95 与任务队列深度并排**：左侧 P95 折线（毫秒），右侧队列深度柱与当前 `pending_submissions` 数字。

数据由 `app/observability.py` 从 `audit_logs` 与 `submissions` 聚合，跨 gunicorn 多 worker 一致；页面刷新按钮同时刷新三张图。2026-12-08 用浏览器登录 `teacher_a` 打开 `/teacher/audit` 验证：三个 `canvas` 均存在且像素非空白，页面无 500、无 JS 错误提示；截图见 `reports/audit-panel.jpg`。

2026-12-08 实测 `/metrics` 输出（节选，完整输出在终端可复跑）：

```
# TYPE skill_invocations_total counter
skill_invocations_total{skill="tutor_hint",status="success"} 1
skill_invocations_total{skill="wrong_explain",status="success"} 1
skill_invocations_total{skill="learning_profile",status="success"} 1
skill_invocations_total{skill="homework_grade",status="success"} 9228
# TYPE api_request_duration_ms histogram
api_request_duration_ms_bucket{le="100"} 51456
api_request_duration_ms_bucket{le="+Inf"} 51802
api_request_duration_ms_count 51802
# TYPE task_queue_depth gauge
task_queue_depth 0
pending_submissions 0
```

## 三、告警规则

- **观察量**：任一技能在最近 5 分钟窗口内的错误率。
- **持续条件**：连续 2 次评估（默认每 60 秒一次）高于 1%。
- **动作**：POST 到 `ALERT_WEBHOOK_URL`，载荷包含技能、窗口、失败数、错误率与面板链接；同一事件只通知一次，回落后复位。
- **脚本**：`scripts/alert_eval.py`；接收器 `scripts/alert_sink.py`；演练 `scripts/alert_drill.py`。

真实触发记录见 `reports/alert-drill.md`：坏网关持续制造 `tutor_hint` 失败，第 125 秒送达通知，`delivery_status=200`。

## 四、复跑命令

```bash
curl http://localhost:8000/metrics
curl "http://localhost:8000/api/observability/summary?minutes=15"
python scripts/alert_eval.py --webhook-url http://127.0.0.1:8012/alert
python scripts/alert_drill.py
```

设置 `OPS_TOKEN` 后，`/metrics` 与 `/api/observability/summary` 需要请求头 `X-Ops-Token`；默认不设，便于本机演示。
