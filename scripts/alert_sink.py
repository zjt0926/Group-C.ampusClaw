"""本地 Webhook 接收器：把告警投递原样写入文件，作为「通知已送达」的证据。

用法：python scripts/alert_sink.py --port 8012 --output reports/alert-deliveries.log
"""
import argparse
import json
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    output = "reports/alert-deliveries.log"

    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length).decode("utf-8", errors="replace")
        record = {
            "received_at": datetime.now(timezone.utc).isoformat(),
            "path": self.path,
            "payload": json.loads(raw) if raw else {},
        }
        with open(self.output, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b'{"ok": true}')
        print(f"delivered: {record['payload'].get('skill')} -> {self.output}", flush=True)

    def log_message(self, _format, *_args):
        return


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8012)
    parser.add_argument("--output", default="reports/alert-deliveries.log")
    args = parser.parse_args()
    Handler.output = args.output
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"alert sink listening on http://{args.host}:{args.port} -> {args.output}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
