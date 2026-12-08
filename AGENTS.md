# AGENTS.md · CampusClaw 交付与核查规则

本文件供 AI Harness（Trae / Cursor 等）在生成与评审代码时读取。任何功能改动必须先过本清单，再进入 `make check` 与 `make check-security`。

## 0. 硬性约束

- 只记录实际执行过的命令与输出；未执行的项写“未执行”，不得写成通过。
- 密钥、令牌、完整 API Key 只放本机 `.env` 或部署平台环境变量；不进代码、不进镜像、不进前端。
- 数据库变更走“扩 → 迁 → 缩”：先加列/加索引，再迁移数据，确认无回退需求后才删旧结构；当前步骤写进变更说明。
- 不在运行中的容器里手改文件；修的是代码与迁移，然后重建实例。
- 学生个人数据仅本人可见；跨班访问一律 404；学生技能只读。

## 1. 七类核查

| 类 | 核查问题 | 手段 | 判据与证据 |
| --- | --- | --- | --- |
| 接口入口 | 参数校验、状态码、错误码、分页与鉴权是否齐全 | 脚本 | `apitest/` 用例断言 200/201/202/400/401/403/404/409/503；`make check` 退出码 0 |
| 业务逻辑 | 状态流转、幂等、截止时间、教师终评优先级是否符合规约 | 脚本 + AI 自审 | `test_submissions.py`、`test_teacher_grading.py`、`cases/test_skill_behavior.py`；对照 `openspec/` 场景 |
| 数据库 | 班级字段、唯一约束、事务回滚、索引与慢查询 | 脚本 + 人工确认 | `test_submit_is_idempotent`、迁移 `0003_search_indexes`、`reports/bench.md` 前后 P95 |
| 公共函数 | 脱敏、截断、聚合空值、检索未命中、缓存失效 | 脚本 | `test_analytics_audit.py`、`test_materials.py`、`cases/test_injection.py`；`retrieval.clear_search_cache()` 覆盖写入/删除 |
| 错误处理 | 409/503、模型超时、队列不可用、降级路径 | 脚本 + AI 自审 | `reports/risk-concurrency.md`、`reports/alert-drill.md`、`test_submissions.py`；失败不得写非法分数 |
| 安全 | 密钥、依赖、越权、CSRF、XSS、SQL 注入、提示词注入 | 脚本 | `make check-security` 0 命中/0 漏洞；`cases/test_injection.py`；`reports/sec08-experiment.md` |
| 性能 | 提交是否等待批改、P95、队列深度、饱和点 | 脚本 + 人工确认 | `bench/k6/*.js` 同脚本同参数两轮；`reports/bench.md` 记录吞吐、P95、错误率与改进提交 |

## 2. 必跑命令

```bash
make check                 # pytest apitest，41+ 用例，退出码 0
make check-security        # 密钥扫描 + pip-audit，高危 0 条
python scripts/check_compliance.py --base-url http://localhost:8000
```

第 10 课新增：

```bash
curl http://localhost:8000/metrics
python scripts/alert_eval.py --webhook-url http://127.0.0.1:8012/alert
python scripts/walkthrough.py --base-url http://localhost:8000
```

## 3. AI 评审工作流

1. AI 初稿：先写迁移与用例，再写实现。
2. AI 自审：按上表逐类过，输出问题清单与证据位置；未脚本化项标注“人工确认”。
3. 脚本门禁：`make check` 与 `make check-security` 必须全绿。
4. 人工确认：只确认机器判不了的需求意图，并补一条用例或规则。
5. 交叉评审：另一人换目录重新启动，独立走一遍最终验收四步。
6. 合入主干：未过门禁不得合入。

## 4. 证据归档

所有结论写入根目录 `reports/`：审核记录至少 3 份、高风险三查、先红后绿、压测、告警触发、H5 走查。报告正文只写结论与指向，不复制长输出。
