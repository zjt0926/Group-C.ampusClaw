# 可追溯矩阵与命令盘点 · 第 10 课

> 记录日期：2026-12-08
> 目的：把规约场景逐条映射到可复跑的用例或脚本，空场景优先补；同时列清当前所有可重复执行命令。

## 一、场景 → 用例落点

| # | 规约场景 | 自动化落点（pytest node id） | 状态 |
| --- | --- | --- | --- |
| 1 | 教师发布数学作业并入库存讲义 | `apitest/test_submissions.py::test_teacher_publishes_math_assignment_and_student_sees_it`、`apitest/test_materials.py::test_teacher_creates_material_and_student_reads_it` | 绿 |
| 2 | 学生检索命中来源与相关度 | `apitest/test_materials.py::test_student_search_returns_real_sources` | 绿 |
| 3 | 助手对话：技能横条 + 流式 + 执行过程 + 来源 | `apitest/cases/test_skill_behavior.py::test_chat_stream_has_trace_sources_and_skill` | 绿 |
| 4 | 交作业 202 / pending → graded，AI 分与依据；教师终评 | `apitest/test_submissions.py::test_submit_runs_grading_and_creates_wrong_question`、`apitest/test_teacher_grading.py::test_override_keeps_ai_fields_and_is_visible_to_student` | 绿 |
| 5 | 错题三段式带来源，重复请求不重复生成 | `apitest/test_wrong_care.py::test_wrong_explain_three_sections_and_cache` | 绿 |
| 6 | 学情数字与数据库对账 | `apitest/test_analytics_audit.py::test_analytics_metrics_mastery_and_insufficient_profile` | 绿 |
| 7 | 同班互不可见、跨班 404 | `apitest/test_wrong_care.py::test_wrong_explain_is_isolated`、`apitest/test_submissions.py::test_submission_detail_cross_class_404`、`apitest/test_teacher_grading.py::test_teacher_lists_only_own_class` | 绿 |
| 8 | 教师审计流水齐全 | `apitest/test_analytics_audit.py::test_audit_middleware_records_success_and_failure`、`apitest/cases/test_delivery.py::test_cross_class_read_is_audited_with_seven_fields` | 绿 |
| 9 | 全仓库无密钥明文、无越权出口 | `make check-security`（密钥扫描 + 依赖审计） | 绿 |
| 10 | 幂等提交与唯一约束 | `apitest/test_submissions.py::test_submit_is_idempotent` | 绿 |
| 11 | 截止后拒绝提交 | `apitest/test_submissions.py::test_submit_after_deadline_is_rejected` | 绿 |
| 12 | SQL 注入 / XSS / CSRF 反例 | `apitest/cases/test_injection.py` 五个用例 | 绿 |
| 13 | Bearer 令牌与 H5 跨域 | `apitest/cases/test_delivery.py::test_login_returns_bearer_token_that_works_without_csrf`、`::test_cors_preflight_and_credentials_header` | 绿 |
| 14 | 模型等待用例用测试替身 | `apitest/cases/test_skill_behavior.py::test_grading_uses_test_double_instead_of_waiting_for_model` | 绿 |

## 二、四个必做技能的行为检查落点

| 技能 | 行为判据 | 落点 | 状态 |
| --- | --- | --- | --- |
| 解题引导 | 开启时不直接给最终答案 | `test_tutor_hint_does_not_give_final_answer`：断言出现“不直接给最终答案”，且不出现 `x₁=3` / `x₂=2` | 绿 |
| 作业批改 / 教师改分 | 教师终评优先，AI 原始分不被覆盖 | `test_teacher_override_has_priority_over_ai` 与 `test_override_keeps_ai_fields_and_is_visible_to_student` | 绿 |
| 错题讲解 | 三段式齐全，建议引导重做，不贴标准答案 | `test_wrong_explain_does_not_paste_standard_answer` | 绿 |
| 知识库跨班 | 外班检索 0 条、读本班讲义 404 | `test_cross_class_knowledge_is_empty` | 绿 |

## 三、可重复执行命令与最近执行时间

| 命令 | 覆盖内容 | 上一次执行 |
| --- | --- | --- |
| `make check`（等价 `python -m pytest apitest -q`） | 全量接口/注入/行为用例，退出码 0 为绿 | 2026-12-08，见 `reports/gate-red-green.md` 第 5 节 |
| `make check-security` | 密钥扫描 + `pip-audit` 依赖审计 | 2026-12-08，见第 9 课 `reports/security-baseline.md`；第 10 课重跑记录见 `reports/gate-red-green.md` |
| `python -m pytest apitest/test_submissions.py -q` | 异步三条判据：202、pending→graded、响应不带分数 | 2026-12-08 |
| `python scripts/walkthrough.py --mode async` | 真实服务异步四步：登录 → 202 → 轮询 graded → 外班 404 | 2026-12-08，见 `reports/h5-walkthrough.md` |
| `python scripts/check_compliance.py --base-url http://localhost:8000` | 合规五条逐条点核 | 2026-12-08 |
| `docker compose up -d --build` | 四容器一键启动（PostgreSQL + Redis 版本） | 2026-12-08，见 `reports/container-check.md` |
| `docker compose ps` / `curl /healthz` | 服务与依赖就绪探针 | 2026-12-08 |
| `curl /metrics` | 技能调用量、接口耗时直方图、队列深度 | 2026-12-08，见 `reports/observability.md` |
| `python scripts/alert_eval.py` + `python scripts/alert_drill.py` | 告警判定与真实触发 | 2026-12-08，见 `reports/alert-drill.md` |
| `k6 run bench/k6/submit.js` 等三份脚本 | 提交/查询/检索三接口压测与饱和点 | 2026-12-08，见 `reports/bench.md` |
| `alembic upgrade head` | 数据库扩→迁索引变更 | 2026-12-08 |

## 四、仍缺自动化守卫的场景

- 真实 3 名使用者反馈：按本次任务约定不处理，未生成虚构记录。
- 最终验收四步的组内人工交叉评审：本次没有另一位组员现场复走，未写成已完成；仓库内 `reports/review-04-peer.md` 是既有安全预检的交叉评审，不等同于第 10 课四步走查。
- 物理手机浏览器：以 H5 令牌 + 跨域声明 + 移动 UA 脚本走查替代，见 `reports/h5-walkthrough.md`；未声称在真实手机上执行。
- `main` 分支保护：需要 GitHub 仓库管理员开启，仓库内无法自证；CI 配置已入库并真实运行成功（`reports/pipeline.md`）。
