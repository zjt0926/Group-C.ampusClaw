"""高风险三查验收脚本：并发、事务、权限。

用法：
  python scripts/risk_acceptance.py --base-url http://127.0.0.1:8000
  python scripts/risk_acceptance.py --assignment-id 7 --count 20
  python scripts/risk_acceptance.py --worker-stop   # 额外做消费者停机对照

依赖：
  - 已启动的 Docker Compose 环境（web / worker / db / redis）
  - Python 依赖 requests（已在 requirements.txt）
  - 账号 student_a1（本班）与 student_b1（外班），默认密码 Campus@123

输出为 PASS / FAIL / UNEXECUTED，退出码 0 表示三项全部通过。
"""

import argparse
import concurrent.futures
import math
from pathlib import Path
import re
import subprocess
import sys
import time
import uuid

import requests

DEFAULT_PASSWORD = "Campus@123"
SUBJECT = "数学"
ROOT = str(Path(__file__).resolve().parents[1])


class Result:
    def __init__(self):
        self.items = []

    def add(self, name, status, detail):
        self.items.append({"name": name, "status": status, "detail": detail})

    def count(self, status):
        return sum(1 for item in self.items if item["status"] == status)


def compose(args, timeout=90):
    """执行 docker compose 命令；失败时返回 (None, 错误信息)。"""
    try:
        completed = subprocess.run(
            ["docker", "compose"] + args,
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
        return None, str(exc)
    if completed.returncode != 0:
        return None, (completed.stderr or completed.stdout).strip()
    return completed.stdout.strip(), ""


def psql(sql):
    output, error = compose(
        ["exec", "-T", "db", "psql", "-U", "campusclaw", "-d", "campusclaw", "-t", "-A", "-c", sql]
    )
    if output is None:
        return None, error
    return output.strip(), ""


def redis_int(command):
    output, error = compose(["exec", "-T", "redis", "redis-cli"] + command)
    if output is None:
        return None, error
    try:
        return int(output.strip().splitlines()[0]), ""
    except (ValueError, IndexError):
        return None, f"无法解析 redis 输出：{output!r}"


class Api:
    def __init__(self, base_url):
        self.base_url = base_url.rstrip("/")
        self.session = requests.Session()

    def login(self, username, password):
        response = self.session.post(
            f"{self.base_url}/api/auth/login",
            json={"username": username, "password": password},
            timeout=15,
        )
        response.raise_for_status()
        payload = response.json()
        return payload["token"], payload["user"]

    def request(self, method, path, token, **kwargs):
        headers = kwargs.pop("headers", {})
        headers["Authorization"] = f"Bearer {token}"
        return self.session.request(
            method, f"{self.base_url}{path}", headers=headers, timeout=30, **kwargs
        )

    def get_json(self, path, token, **kwargs):
        response = self.request("GET", path, token, **kwargs)
        return response, response.json()

    def post_json(self, path, token, payload):
        return self.request("POST", path, token, json=payload)


def wait_submission(api, token, submission_id, timeout=45):
    deadline = time.time() + timeout
    last = {}
    while time.time() < deadline:
        response, payload = api.get_json(f"/api/submissions/{submission_id}", token)
        if response.status_code != 200:
            return last
        last = payload.get("submission", {})
        if last.get("status") in {"graded", "failed"}:
            return last
        time.sleep(0.5)
    return last


def choose_assignment(api, token, assignment_id):
    response, payload = api.get_json(
        "/api/assignments", token, params={"subject": SUBJECT}
    )
    response.raise_for_status()
    items = payload.get("items", [])
    if assignment_id is not None:
        selected = next((item for item in items if item["id"] == assignment_id), None)
        if selected is None:
            raise RuntimeError(f"作业 {assignment_id} 不属于当前班级或学科")
        if selected.get("closed"):
            raise RuntimeError(f"作业 {assignment_id} 已过截止时间")
        return selected

    opened = [item for item in items if not item.get("closed")]
    if not opened:
        raise RuntimeError("没有开放的数学作业，请先发布作业或传 --assignment-id")
    return opened[0]


def section_concurrency(api, token, assignment_id, count, result, worker_stop):
    prefix = f"risk-conc-{int(time.time())}-{uuid.uuid4().hex[:6]}"
    codes = []
    times = []
    submissions = []

    for index in range(1, count + 1):
        body = {
            "content": f"高风险并发验收第 {index} 次提交",
            "idempotency_key": f"{prefix}-{index}",
        }
        started = time.perf_counter()
        response = api.post_json(f"/api/assignments/{assignment_id}/submit", token, body)
        elapsed = time.perf_counter() - started
        times.append(elapsed)
        codes.append(response.status_code)
        try:
            payload = response.json()
        except ValueError:
            payload = {}
        if response.status_code == 202 and payload.get("submission_id"):
            submissions.append(payload["submission_id"])

    sorted_times = sorted(times)
    p95 = sorted_times[math.ceil(0.95 * len(sorted_times)) - 1]
    all_accepted = len(codes) == count and all(code == 202 for code in codes)
    if not all_accepted:
        result.add("并发", "FAIL", f"提交状态码：{codes}")
        return

    deadline = time.time() + 45
    final = {}
    while time.time() < deadline:
        final = {
            submission_id: wait_submission(api, token, submission_id, timeout=5)
            for submission_id in submissions
        }
        if all(item.get("status") in {"graded", "failed"} for item in final.values()):
            break
        time.sleep(1)

    graded = sum(1 for item in final.values() if item.get("status") == "graded")
    failed = sum(1 for item in final.values() if item.get("status") == "failed")

    row_count, row_error = psql(
        "SELECT count(*), "
        "count(*) FILTER (WHERE status='graded'), "
        "count(*) FILTER (WHERE status='pending'), "
        "count(*) FILTER (WHERE status='failed') "
        f"FROM submissions WHERE idempotency_key LIKE '{prefix}-%';"
    )
    celery, celery_error = redis_int(["LLEN", "celery"])
    unacked, unacked_error = redis_int(["LLEN", "unacked"])

    detail = (
        f"{count}/{count} 为 202；P95 {p95:.4f}s；API 终态 graded={graded} failed={failed}"
    )
    if row_count is not None and not row_error:
        detail += f"；数据库 {row_count}"
    else:
        detail += f"；数据库未执行（{row_error}）"
    if celery is not None and unacked is not None:
        detail += f"；队列 celery={celery} unacked={unacked}"
    else:
        detail += f"；队列未执行（{celery_error or unacked_error}）"

    ok = (
        p95 <= 0.8
        and graded == count
        and failed == 0
        and row_count is not None
        and row_count.startswith(f"{count}|{count}|0|0")
        and celery == 0
        and unacked == 0
    )
    result.add("并发", "PASS" if ok else "FAIL", detail)

    if worker_stop:
        section_worker_stop(api, token, assignment_id, result)


def section_worker_stop(api, token, assignment_id, result):
    prefix = f"risk-dur-{int(time.time())}-{uuid.uuid4().hex[:6]}"
    start_output, start_error = compose(["stop", "worker"])
    if start_output is None:
        result.add("并发-停机对照", "UNEXECUTED", f"无法停止 worker：{start_error}")
        return
    try:
        codes = []
        submission_ids = []
        for index in range(1, 4):
            body = {
                "content": f"高风险停机对照第 {index} 次提交",
                "idempotency_key": f"{prefix}-{index}",
            }
            response = api.post_json(
                f"/api/assignments/{assignment_id}/submit", token, body
            )
            codes.append(response.status_code)
            try:
                submission_ids.append(response.json().get("submission_id"))
            except ValueError:
                pass
        queue_while_down, queue_error = redis_int(["LLEN", "celery"])
    finally:
        start_output, start_error = compose(["start", "worker"])

    if codes != [202, 202, 202] or queue_while_down != 3:
        result.add(
            "并发-停机对照",
            "FAIL",
            f"提交状态码={codes}，停机队列={queue_while_down}，错误={queue_error}",
        )
        return
    if start_output is None:
        result.add("并发-停机对照", "FAIL", f"worker 重启失败：{start_error}")
        return
    time.sleep(10)
    statuses = [
        wait_submission(api, token, submission_id, timeout=20)
        for submission_id in submission_ids
        if submission_id
    ]
    graded = sum(1 for item in statuses if item.get("status") == "graded")
    queue_after, queue_error = redis_int(["LLEN", "celery"])
    ok = graded == 3 and queue_after == 0
    result.add(
        "并发-停机对照",
        "PASS" if ok else "FAIL",
        f"停机期间 3/3 为 202、队列=3；重启后 graded={graded}/3、队列={queue_after}",
    )


def section_transaction(api, token, assignment_id, result):
    sequential_key = f"risk-tx-seq-{int(time.time())}-{uuid.uuid4().hex[:6]}"
    body = {
        "content": "高风险事务验收：同一幂等键顺序提交",
        "idempotency_key": sequential_key,
    }
    first = api.post_json(f"/api/assignments/{assignment_id}/submit", token, body)
    if first.status_code != 202:
        result.add("事务", "FAIL", f"首次提交返回 {first.status_code}：{first.text[:160]}")
        return
    submission_id = first.json()["submission_id"]
    final = wait_submission(api, token, submission_id)
    if final.get("status") != "graded":
        result.add("事务", "FAIL", f"首次提交未完成批改，最终状态 {final.get('status')}")
        return

    second = api.post_json(f"/api/assignments/{assignment_id}/submit", token, body)
    second_payload = second.json()
    sequential_ok = (
        second.status_code == 200
        and second_payload.get("submission_id") == submission_id
        and second_payload.get("status") == "graded"
    )

    parallel_key = f"risk-tx-par-{int(time.time())}-{uuid.uuid4().hex[:6]}"
    parallel_body = {
        "content": "高风险事务验收：同一幂等键并行提交",
        "idempotency_key": parallel_key,
    }

    def post_once():
        return requests.post(
            f"{api.base_url}/api/assignments/{assignment_id}/submit",
            headers={"Authorization": f"Bearer {token}"},
            json=parallel_body,
            timeout=30,
        )

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
        parallel_responses = list(executor.map(lambda _: post_once(), range(2)))
    parallel_ids = []
    parallel_codes = []
    for response in parallel_responses:
        parallel_codes.append(response.status_code)
        try:
            parallel_ids.append(response.json().get("submission_id"))
        except ValueError:
            parallel_ids.append(None)
    parallel_ok = (
        len(set(parallel_ids)) == 1
        and parallel_ids[0] is not None
        and sorted(parallel_codes) == [200, 202]
    )

    rows, rows_error = psql(
        "SELECT id,status,ai_score FROM submissions "
        f"WHERE idempotency_key IN ('{sequential_key}', '{parallel_key}') ORDER BY id;"
    )
    row_lines = [line for line in (rows or "").splitlines() if line.strip()]
    rows_ok = (
        len(row_lines) == 2
        and all("|graded|" in line for line in row_lines)
    )
    constraint, constraint_error = psql(
        "SELECT conname || '|' || pg_get_constraintdef(oid) FROM pg_constraint "
        "WHERE conrelid='submissions'::regclass AND contype='u';"
    )
    unique_ok = (
        constraint is not None
        and "uq_submission_idempotency" in constraint
        and "assignment_id" in constraint
        and "student_id" in constraint
        and "idempotency_key" in constraint
    )

    before, before_error = psql(
        "SELECT status,ai_score,graded_at FROM submissions "
        f"WHERE id={submission_id};"
    )
    audit_before, audit_before_error = psql(
        "SELECT count(*) FROM audit_logs WHERE skill='homework_grade' "
        f"AND status='success' AND params LIKE '%\"submission_id\": {submission_id}%';"
    )
    delivery, delivery_error = compose(
        [
            "exec",
            "-T",
            "worker",
            "python",
            "-c",
            "from app.tasks import grade_submission_task; "
            f"print(grade_submission_task.delay({submission_id}).id)",
        ]
    )
    if delivery is not None:
        time.sleep(4)
        after, after_error = psql(
            "SELECT status,ai_score,graded_at FROM submissions "
            f"WHERE id={submission_id};"
        )
        audit_after, audit_after_error = psql(
            "SELECT count(*) FROM audit_logs WHERE skill='homework_grade' "
            f"AND status='success' AND params LIKE '%\"submission_id\": {submission_id}%';"
        )
    else:
        after = after_error = audit_after = audit_after_error = None

    details = [
        f"顺序 {first.status_code}->{second.status_code}，id={submission_id}",
        f"并行状态码={parallel_codes}，id={parallel_ids}",
        f"数据库行={rows or rows_error}",
        f"唯一约束={'存在' if unique_ok else (constraint_error or '缺失')}",
    ]
    if delivery is None:
        details.append(f"重复投递未执行（{delivery_error}）")
    else:
        unchanged = after == before and audit_after == audit_before
        details.append(
            f"重复投递后分数/时间{'不变' if unchanged else '变化'}，"
            f"审计条数 {audit_before}->{audit_after}"
        )
        if after_error or audit_after_error:
            details.append(f"重复投递查询错误={after_error or audit_after_error}")

    ok = (
        sequential_ok
        and parallel_ok
        and rows_ok
        and unique_ok
        and delivery is not None
        and after == before
        and audit_after == audit_before
    )
    result.add("事务", "PASS" if ok else "FAIL", "；".join(details))


def section_authz(api_a1, a1_token, api_b1, b1_token, result):
    a1_materials, a1_payload = api_a1.get_json(
        "/api/materials", a1_token, params={"subject": SUBJECT}
    )
    b1_materials, b1_payload = api_b1.get_json(
        "/api/materials", b1_token, params={"subject": SUBJECT}
    )
    if a1_materials.status_code != 200 or b1_materials.status_code != 200:
        result.add("权限", "FAIL", "本班或外班讲义列表不可读")
        return
    a1_items = a1_payload.get("items", [])
    b1_items = b1_payload.get("items", [])
    if not a1_items or not b1_items:
        result.add("权限", "UNEXECUTED", "缺少本班或外班讲义，无法做跨班对照")
        return

    b1_material_id = b1_items[0]["id"]
    b1_material, b1_detail = api_b1.get_json(f"/api/materials/{b1_material_id}", b1_token)
    if b1_material.status_code != 200:
        result.add("权限", "FAIL", f"外班读自己的讲义返回 {b1_material.status_code}")
        return

    title = b1_detail.get("material", {}).get("title") or "空集"
    chunks = b1_detail.get("material", {}).get("chunks", [])
    candidates = []
    for chunk in chunks[:8]:
        text = re.sub(r"[^\u4e00-\u9fa5]", "", chunk.get("text", ""))
        for size in (2, 3, 4):
            for index in range(0, max(0, len(text) - size + 1)):
                candidate = text[index : index + size]
                if candidate not in candidates:
                    candidates.append(candidate)
    if title not in candidates:
        candidates.insert(0, title)
    candidates = candidates[:60]

    a1_search_payload = {}
    b1_search_payload = {}
    query = ""
    for candidate in candidates:
        a1_response, a1_payload = api_a1.get_json(
            "/api/materials/search", a1_token, params={"subject": SUBJECT, "q": candidate}
        )
        b1_response, b1_payload = api_b1.get_json(
            "/api/materials/search", b1_token, params={"subject": SUBJECT, "q": candidate}
        )
        if (
            a1_response.status_code == 200
            and b1_response.status_code == 200
            and a1_payload.get("total") == 0
            and b1_payload.get("total", 0) > 0
        ):
            query = candidate
            a1_search_payload = a1_payload
            b1_search_payload = b1_payload
            break
    if not query:
        result.add("权限", "FAIL", "找不到只在外班命中的检索词，无法验证跨班检索隔离")
        return

    a1_cross = api_a1.request("GET", f"/api/materials/{b1_material_id}", a1_token)
    b1_own = api_b1.request("GET", f"/api/materials/{b1_material_id}", b1_token)

    b1_submissions, b1_submission_payload = api_b1.get_json(
        "/api/submissions", b1_token, params={"subject": SUBJECT}
    )
    cross_submission = None
    if b1_submissions.status_code == 200 and b1_submission_payload.get("items"):
        cross_submission = b1_submission_payload["items"][0]["id"]
        cross_submission_status = api_a1.request(
            "GET", f"/api/submissions/{cross_submission}", a1_token
        ).status_code
    else:
        cross_submission_status = None

    a1_ids = {item["id"] for item in a1_items}
    detail = (
        f"跨班讲义 {a1_cross.status_code} / 外班对照 {b1_own.status_code}；"
        f"跨班检索 total={a1_search_payload.get('total')} matched={a1_search_payload.get('matched')}；"
        f"外班对照 total={b1_search_payload.get('total')} matched={b1_search_payload.get('matched')}；"
        f"本班列表含外班讲义={b1_material_id in a1_ids}"
    )
    if cross_submission is not None:
        detail += f"；跨班提交 {cross_submission_status}（id={cross_submission}）"
    else:
        detail += "；外班无提交，跨班提交检查跳过"

    ok = (
        a1_cross.status_code == 404
        and b1_own.status_code == 200
        and a1_search_payload.get("total") == 0
        and b1_search_payload.get("total", 0) > 0
        and b1_material_id not in a1_ids
        and (cross_submission is None or cross_submission_status == 404)
    )
    result.add("权限", "PASS" if ok else "FAIL", detail)


def main():
    parser = argparse.ArgumentParser(description="高风险三查验收：并发、事务、权限")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--assignment-id", type=int, default=None)
    parser.add_argument("--count", type=int, default=20)
    parser.add_argument("--password", default=DEFAULT_PASSWORD)
    parser.add_argument("--username-a1", default="student_a1")
    parser.add_argument("--username-b1", default="student_b1")
    parser.add_argument("--worker-stop", action="store_true", help="额外执行消费者停机对照")
    args = parser.parse_args()

    api_a1 = Api(args.base_url)
    api_b1 = Api(args.base_url)
    result = Result()
    try:
        a1_token, _ = api_a1.login(args.username_a1, args.password)
        b1_token, _ = api_b1.login(args.username_b1, args.password)
        assignment = choose_assignment(api_a1, a1_token, args.assignment_id)
        print(f"验收作业：id={assignment['id']} title={assignment['title']}\n")
        section_concurrency(
            api_a1, a1_token, assignment["id"], args.count, result, args.worker_stop
        )
        section_transaction(api_a1, a1_token, assignment["id"], result)
        section_authz(api_a1, a1_token, api_b1, b1_token, result)
    except Exception as exc:  # noqa: BLE001
        print(f"[ERROR] {exc}")
        return 2

    print("高风险三查结果：")
    for item in result.items:
        print(f"[{item['status']}] {item['name']}：{item['detail']}")
    passed = result.count("PASS")
    failed = result.count("FAIL")
    unexecuted = result.count("UNEXECUTED")
    print(f"\n汇总：PASS {passed} / FAIL {failed} / UNEXECUTED {unexecuted}")
    if failed or unexecuted or passed < 3:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
