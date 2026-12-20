"""P37.2: write the range requests p37_measure.py reads (P37_WORK/req/*.json). Not for main.

    P37_WORK=DIR python scripts/experiments/p37_requests.py

Label ranges of the P37 snapshot (``cur__``, the current set) and of the P31 snapshot (``P31__``),
each as the label's own first..last pivot with 20 margin candles, without (``.off``) and with
(``.low``) its lower candles. Long selections: the last 500/1000/2000 candles of the XRP 5m file
(``.low`` with Binance XRPUSDT 1m candles, fetched once into DIR/xrp1m/x.json) and of SOL 1s
grouped into 5 s candles. Same requests as the P36 measurement.
"""

import json
import os
import sys
import urllib.request
from datetime import UTC, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "src"))

from elliottlens.data.loader import load_csv
from elliottlens.data.schema import Candle
from elliottlens.labels.goldset import discover_label_set

WORK = Path(os.environ["P37_WORK"])
OUT = WORK / "req"
PAY = 20
SETS = (("cur", "labels", "data/labels_snapshots/P37"), ("P31", "P31", "data/labels_snapshots/P31"))


def rows(candles):
    return [{"timestamp": c.timestamp.isoformat(), "open": c.open, "high": c.high, "low": c.low,
             "close": c.close, "volume": c.volume} for c in candles]


def put(name, symbol, interval, candles, first, last, lower, meta):
    b, e = max(0, first - PAY), min(len(candles), last + PAY + 1)
    body = {"symbol": symbol, "timeframe": interval, "candles": rows(candles[b:e]), "top_k": 10,
            "selection": {"start": candles[first].timestamp.isoformat(), "end": candles[last].timestamp.isoformat()}}
    variants = [("off", {})]
    if lower is not None:
        lo, iv = lower
        s, t = candles[first].timestamp, candles[min(last + 1, len(candles) - 1)].timestamp
        part = [c for c in lo if s <= c.timestamp and (c.timestamp < t or last == len(candles) - 1)]
        if part:
            variants.append(("low", {"lower_interval": iv, "lower_candles": rows(part)}))
    for tag, extra in variants:
        (OUT / f"{name}.{tag}.json").write_text(json.dumps({"meta": meta, "request": body | extra}))


def xrp_1m():
    """Public Binance klines (open time ms, OHLCV) covering the XRP 5m file."""
    path = WORK / "xrp1m" / "x.json"
    if not path.exists():
        t = int(datetime(2026, 11, 21, 5, tzinfo=UTC).timestamp() * 1000)
        end = int(datetime(2026, 12, 1, 13, tzinfo=UTC).timestamp() * 1000)
        got_all = []
        while t < end:
            url = ("https://api.binance.com/api/v3/klines?symbol=XRPUSDT&interval=1m"
                   f"&startTime={t}&endTime={end - 1}&limit=1000")
            got = json.loads(urllib.request.urlopen(url, timeout=20).read())
            if not got:
                break
            got_all += got
            t = got[-1][0] + 60000
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps([[r[0], *map(float, r[1:6])] for r in got_all]))
    return json.loads(path.read_text())


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for prefix, set_name, folder in SETS:
        for entry in discover_label_set(ROOT / folder).entries:
            f = entry.label_file
            if f is None:
                continue
            for c in f.counts:
                s = f.candles_of(c)
                lo = f.lower_of(c)
                bars = [p.bar for p in c.pivots]
                first, last = bars[0], bars[-1]
                put(f"{prefix}__{f.path.stem.replace(' ', '')}__{c.id}", f.symbol,
                    s.timeframe or c.interval or f.interval, s.candles, first, last,
                    (lo.series.candles, lo.interval) if lo else None,
                    {"kind": "label", "set": set_name, "structure": c.root_structure,
                     "gold": [b - first for b in bars], "kinds": [p.kind for p in c.pivots],
                     "labels": [p.label for p in c.pivots], "candles": last - first + 1,
                     "inner": c.parent_id is not None})

    one = load_csv(ROOT / "data/labels/SOLUSDT_1s_20261206T1635Z_20261206T1920Z.csv").candles
    five = []
    for i in range(0, len(one) - 4, 5):
        g = one[i:i + 5]
        five.append(Candle(g[0].timestamp, g[0].open, max(x.high for x in g), min(x.low for x in g), g[-1].close,
                           sum(x.volume for x in g)))
    for n in (250, 500, 1000, min(2000, len(five))):
        put(f"long__SOL5s__{n}", "SOLUSDT", "5s", five, len(five) - n, len(five) - 1, (one, "1s"),
            {"kind": "long", "candles": n})
    xrp = load_csv(ROOT / "data/labels/XRPUSDT_5m_20261121T0500Z_20261201T1255Z.csv").candles
    minute = xrp_1m()
    for n in (500, 1000, 2000):
        put(f"long__XRP5m__{n}", "XRPUSDT", "5m", xrp, len(xrp) - 20 - n, len(xrp) - 21, None,
            {"kind": "long", "candles": n})
        path = OUT / f"long__XRP5m__{n}.off.json"
        doc = json.loads(path.read_text())
        r = doc["request"]
        s = datetime.fromisoformat(r["selection"]["start"])
        e = datetime.fromisoformat(r["selection"]["end"]) + timedelta(minutes=5)
        r.update(lower_interval="1m", lower_candles=[
            {"timestamp": t.isoformat(), "open": o, "high": h, "low": low, "close": c, "volume": v}
            for ms, o, h, low, c, v in minute for t in [datetime.fromtimestamp(ms / 1000, UTC)] if s <= t < e])
        (OUT / f"long__XRP5m__{n}.low.json").write_text(json.dumps(doc))
    print(len(list(OUT.glob("*.json"))), "requests in", OUT)


if __name__ == "__main__":
    main()
