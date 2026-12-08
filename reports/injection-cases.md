# 注入反例三件套 · 三段式记录

> 记录日期：2026-12-08　用例本体：`apitest/cases/test_injection.py`
> 运行入口：`make check`（`python -m pytest apitest -q`）

## 1. SQL 注入

- **前置条件**：学生 A1 已登录；本班数学讲义存在，B 班讲义 `material_id=6` 存在。
- **操作**：`GET /api/materials/search?subject=数学&q=' OR '1'='1`。
- **可观测结果**：HTTP 200；返回行中不出现 `material_id=6`（B 班讲义）；查询未抛 500。对应用例 `test_sql_injection_does_not_leak_other_class`。

## 2. XSS

- **前置条件**：教师 A 已登录，学生 A1 已登录。
- **操作**：教师创建标题为 `<script>alert(1)</script>` 的语文讲义；学生打开 `/student/knowledge`，并检查 `app/static/js/student.js` 的渲染路径。
- **可观测结果**：列表页源码不出现未转义的 `<script>alert(1)</script>`；渲染器使用 `CC.escape(item.title)` 与 `CC.escape(hit.material_title)`；API 仍返回原始标题文本，转义发生在输出层。对应用例 `test_xss_material_title_is_escaped_by_renderer`。

## 3. CSRF

- **前置条件**：教师 A 已登录并持有 `access_token` 与 `csrf_token` Cookie。
- **操作**：不带 `X-CSRF-Token` 请求头，直接 `POST /api/teacher/materials`；另检查登录响应 Cookie 标记。
- **可观测结果**：写请求返回 403 `csrf_failed`；`access_token` 带 `HttpOnly` 与 `SameSite=Lax`，`csrf_token` 带 `SameSite=Lax` 且不带 `HttpOnly`。对应用例 `test_csrf_missing_token_is_rejected`、`test_session_cookie_flags`。

## 运行结果

```
$ make check
41 passed
```

三条反例随 `make check` 常驻回归；修复前的越权写、缺失 CSRF 头或 XSS 原文进入页面时，用例会失败。
