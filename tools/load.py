"""Bounded synthetic workload for this local lab, not a general load tester."""
import argparse
import os
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", choices=["healthy", "errors", "latency"], default="healthy")
    parser.add_argument("--seconds", type=int, default=90, help="1-300 seconds; 0 only for healthy background traffic")
    parser.add_argument("--rps", type=float, default=2, help="Maximum requests per second (0.2-10)")
    args = parser.parse_args()
    if not (0.2 <= args.rps <= 10) or not 0 <= args.seconds <= 300:
        parser.error("rps must be 0.2-10 and seconds must be 0-300")
    if args.seconds == 0 and args.scenario != "healthy":
        parser.error("fault scenarios require a finite duration")
    target = os.getenv("LAB_URL", "http://127.0.0.1:8080/work")
    url = urlsplit(target)
    if (url.scheme != "http" or url.hostname not in {"api", "127.0.0.1", "localhost"}
            or url.path != "/work" or url.username or url.password or url.query or url.fragment):
        parser.error("target must be the local lab's /work endpoint")
    opener = build_opener(ProxyHandler({}), NoRedirect())
    deadline = time.monotonic() + args.seconds if args.seconds else float("inf")
    counts = {"ok": 0, "http_error": 0, "transport_error": 0}
    header = {"errors": "error", "latency": "slow"}.get(args.scenario)
    while time.monotonic() < deadline:
        started = time.monotonic()
        try:
            req = Request(target, headers={"X-Lab-Fault": header} if header else {})
            with opener.open(req, timeout=2) as response:
                response.read()
                counts["ok"] += 1
        except HTTPError as err:
            counts["http_error"] += 1
            err.close()
        except (URLError, TimeoutError):
            counts["transport_error"] += 1
        time.sleep(max(0.0, min(1 / args.rps - (time.monotonic() - started),
                                deadline - time.monotonic())))
    print(f"Scenario={args.scenario}; results={counts}")


if __name__ == "__main__":
    main()
