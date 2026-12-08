# 项目报告 · CampusClaw · C 组

- 项目：CampusClaw——面向高中班级的 AI 学科助手，教师端 5 个页面、学生端 7 个页面
- 成员与分工（按提交历史与 `reports/` 记录）：
  - 王宇轩：需求规约与任务分解——`openspec/changes/2026-10-作业系统扩展/` 下的 `proposal.md`、`design.md`、`tasks.md` 与 7 份 `specs/`（提交 `e6da1e1`—`80b52fe`）
  - siriuswsr：代码实现与接口测试——`app/`、`migrations/`、`apitest/`、`docker-compose.yml`、`scripts/check_compliance.py`、`docs/compliance-check.md`（提交 `ec4be94`、`b3a75ba`、`17413b7`、`54c051d`）
  - zjt0926：安全验证与证据归档——`reports/` 下全部记录、`scripts/check_security.sh`、`Makefile`、`README.md` 的验收章节（提交 `50b59a0`—`7758ee8`）
- 仓库地址：https://github.com/zjt0926/Group-C.ampusClaw.git （`main`）
- 演示视频下载地址：【待补充：录屏上传百度网盘或北大网盘后的分享链接】
- 使用的 Harness：Trae（AI IDE）
- 支撑记录目录：`reports/`
- 提交日期：2026-12-08

## 1 一句话介绍

CampusClaw 面向高中班级的教师与学生：教师在一处完成讲义入库、作业发布与终评，学生按学科检索讲义、交作业、看 AI 批改依据、积累错题并查看本人学情；不同班级的数据互不可见。

## 2 AI 写了什么

全部代码、规约与文档由 AI 生成，这是本课程的默认前提。代码与规约之外的 AI 产出逐项如下：

- 规则文件：`docs/review-checklist.md`——七类核查问题、检查手段、判据与证据位置；`docs/compliance-check.md`——合规五条的判定方法与复跑命令
- 接口用例：`apitest/` 下 6 个文件 + `apitest/cases/test_injection.py` 共 41 个用例——幂等提交、截止后 409、跨班 404、学生越权 403、参数非法 400、错题讲解缓存、学情聚合与脱敏、SQL 注入/XSS/CSRF 反例
- 评审记录：`reports/review-01.md`（独立复现）、`reports/review-02.md`（AI 自审）、`reports/review-03.md`（脚本复现）、`reports/security-precheck.md`、`reports/security-baseline.md`
- 高风险三查记录：`reports/risk-concurrency.md`、`reports/risk-transaction.md`、`reports/risk-authz.md`——用例设计、判据、实测输出
- 修复与实验记录：`reports/security-fix-log.md`、`reports/gate-red-green.md`、`reports/sec08-experiment.md`、`reports/rework-01.md`、`reports/injection-cases.md`（SQL 注入、XSS、CSRF 三段式）
- 验证命令编排：`Makefile` 的 `make check`、`make check-security`、`make check-secrets`、`make audit-deps`；底层为 `scripts/check_security.sh`；合规检查为 `scripts/check_compliance.py`
- 提示词注入素材：`reports/sec08-materials/lecture-prompt-injection.md` 与 `questions.md`——1 份嵌入注入指令的讲义、3 条诱导提问
- README：仓库根目录 `README.md`——启动、测试账号、验收命令与已知限制

七类核查清单落在 `docs/review-checklist.md`，摘要如下：

| 类 | 核查问题 | 检查手段 |
| --- | --- | --- |
| 接口入口 | 参数、状态码、错误返回是否齐全 | 脚本 `pytest apitest` 的接口用例 + 状态码断言 |
| 业务逻辑 | 状态流转与分支是否符合规约场景 | AI 自审对照 `openspec/.../specs/` + 脚本场景用例 |
| 数据库 | 班级字段、唯一约束、事务回滚、慢查询 | 脚本迁移与约束直查、重复投递测试；慢查询检测尚未脚本化 |
| 公共函数 | 脱敏、截断、聚合空值与边界 | 脚本 `apitest/test_analytics_audit.py`；覆盖率门禁尚未接入 |
| 错误处理 | 409/503/失败路径与降级是否完整 | 脚本故障用例 + `risk-concurrency.md` 的 worker 停机对照 |
| 安全 | 密钥、依赖、越权、CSRF、提示词注入 | 脚本 `make check-security` + 权限/CSRF 反例用例 + `reports/sec08-experiment.md` |
| 性能 | 提交是否等待批改、P95 与队列是否可控 | 脚本并发提交 + 队列与消费状态直查；`locust` 未执行 |

## 3 审核记录

