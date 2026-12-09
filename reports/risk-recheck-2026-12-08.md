# 高风险三查 · 验收复跑记录

> 日期：2026-12-08　代码提交：`8f369b0`　地址：http://127.0.0.1:8000
> 环境：Docker Compose 四容器，复跑时 `db / redis / web` 为 healthy，`worker` 运行中。
> 说明：首次对作业 `id=1` 提交时返回 409 `assignment_closed`（截止时间 2026-11-12），改用开放的演示作业 `id=7` 复跑；以下均为实际输出，未改写。

## 一、并发

### 命令

```powershell
# 学生登录取 Bearer 令牌后，连续提交 20 次，每次换幂等键
# POST /api/assignments/7/submit
# 请求体：{"content":"acceptance concurrency check #N answer text","idempotency_key":"acc2-conc-20261208-N"}
```

```sql
SELECT count(*) AS total,
       count(*) FILTER (WHERE status='graded') AS graded,
       count(*) FILTER (WHERE status='pending') AS pending,
       count(*) FILTER (WHERE status='failed') AS failed,
       min(ai_score) AS min_score, max(ai_score) AS max_score
FROM submissions WHERE idempotency_key LIKE 'acc2-conc-20261208-%';
```

### 输出

```
codes=202x20
P95=0.0317s median=0.0197s max=0.1416s score_keyword_hits=0
sample={"status":"pending","submission_id":11422}

 total | graded | pending | failed | min_score | max_score
-------+--------+---------+--------+-----------+-----------
    20 |     20 |       0 |      0 |        68 |        68

LLEN celery = 0
LLEN unacked = 0
```

### 消费者停机对照

```
submit#1 code=202 body={"status":"pending","submission_id":11442}
submit#2 code=202 body={"status":"pending","submission_id":11443}
submit#3 code=202 body={"status":"pending","submission_id":11444}
queue_while_down=3

 total | graded | pending
-------+--------+---------
     3 |      3 |       0

queue_after=0
```

判定：20/20 为 202，响应不含分数；P95 0.0317 s ≤ 800 ms；20 条全部 `graded`，队列归 0；worker 停机期间 3 条不丢，重启后 3/3 补齐。**通过。**

## 二、事务

### 顺序同键

```
first code=202 body={"status":"pending","submission_id":11445}
second code=200 body={"status":"graded","submission_id":11445}

  id   |   idempotency_key    | status | ai_score | teacher_score
-------+----------------------+--------+----------+---------------
 11445 | acc2-tx-seq-20261208 | graded |       68 |
```

### 并行同键

```
A 202 {"status":"pending","submission_id":11446}
B 200 {"status":"graded","submission_id":11446}

  id   |    idempotency_key     | status | ai_score
-------+------------------------+--------+----------
 11446 | acc2-tx-par2-20261208  | graded |       68
(1 row)
```

### 重复投递

对已完成提交 `11445` 再投一次 `grade_submission_task.delay(11445)`：

```
投递前：11445 | graded | 68 | 2026-12-08 15:18:25.468087
投递后：11445 | graded | 68 | 2026-12-08 15:18:25.468087
审计 success 记录：1 条
```

### 唯一约束

```
          conname          |                pg_get_constraintdef
---------------------------+-----------------------------------------------------
 uq_submission_idempotency | UNIQUE (assignment_id, student_id, idempotency_key)
```

判定：同键顺序与并行都只留 1 行、返回同一 `submission_id`；重复投递后分数、时间、审计条数不变；唯一约束存在。**通过。**

## 三、权限

### 命令

```powershell
# A1 = student_a1（cls-a），B1 = student_b1（cls-b）
# 分别登录取 Bearer 令牌后请求：
GET /api/materials/6
GET /api/materials/search?q=空集
GET /api/submissions/3
GET /api/materials?subject=数学
```

### 输出

```
A1 GET material 6 = 404
B1 GET material 6 = 200
A1 search total=0 matched=False
B1 search total=2 matched=True
A1 GET submission 3 = 404
A1 materials ids=1
```

判定：跨班读讲义、读提交均为 404；跨班检索 0 条；本班对照 200 且有命中；本班讲义列表只返回 cls-a 的 `id=1`。**通过。**

## 四、结论

三项高风险检查在 2026-12-08 的容器环境复跑均通过，判据与 `reports/risk-concurrency.md`、`reports/risk-transaction.md`、`reports/risk-authz.md` 一致。
