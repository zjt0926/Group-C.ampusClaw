# 返工记录 01 · CSRF 接入引入的回归

> 记录日期：2026-12-08　关联提交：`86e105f`、`07d3ace`
> 记录文件：`reports/rework-01.md`

## 一、哪次修复引入了什么回归

**修复动作**：给所有已登录的写请求加 CSRF 双提交校验，并把 `audit_logs` 的“操作对象”补成独立列。

**引入的回归**：

1. `apitest/test_teacher_grading.py::test_override_permissions` 从预期的 404 变成 403。原因是该校验在 `before_request` 里先于角色与归属判断执行，测试里手工创建的 teacher_b 客户端没有带 `X-CSRF-Token`，请求被 CSRF 层提前拦下。
2. `apitest/test_analytics_audit.py` 中技能日志的 `target` 为空。原因是 `app/audit.py` 里同时存在新旧两个 `record_skill` 定义，旧定义覆盖了新定义，`target` 与 `tokens` 字段没有写入。

## 二、怎么定位

- 先跑 `make check`，两个失败用例名直接给出定位入口：`test_override_permissions` 的 403 与 `test_audit_middleware...` 的 `target` 断言。
- 对照 `app/auth.py` 的 `validate_csrf` 执行顺序，确认 CSRF 在角色判断之前；对照 `app/audit.py` 发现重复函数定义。

## 三、怎么修（可执行）

- 测试侧：在 `apitest/conftest.py` 增加 `attach_csrf(client)`，登录后把 `csrf_token` Cookie 的值写入 `client.environ_base["HTTP_X_CSRF_TOKEN"]`；手工创建客户端的用例（`test_teacher_grading.py`）显式调用它。这样测试仍覆盖真实 CSRF 校验，不做测试环境绕过。
- 代码侧：删除 `app/audit.py` 里旧的 `record_skill` 定义，保留带 `target` 的新定义；在 `record_skill` 中当没有 `*_id` 参数时回退为 `f"{skill}:{action}"`，保证七列中的“操作对象”非空。
- 复测：再跑 `make check`，`41 passed in 74.61s`，退出码 0。

## 四、代价

- 定位：1 次全量回归（约 75 秒）锁定两个失败用例。
- 修复：2 个文件（`apitest/conftest.py`、`app/audit.py`）+ 1 次全量回归（约 75 秒）。
- 教训：安全中间件应明确“先认证、再 CSRF、再角色/归属”的顺序；同一模块新增函数前先查重名，避免旧定义覆盖新定义。
