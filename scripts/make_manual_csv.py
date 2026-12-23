"""Create a sample CSV for one-shot (manual) ingestion into data/manual/orders.csv"""
import csv, random, datetime, pathlib
out = pathlib.Path(__file__).resolve().parent.parent / "data/manual/orders.csv"
out.parent.mkdir(parents=True, exist_ok=True)
random.seed(7)
start = datetime.datetime(2026, 12, 1)
with out.open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["order_id", "order_time", "region", "product", "qty", "amount"])
    for i in range(1, 501):
        t = start + datetime.timedelta(minutes=random.randint(0, 60 * 24 * 22))
        w.writerow([f"O{i:05d}", t.strftime("%Y-%m-%d %H:%M:%S"),
                    random.choice(["seoul", "busan", "daegu", "incheon"]),
                    random.choice(["keyboard", "mouse", "monitor", "dock"]),
                    random.randint(1, 5), random.randint(10, 900)])
print("wrote", out)
