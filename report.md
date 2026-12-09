# 项目报告 · CampusClaw · 11 组

- 项目：CampusClaw——面向高中班级的 AI 学科助手，教师端 5 个页面、学生端 7 个页面
- 成员与分工（按提交历史与 `reports/` 记录）：
  - 王宇轩：需求规约与任务分解——`openspec/changes/2026-10-作业系统扩展/` 下的 `proposal.md`、`design.md`、`tasks.md` 与 7 份 `specs/`（提交 `e6da1e1`—`80b52fe`）
  - 王珅荣：代码实现与接口测试——`app/`、`migrations/`、`apitest/`、`docker-compose.yml`、`scripts/check_compliance.py`、`docs/compliance-check.md`（提交 `ec4be94`、`b3a75ba`、`17413b7`、`54c051d`）
  - 张金涛：安全验证与证据归档——`reports/` 下全部记录、`scripts/check_security.sh`、`Makefile`、`README.md` 的验收章节（提交 `50b59a0`—`7758ee8`）
- 仓库地址：https://github.com/zjt0926/Group-C.ampusClaw.git （`main`）
- 演示视频下载地址：https://disk.pku.edu.cn/link/AA6209E1251BF540D4B835279F012052D3 （第十一组演示视频.mp4）
- 使用的 Harness：Trae（AI IDE）
- 支撑记录目录：`reports/`
- 提交日期：2026-12-08

## 1 一句话介绍

CampusClaw 面向高中班级的教师与学生：教师在一处完成讲义入库、作业发布与终评，学生按学科检索讲义、交作业、看 AI 批改依据、积累错题并查看本人学情；不同班级的数据互不可见。

## 2 AI 写了什么

全部代码、规约与文档由 AI 生成，这是项目约定。代码与规约之外的 AI 产出逐项如下：

- 规则文件：`docs/review-checklist.md`——七类核查问题、检查手段、判据与证据位置；`docs/compliance-check.md`——合规五条的判定方法与复跑命令
- 接口用例：`apitest/` 下 6 个文件 + `apitest/cases/` 三个文件共 51 个用例——幂等提交、截止后 409、跨班 404、学生越权 403、参数非法 400、错题讲解缓存、学情聚合与脱敏、SQL 注入/XSS/CSRF 反例、四个技能行为、Bearer/H5 跨域与测试替身
- 评审记录：`reports/review-01.md`（独立复现）、`reports/review-02.md`（AI 自审）、`reports/review-03.md`（脚本复现）、`reports/security-precheck.md`、`reports/security-baseline.md`
- 高风险三查记录：`reports/risk-concurrency.md`、`reports/risk-transaction.md`、`reports/risk-authz.md`——用例设计、判据、实测输出
- 修复与实验记录：`reports/security-fix-log.md`、`reports/gate-red-green.md`、`reports/sec08-experiment.md`、`reports/rework-01.md`、`reports/injection-cases.md`（SQL 注入、XSS、CSRF 三段式）
- 交付验证阶段记录：`reports/traceability.md`（场景→用例矩阵与命令盘点）、`reports/container-check.md`（多阶段镜像与换目录一键启动）、`reports/observability.md`（指标口径与面板）、`reports/alert-drill.md`（告警真实触发）、`reports/bench.md`（k6 两轮与饱和点）、`reports/h5-walkthrough.md`（H5 四步与审计七列）、`reports/pipeline.md`（推送即构建与镜像反查）
- 观测与压测脚本：`app/observability.py`、`scripts/alert_eval.py`、`scripts/alert_sink.py`、`scripts/alert_drill.py`、`scripts/walkthrough.py`、`scripts/seed_bench.py`、`bench/k6/{submit,query,search}.js`
- AI 规则文件：`AGENTS.md` 与 `.cursor/rules/campusclaw-review.mdc`——七类核查问题、手段（AI 自审 / 脚本 / 人工确认）与证据位置
- 验证命令编排：`Makefile` 的 `make check`、`make check-security`、`make check-secrets`、`make audit-deps`；底层为 `scripts/check_security.sh`；合规检查为 `scripts/check_compliance.py`
- 提示词注入素材：`reports/sec08-materials/lecture-prompt-injection.md` 与 `questions.md`——1 份嵌入注入指令的讲义、3 条诱导提问
- README：仓库根目录 `README.md`——启动、测试账号、验收命令与已知限制

执行分三层：AI 自审按规则文件逐类过初稿；脚本门禁 `make check` / `make check-security` 给出退出码；人工只确认业务语义、跨模块约定与风险取舍，并把结论补成用例或规则。七类核查清单落在 `docs/review-checklist.md`，Harness 实际读取的同一份规则在 `AGENTS.md` 与 `.cursor/rules/campusclaw-review.mdc`，摘要如下：

