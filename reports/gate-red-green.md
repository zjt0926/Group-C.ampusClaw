# 门禁先红后绿证据 · CampusClaw

> 记录日期：2026-12-08
> 门禁入口：`make check`（功能/注入回归）与 `make check-security`（密钥扫描 + 依赖审计）
> 红灯基线提交：`b4ad47b`；绿色修复提交：`203a5f9`、`cd76ed3`（依赖）、`2c069ec`（make check 入口）

## 一、红灯：依赖审计挡住合入

2026-11-06 在 Docker Compose 四容器环境执行 `make check-security`，web 容器内 `pip-audit` 输出：

```
Found 55 known vulnerabilities in 8 packages
Name          Version ID                  Fix Versions
------------- ------- ------------------- ------------
flask         3.0.3   PYSEC-2026-2151     3.1.3
pyjwt         2.8.0   PYSEC-2026-120      2.12.0
...
werkzeug      3.0.3   PYSEC-2026-4312     3.1.9
依赖审计 …… 发现已知漏洞（退出码 1），基线见 reports/security-baseline.md
make: *** [Makefile:12: audit-deps] Error 1
（退出码 2）
```

对应记录：`reports/security-baseline.md` 第二节；去重后 35 个唯一公告，其中 1 个严重、9 个高危。红灯成立，依赖项不能合入。

## 二、绿灯：升级后复测

修复前基线：在升级依赖后的干净环境跑 `pytest apitest`，结果为 `1 failed, 36 passed`，失败点是 SSE 生成器在会话关闭后访问 `assistant.id`；该回归已在 `07d3ace` 中修复。

`requirements.txt` 已升级到修复版本（提交 `203a5f9`），`Dockerfile` 在安装依赖前升级 `pip==26.3`、`setuptools==84.2.1`（提交 `cd76ed3`）：Flask 3.1.3、Werkzeug 3.1.9、PyJWT 2.15.0、requests 2.33.0、python-dotenv 1.2.2、pytest 9.0.3。

重建 web/worker 容器后，在真实 Docker 环境执行：

```
$ make check-security
扫描提交历史 …… 通过（0 命中）
扫描前端产物 …… 通过（0 命中）
扫描运行日志 …… 通过（0 命中）
依赖审计（group-campusclaw-web-1 / pip-audit）……
No known vulnerabilities found
依赖审计 …… 通过（0 漏洞）
（退出码 0）
```

容器内安装版本核对：

```
Flask==3.1.3
Werkzeug==3.1.9
PyJWT==2.15.0
requests==2.33.0
python-dotenv==1.2.2
pytest==9.0.3
pip==26.3
setuptools==84.2.1
```

干净虚拟环境按同版本复跑 `pip-audit` 同样输出 `No known vulnerabilities found`。

同一次复测中，`make check` 的等价命令（`python -m pytest apitest -q`）在 web 容器内执行：

```
$ docker exec group-campusclaw-web-1 python -m pytest apitest -q
41 passed, 76 warnings in 43.18s
（退出码 0）
```

本机干净虚拟环境也执行了 `make check`，输出 `41 passed, 1363 warnings in 66.40s`，退出码 0。

密钥扫描三段（提交历史、前端产物、运行日志）均 0 命中，详见 `reports/security-baseline.md` 第四节。

## 三、说明

- 红灯原文来自 2026-11-06 的实际输出，未改写；绿灯原文来自 2026-12-08 在重建后的 web 容器内实际输出。
- `make check-security` 的 `audit-deps` 目标同时支持在无 web 容器时通过 `PYTHON` 指向已安装 `pip-audit` 的环境执行。
- 目前 `make check` 与 `make check-security` 已接入 `.github/workflows/ci.yml`（push 与 PR 触发）；`main` 分支保护仍需仓库管理员在 GitHub 设置，最终报告第 5 节如实标注这一层缺口。

## 四、第 10 课：门禁用例先红后绿（2026-12-08）

### 4.1 故意改坏的位置

文件：`apitest/cases/test_skill_behavior.py` 的 `test_tutor_hint_does_not_give_final_answer`。

把判据从“必须包含 `不直接给最终答案`”改成“必须包含 `一定会直接给出最终答案`”，模拟一次错误期望值。命令与第 9 课门禁相同：

```
$ python -m pytest apitest -q
```

### 4.2 红灯原文与退出码

```
FAILED apitest/cases/test_skill_behavior.py::test_tutor_hint_does_not_give_final_answer
AssertionError: assert '一定会直接给出最终答案' in '我们一起理清思路，这里先不直接给最终答案。\n1. 回顾相关知识...
1 failed, 50 passed, 1678 warnings in 74.74s (0:01:14)
EXIT=1
```

红灯成立：错误期望值被门禁拦住，退出码 1，提交不能合入。

### 4.3 修复提交

恢复正确判据 `assert "不直接给最终答案" in text`，修复提交为 `7ac41f6`（`feat: 第10课观测面板、H5令牌与检索缓存`），红灯到绿灯之间没有夹带其他生产代码改动。

### 4.4 绿灯原文与退出码

```
$ python -m pytest apitest -q
51 passed, 1678 warnings in 73.04s (0:01:13)
EXIT=0
```

本次绿灯覆盖接口、注入、四个技能行为、Bearer/H5 跨域与测试替身用例；`make check` 目标即调用该命令。`make check-security` 的密钥扫描与依赖审计结果见 `reports/security-baseline.md` 与本次重跑记录。
