# 告警真实触发记录 · 第 10 课

> 记录日期：2026-12-08
> 判定：`tutor_hint` 错误率在 5 分钟窗口内连续 2 次评估高于 1% → 通知负责人 → 附面板链接
> 脚本：`scripts/alert_drill.py`（临时 SQLite 库 + 坏 AI 网关 + 本地 Webhook 接收器）

## 一、演练方式（真实执行，不是模拟数据）

- 播种一份临时数据库，启动 8011 端口实例，把 `AI_GATEWAY_BASE_URL` 指向 `http://127.0.0.1:9`，网关请求必然失败。
- 学生账号用 Bearer 令牌每 6 秒发起一次助手提问，触发 `tutor_hint` 失败路径；失败真实写入 `audit_logs`。
- 每 60 秒执行一次 `scripts/alert_eval.py`，窗口 5 分钟、阈值 1%、连续 2 次；接收器 `scripts/alert_sink.py` 监听 8012。

## 二、实际输出

```
== 准备临时数据库（真实播种） ==
种子数据已写入
实例已启动：http://127.0.0.1:8011（AI 网关指向 127.0.0.1:9，必然失败）
告警接收器：http://127.0.0.1:8012/alert -> reports\alert-deliveries.log
[  2s] 失败请求 1 次，最后一个返回 200
[ 34s] 失败请求 5 次，最后一个返回 200
[ 67s] 执行告警判定：
care_chat        total=0    error_rate=—        streak=0/2 ok
homework_grade   total=0    error_rate=—        streak=0/2 ok
tutor_hint       total=9    error_rate=100.00%  streak=1/2 BREACH
wrong_explain    total=0    error_rate=—        streak=0/2 ok
[ 84s] 失败请求 10 次，最后一个返回 200
[125s] 失败请求 15 次，最后一个返回 200
[125s] 执行告警判定：
care_chat        total=0    error_rate=—        streak=0/2 ok
homework_grade   total=0    error_rate=—        streak=0/2 ok
tutor_hint       total=15   error_rate=100.00%  streak=2/2 BREACH
ALERT {"rule": "tutor_hint 错误率连续 2 次高于 1%", "skill": "tutor_hint", "label": "解题引导", "window_minutes": 5, "total": 15, "failures": 15, "error_rate": 1.0, "dashboard_url": "http://localhost:8000/teacher/audit", "fired_at": "2026-12-08T12:24:06.052165+00:00", "delivery_status": 200}
wrong_explain    total=0    error_rate=—        streak=0/2 ok
[174s] 失败请求 20 次，最后一个返回 200

送达通知 1 条，结果写入 reports\alert-drill.json
```

## 三、送达证据

`reports/alert-deliveries.log` 由接收器在收到 POST 时写入，内容包含 `received_at`、`path` 与完整载荷；`reports/alert-drill.json` 记录演练时长、失败请求数、每次评估输出与送达列表。

- 触发时间：演练第 125 秒（约 2 分 05 秒），在设定的 3 分钟内送达。
- 送达状态码：200。
- 通知含面板链接 `http://localhost:8000/teacher/audit`。
- 同一事件只送达一次；错误率回落后 `streak` 复位，可再次触发。
