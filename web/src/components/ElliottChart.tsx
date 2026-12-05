import {
  CandlestickSeries,
  ColorType,
  LineStyle,
  LineSeries,
  createChart,
  createSeriesMarkers,
  type LineWidth,
  type SeriesMarker,
  type Time,
  type UTCTimestamp,
} from "lightweight-charts";
import { useEffect, useRef } from "react";
import type { CandleDto, InProgressWaveDto, PivotDto, WaveNodeDto } from "../types";
import { buildInvalidationLine, buildWaveOverlay, isoToUnixSeconds } from "../waveOverlay";

export interface ElliottChartProps {
  candles: readonly CandleDto[];
  pivots: readonly PivotDto[];
  activeTree: WaveNodeDto | null;
  invalidationPrice: number | null;
  inProgress: InProgressWaveDto | null;
}

export function ElliottChart({ candles, pivots, activeTree, invalidationPrice, inProgress }: ElliottChartProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const container = containerRef.current;
    if (!container) {
      return;
    }
    container.dataset.markerCount = "0";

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

    const invalidationLine = buildInvalidationLine(invalidationPrice);
    if (invalidationLine) {
      candleSeries.createPriceLine({
        price: invalidationLine.price,
        color: invalidationLine.color,
        lineWidth: 2,
        lineStyle: LineStyle.Dashed,
        axisLabelVisible: true,
        title: invalidationLine.title,
      });
    }

    if (activeTree) {
      const { polylines, markers } = buildWaveOverlay(activeTree, pivots, candles, inProgress);
      container.dataset.markerCount = String(markers.length);

      for (const poly of polylines) {
        const line = chart.addSeries(LineSeries, {
          color: poly.color,
          lineWidth: poly.lineWidth as LineWidth,
          lineStyle: poly.dashed ? LineStyle.Dashed : LineStyle.Solid,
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
  }, [candles, pivots, activeTree, invalidationPrice, inProgress]);

  return <div ref={containerRef} className="chart-canvas" data-testid="elliott-chart" />;
}
