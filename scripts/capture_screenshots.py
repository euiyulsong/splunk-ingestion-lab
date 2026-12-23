"""Capture Splunk Web UI screenshots into screenshots/ using headless Chromium.
Reads the admin password from .env (never printed)."""
import asyncio, pathlib, sys
from playwright.async_api import async_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "screenshots"
PW = next(l.split("=", 1)[1].strip() for l in (ROOT / ".env").read_text().splitlines() if l.startswith("SPLUNK_PASSWORD="))
BASE = "http://localhost:8000"
EXE = sys.argv[1] if len(sys.argv) > 1 else None  # optional chromium binary path

SEARCHES = {
  "02-search-live-log-timechart": ("search index=lab sourcetype=lab:app | timechart span=1m count by level", "Last 60 minutes"),
  "03-search-api-errors-table":   ("search index=lab sourcetype=lab:app status>=500 | stats count by path, status | sort -count", "Last 60 minutes"),
  "04-search-orders-by-region":   ("search index=lab sourcetype=lab:orders | stats count, sum(amount) as total by region | sort -total", "Last 30 days"),
  "13-internal-indexing-thruput": ("search index=_internal source=*metrics.log group=per_index_thruput series=lab | timechart span=1m sum(kb) as KB", "Last 60 minutes"),
  "05-search-hec-and-cron":       ("search index=lab (sourcetype=lab:hec OR sourcetype=lab:metrics) | table _time sourcetype msg load1 disk_used_pct", "Last 24 hours"),
}
FILTERS = {"07-settings-data-inputs-monitor": "app.log", "08-settings-scripted-inputs-cron": "metrics.sh", "10-settings-indexes": "lab"}
PAGES = {
  "07-settings-data-inputs-monitor": "/en-US/manager/search/data/inputs/monitor",
  "08-settings-scripted-inputs-cron": "/en-US/manager/search/data/inputs/script",
  "10-settings-indexes":          "/en-US/manager/search/data/indexes",
  "11-add-data-upload":           "/en-US/manager/search/adddata/selectsource",
  "12-monitoring-console":        "/en-US/app/splunk_monitoring_console/overview",
}

async def login(pg):
    await pg.goto(f"{BASE}/en-US/account/login", wait_until="domcontentloaded", timeout=120000)
    await pg.fill('input[name="username"]', "admin")
    await pg.fill('input[name="password"]', PW)
    await pg.keyboard.press("Enter")
    await pg.wait_for_timeout(8000)

async def dismiss(pg):
    """Close first-run tour / what's-new dialogs if they appear."""
    for _ in range(3):
        await pg.wait_for_timeout(4000)
        await _click_dialogs(pg)

async def _click_dialogs(pg):
    for label in ["Skip", "Close", "Got it!"]:
        btn = pg.get_by_text(label, exact=True)
        if await btn.count():
            try:
                await btn.first.click(timeout=3000)
            except Exception:
                pass
            await pg.wait_for_timeout(800)

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=EXE) if EXE else await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": 1440, "height": 900}, ignore_https_errors=True)
        pg = await ctx.new_page()
        await login(pg)
        if "login" in pg.url:
            raise SystemExit(f"login failed, still at {pg.url}")
        for name, (spl, label) in SEARCHES.items():
            await pg.goto(f"{BASE}/en-US/app/search/search", wait_until="domcontentloaded", timeout=120000)
            await dismiss(pg)
            await pg.mouse.click(600, 133)  # search bar sits at the top of the Search page
            await pg.keyboard.type(spl, delay=5)
            await pg.mouse.click(1225, 133)  # "Time range" picker
            await pg.wait_for_timeout(1500)
            try:
                await pg.get_by_text(label, exact=True).first.click(timeout=5000, force=True)
            except Exception as e:
                print("  (time range not set:", label, type(e).__name__, ")")
            await pg.wait_for_timeout(1500)
            await pg.mouse.click(1351, 133)  # run search
            await pg.wait_for_timeout(12000)
            try:
                await pg.keyboard.press("Escape")
                await pg.get_by_text("Visualization", exact=True).first.click(timeout=5000, force=True)
            except Exception as e:
                print("  (could not switch to Visualization tab:", type(e).__name__, ")")
            await pg.wait_for_timeout(8000)
            await pg.screenshot(path=str(OUT / f"{name}.png"), full_page=False)
            print("saved", name)
        # HEC: open Add Data > HTTP Event Collector (direct URL is 404 on this build)
        await pg.goto(BASE + "/en-US/manager/search/adddata/selectsource", wait_until="domcontentloaded", timeout=120000)
        await dismiss(pg)
        await pg.get_by_text("HTTP Event Collector", exact=True).first.click()
        await pg.wait_for_timeout(8000)
        await pg.screenshot(path=str(OUT / "09-settings-hec-tokens.png"))
        print("saved 09-settings-hec-tokens")
        for name, path in PAGES.items():
            if path is None:
                path = "/en-US/app/search/search?q=" + quote("search index=_internal source=*metrics.log group=per_index_thruput | timechart span=5m sum(kb) as KB") + "&earliest=-30m&latest=now"
            await pg.goto(BASE + path, wait_until="domcontentloaded", timeout=120000)
            await dismiss(pg)
            flt = FILTERS.get(name)
            if flt:
                box = pg.locator('input[placeholder="filter"], input[placeholder="Search..."]').first
                await box.fill(flt)
                await pg.keyboard.press("Enter")
            await pg.wait_for_timeout(8000)
            await pg.screenshot(path=str(OUT / f"{name}.png"), full_page=False)
            print("saved", name)
        await b.close()

from urllib.parse import quote
asyncio.run(main())
