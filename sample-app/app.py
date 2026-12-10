"""Sample customer workload for the AI NOC Agent demo. Stdlib only.

Real faults (not faked metrics), each cured by exactly one of the agent's three actions:
  POST /fault/leak   real memory growth in this process        -> cured by RESTART (new process)
  GET  /work?ms=N    burns real CPU per request (use load.py)  -> cured by SCALE OUT (load spreads over more tasks)
  BAD_RELEASE=1 env  30% of /orders return 500                 -> cured by ROLLBACK to the previous task definition
Metrics are emitted as CloudWatch Embedded Metric Format lines on stdout (namespace NOC/App), so the
awslogs driver turns them into metrics with no extra permissions. AWS/ECS provides CPU and memory.
"""
import json
import os
import random
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SERVICE = os.getenv("SERVICE_NAME", "orders")
VERSION = os.getenv("APP_VERSION", "v1")
BAD_RELEASE = os.getenv("BAD_RELEASE") == "1"
MEM_LIMIT_MB = int(os.getenv("MEM_LIMIT_MB", "512"))
LEAK_TARGET_PCT = float(os.getenv("LEAK_TARGET_PCT", "92"))
EMIT_EVERY_S = float(os.getenv("EMIT_INTERVAL_S", "15"))
PORT = int(os.getenv("PORT", "8080"))

lock = threading.Lock()
win = {"req": 0, "err": 0, "inflight": 0, "inflight_max": 0}
leak: list[bytearray] = []
leaking = threading.Event()


def log(level: str, msg: str) -> None:
    print(f"{level:5} {msg}", flush=True)


def leak_loop() -> None:
    log("WARN", "heap growth detected in OrderCache")
    while leaking.is_set():
        used_mb = sum(len(b) for b in leak) // (1024 * 1024) + 60   # ~60MB baseline interpreter footprint
        pct = used_mb * 100 / MEM_LIMIT_MB
        if pct >= LEAK_TARGET_PCT:
            log("ERROR", f"java.lang.OutOfMemoryError: Java heap space in OrderCache.put (heap {pct:.0f}%)")
            time.sleep(5)
            continue
        leak.append(bytearray(8 * 1024 * 1024))
        for b in leak[-1:]:
            b[::4096] = b"x" * len(b[::4096])   # touch the pages so they are really resident
        log("WARN", f"heap usage {pct:.0f}% after GC (old gen not shrinking)")
        time.sleep(1)


def burn(ms: int) -> None:
    end = time.perf_counter() + ms / 1000
    x = 0
    while time.perf_counter() < end:
        x += 1


def emit_loop() -> None:
    while True:
        time.sleep(EMIT_EVERY_S)
        with lock:
            req, err, mx = win["req"], win["err"], win["inflight_max"]
            win.update(req=0, err=0, inflight_max=win["inflight"])
        rate = (err * 100.0 / req) if req else 0.0
        if req / EMIT_EVERY_S > 20:
            log("INFO", f"request rate {req / EMIT_EVERY_S:.0f}/s, well above baseline")
        if mx >= 8:
            log("WARN", "worker pool saturated, queueing requests")
        if rate > 5:
            log("ERROR", f"5xx rate {rate:.0f}% (version {VERSION})")
        print(json.dumps({
            "_aws": {"Timestamp": int(time.time() * 1000), "CloudWatchMetrics": [{
                "Namespace": "NOC/App", "Dimensions": [["ServiceName"]],
                "Metrics": [{"Name": "5xxErrorRate", "Unit": "Percent"}, {"Name": "RequestCount", "Unit": "Count"}]}]},
            "ServiceName": SERVICE, "5xxErrorRate": round(rate, 2), "RequestCount": req}), flush=True)


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):  # silence default access log
        pass

    def _send(self, code: int, body: dict) -> None:
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/health":
            return self._send(200, {"ok": True, "service": SERVICE, "version": VERSION})
        with lock:
            win["inflight"] += 1
            win["inflight_max"] = max(win["inflight_max"], win["inflight"])
        failed = False
        try:
            if self.path.startswith("/work"):
                ms = int(self.path.split("ms=")[1]) if "ms=" in self.path else 50
                burn(min(ms, 500))
            if BAD_RELEASE and self.path.startswith("/orders") and random.random() < 0.30:
                failed = True
                log("ERROR", f"NullPointerException in PaymentHandler.process (new in {VERSION})")
                self._send(500, {"error": "internal"})
            else:
                self._send(200, {"ok": True, "version": VERSION})
        finally:
            with lock:
                win["inflight"] -= 1
                win["req"] += 1
                win["err"] += int(failed)

    def do_POST(self):
        if self.path == "/fault/leak" and not leaking.is_set():
            leaking.set()
            threading.Thread(target=leak_loop, daemon=True).start()
            return self._send(202, {"fault": "leak started"})
        if self.path == "/fault/clear":
            leaking.clear()
            leak.clear()
            return self._send(200, {"fault": "cleared"})
        self._send(404, {"error": "unknown"})


if __name__ == "__main__":
    log("INFO", f"{SERVICE} {VERSION} starting (bad_release={BAD_RELEASE})")
    threading.Thread(target=emit_loop, daemon=True).start()
    ThreadingHTTPServer(("0.0.0.0", PORT), H).serve_forever()
