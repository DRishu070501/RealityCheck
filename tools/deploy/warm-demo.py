#!/usr/bin/env python3
"""Runs the demonstration's scenarios, its backtest and one analyst comparison, after the nightly reset.

    python3 warm-demo.py https://<site>          # on the server, from cron, ten minutes after the reset

The reset leaves the demonstration with scenarios but no runs, so Simulation Results, ghost futures, the AI
Analyst and Accuracy would open empty. This presses the same buttons a visitor would, through the public API:
every number still comes from the engine. Two analyst requests a night stay far inside the daily AI cap.
"""
import json
import sys
import time
import urllib.request

BASE = sys.argv[1].rstrip("/") + "/api"
QUESTION = "Why does halving parking time shorten completion so much, and what should we watch?"


def call(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.load(r) if r.length != 0 else None


def items(value):
    return value.get("items", value) if isinstance(value, dict) else value


factory = items(call("GET", "/factories"))[0]["id"]
scenarios = {s["name"]: s["id"] for s in items(call("GET", f"/scenarios?factoryId={factory}"))}
runs = {}
for name, sid in scenarios.items():  # one at a time: the simulator refuses work while it is busy
    done = [r for r in items(call("GET", f"/scenarios/{sid}/simulations")) if r["status"] == "COMPLETED"]
    rid = runs[name] = done[0]["runId"] if done else call("POST", f"/scenarios/{sid}/simulate")["runId"]
    status = "COMPLETED"
    for _ in range(120):
        status = call("GET", f"/simulations/{rid}")["status"]
        if status not in ("PENDING", "RUNNING", "QUEUED"):
            break
        time.sleep(2)
    print(f"{name}: {status}")
if not items(call("GET", f"/backtests?factoryId={factory}")):
    call("POST", "/backtests", {"factoryId": factory})
print("backtest ready")
park, base = runs.get("Park half as long"), runs.get("Current factory operations")
if park and base:
    stored = items(call("GET", f"/ai/insights/{park}?page=0&size=1"))
    if not stored:
        call("POST", "/ai/insights", {"runId": park, "baselineRunId": base, "type": "COMPARISON_SUMMARY"})
        call("POST", "/ai/ask", {"runId": park, "baselineRunId": base, "question": QUESTION})
    print("analyst answers ready")
