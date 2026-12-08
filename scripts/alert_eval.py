"""告警判定：5 分钟窗口内任一技能错误率连续高于阈值 → 通知负责人。

判定 = 观察量（技能错误率）+ 持续条件（连续 N 次评估）+ 动作（POST Webhook）。
用法：python scripts/alert_eval.py --webhook-url http://127.0.0.1:8012/alert
"""
import argparse
import json
import os
import sys
import tempfile
from datetime import datetime, timezone

import requests


def _state_path(value):
    if value:
        return value
    return os.path.join(tempfile.gettempdir(), "campusclaw-alert-state.json")


def _load_state(path):
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return {}


def _save_state(path, state):
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(state, handle, ensure_ascii=False, indent=2)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--webhook-url", default="")
    parser.add_argument("--window-minutes", type=int, default=5)
    parser.add_argument("--threshold", type=float, default=0.01)
    parser.add_argument("--consecutive", type=int, default=2)
    parser.add_argument("--state-file", default="")
    parser.add_argument("--dashboard-url", default="http://localhost:8000/teacher/audit")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args()

    state_file = _state_path(args.state_file)
    state = _load_state(state_file)
    try:
        response = requests.get(
            f"{args.base_url.rstrip('/')}/api/observability/summary",
            params={"minutes": args.window_minutes},
            timeout=10,
        )
        response.raise_for_status()
        summary = response.json()
    except Exception as exc:  # noqa: BLE001
        print(f"读取观测指标失败：{exc}")
        return 2

    triggered = []
    for skill in summary.get("skills", []):
        key = skill["skill"]
        total = int(skill.get("total") or 0)
        rate = skill.get("error_rate")
        entry = state.setdefault(key, {"streak": 0, "notified": False})
        breach = total > 0 and rate is not None and rate > args.threshold
        if breach:
            entry["streak"] = int(entry.get("streak", 0)) + 1
        else:
            entry["streak"] = 0
            entry["notified"] = False
        status = "BREACH" if breach else "ok"
        if not args.quiet:
            shown = "—" if rate is None else f"{rate * 100:.2f}%"
            print(
                f"{key:<16} total={total:<4} error_rate={shown:<8} "
                f"streak={entry['streak']}/{args.consecutive} {status}"
            )
        if breach and entry["streak"] >= args.consecutive and not entry.get("notified"):
            payload = {
                "rule": f"{key} 错误率连续 {args.consecutive} 次高于 {args.threshold:.0%}",
                "skill": key,
                "label": skill.get("label", key),
                "window_minutes": args.window_minutes,
                "total": total,
                "failures": skill.get("failures"),
                "error_rate": rate,
                "dashboard_url": args.dashboard_url,
                "fired_at": datetime.now(timezone.utc).isoformat(),
            }
            if args.webhook_url:
                try:
                    delivery = requests.post(args.webhook_url, json=payload, timeout=5)
                    payload["delivery_status"] = delivery.status_code
                except Exception as exc:  # noqa: BLE001
                    payload["delivery_status"] = f"error: {exc}"
            else:
                payload["delivery_status"] = "no-webhook-configured"
            print(f"ALERT {json.dumps(payload, ensure_ascii=False)}")
            triggered.append(payload)
            entry["notified"] = True

    _save_state(state_file, state)
    return 3 if triggered else 0


if __name__ == "__main__":
    sys.exit(main())
