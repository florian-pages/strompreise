#!/usr/bin/env python3
"""Holt Day-Ahead-Preise (DE-LU) und ergänzt data/<Jahr>.json.

Quelle ist SMARD.de (Bundesnetzagentur), als Reserve Energy-Charts.

Format: {"2026-11-18": [108.86, ...]} in EUR/MWh, ein Eintrag je Stunde oder
Viertelstunde ab Mitternacht (deutsche Zeit). Nur Standardbibliothek.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

SMARD = os.environ.get("SMARD_URL", "https://www.smard.de/app/chart_data/4169/DE-LU")
API = os.environ.get("API_URL", "https://api.energy-charts.info/price")
PAUSE = float(os.environ.get("API_PAUSE", "31"))  # erlaubt: 2 Abfragen pro Minute
DATA = Path(os.environ.get("DATA_DIR", Path(__file__).resolve().parent.parent / "data"))
START = date(2025, 1, 1)
TZ = ZoneInfo("Europe/Berlin")
DAY = timedelta(days=1)
_last_call = 0.0
AGENT = {"User-Agent": "strompreise (github.com/florian-pages/strompreise)"}
_smard = {}  # schon geladene SMARD-Dateien


def smard_json(name):
    if name not in _smard:
        req = urllib.request.Request(f"{SMARD}/{name}", headers=AGENT)
        for attempt in range(3):
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    _smard[name] = json.load(r)
                break
            except (urllib.error.URLError, TimeoutError):
                if attempt == 2:
                    raise
                time.sleep(5)
    return _smard[name]


def fetch_smard(start, end):
    """Liefert {Tag: [Preise]} aus den Wochendateien von SMARD."""
    first = datetime(start.year, start.month, start.day, tzinfo=TZ).timestamp() * 1000
    last = datetime(end.year, end.month, end.day, 23, 59, tzinfo=TZ).timestamp() * 1000
    stamps = sorted(smard_json("index_quarterhour.json")["timestamps"])
    rows = []
    for ts, nxt in zip(stamps, stamps[1:] + [float("inf")]):
        if ts <= last and nxt > first:
            rows += smard_json(f"4169_DE-LU_quarterhour_{ts}.json")["series"]
    days = by_day({"unix_seconds": [t / 1000 for t, _ in rows], "price": [p for _, p in rows]})
    return {d: p for d, p in days.items() if start <= d <= end}


def get(start, end):
    """Erst SMARD; was dort fehlt, bei Energy-Charts versuchen. Ausfälle nur melden."""
    got = {}
    for name, source in (("SMARD", fetch_smard), ("Energy-Charts", fetch)):
        try:
            got = {**(source(start, end) or {}), **got}
        except Exception as e:
            print(f"::warning::{name} nicht erreichbar: {e}")
        if len(got) > (end - start).days:
            break
    return got


def fetch(start, end):
    """Liefert {Tag: [Preise]} oder None, wenn es für den Zeitraum nichts gibt."""
    global _last_call
    url = API + "?" + urllib.parse.urlencode({"bzn": "DE-LU", "start": start, "end": end})
    req = urllib.request.Request(url, headers=AGENT)
    for attempt in range(4):
        time.sleep(max(0, _last_call + PAUSE - time.monotonic()))
        _last_call = time.monotonic()
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return by_day(json.load(r))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if e.code != 429 and e.code < 500:
                raise
            error = e
            wait = e.headers.get("Retry-After") or ""
            time.sleep(min(int(wait), 300) if wait.isdigit() else PAUSE)
        except (urllib.error.URLError, TimeoutError) as e:
            error = e
    raise error


def by_day(raw):
    days = {}
    for ts, price in zip(raw["unix_seconds"], raw["price"], strict=True):
        days.setdefault(datetime.fromtimestamp(ts, TZ).date(), []).append(price)
    return {d: p for d, p in days.items() if complete(d, p)}


def complete(d, prices):
    """Nur volle Tage speichern (23/25 Stunden bei der Zeitumstellung)."""
    begin = datetime(d.year, d.month, d.day, tzinfo=TZ)
    nxt = d + DAY
    hours = round((datetime(nxt.year, nxt.month, nxt.day, tzinfo=TZ).timestamp() - begin.timestamp()) / 3600)
    return len(prices) in (hours, hours * 4) and None not in prices


def load():
    days = {}
    for f in DATA.glob("[0-9][0-9][0-9][0-9].json"):
        days.update({date.fromisoformat(k): v for k, v in json.loads(f.read_text()).items()})
    return days


def save(days):
    DATA.mkdir(parents=True, exist_ok=True)
    for year in sorted({d.year for d in days}):
        lines = [f'"{d}":{json.dumps(p, separators=(",", ":"))}' for d, p in sorted(days.items()) if d.year == year]
        (DATA / f"{year}.json").write_text("{\n" + ",\n".join(lines) + "\n}\n")
    index = {"von": str(min(days)), "bis": str(max(days))}
    (DATA / "index.json").write_text(json.dumps(index) + "\n")


def ranges(missing):
    """Fasst fehlende Tage zu Abfragen von höchstens 92 Tagen zusammen."""
    out = []
    for d in missing:
        if out and (d - out[-1][0]).days < 92:
            out[-1][1] = d
        else:
            out.append([d, d])
    return out


def main():
    days = load()
    known = set(days)
    today = datetime.now(TZ).date()
    missing = [START + DAY * i for i in range((today - START).days + 1) if START + DAY * i not in days]
    for start, end in ranges(missing):
        got = get(start, end)
        days.update(got)
        print(f"{start} bis {end}: {len(got)} Tage")
        if got:
            save(days)
    tomorrow = today + DAY
    if tomorrow not in days:
        got = get(tomorrow, tomorrow)
        days.update(got)
        print("morgen:", "geladen" if tomorrow in days else "noch nicht veröffentlicht")
    if not days:
        sys.exit("Keine Daten erhalten")
    if set(days) != known:
        save(days)
    if today not in days:
        sys.exit(f"Für heute ({today}) fehlen Preise")


if __name__ == "__main__":
    main()
