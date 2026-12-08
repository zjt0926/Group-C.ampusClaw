"""真实告警演练：坏网关制造持续技能失败，验证通知在设定时间内送达。

流程：临时 SQLite 库播种 → 8011 端口启动一个把 AI 网关指向坏地址的实例 →
每 6 秒发一次助手提问（全部失败）→ 每 60 秒执行一次 alert_eval →
本地 8012 Webhook 接收器把通知落盘。
用法：python scripts/alert_drill.py
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
PASSWORD = "Campus@123"


def _wait(url, timeout=60):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            response = requests.get(url, timeout=5)
            if response.status_code < 500:
                return True
        except requests.RequestException:
            pass
        time.sleep(0.5)
    return False


def _login(base_url):
    response = requests.post(
        f"{base_url}/api/auth/login",
        json={"username": "student_a1", "password": PASSWORD},
        timeout=10,
    )
    response.raise_for_status()
    return response.json()["token"]


def _chat(base_url, token):
    return requests.post(
        f"{base_url}/api/chat",
        json={"subject": "数学", "message": "求根公式怎么用"},
        headers={"Authorization": f"Bearer {token}"},
        timeout=15,
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8011)
    parser.add_argument("--sink-port", type=int, default=8012)
    parser.add_argument("--duration", type=int, default=180)
    parser.add_argument("--interval", type=int, default=6)
    parser.add_argument("--eval-interval", type=int, default=60)
    args = parser.parse_args()
    base_url = f"http://127.0.0.1:{args.port}"
    webhook = f"http://127.0.0.1:{args.sink_port}/alert"

    db_path = Path(tempfile.gettempdir()) / "campusclaw-alert-drill.db"
    if db_path.exists():
        db_path.unlink()
    state_path = Path(tempfile.gettempdir()) / "campusclaw-alert-drill-state.json"
    if state_path.exists():
        state_path.unlink()
    delivery_log = ROOT / "reports" / "alert-deliveries.log"
    delivery_log.parent.mkdir(parents=True, exist_ok=True)
    delivery_log.write_text("", encoding="utf-8")

    env = os.environ.copy()
    env.update(
        {
            "DATABASE_URL": f"sqlite:///{db_path.as_posix()}",
            "AI_GATEWAY_BASE_URL": "http://127.0.0.1:9",
            "AI_GATEWAY_API_KEY": "offline",
            "AI_GATEWAY_MODEL": "drill-model",
            "AI_TIMEOUT_SECONDS": "1",
            "CELERY_ALWAYS_EAGER": "1",
            "SEARCH_CACHE_TTL": "0",
        }
    )

    print("== 准备临时数据库（真实播种） ==", flush=True)
    seeded = subprocess.run(
        [sys.executable, "-m", "app.seed"],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=90,
    )
    print((seeded.stdout or seeded.stderr).strip(), flush=True)
    if seeded.returncode != 0:
        raise SystemExit("播种失败")

    server_log = open(Path(tempfile.gettempdir()) / "campusclaw-alert-drill-server.log", "w", encoding="utf-8")
    server = subprocess.Popen(
        [sys.executable, "-m", "flask", "--app", "app.wsgi", "run", "-p", str(args.port), "--no-reload"],
        cwd=ROOT,
        env=env,
        stdout=server_log,
        stderr=subprocess.STDOUT,
    )
    sink = subprocess.Popen(
        [
            sys.executable,
            "scripts/alert_sink.py",
            "--port",
            str(args.sink_port),
            "--output",
            str(delivery_log),
        ],
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.STDOUT,
    )

    try:
        if not _wait(f"{base_url}/healthz", timeout=60):
            raise SystemExit("坏网关实例未能启动")
        print(f"实例已启动：{base_url}（AI 网关指向 127.0.0.1:9，必然失败）", flush=True)
        print(f"告警接收器：{webhook} -> {delivery_log}", flush=True)
        token = _login(base_url)

        started = time.time()
        next_eval = started + args.eval_interval
        sent = 0
        evals = []
        while time.time() - started < args.duration:
            response = _chat(base_url, token)
            sent += 1
            if sent == 1 or sent % 5 == 0:
                print(f"[{int(time.time() - started):>3}s] 失败请求 {sent} 次，最后一个返回 {response.status_code}", flush=True)
            if time.time() >= next_eval:
                print(f"[{int(time.time() - started):>3}s] 执行告警判定：", flush=True)
                result = subprocess.run(
                    [
                        sys.executable,
                        "scripts/alert_eval.py",
                        "--base-url",
                        base_url,
                        "--webhook-url",
                        webhook,
                        "--state-file",
                        str(state_path),
                        "--consecutive",
                        "2",
                        "--window-minutes",
                        "5",
                    ],
                    cwd=ROOT,
                    capture_output=True,
                    text=True,
                    timeout=60,
                )
                print(result.stdout.strip(), flush=True)
                evals.append(
                    {
                        "at_seconds": int(time.time() - started),
                        "exit_code": result.returncode,
                        "output": result.stdout.strip(),
                    }
                )
                next_eval += args.eval_interval
            time.sleep(args.interval)
    finally:
        for process in (server, sink):
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
        server_log.close()

    deliveries = [
        json.loads(line)
        for line in delivery_log.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    summary = {
        "duration_seconds": args.duration,
        "failed_requests": sent,
        "evaluations": evals,
        "deliveries": deliveries,
    }
    output = ROOT / "reports" / "alert-drill.json"
    output.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n送达通知 {len(deliveries)} 条，结果写入 {output}", flush=True)
    if not deliveries:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