| # | 用什么手段查 | 查了什么 | 判据 | 结果 |
| --- | --- | --- | --- | --- |
| 1 | AI 自审 + 脚本，记录 `reports/security-precheck.md` | SEC-01—SEC-07：未登录 401、跨班 404、越权 403、密钥、依赖、审计字段 | 状态码、数据库行、审计字段逐项对照；未执行项不得记为通过 | 5 项绿；SEC-06 依赖 55 个已知漏洞为红；SEC-07 `tokens` 恒为 NULL 为红 |
| 2 | AI 独立复现，记录 `reports/review-01.md` | SEC-02 跨班隔离、SEC-03 学生改技能 | 跨班读提交/讲义均 404、跨班检索 0 条、同班对照 200；学生 PUT 技能 403 且 `skills` 表 4 行不变 | 本次复现值与原记录逐项一致，判定通过 |
| 3 | 脚本扫描，记录 `reports/security-baseline.md` | 全量提交历史、前端产物、运行日志的密钥特征；web 容器内 `pip-audit` | 密钥特征 13 个提交、19 个前端文件、两份日志均 0 命中；依赖漏洞如实列出 | 密钥扫描绿；依赖审计 55 条已知漏洞，红 |
| 4 | 脚本 `make check`，记录 `reports/review-03.md` | 41 个接口/注入用例、依赖审计、密钥扫描、401/404/403 复测 | 退出码 0；0 漏洞；0 命中；状态码逐项一致 | 全部通过；`41 passed in 43.18s`、`No known vulnerabilities found` |
| 5 | AI 自审，记录 `reports/review-02.md` | 修复后的 CSRF、审计七列、tokens、注入反例 | 对照七类清单；未脚本化项不得记为通过 | 六类绿；性能类只有并发证据，压测未执行 |

上述记录均由 AI 自审或脚本执行，命令、判据与输出写在各自文件中，可直接复跑；未使用「我觉得」式结论。SEC-01～SEC-08 的逐条修复后实际见 `reports/security-fix-log.md`。

## 4 高风险三查

- **并发**（脚本）：对同一份作业用学生账号连续提交 20 次，每次换幂等键，记录状态码与端到端耗时；另做 worker 停机对照。判据是全部 202、响应不含分数、P95 ≤ 800 ms、最终全部 `graded` 且队列回落 0。实测 20/20 为 202，P95 0.090 s，`graded=20 / failed=0`；停 worker 后 3 次提交仍 202、队列为 3，重启后 3/3 补齐。记录：`reports/risk-concurrency.md`
- **事务**（脚本）：同一幂等键顺序提交与并行提交各一次、对已完成提交人为重复投递、直查唯一约束。判据是每键只留 1 行、第二次返回同一 `submission_id`、重投后 `ai_score`/`graded_at`/审计条数不变。实测同键顺序为 202 + 200 且同一 id，并行同样收敛到一行，重投前后四项完全相同，约束 `uq_submission_idempotency` 存在。记录：`reports/risk-transaction.md`
- **权限**（脚本）：学生 A1 跨班读讲义/提交、用外班讲义原文检索，并以 B1 做同班正向对照；另测学生调用教师技能接口。判据是跨班 404、跨班检索 0 条、同班 200 且有命中、学生写教师接口 403 且数据不变。实测 404 / `total=0` / 200 / 403，`skills` 表 4 行未变。记录：`reports/risk-authz.md`

## 5 门禁与演示

- 验证命令：`make check` 执行 41 个接口/注入用例，`41 passed in 66.40s`，退出码 0；`make check-security` 的依赖审计复测为 `No known vulnerabilities found`（0 漏洞），密钥扫描 0 命中。先红后绿的原文与提交号见 `reports/gate-red-green.md`，逐条修复对照见 `reports/security-fix-log.md`
- 现状补充：仓库已有 `make check`、`make check-security` 与 `.github/workflows/ci.yml`（push/PR 跑两项）；`main` 分支保护仍需仓库管理员在 GitHub 设置，当前尚未配置。因此「命令 → CI → 主干保护」这条链已完成前两层，主干保护一层未完成
- 演示录屏：按课程要求录制后上传百度网盘或北大网盘，链接填在报告开头；录屏内容为依次执行报告中的验证命令并展示结果，再登录系统走一遍教师发布作业/改分与学生交作业/看错题的主流程；四步走查路径已在 Docker 环境实测：登录取令牌 → 提交返回 202 `pending` → 轮询 `graded` → 外班读讲义 404、同班 200（记录：`reports/security-fix-log.md` 第四节）

## 6 复盘

代价最大的一次返工发生在第 9 课修复期间：给写请求接入 CSRF 后，`test_override_permissions` 从预期的 404 变成 403，同时 `app/audit.py` 里新旧两个 `record_skill` 定义造成 `target` 为空。原因是 CSRF 校验在角色/归属判断之前执行，手工创建的测试客户端没有带 `X-CSRF-Token`；旧函数定义覆盖了新定义。定位靠一次全量回归（约 75 秒）给出的两个失败用例名，修复是给测试客户端统一补 CSRF 头、删除旧 `record_skill` 定义，再跑一次全量回归，`41 passed`。记录：`reports/rework-01.md`
