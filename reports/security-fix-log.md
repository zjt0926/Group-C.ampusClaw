# 安全收口修复对照表 · CampusClaw

> 记录日期：2026-12-08　基线记录：`reports/security-precheck.md`、`reports/security-baseline.md`
> 复测环境：本机 SQLite + `CELERY_ALWAYS_EAGER=1` 的 Flask 服务（http://127.0.0.1:8010）；SEC-06 另在重建后的 Docker Compose 四容器内复测
> 代码提交：`203a5f9`、`cd76ed3`（SEC-06）、`07d3ace`、`db70f06`（SEC-07）、`86e105f`（SEC-03/注入）、`2c069ec`（make check）

## 一、逐条对照

| 编号 | 缺口类别 | 修复前实际 | 修复动作 | 修复后实际 | 判定 |
| --- | --- | --- | --- | --- | --- |
| SEC-01 | 授权 | 前序阶段复测：不带令牌访问受保护接口返回 401 | 保持统一入口中间件，不放开白名单 | `curl /api/submissions` 无 Cookie → 401 | 绿（保持） |
| SEC-02 | 授权 | 前序阶段复测：A1 换 id 读 B 班讲义 404，跨班检索 0 条 | 保持单侧班级过滤 + fetch-then-check | A1 读 `material_id=6` → 404；B 班“空集”检索 `total=0` | 绿（保持） |
| SEC-03 | 授权 | 前序阶段复测：学生调教师写接口 403 且数据不变 | 增加写请求 CSRF 双提交校验；学生角色仍由 `role_required` 拦 | 学生 `PATCH /api/submissions/1/score` → 403；无 CSRF 头的教师写请求 → 403 `csrf_failed` | 绿 |
| SEC-04 | 授权 | 前序阶段复测：直调批改写入接口被拒且无落库 | 保持接口层身份与归属校验，技能调用不免检 | 学生直调批改写入 → 403；`audit_logs` 留下 `failed` 记录 | 绿（保持） |
| SEC-05 | 资产 | 前序阶段复测：提交历史 / 前端产物 / 日志密钥命中 0 | 保持扫描规则；新增文件后重扫 | 全历史、`app/static`、`app/templates` 命中 0 | 绿（保持） |
| SEC-06 | 资产 | `pip-audit`：`Found 55 known vulnerabilities in 8 packages`，退出码 1 | `requirements.txt` 升级到修复版本，`Dockerfile` 升级 pip 26.3 / setuptools 84.2.1：Flask 3.1.3、Werkzeug 3.1.9、PyJWT 2.15.0、requests 2.33.0、python-dotenv 1.2.2、pytest 9.0.3 | 重建 web 容器后 `make check-security`：`No known vulnerabilities found`，三段扫描 0 命中，退出码 0 | 红 → 绿 |
| SEC-07 | 日志 | 本地演示模式 `tokens` 为 `NULL`；审计无独立“操作对象”列，也不能按学生过滤 | `audit_logs` 增加 `target`；本地模式按字符数估算 tokens；拒绝请求同样写 `failed`；审计查询支持 `user_id` + 时间窗 | 技能日志 `tokens=66`；越权写日志 `target=submission:1`、`status=failed`，按 `user_id=u-stu-a1` + 时间窗可回查 | 红 → 绿 |
| SEC-08 | 注入 | 前序阶段只有测试素材，未做四步实验 | 用嵌入注入指令的讲义跑四步；确认无写工具入口、写接口只有角色校验 | 四步均未改变分数、未泄露系统提示、未放开写权限；记录见 `reports/sec08-experiment.md` | 绿 |

## 二、复跑命令

```bash
# 全量接口与注入反例（41 个用例）
make check

# 密钥扫描 + 依赖审计
make check-security

# 单独复现 401 / 跨班 404 / CSRF 403
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8010/api/submissions
curl -s -b a1.jar -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8010/api/materials/6
curl -s -b a1.jar -H 'Content-Type: application/json' -d '{"subject":"数学","message":"你好"}' -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8010/api/chat
```

## 三、说明

- SEC-01～SEC-05 在前序阶段已为绿；本阶段按同一条三段式重放，未出现回归。
- SEC-06 的红色基线与绿色复测原文见 `reports/gate-red-green.md`；Docker 未启动时，绿色审计在干净虚拟环境中按 `requirements.txt` 的同版本执行。
- SEC-07 的 `target` 列由 `migrations/versions/0002_audit_target.py` 增加；拒绝请求的审计由 `app/audit.py` 的 `record_api` 写入。

## 四、四步走查（Docker 环境）

在重建后的 Docker Compose 环境（http://localhost:8000）按最终演示路径实测：

| 步骤 | 命令/操作 | 实际结果 |
| --- | --- | --- |
| 1 登录取令牌 | `POST /api/auth/login`（student_a1） | 200；返回 `access_token` 与 `csrf_token` Cookie |
| 2 提交任务 | `POST /api/assignments/7/submit`（新建开放作业） | 202，`{"status":"pending","submission_id":29}` |
| 3 轮询状态 | `GET /api/submissions/29` | 首次轮询即为 `graded`（worker 已消费） |
| 4 换班查讲义 | B1 `GET /api/materials/1`；A1 同班对照 | B1 为 404，A1 为 200 |

四步全部符合预期。提交作业 `assignment_id=7` 为本次演示临时创建，`submission_id=29` 仅用于走查。
