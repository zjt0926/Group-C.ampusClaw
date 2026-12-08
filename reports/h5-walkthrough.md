# H5 四步走查 · 交付验证阶段

> 记录日期：2026-12-08
> 脚本：`scripts/walkthrough.py`；目标：Docker Compose 栈 `http://localhost:8000`
> 客户端：移动端 UA（Android 14 / Pixel 8 Chrome），只带 Bearer 令牌，不依赖 Cookie/CSRF

## 一、实际输出

```
== 步骤 1：手机 UA 登录取令牌 ==
账号 student_a1 登录成功，令牌前缀 eyJhbGciOiJI...

== 步骤 2：提交作业返回 202 与任务标识 ==
POST /api/assignments/7/submit -> 202 {'status': 'pending', 'submission_id': 11421}

== 步骤 3：轮询 pending → running → graded（或直接 graded）==
轮询状态：grading
轮询状态：graded
批改完成：AI 分 68，终评 68，依据 3 条

== 步骤 4：换外班账号读本班讲义应 404 ==
student_b1 GET /api/materials/1 -> 404 {'error': '讲义不存在', 'error_code': 'not_found'}

CORS 预检 -> 200，Allow-Origin=http://h5.local

四步全部通过，结果已写入 reports/h5-walkthrough.json
```

说明：提交响应体已经是 `pending`；worker 很快把状态推进到 `grading`，下一次轮询即为 `graded`，因此轮询序列没有捕捉到 `running` 中间态；接口状态机实际为 `pending → grading → graded`，与前序阶段一致。

## 二、跨域声明

- 服务端读取 `CORS_ALLOW_ORIGINS`（逗号分隔），只对命中来源回显 `Access-Control-Allow-Origin`，并允许 `Content-Type, X-CSRF-Token, Authorization` 与常见方法。
- 预检 `OPTIONS /api/auth/login` 返回 200，`Access-Control-Allow-Credentials: true`；本次以 `http://h5.local` 验证。
- 手机与 API 同源访问时（`http://<局域网IP>:8000`）不依赖跨域；跨域 H5 使用 Bearer 令牌。
- Bearer 请求不再要求 CSRF 双提交：`Authorization` 头不会被浏览器自动携带，不存在 CSRF 环境；Cookie 会话路径仍保留 CSRF 校验。

## 三、审计七列核对

查 `student_b1` 的跨班 404 记录（`docker compose exec db psql`）：

```
 class_id | user_id  | skill |                action                |   target   | status | duration_ms | tokens | params
----------+----------+-------+--------------------------------------+------------+--------+-------------+--------+--------
 cls-b    | u-stu-b1 |       | GET /api/materials/<int:material_id> | material:1 | failed |           3 |        |
```

查 `student_a1` 的提交记录：

```
 class_id | user_id  | skill |                      action                      |    target    | status  | duration_ms | tokens
----------+----------+-------+------------------------------------------------+--------------+---------+-------------+--------
 cls-a    | u-stu-a1 |       | POST /api/assignments/<int:assignment_id>/submit | assignment:7 | success |         135 |
```

- 七列口径：`class_id`、`user_id`、`skill`、`action`、`target`、`status`、`duration_ms`（另含 `params`、`tokens`）；普通接口行 `skill` 与 `tokens` 为空，技能调用行才写技能名与估算 token。
- 跨班 404 被记录为 `failed`，目标为 `material:1`，班级与用户均来自外班账号。

## 四、限制

- 本次是移动端 UA + 真实服务的脚本走查，不是在物理手机上手动点击；若需要真机截图，按 `README.md` 用同一局域网 IP 打开即可，接口与跨域声明已就绪。
