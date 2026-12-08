# AI 生成代码七类核查清单

本清单供 AI 自审与脚本门禁使用。每一类都写明核查问题、检查手段、判据和当前证据位置；未执行或未通过的项如实标注，不预填「通过」。

| 类 | 核查问题 | 检查手段 | 判据 | 当前证据 / 缺口 |
| --- | --- | --- | --- | --- |
| 接口入口 | 非法参数是否 400、未登录是否 401、跨班资源是否 404、角色越权是否 403、缺 CSRF 头是否 403 | 脚本接口用例：`pytest apitest -q` | 五类状态码均有断言，且断言响应体错误码 | `apitest/` 共 41 个用例（含 `apitest/cases/test_injection.py`）；跨班 404 见 `reports/risk-authz.md` |
| 业务逻辑 | 状态流转、截止时间、教师终评、错题幂等是否符合规约场景 | AI 自审对照 `openspec/changes/2026-10-作业系统扩展/specs/*/spec.md` 场景 + 脚本场景用例 | 每条规约场景都有对应用例且为绿 | `apitest/test_submissions.py`、`test_teacher_grading.py`、`test_wrong_care.py`；自审记录 `reports/security-precheck.md` |
| 数据库 | 班级字段、唯一约束、事务回滚、慢查询是否存在隐患 | 脚本迁移校验 + 约束直查 + 回滚/重投测试 | `class_id` 条件齐全；唯一约束存在；重复投递不产生第二行；无全表扫描 | `migrations/versions/0001_initial.py`；`reports/risk-transaction.md` 的约束查询与重复投递；慢查询检测尚未脚本化 |
| 公共函数 | 脱敏、截断、聚合口径、检索空结果是否处理边界值 | 脚本单元/接口用例 | 空值与边界有断言；分页/聚合与数据库行数对账 | `apitest/test_analytics_audit.py` 的脱敏、截断、`null` 口径用例；覆盖率阈值门禁尚未接入 |
| 错误处理 | 技能停用、截止后提交、批改失败、worker 停机是否有明确错误码与降级路径 | 脚本故障注入用例 + AI 自审 | 409/503/`failed` 有断言；失败不写分数；停机不丢任务 | `test_wrong_care.py` 的 409 用例；`reports/risk-concurrency.md` 的 worker 停机对照；网关 500/超时注入尚未脚本化 |
| 安全 | 密钥是否入库、依赖是否高危、跨班与越权是否可绕过、CSRF 与提示词注入是否挡住 | 脚本 `make check-security`（密钥扫描 + 依赖审计）+ 权限与 CSRF 反例用例 | 密钥 0 命中；高危依赖 0；跨班 404、越权 403、缺 CSRF 头 403 | `scripts/check_security.sh`；`reports/security-baseline.md`（密钥 0、依赖 0 漏洞）；`reports/risk-authz.md`；`apitest/cases/test_injection.py`；注入实验 `reports/sec08-experiment.md` |
| 性能 | 提交接口是否等待批改、并发下 P95 与队列是否可控 | 脚本并发提交 + 队列长度与消费状态直查 | 提交返回 202 且不含分数；P95 ≤ 800 ms；队列回落 0、无死信 | `reports/risk-concurrency.md`（20 次提交 P95 0.090 s、全部 graded）；`locust` 压测未执行，`reports/bench.md` 缺失 |

## 使用约定

- AI 自审按上表逐类过初稿，问题写入 `reports/review-0X.md` 或对应的 `reports/security-*.md`、`reports/risk-*.md`。
- 脚本能判的项进入 `make check-security` 或 `pytest apitest`；脚本未覆盖的项在表中标「尚未脚本化」，不冒充已通过。
- 人工只确认机器给不出判据的业务语义与风险取舍，确认结论必须补成新用例或新规则，否则本次确认不计入。
