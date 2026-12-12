"""Measure the public synthetic release without printing session values."""

import argparse
import json
from collections import Counter
from datetime import datetime, timezone
from http.cookiejar import CookieJar
from math import ceil
from pathlib import Path
from statistics import median
from time import monotonic, perf_counter, sleep
from urllib.error import HTTPError, URLError
from urllib.request import HTTPCookieProcessor, Request, build_opener


FRONTEND = "https://kirana-iq.netlify.app"
BACKEND = "https://kirana-iq-backend-1an1.onrender.com"
REVISION = "1720419a617db2747a0bed21ece7cfb0ff7945ca"


def request(client, origin, path, timeout, *, data=None, csrf=None):
    headers = {"Accept": "application/json", "Cache-Control": "no-cache"}
    payload = None
    if data is not None:
        headers |= {"Origin": origin, "Content-Type": "application/json"}
        payload = json.dumps(data).encode()
    if csrf is not None:
        headers["X-CSRF-Token"] = csrf
    started = perf_counter()
    try:
        try:
            response = client.open(Request(origin + path, data=payload, headers=headers), timeout=timeout)
        except HTTPError as error:
            response = error
        with response:
            body = response.read()
            if "application/json" in response.headers.get("Content-Type", ""):
                return response.status, round((perf_counter() - started) * 1000, 3), json.loads(body)
            parked = path == "/robots.txt" and b"disallow: /" in body.lower()
            category = "robots-disallow" if parked else "non-json"
            return response.status, round((perf_counter() - started) * 1000, 3), {"category": category}
    except (URLError, TimeoutError, ValueError) as error:
        return None, round((perf_counter() - started) * 1000, 3), {"category": type(error).__name__}


def cold():
    client = build_opener()
    robots_status, robots_ms, robots = request(client, BACKEND, "/robots.txt", 8)
    parked = robots_status == 200 and robots.get("category") == "robots-disallow"
    start = monotonic()
    attempts = []
    ready = False
    while not ready and (remaining := 90 - (monotonic() - start)) > 0:
        status, elapsed, body = request(client, BACKEND, "/api/v1/health/ready", min(8, remaining))
        ready = status == 200 and body.get("ready") is True and body.get("revision") == REVISION
        attempts.append({"httpStatus": status, "requestMs": elapsed, "sinceTriggerMs": round((monotonic() - start) * 1000, 3),
                         "ready": ready, "category": body.get("category")})
        if not ready:
            sleep(max(0, min(4, 90 - (monotonic() - start))))
    return {"revision": REVISION, "coldMarker": parked, "robotsHttpStatus": robots_status,
            "robotsRequestMs": robots_ms, "attempts": attempts, "ready": ready,
            "triggerToReadyMs": attempts[-1]["sinceTriggerMs"] if ready else None}


def percentiles(values):
    ascending = sorted(values)
    return {"p50": median(ascending), "p95": ascending[ceil(len(ascending) * 0.95) - 1]} if ascending else None


def warm(samples):
    client = build_opener(HTTPCookieProcessor(CookieJar()))
    status, _, health = request(client, FRONTEND, "/api/v1/health/ready", 10)
    if status != 200 or health.get("revision") != REVISION or health.get("ready") is not True:
        raise SystemExit("Required deployed revision is unavailable")
    status, _, session = request(client, FRONTEND, "/api/v1/demo/session", 10, data={})
    if status != 200 or "csrfToken" not in session:
        raise SystemExit("Could not open an isolated synthetic session")
    confirmed_revision = health["revision"]
    results = []
    for _ in range(samples + 1):
        status, elapsed, plan = request(client, FRONTEND, "/api/v1/purchase-plans", 10,
                                        data={"budgetPaise": 100_000}, csrf=session["csrfToken"])
        optimization = plan.get("plan") or {}
        results.append({"httpStatus": status, "roundTripMs": elapsed, "solverMs": plan.get("solverMs"),
                        "pipelineMs": plan.get("pipelineMs"), "status": plan.get("status"),
                        "primaryOptimal": plan.get("primaryOptimal"),
                        "tieBreakComplete": plan.get("tieBreakComplete"),
                        "spendPaise": optimization.get("spendPaise"),
                        "contributionPaise": optimization.get("contributionPaise")})
    warmup, *measured = results
    http_success = sum(row["httpStatus"] == 200 for row in measured)
    solved = [row for row in measured if row["httpStatus"] == 200 and row["solverMs"] is not None
              and row["status"] in {"OPTIMAL", "FEASIBLE"} and type(row["spendPaise"]) is int
              and 0 <= row["spendPaise"] <= 100_000]
    return {"revision": confirmed_revision, "budgetPaise": 100_000, "warmup": warmup,
            "requestCount": samples, "httpSuccessCount": http_success, "httpFailureCount": samples - http_success,
            "validPlanCount": len(solved), "statuses": dict(Counter(row["status"] or "NO_STATUS" for row in measured)),
            "roundTripMs": percentiles([row["roundTripMs"] for row in solved]),
            "solverMs": percentiles([row["solverMs"] for row in solved]), "attempts": measured}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("cold", "warm"))
    parser.add_argument("output", type=Path)
    parser.add_argument("--samples", type=int, default=30, choices=range(1, 51), metavar="1..50")
    args = parser.parse_args()
    started = datetime.now(timezone.utc).isoformat()
    result = cold() if args.mode == "cold" else warm(args.samples)
    output = {"mode": args.mode, "startedAtUtc": started, **result}
    args.output.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in output.items() if key != "attempts"}))


if __name__ == "__main__":
    main()
