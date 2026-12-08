# 评审记录 02 · AI 自审（修复后复核）

> 评审日期：2026-12-08　评审方式：AI 自审（Harness 对照 `docs/review-checklist.md`）
> 评审对象：安全收口阶段改动（`203a5f9`、`07d3ace`、`86e105f`、`2c069ec`）
> 记录文件：`reports/review-02.md`

## 一、逐类核查

| 类 | 查了什么 | 判据 | 结果 |
| --- | --- | --- | --- |
| 接口入口 | `app/auth.py` 的 `validate_csrf`、`app/api/auth_api.py` 的登录 Cookie、`apitest/cases/test_injection.py` | 写请求缺 `X-CSRF-Token` 返回 403 `csrf_failed`；未登录仍返回 401 | 通过：`test_csrf_missing_token_is_rejected`、`test_session_cookie_flags` 为绿 |
| 业务逻辑 | `app/adapters/ai_gateway.py` 本地模式返回、`app/api/chat_api.py` SSE 生成器 | 本地技能调用 `tokens` 非空；SSE 不因会话关闭抛异常 | 通过：`tokens=66`；`make check` 41 个用例全绿 |
| 数据库 | `migrations/versions/0002_audit_target.py`、`app/models.py` | `audit_logs.target` 可空、可查询；迁移链 `0001 → 0002` 连续 | 通过：模型与迁移一致；测试库建表含 `target` |
| 公共函数 | `app/audit.py` 的 `record_api` / `record_skill` | 成功与失败请求都写审计；技能日志有 `target` 与 `tokens` | 通过：`test_audit_middleware_records_success_and_failure` 为绿 |
| 错误处理 | 学生直调批改写接口、缺 CSRF 的教师写请求 | 403 且审计 `status=failed`；无写库残留 | 通过：`test_denied_write_is_logged_with_target` 为绿 |
| 安全 | `requirements.txt`、密钥扫描、SQL 注入与 XSS 反例 | 依赖 0 漏洞；密钥 0 命中；注入不跨班、XSS 渲染转义 | 通过：`pip-audit` 0 漏洞；`test_sql_injection...`、`test_xss...` 为绿 |
| 性能 | `reports/risk-concurrency.md` | 20 次提交 P95 ≤ 800 ms、全部 graded | 通过：P95 0.090 s、20/20 graded；`locust` 压测仍未执行，`reports/bench.md` 缺失 |

## 二、发现与处置

- 本次未发现新的高危或越权问题；SEC-07 的 `tokens` 与 `target` 已由 `07d3ace` 修复，SEC-06 依赖已由 `203a5f9` 修复。
- 残留缺口如实保留：`locust` 压测、慢查询检测、覆盖率阈值、网关超时/500 故障注入尚未脚本化，已在 `docs/review-checklist.md` 标为“尚未脚本化/未执行”，未冒充通过。

## 三、结论

修复后七类中六类有可复跑证据且为绿；性能类只有并发提交证据，压测未执行。判定：**通过（性能项部分通过）**。
