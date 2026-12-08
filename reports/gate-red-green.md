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
