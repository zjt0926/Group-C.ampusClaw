# 评审记录 03 · 脚本独立复现

> 评审日期：2026-12-08　评审方式：脚本输出（`make check` / `pip-audit` / 密钥扫描 / curl）
> 评审对象：`reports/security-fix-log.md` 中 SEC-01～SEC-07 的修复后实际
> 记录文件：`reports/review-03.md`

## 一、复现命令与结果

| # | 用什么手段查 | 查了什么 | 判据 | 结果 |
| --- | --- | --- | --- | --- |
| 1 | `make check` | `apitest/` 全部接口用例 + `apitest/cases/` 注入反例 | 退出码 0，全部通过 | `41 passed in 43.18s`（web 容器内），退出码 0 |
| 2 | `python -m pip_audit` | 按 `requirements.txt` 升级后的环境 | 0 个已知漏洞 | `No known vulnerabilities found`，退出码 0 |
| 3 | 密钥扫描（全历史 + 前端） | `PAT='sk-...|AKIA...|BEGIN ... PRIVATE KEY|SECRET_KEY=...|JWT_SECRET=...'` | 0 命中 | 历史 0 命中、前端 0 命中 |
| 4 | `curl` 无 Cookie | `GET /api/submissions` | 未登录返回 401 | 401 |
| 5 | `curl` A1 Cookie | `GET /api/materials/6`（B 班讲义） | 跨班返回 404 | 404 |
| 6 | `curl` A1 Cookie，无 CSRF 头 | `POST /api/chat` | 缺一次性令牌返回 403 | 403 `csrf_failed` |
| 7 | `curl` A1 Cookie，带 CSRF 头 | `POST /api/chat` | 正常返回 SSE，审计 `tokens > 0` | 200；审计 `tokens=66` |
| 8 | `curl` 学生 Cookie | `PATCH /api/submissions/1/score` | 学生越权写返回 403，审计留痕 | 403；`target=submission:1`、`status=failed` |
| 9 | `curl` 教师 Audit | `GET /api/teacher/audit?skill=tutor_hint` | 七列可回查：操作人/时间/类型/对象/状态/技能/用量耗时 | `user_id=u-stu-a1`、`target=tutor_hint:chat`、`status=success`、`skill=tutor_hint`、`duration_ms` 非空、`tokens=66` |

## 二、交叉结论

脚本复现与 `reports/security-fix-log.md` 的“修复后实际”逐项一致：SEC-01 为 401、SEC-02 为 404/空结果、SEC-03 为 403/CSRF 403、SEC-04 为 403 且留痕、SEC-05 为 0 命中、SEC-06 为 0 漏洞、SEC-07 为 `tokens=66` 且 `target` 非空。

## 三、结论

判定：**一致通过**。SEC-08 的行为实验另见 `reports/sec08-experiment.md`。
