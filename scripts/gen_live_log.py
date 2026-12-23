"""Append JSON log lines to data/live/app.log forever (Ctrl+C to stop).
Splunk's file monitor picks these up in near real time."""
import json, random, time, datetime, pathlib, sys
out = pathlib.Path(__file__).resolve().parent.parent / "data/live/app.log"
out.parent.mkdir(parents=True, exist_ok=True)
paths = ["/api/login", "/api/orders", "/api/search", "/api/cart", "/health"]
n = int(sys.argv[1]) if len(sys.argv) > 1 else 0  # 0 = infinite
i = 0
with out.open("a") as f:
    while n == 0 or i < n:
        status = random.choices([200, 201, 404, 500, 503], [80, 5, 7, 4, 2])[0]
        ev = {
            "ts": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3],
            "level": "ERROR" if status >= 500 else ("WARN" if status == 404 else "INFO"),
            "method": random.choice(["GET", "POST"]),
            "path": random.choice(paths),
            "status": status,
            "latency_ms": round(random.lognormvariate(3.5, 0.6), 1),
            "user": f"u{random.randint(1, 200)}",
        }
        f.write(json.dumps(ev) + "\n"); f.flush()
        i += 1
        time.sleep(random.uniform(0.2, 1.0))