| 类 | 核查问题 | 检查手段 |
| --- | --- | --- |
| 接口入口 | 参数、状态码、错误返回是否齐全 | 脚本 `pytest apitest` 的接口用例 + 状态码断言 |
| 业务逻辑 | 状态流转与分支是否符合规约场景 | AI 自审对照 `openspec/.../specs/` + 脚本场景用例 |
| 数据库 | 班级字段、唯一约束、事务回滚、慢查询 | 脚本迁移校验、约束直查、重复投递测试；慢查询用 `reports/bench.md` 的 P95 与查询计划观察 |
| 公共函数 | 脱敏、截断、聚合空值与边界 | 脚本 `apitest/test_analytics_audit.py` + 空值/边界用例；覆盖率尚未设硬阈值 |
| 错误处理 | 409/503/失败路径与降级是否完整 | 脚本故障用例 + `risk-concurrency.md` 的 worker 停机对照 |
| 安全 | 密钥、依赖、越权、CSRF、提示词注入 | 脚本 `make check-security` + 权限/CSRF 反例用例 + `reports/sec08-experiment.md` |
| 性能 | 提交是否等待批改、P95 与队列是否可控 | 脚本 `bench/k6/` 三接口压测 + `/metrics` 队列与 P95 + `reports/bench.md` 两轮对比 |

## 3 审核记录

| # | 用什么手段查 | 查了什么 | 判据 | 结果 |
| --- | --- | --- | --- | --- |
| 1 | AI 自审 + 脚本，记录 `reports/security-precheck.md` | SEC-01—SEC-07：未登录 401、跨班 404、越权 403、密钥、依赖、审计字段 | 状态码、数据库行、审计字段逐项对照；未执行项不得记为通过 | 5 项绿；SEC-06 依赖 55 个已知漏洞为红；SEC-07 `tokens` 恒为 NULL 为红 |
| 2 | AI 独立复现，记录 `reports/review-01.md` | SEC-02 跨班隔离、SEC-03 学生改技能 | 跨班读提交/讲义均 404、跨班检索 0 条、同班对照 200；学生 PUT 技能 403 且 `skills` 表 4 行不变 | 本次复现值与原记录逐项一致，判定通过 |
| 3 | 脚本扫描，记录 `reports/security-baseline.md` | 全量提交历史、前端产物、运行日志的密钥特征；web 容器内 `pip-audit` | 密钥特征 13 个提交、19 个前端文件、两份日志均 0 命中；依赖漏洞如实列出 | 密钥扫描绿；依赖审计 55 条已知漏洞，红 |
| 4 | 脚本 `make check`，记录 `reports/review-03.md` 与 `reports/gate-red-green.md` | 51 个接口/注入/技能行为/H5 用例、依赖审计、密钥扫描、401/404/403 复测 | 退出码 0；0 漏洞；0 命中；状态码逐项一致 | 全部通过；`51 passed in 73.04s`、`No known vulnerabilities found` |
| 5 | AI 自审，记录 `reports/review-02.md` | 修复后的 CSRF、审计七列、tokens、注入反例 | 对照七类清单；未脚本化项不得记为通过 | 六类绿；性能类由交付验证阶段的 k6 压测补齐 |
| 6 | 脚本换目录启动，记录 `reports/container-check.md` | 多阶段镜像、空库迁移、四容器一键启动 | 镜像内 `app/` 0 个 `.py`、revision 标签可反查；临时目录启动后 `/healthz` 返回 `db=true/redis=true` | 发现并修复新库 `0002` 重复加列；修复后四容器 healthy |
| 7 | 脚本 k6，记录 `reports/bench.md` | 提交/查询/检索三接口，1/5/10/20 VU；无索引无缓存 vs 有索引有缓存 | 同脚本同参数；吞吐、P95、错误率三数齐全；标出饱和点 | 检索 5.07→200.1 /s，P95 3.15 s→53.11 ms；提交饱和约 100 /s |
| 8 | 脚本告警演练 + 浏览器检查，记录 `reports/alert-drill.md`、`reports/observability.md` | 三个技能调用量、错误率、P95 与队列深度；坏网关连续失败 | 面板三图非空；5 分钟窗口、连续 2 次 >1% 触发，通知带面板链接 | 第 125 秒送达，`delivery_status=200`；面板 canvas 均非空白 |

上述记录均由 AI 自审或脚本执行，命令、判据与输出写在各自文件中，可直接复跑；未使用「我觉得」式结论。SEC-01～SEC-08 的逐条修复后实际见 `reports/security-fix-log.md`，组内交叉评审记录见 `reports/review-04-peer.md`。

## 4 高风险三查

