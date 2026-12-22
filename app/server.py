"""Small local-only HTTP API with bounded metric cardinality."""
import json
import os
import signal
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

BUCKETS = (0.01, 0.025, 0.05, 0.1, 0.3, 0.5, 1.0, 2.0)


class Metrics:
    def __init__(self):
        self.lock = threading.Lock()
        self.requests = {"success": 0, "error": 0}
        self.buckets = [0] * len(BUCKETS)
        self.total_duration = 0.0
        self.inflight = 0

    def begin(self):
        with self.lock:
            self.inflight += 1

    def complete(self, status, elapsed):
        with self.lock:
            self.inflight -= 1
            self.requests["success" if status == 200 else "error"] += 1
            self.total_duration += elapsed
            for i, bound in enumerate(BUCKETS):
                if elapsed <= bound:
                    self.buckets[i] += 1

    def render(self):
        with self.lock:
            count = sum(self.requests.values())
            lines = [
                "# HELP lab_requests_total Completed work requests.",
                "# TYPE lab_requests_total counter",
                *[f'lab_requests_total{{outcome="{k}"}} {v}' for k, v in self.requests.items()],
                "# HELP lab_request_duration_seconds Work handler elapsed time.",
                "# TYPE lab_request_duration_seconds histogram",
                *[f'lab_request_duration_seconds_bucket{{le="{bound:g}"}} {n}'
                  for bound, n in zip(BUCKETS, self.buckets)],
                f'lab_request_duration_seconds_bucket{{le="+Inf"}} {count}',
                f"lab_request_duration_seconds_count {count}",
                f"lab_request_duration_seconds_sum {self.total_duration:.9f}",
                "# HELP lab_inflight_requests Work requests currently in progress.",
                "# TYPE lab_inflight_requests gauge",
                f"lab_inflight_requests {self.inflight}",
            ]
            return ("\n".join(lines) + "\n").encode()


class Handler(BaseHTTPRequestHandler):
    # HTTP/1.0 closes each connection; this keeps the tiny example simple.
    def log_message(self, *args):
        # Log only meaningful work failures/slow responses; avoid scrape noise.
        return

    def respond(self, status, body, content_type="application/json"):
        if not isinstance(body, bytes):
            body = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/healthz":
            return self.respond(200, {"status": "ok"})
        if path == "/metrics":
            return self.respond(200, self.server.metrics.render(),
                                "text/plain; version=0.0.4; charset=utf-8")
        if path == "/":
            return self.respond(200, {
                "service": "SRE reliability lab",
                "routes": ["/work", "/healthz", "/metrics"],
                "note": "Synthetic traffic only; inspect Grafana on port 3000."
            })
        if path != "/work":
            return self.respond(404, {"error": "not found"})
        fault = self.headers.get("X-Lab-Fault", "")
        if fault and (not self.server.faults_enabled or fault not in {"error", "slow"}):
            return self.respond(400, {"error": "fault injection unavailable or invalid"})
        started = time.monotonic()
        self.server.metrics.begin()
        status = 503 if fault == "error" else 200
        try:
            time.sleep(0.65 if fault == "slow" else 0.025)
            self.respond(status, {"status": "simulated dependency unavailable"}
                         if status == 503 else {"status": "ok"})
        except (BrokenPipeError, ConnectionResetError):
            # A disconnected client is a bad outcome from the server viewpoint.
            status = 503
        finally:
            elapsed = time.monotonic() - started
            self.server.metrics.complete(status, elapsed)
            if status != 200 or elapsed > 0.3:
                print(json.dumps({"event": "work_request", "status": status,
                                  "duration_ms": round(elapsed * 1000, 1)}), flush=True)


class LabServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address, faults_enabled=False):
        self.metrics = Metrics()
        self.faults_enabled = faults_enabled
        super().__init__(address, Handler)


def main():
    server = LabServer(("0.0.0.0", int(os.getenv("PORT", "8080"))),
                       faults_enabled=os.getenv("LAB_ENABLE_FAULTS", "0") == "1")

    def shutdown(_signum, _frame):
        # HTTPServer.shutdown() must run outside serve_forever's thread.
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, shutdown)
    signal.signal(signal.SIGINT, shutdown)
    print("Reliability lab listening", flush=True)
    with server:
        server.serve_forever()


if __name__ == "__main__":
    main()
