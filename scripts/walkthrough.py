"""H5 四步走查：登录取令牌 → 提交 202 → 轮询 pending/running/graded → 外班 404。

按手机浏览器的方式只带 Bearer 令牌，不依赖 Cookie/CSRF；默认附带移动端 UA。
用法：python scripts/walkthrough.py --base-url http://localhost:8000
"""
import argparse
import json
import sys
import time
from pathlib import Path

import requests

MOBILE_UA = (
    "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/125.0 Mobile Safari/537.36"
)
PASSWORD = "Campus@123"


def _login(base_url, username):
    response = requests.post(
        f"{base_url}/api/auth/login",
        json={"username": username, "password": PASSWORD},
        headers={"User-Agent": MOBILE_UA},
        timeout=10,
    )
    response.raise_for_status()
    payload = response.json()
    token = payload["token"]
    return token, payload["user"]


def _headers(token, origin=None):
    headers = {"Authorization": f"Bearer {token}", "User-Agent": MOBILE_UA}
    if origin:
        headers["Origin"] = origin
    return headers


def _get(base_url, path, token, origin=None):
    return requests.get(
        f"{base_url}{path}", headers=_headers(token, origin), timeout=10
    )


def _post(base_url, path, token, payload, origin=None):
    return requests.post(
        f"{base_url}{path}",
        json=payload,
        headers=_headers(token, origin),
        timeout=10,
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--origin", default="", help="跨域走查时传入被允许的 Origin")
    parser.add_argument("--timeout", type=int, default=90)
    args = parser.parse_args()
    base_url = args.base_url.rstrip("/")
    results = {}

    print("== 步骤 1：手机 UA 登录取令牌 ==")
    token, user = _login(base_url, "student_a1")
    results["login"] = {"user": user["username"], "token_prefix": token[:12] + "..."}
    print(f"账号 {user['username']} 登录成功，令牌前缀 {token[:12]}...")

    print("\n== 步骤 2：提交作业返回 202 与任务标识 ==")
    assignments = _get(base_url, "/api/assignments?subject=数学", token, args.origin).json()["items"]
    open_items = [item for item in assignments if not item.get("closed")]
    assert open_items, "没有未截止的数学作业，请先发布一条"
    assignment = open_items[0]
    key = f"h5-{int(time.time())}"
    submitted = _post(
        base_url,
        f"/api/assignments/{assignment['id']}/submit",
        token,
        {"content": "Δ=25-24=1，x=(5±1)/2，x₁=3，x₂=2。", "idempotency_key": key},
        args.origin,
    )
    body = submitted.json()
    print(f"POST /api/assignments/{assignment['id']}/submit -> {submitted.status_code} {body}")
    assert submitted.status_code == 202, submitted.text
    assert body.get("submission_id"), body
    submission_id = body["submission_id"]
    results["submit"] = {"status_code": submitted.status_code, "submission_id": submission_id}

    print("\n== 步骤 3：轮询 pending → running → graded（或直接 graded）==")
    seen = []
    deadline = time.time() + args.timeout
    detail = {}
    while time.time() < deadline:
        detail = _get(base_url, f"/api/submissions/{submission_id}", token, args.origin).json()["submission"]
        status = detail["status"]
        if not seen or seen[-1] != status:
            seen.append(status)
            print(f"轮询状态：{status}")
        if status in {"graded", "failed"}:
            break
        time.sleep(1)
    assert detail.get("status") == "graded", detail
    print(
        f"批改完成：AI 分 {detail.get('ai_score')}，终评 {detail.get('final_score')}，"
        f"依据 {len(detail.get('ai_evidence') or [])} 条"
    )
    results["poll"] = {"seen": seen, "final": detail.get("status"), "ai_score": detail.get("ai_score")}

    print("\n== 步骤 4：换外班账号读本班讲义应 404 ==")
    material_id = _get(base_url, "/api/materials?subject=数学", token, args.origin).json()["items"][0]["id"]
    b_token, _b_user = _login(base_url, "student_b1")
    denied = _get(base_url, f"/api/materials/{material_id}", b_token, args.origin)
    print(f"student_b1 GET /api/materials/{material_id} -> {denied.status_code} {denied.json()}")
    assert denied.status_code == 404, denied.text
    results["cross_class"] = {"status_code": denied.status_code, "material_id": material_id}

    if args.origin:
        preflight = requests.options(
            f"{base_url}/api/auth/login",
            headers={
                "Origin": args.origin,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "Content-Type",
            },
            timeout=10,
        )
        print(f"\nCORS 预检 -> {preflight.status_code}，Allow-Origin={preflight.headers.get('Access-Control-Allow-Origin')}")
        assert preflight.status_code == 200, preflight.text
        assert preflight.headers.get("Access-Control-Allow-Origin") == args.origin
        results["cors"] = {
            "status_code": preflight.status_code,
            "allow_origin": preflight.headers.get("Access-Control-Allow-Origin"),
        }

    output = Path("reports/h5-walkthrough.json")
    output.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n四步全部通过，结果已写入 {output}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:  # noqa: BLE001
        print(f"走查失败：{exc}", file=sys.stderr)
        sys.exit(1)