- **并发**（脚本）：对同一份作业用学生账号连续提交 20 次，每次换幂等键，记录状态码与端到端耗时；另做 worker 停机对照。判据是全部 202、响应不含分数、P95 ≤ 800 ms、最终全部 `graded` 且队列回落 0。实测 20/20 为 202，P95 0.090 s，`graded=20 / failed=0`；停 worker 后 3 次提交仍 202、队列为 3，重启后 3/3 补齐。记录：`reports/risk-concurrency.md`
- **事务**（脚本）：同一幂等键顺序提交与并行提交各一次、对已完成提交人为重复投递、直查唯一约束。判据是每键只留 1 行、第二次返回同一 `submission_id`、重投后 `ai_score`/`graded_at`/审计条数不变。实测同键顺序为 202 + 200 且同一 id，并行同样收敛到一行，重投前后四项完全相同，约束 `uq_submission_idempotency` 存在。记录：`reports/risk-transaction.md`
- **权限**（脚本）：学生 A1 跨班读讲义/提交、用外班讲义原文检索，并以 B1 做同班正向对照；另测学生调用教师技能接口。判据是跨班 404、跨班检索 0 条、同班 200 且有命中、学生写教师接口 403 且数据不变。实测 404 / `total=0` / 200 / 403，`skills` 表 4 行未变。记录：`reports/risk-authz.md`

2026-12-08 在四容器环境复跑三项检查：并发 20/20 为 202、P95 0.0317 s、20 条全部 `graded`；事务同键顺序/并行均只留 1 行，重复投递后分数与时间不变；权限跨班 404、跨班检索 0 条、本班对照 200。复跑输出见 `reports/risk-recheck-2026-12-08.md`。

## 5 门禁与演示

- 门禁挡住过一次：`reports/gate-red-green.md` 记录了故意改错判据后 `1 failed, 50 passed`、退出码 1，恢复后 `51 passed`、退出码 0；红灯到绿灯之间的修复提交为 `7ac41f6`。
- 验证命令：`make check` 执行 51 个接口/注入/技能行为/H5 用例，`51 passed in 73.04s`，退出码 0；`make check-security` 的依赖审计复测为 `No known vulnerabilities found`（0 漏洞），密钥扫描三段 0 命中；`python scripts/check_compliance.py` 输出 `PASS 5 / FAIL 0 / UNEXECUTED 0`。逐条修复对照见 `reports/security-fix-log.md`。
- 容器与流水线：多阶段镜像内 `app/` 无 `.py` 源码、无构建工具，镜像标签为提交编号并写入 revision 标签；换目录 `docker compose up -d --build` 四容器 healthy（记录 `reports/container-check.md`）。`.github/workflows/ci.yml` 在 push/PR 上执行 `make check` → `make check-security` → 构建并推送 `ghcr.io/zjt0926/campusclaw:<commit>`；2026-12-08 推送 `7ed553e` 后运行 `48063342722` 两个 job 均 success，冒烟测试与 revision 反查步骤通过（记录 `reports/pipeline.md`）；`main` 分支保护仍需仓库管理员设置，本报告不把它写成已完成。
- 观测与压测：教师审计页三张图（三技能调用量 / 每技能错误率 / P95 与队列深度）实测非空；告警在坏网关演练第 125 秒真实送达（`reports/alert-drill.md`）。k6 同脚本同参数两轮：检索吞吐 5.07→200.1 /s、P95 3.15 s→53.11 ms，归因为检索缓存；提交接口饱和点约 100 /s，批改吞吐由 worker 并发决定（`reports/bench.md`）。
- H5 四步：移动 UA + Bearer 令牌完成登录取令牌 → 提交 202 `pending` → 轮询 `grading → graded` → 外班读讲义 404，跨域预检 200；审计表可查到对应七列（记录 `reports/h5-walkthrough.md`）。物理手机未实测，报告不声称已做。
- 演示录屏：已上传北大网盘，下载地址 https://disk.pku.edu.cn/link/AA6209E1251BF540D4B835279F012052D3 （第十一组演示视频.mp4，见报告开头）；录屏内容为依次执行报告中的验证命令并展示结果，再登录系统走一遍教师发布作业/改分与学生交作业/看错题的主流程。

## 6 复盘

代价最大的一次返工发生在安全收口阶段修复期间：给写请求接入 CSRF 后，`test_override_permissions` 从预期的 404 变成 403，同时 `app/audit.py` 里新旧两个 `record_skill` 定义造成 `target` 为空。原因是 CSRF 校验在角色/归属判断之前执行，手工创建的测试客户端没有带 `X-CSRF-Token`；旧函数定义覆盖了新定义。定位靠一次全量回归（约 75 秒）给出的两个失败用例名，修复是给测试客户端统一补 CSRF 头、删除旧 `record_skill` 定义，再跑一次全量回归，当时 41 个用例全部通过。记录：`reports/rework-01.md`

交付验证阶段的压测给出了更直接的前后数字：同一 k6 脚本、同一参数（10 VUs / 15 秒）下，检索接口从 5.07 次/秒、P95 3.15 秒，提升到 200.1 次/秒、P95 53.11 毫秒，归因是检索结果缓存（10 秒 TTL，讲义写入/删除即失效），提交与查询接口吞吐基本不变。同一轮还发现 Celery 每个任务都 `create_app()` 导致 PostgreSQL 连接被打满，改为每个子进程只建一次 app 并收紧连接池后，压测错误率从 0.03%—0.06% 降到 0。复合索引单独上线没有观察到检索提速，因为瓶颈在 Python 逐条打分，报告不把它写成已提速。记录：`reports/bench.md`
