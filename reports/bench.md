# 压测与改进 · 第 10 课

> 记录日期：2026-12-08
> 脚本：`bench/k6/submit.js`、`query.js`、`search.js`（参数全部走环境变量）
> 运行方式：`k6` 容器 `grafana/k6:0.54.0`，目标 `http://host.docker.internal:8000`
> 数据：独立压测班 `cls-bench`，40 篇语料 × 500 行 = 20000 个检索片段，账号 `student_bench`

## 一、两轮对比（同一脚本、同一参数：10 VUs，15 秒）

| 轮次 | 条件 | 检索吞吐 | 检索 P95 | 检索错误率 | 查询吞吐 | 查询 P95 | 提交吞吐 | 提交 P95 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 无索引、无缓存 | 5.07 /s | 3.15 s | 0.00% | 213.9 /s | 67.95 ms | 105.9 /s | 137.09 ms |
| B | 有索引、无缓存 | 4.30 /s | 3.43 s | 0.00% | 181.0 /s | 77.86 ms | 109.0 /s | 130.20 ms |
| C | 有索引、有缓存 | **200.1 /s** | **53.11 ms** | 0.00% | 203.0 /s | 73.50 ms | 102.2 /s | 136.77 ms |

原始输出：`bench/results/A-*.txt`、`B-*.txt`、`C-*.txt`。

## 二、改进与归因

1. **检索结果缓存（有效改进）**：`app/retrieval.py` 增加 10 秒 TTL 缓存，键为数据库 URL + 班级 + 学科 + 查询 + 条数；讲义新增/删除时调用 `clear_search_cache()` 失效。B→C 同一脚本同一参数下，检索吞吐从 4.30 /s 提升到 200.1 /s（约 46 倍），P95 从 3.43 s 降到 53.11 ms。
2. **复合索引（未观察到收益）**：迁移 `0003_search_indexes` 增加 `material_chunks(class_id, subject)` 与 `submissions(status, created_at)`。A→B 检索吞吐没有提升，原因是瓶颈在 Python 逐条分词打分，数据库取数不是主要成本；索引保留用于队列深度统计与后续数据量增长，但不把它写成“已提速”。
3. **连接池与 Celery 应用复用（稳定性修复）**：压测初期出现 `FATAL: too many clients already`，查询/提交错误率 0.03%—0.06%。根因是 Celery 每个任务都 `create_app()`，每次新建引擎与连接池。改为每个子进程只建一次 app，并把 PostgreSQL 连接池限制为 `pool_size=3 / max_overflow=3`；修复后 C 轮错误率 0.00%。

改进提交：`7ac41f6`（`feat: 第10课观测面板、H5令牌与检索缓存`，包含检索缓存、索引迁移、连接池与 Celery 应用复用）。

## 三、饱和点（C 轮条件，10 秒一轮）

| 并发 | 查询吞吐 / P95 | 检索吞吐 / P95 | 提交吞吐 / P95 |
| --- | --- | --- | --- |
| 1 VU | 72.9 /s / 15.64 ms | 89.4 /s / 12.65 ms | 42.8 /s / 29.90 ms |
| 5 VU | 184.6 /s / 41.76 ms | 182.4 /s / 38.00 ms | 95.8 /s / 76.37 ms |
| 10 VU | 177.8 /s / 79.32 ms | 198.7 /s / 61.03 ms | 100.3 /s / 136.01 ms |
| 20 VU | 173.1 /s / 139.67 ms | 209.9 /s / 114.14 ms | 101.4 /s / 247.09 ms |

原始输出：`bench/results/S-*.txt`。

## 四、瓶颈归因

- **提交接口**：饱和点约 100 次/秒，这是“接收能力”（写入 + 入队）；批改吞吐由 Celery 消费者数量决定，本环境 `--concurrency=2`，队列深度在 `/metrics` 的 `task_queue_depth` 可直接看到。提升提交吞吐要加消费者或减少入队写放大，不是加大 k6 并发。
- **查询接口**：约 180 次/秒后吞吐持平，P95 从 41.76 ms 升到 139.67 ms，属于数据库连接与审计写入竞争；继续加压只增加排队。
- **检索接口**：无缓存时约 5 次/秒即饱和（2 个 gunicorn worker 的 CPU 被打分占满）；加缓存后饱和点约 200 次/秒，P95 随并发上升但仍在百毫秒级。
- 本轮所有提交均返回 202，未在提交请求内等待批改；批改结果由 worker 异步落库。

## 五、复跑

```bash
# 1. 准备语料（在 web 容器内执行，或本地指向同一 DATABASE_URL）
python scripts/seed_bench.py

# 2. 三接口压测（示例：10 VUs，15 秒）
docker run --rm -v "$PWD/bench:/scripts" \
  -e BASE_URL=http://host.docker.internal:8000 -e ASSIGNMENT_ID=8 \
  -e VUS=10 -e DURATION=15s \
  grafana/k6:0.54.0 run /scripts/k6/search.js

# 3. 清理
python scripts/seed_bench.py --clean
```
