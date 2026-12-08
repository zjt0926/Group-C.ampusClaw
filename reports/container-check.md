# 容器化与一键启动验证 · 交付验证阶段

> 记录日期：2026-12-08
> 口径：沿用项目实际技术栈 PostgreSQL 16 + Redis 7（通用模板写 MySQL + Qdrant，本项目不迁移数据层，原因见报告）

## 一、多阶段镜像

`Dockerfile` 分 `builder` 与 `runtime`：

- builder 用 `pip wheel` 产出全部依赖 wheel（含 `pip==26.3`、`setuptools==84.2.1`），并把 `app/` 编译为字节码后删除 `.py`。
- runtime 只装 wheel、复制编译后的 `app/`、迁移脚本、入口脚本；不复制测试、报告、Git 历史与构建工具；以非 root 用户 `campusclaw` 运行。
- 密钥与环境值全部通过 Compose 环境变量注入，镜像内不写任何 Key。

镜像编号取构建时的提交编号，并写入 OCI 标签：

```
$ docker inspect --format '{{json .Config.Labels}}' campusclaw-web:7ac41f68b91d
{"org.opencontainers.image.description":"CampusClaw 班级 AI 学科助手",
 "org.opencontainers.image.revision":"7ac41f68b91d",
 "org.opencontainers.image.title":"campusclaw"}

$ docker images campusclaw-web --format '{{.Repository}}:{{.Tag}} {{.Size}}'
campusclaw-web:7ac41f68b91d   362MB
```

源码与可导入性核对：

```
$ docker run --rm --entrypoint sh campusclaw-web:7ac41f68b91d \
    -c 'find /app/app -name "*.py" | wc -l; find /app/app -name "*.pyc" | wc -l'
0
68

$ docker run --rm --entrypoint python campusclaw-web:7ac41f68b91d \
    -c "from app import create_app; create_app(); print('import ok')"
import ok
```

## 二、当前栈状态

```
$ docker compose ps --format "table {{.Name}}\t{{.Image}}\t{{.Status}}"
NAME                        IMAGE                            STATUS
group-campusclaw-db-1       postgres:16-alpine               Up (healthy)
group-campusclaw-redis-1    redis:7-alpine                   Up (healthy)
group-campusclaw-web-1      campusclaw-web:7ac41f68b91d      Up (healthy)
group-campusclaw-worker-1   campusclaw-worker:7ac41f68b91d   Up
```

`GET /healthz` 返回：

```json
{"audit_failures":0,"db":true,"redis":true,"status":"ok","time":"2026-12-08T12:28:33.561879Z"}
```

## 三、换目录一键启动（真实验证）

把仓库复制到临时目录（排除 `.git`、`.venv`、`__pycache__`、`reports`、`apitest` 等），只按 `README.md` 的 `docker compose up -d --build` 启动，另起项目名与端口避免冲突：

```
$ docker compose -p campusclaw-clean up -d --build
...
 Container campusclaw-clean-web-1 Started
 Container campusclaw-clean-worker-1 Started

$ docker compose -p campusclaw-clean ps -a
campusclaw-clean-db-1       Up (healthy)
campusclaw-clean-redis-1    Up (healthy)
campusclaw-clean-web-1      Up (healthy)
campusclaw-clean-worker-1   Up

$ curl http://localhost:8020/healthz
{"audit_failures":0,"db":true,"redis":true,"status":"ok",...}
```

首次在空库启动时发现并修复了一个真实问题：`0001_initial` 的 `create_all` 会按当前模型建表，随后 `0002_audit_target` 再执行 `ALTER TABLE ... ADD COLUMN target` 报 `DuplicateColumn`，web 容器退出。修复为 0002 先检查列是否存在（`sa.inspect(...).get_columns`），再决定是否补列；0003 索引迁移同样先检查索引。修复后在全新数据库重新启动，四容器全部就绪，上述 healthz 即修复后的输出。

验证完成后执行 `docker compose -p campusclaw-clean down -v` 清理临时容器、网络与数据卷。

## 四、就绪探针与依赖顺序

- `db`：`pg_isready`，`redis`：`PING`，`web`：请求 `http://127.0.0.1:8000/healthz`。
- `web` 与 `worker` 都通过 `depends_on: condition: service_healthy` 等数据库与 Redis 就绪后再启动，不靠脚本里的等待循环。
- 数据库连不上时 `/healthz` 返回 503，Compose 不会把实例标记为 healthy，发布侧不会接流量。

## 五、已知差异

- Compose 为 `web + worker + db + redis` 四服务，不是模板中的“应用 + MySQL + Qdrant”三服务；这是项目既有数据层的实际形态，迁移到 MySQL/Qdrant 会牵动迁移、检索与测试，本阶段不承担该风险。
- Docker Hub 直连受限时，k6 使用 `docker.m.daocloud.io/grafana/k6:0.54.0` 镜像；应用基础镜像 `python:3.11-slim`、`postgres:16-alpine`、`redis:7-alpine` 已在本地可用。

