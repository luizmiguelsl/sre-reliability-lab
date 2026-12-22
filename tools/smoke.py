"""Verify the isolated Compose stack on localhost with a bounded startup wait."""
import json
import os
import time
from urllib.error import URLError
from urllib.request import urlopen


def wait_for(description, url, validate=lambda _: True, timeout=90):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with urlopen(url, timeout=3) as response:
                body = response.read()
                if response.status == 200 and validate(body):
                    print(f"PASS: {description}")
                    return
        except (URLError, TimeoutError, ValueError):
            pass
        time.sleep(2)
    raise SystemExit(f"FAIL: {description} ({url})")


api = "http://127.0.0.1:" + os.getenv("LAB_API_PORT", "8083")
prom = "http://127.0.0.1:" + os.getenv("LAB_PROMETHEUS_PORT", "9090")
grafana = "http://127.0.0.1:" + os.getenv("LAB_GRAFANA_PORT", "3000")
wait_for("API health", api + "/healthz")
wait_for("API work", api + "/work")
wait_for("Prometheus scrape", prom + "/api/v1/query?query=up%7Bjob%3D%22lab-api%22%7D",
         lambda b: any(s["value"][1] == "1" for s in json.loads(b)["data"]["result"]))
wait_for("Prometheus observes traffic", prom + "/api/v1/query?query=sum%28lab_requests_total%29",
         lambda b: any(float(s["value"][1]) > 0 for s in json.loads(b)["data"]["result"]))
wait_for("Grafana provisioned dashboard", grafana + "/api/dashboards/uid/sre-reliability",
         lambda b: json.loads(b).get("dashboard", {}).get("uid") == "sre-reliability")
