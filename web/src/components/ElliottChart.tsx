import {
  CandlestickSeries,
  ColorType,
  LineSeries,
  createChart,
  createSeriesMarkers,
  type LineWidth,
  type SeriesMarker,
  type Time,
  type UTCTimestamp,
} from "lightweight-charts";
import { useEffect, useRef } from "react";
import type { CandleDto, PivotDto, WaveNodeDto } from "../types";
import { buildWaveOverlay, isoToUnixSeconds } from "../waveOverlay";

export interface ElliottChartProps {
  candles: readonly CandleDto[];
  pivots: readonly PivotDto[];
  activeTree: WaveNodeDto | null;
}

export function ElliottChart({ candles, pivots, activeTree }: ElliottChartProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const container = containerRef.current;
    if (!container) {
      return;
    }

    const chart = createChart(container, {
      layout: {
        background: { type: ColorType.Solid, color: "#0b1220" },
        textColor: "#cbd5e1",
      },
      grid: {
        vertLines: { color: "#1e293b" },
        horzLines: { color: "#1e293b" },
      },
      width: container.clientWidth || 900,
      height: 500,
      timeScale: {
        timeVisible: true,
        secondsVisible: false,
      },
    });

    const candleSeries = chart.addSeries(CandlestickSeries, {
      upColor: "#22c55e",
      downColor: "#ef4444",
      borderVisible: false,
      wickUpColor: "#22c55e",
      wickDownColor: "#ef4444",
    });

    candleSeries.setData(
      candles.map((c) => ({
        time: isoToUnixSeconds(c.timestamp) as UTCTimestamp,
        open: c.open,
        high: c.high,
        low: c.low,
        close: c.close,
      })),
    );

    if (activeTree) {
      const { polylines, markers } = buildWaveOverlay(activeTree, pivots, candles);

      for (const poly of polylines) {
        const line = chart.addSeries(LineSeries, {
          color: poly.color,
          lineWidth: poly.lineWidth as LineWidth,
          priceLineVisible: false,
          lastValueVisible: false,
        });
        line.setData(
          poly.points.map((pt) => ({
            time: pt.time as UTCTimestamp,
            value: pt.value,
          })),
        );
      }

      const lwMarkers: SeriesMarker<Time>[] = markers.map((m) => ({
        time: m.time as UTCTimestamp,
        position: m.position,
        color: m.color,
        shape: m.shape,
        text: m.text,
      }));
      createSeriesMarkers(candleSeries, lwMarkers);
    }

    chart.timeScale().fitContent();

    const handleResize = () => {
      if (container) {
        chart.applyOptions({ width: container.clientWidth });
      }
    };
    window.addEventListener("resize", handleResize);

    return () => {
      window.removeEventListener("resize", handleResize);
      chart.remove();
    };
  }, [candles, pivots, activeTree]);

  return <div ref={containerRef} className="chart-canvas" data-testid="elliott-chart" />;
}
