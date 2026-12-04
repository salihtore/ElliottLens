import type { CandleDto } from "./types";

/**
 * Built-in deterministic sample impulse OHLCV series for immediate interactive preview.
 */
export function buildSampleImpulseCandles(): CandleDto[] {
  const waypoints: Array<[number, number]> = [
    [0, 115.0],
    [6, 100.0],
    [16, 120.0],
    [26, 107.64],
    [38, 140.0],
    [48, 127.64],
    [60, 147.64],
    [70, 130.0],
  ];
  const baseMs = Date.UTC(2025, 0, 1, 0, 0, 0);
  const candles: CandleDto[] = [];

  for (let s = 0; s < waypoints.length - 1; s += 1) {
    const [i0, p0] = waypoints[s];
    const [i1, p1] = waypoints[s + 1];
    const span = i1 - i0;
    const step = Math.abs(p1 - p0) / span;
    const rising = p1 > p0;

    for (let idx = i0; idx < i1; idx += 1) {
      const frac = (idx - i0) / span;
      const anchor = p0 + (p1 - p0) * frac;
      const ts = new Date(baseMs + idx * 5 * 60_000).toISOString();
      if (idx === i0) {
        const isLow = (s % 2 === 0 && p1 > p0) || (s % 2 === 1 && p1 < p0);
        candles.push({
          timestamp: ts,
          open: isLow ? p0 + 0.15 * step : p0 - 0.15 * step,
          high: isLow ? p0 + 0.35 * step : p0,
          low: isLow ? p0 : p0 - 0.35 * step,
          close: isLow ? p0 + 0.25 * step : p0 - 0.25 * step,
          volume: 1000,
        });
      } else {
        const open = rising ? anchor - 0.25 * step : anchor + 0.25 * step;
        const close = rising ? anchor + 0.25 * step : anchor - 0.25 * step;
        candles.push({
          timestamp: ts,
          open,
          high: Math.max(open, close) + 0.1 * step,
          low: Math.min(open, close) - 0.1 * step,
          close,
          volume: 1000,
        });
      }
    }
  }

  const [lastIdx, lastPrice] = waypoints[waypoints.length - 1];
  candles.push({
    timestamp: new Date(baseMs + lastIdx * 5 * 60_000).toISOString(),
    open: lastPrice + 0.1,
    high: lastPrice + 0.25,
    low: lastPrice,
    close: lastPrice + 0.15,
    volume: 1000,
  });

  return candles;
}

export function parseCsvCandles(csvText: string): CandleDto[] {
  const lines = csvText
    .split(/\r?\n/)
    .map((l) => l.trim())
    .filter(Boolean);
  if (lines.length < 2) {
    throw new Error("CSV en az başlık ve 1 mum satırı içermelidir.");
  }
  const headers = lines[0].split(",").map((h) => h.trim().toLowerCase());
  const tsCol = ["timestamp", "time", "datetime", "date", "open_time"].findIndex((a) =>
    headers.includes(a),
  );
  const tsIdx =
    tsCol >= 0
      ? headers.indexOf(["timestamp", "time", "datetime", "date", "open_time"][tsCol])
      : -1;
  const openIdx = headers.indexOf("open");
  const highIdx = headers.indexOf("high");
  const lowIdx = headers.indexOf("low");
  const closeIdx = headers.indexOf("close");
  const volIdx = headers.indexOf("volume");

  if (tsIdx < 0 || openIdx < 0 || highIdx < 0 || lowIdx < 0 || closeIdx < 0) {
    throw new Error("CSV şu sütunları içermelidir: timestamp, open, high, low, close");
  }

  return lines.slice(1).map((line) => {
    const parts = line.split(",");
    const rawTs = parts[tsIdx].trim();
    const numTs = Number(rawTs);
    let iso = rawTs;
    if (!Number.isNaN(numTs)) {
      const ms = Math.abs(numTs) >= 1e11 ? numTs : numTs * 1000;
      iso = new Date(ms).toISOString();
    }
    return {
      timestamp: iso,
      open: Number(parts[openIdx]),
      high: Number(parts[highIdx]),
      low: Number(parts[lowIdx]),
      close: Number(parts[closeIdx]),
      volume: volIdx >= 0 ? Number(parts[volIdx]) : 0,
    };
  });
}
