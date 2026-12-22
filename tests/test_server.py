import json
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, ProxyHandler, build_opener

from app.server import LabServer, Metrics


class MetricTests(unittest.TestCase):
    def test_histogram_and_outcomes(self):
        metrics = Metrics()
        metrics.begin()
        metrics.complete(200, .02)
        metrics.begin()
        metrics.complete(503, .65)
        raw = metrics.render().decode()
        self.assertIn('lab_requests_total{outcome="success"} 1', raw)
        self.assertIn('lab_requests_total{outcome="error"} 1', raw)
        self.assertIn('lab_request_duration_seconds_bucket{le="0.025"} 1', raw)
        self.assertIn('lab_request_duration_seconds_bucket{le="0.3"} 1', raw)
        self.assertIn('lab_request_duration_seconds_bucket{le="1"} 2', raw)
        self.assertIn('lab_request_duration_seconds_bucket{le="+Inf"} 2', raw)
        self.assertIn("lab_request_duration_seconds_count 2", raw)
        self.assertIn("lab_inflight_requests 0", raw)


class HttpTests(unittest.TestCase):
    def setUp(self):
        self.server = LabServer(("127.0.0.1", 0), faults_enabled=True)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        self.opener = build_opener(ProxyHandler({}))
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.thread.join()
        self.server.server_close()

    def request(self, path, fault=None):
        req = Request(self.url + path, headers={"X-Lab-Fault": fault} if fault else {})
        with self.opener.open(req, timeout=2) as res:
            return res.status, res.read(), res.headers

    def test_health_and_scrapes_excluded(self):
        status, body, _ = self.request("/healthz")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body), {"status": "ok"})
        for _ in range(2):
            _, data, headers = self.request("/metrics")
            self.assertIn("version=0.0.4", headers["Content-Type"])
            self.assertIn(b"lab_request_duration_seconds_count 0", data)

    def test_success_and_error(self):
        self.assertEqual(self.request("/work")[0], 200)
        with self.assertRaises(HTTPError) as ctx:
            self.request("/work", "error")
        self.assertEqual(ctx.exception.code, 503)
        ctx.exception.close()
        _, raw, _ = self.request("/metrics")
        self.assertIn(b'lab_requests_total{outcome="success"} 1', raw)
        self.assertIn(b'lab_requests_total{outcome="error"} 1', raw)

    def test_slow_request_outside_latency_objective(self):
        self.assertEqual(self.request("/work", "slow")[0], 200)
        _, raw, _ = self.request("/metrics")
        self.assertIn(b'lab_request_duration_seconds_bucket{le="0.3"} 0', raw)
        self.assertIn(b'lab_request_duration_seconds_bucket{le="+Inf"} 1', raw)

    def test_faults_disabled_and_invalid(self):
        for fault in ("unknown", "error"):
            self.server.faults_enabled = fault != "error"
            with self.assertRaises(HTTPError) as ctx:
                self.request("/work", fault)
            self.assertEqual(ctx.exception.code, 400)
            ctx.exception.close()
        _, raw, _ = self.request("/metrics")
        self.assertIn(b"lab_request_duration_seconds_count 0", raw)


if __name__ == "__main__":
    unittest.main()
