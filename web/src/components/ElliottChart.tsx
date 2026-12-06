import {
  CandlestickSeries,
  ColorType,
  LineStyle,
  LineSeries,
  createChart,
  type LineWidth,
  type UTCTimestamp,
} from "lightweight-charts";
import { useEffect, useRef, useState } from "react";
import type { CandleDto, InProgressWaveDto, PivotDto, WaveNodeDto } from "../types";
import { buildInvalidationLine, buildWaveOverlay, isoToUnixSeconds } from "../waveOverlay";

export interface ElliottChartProps {
  candles: readonly CandleDto[];
  pivots: readonly PivotDto[];
  activeTree: WaveNodeDto | null;
  invalidationPrice: number | null;
  inProgress: InProgressWaveDto | null;
  /** R-DEC-5 geçici bitiş (P16.3): the last root-degree label is drawn with "?". */
  endProvisional?: boolean;
  visibleDegrees: readonly boolean[];
  waveLabelsVisible: boolean;
  focusRange: [number, number] | null;
}

interface PositionedMarker {
  label: string;
  degree: number;
  color: string;
  x: number;
  y: number;
}

export function ElliottChart({
  candles,
  pivots,
  activeTree,
  invalidationPrice,
  inProgress,
  endProvisional = false,
  visibleDegrees,
  waveLabelsVisible,
  focusRange,
}: ElliottChartProps) {
  const plotRef = useRef<HTMLDivElement | null>(null);
  const chartRef = useRef<HTMLDivElement | null>(null);
  const [positionedMarkers, setPositionedMarkers] = useState<PositionedMarker[]>([]);

  useEffect(() => {
    const plot = plotRef.current;
    const container = chartRef.current;
    if (!plot || !container) return;

    const theme = getComputedStyle(document.documentElement);
    const color = (token: string, fallback: string) => theme.getPropertyValue(token).trim() || fallback;
    const chart = createChart(container, {
      layout: {
        background: { type: ColorType.Solid, color: color("--surface", "#111622") },
        textColor: color("--text-dim", "#8a94a8"),
      },
      grid: {
        vertLines: { color: color("--border", "#1e2636") },
        horzLines: { color: color("--border", "#1e2636") },
      },
      width: container.clientWidth || 900,
      height: container.clientHeight || 500,
      timeScale: { timeVisible: true, secondsVisible: false },
    });

    const candleSeries = chart.addSeries(CandlestickSeries, {
      upColor: color("--up", "#26a69a"),
      downColor: color("--down", "#ef5350"),
      borderVisible: false,
      wickUpColor: color("--up", "#26a69a"),
      wickDownColor: color("--down", "#ef5350"),
    });
    candleSeries.setData(
      candles.map((candle) => ({
        time: isoToUnixSeconds(candle.timestamp) as UTCTimestamp,
        open: candle.open,
        high: candle.high,
        low: candle.low,
        close: candle.close,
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

    const overlay = activeTree ? buildWaveOverlay(activeTree, pivots, candles, inProgress, endProvisional) : { polylines: [], markers: [] };
    const visibleLines = overlay.polylines.filter((line) => visibleDegrees[line.degree] ?? true);
    const visibleMarkers = waveLabelsVisible
      ? overlay.markers.filter((marker) => visibleDegrees[marker.degree] ?? true)
      : [];
    plot.dataset.markerCount = String(visibleMarkers.length);

    for (const polyline of visibleLines) {
      const line = chart.addSeries(LineSeries, {
        color: polyline.color,
        lineWidth: polyline.lineWidth as LineWidth,
        lineStyle: polyline.dashed ? LineStyle.Dashed : LineStyle.Solid,
        priceLineVisible: false,
        lastValueVisible: false,
      });
      line.setData(
        polyline.points.map((point) => ({ time: point.time as UTCTimestamp, value: point.value })),
      );
    }

    let scheduledFrame = 0;
    const updateMarkers = () => {
      cancelAnimationFrame(scheduledFrame);
      scheduledFrame = requestAnimationFrame(() => {
        const placed: PositionedMarker[] = [];
        const crowded: Array<{ x: number; y: number }> = [];
        const markerWidth = 36;
        const markerHeight = 18;
        for (const marker of visibleMarkers) {
          const x = chart.timeScale().timeToCoordinate(marker.time as UTCTimestamp);
          const priceY = candleSeries.priceToCoordinate(marker.price);
          if (x === null || priceY === null) continue;
          const direction = marker.position === "aboveBar" ? -1 : 1;
          let y = priceY + direction * 20;
          let attempts = 0;
          while (
            crowded.some((point) => Math.abs(point.x - x) < markerWidth && Math.abs(point.y - y) < markerHeight) &&
            attempts < 8
          ) {
            y += direction * markerHeight;
            attempts += 1;
          }
          y = Math.max(markerHeight / 2, Math.min(container.clientHeight - markerHeight / 2, y));
          crowded.push({ x, y });
          placed.push({ label: marker.text, degree: marker.degree, color: marker.color, x, y });
        }
        setPositionedMarkers(placed);
      });
    };

    updateMarkers();
    chart.timeScale().subscribeVisibleLogicalRangeChange(updateMarkers);
    const resizeObserver = new ResizeObserver(([entry]) => {
      if (entry) {
        chart.applyOptions({
          width: Math.max(1, Math.floor(entry.contentRect.width)),
          height: Math.max(1, Math.floor(entry.contentRect.height)),
        });
        updateMarkers();
      }
    });
    resizeObserver.observe(container);

    chart.timeScale().fitContent();
    if (focusRange) {
      const from = candles[focusRange[0]];
      const to = candles[focusRange[1]];
      if (from && to && from.timestamp < to.timestamp) {
        chart.timeScale().setVisibleRange({
          from: isoToUnixSeconds(from.timestamp) as UTCTimestamp,
          to: isoToUnixSeconds(to.timestamp) as UTCTimestamp,
        });
      }
    }
    updateMarkers();

    return () => {
      cancelAnimationFrame(scheduledFrame);
      chart.timeScale().unsubscribeVisibleLogicalRangeChange(updateMarkers);
      resizeObserver.disconnect();
      chart.remove();
    };
  }, [candles, pivots, activeTree, invalidationPrice, inProgress, endProvisional, visibleDegrees, waveLabelsVisible, focusRange]);

  return (
    <div ref={plotRef} className="chart-plot" data-testid="elliott-chart" data-marker-count="0">
      <div ref={chartRef} className="chart-canvas" />
      {positionedMarkers.map((marker, index) => (
        <span
          key={`${marker.degree}-${marker.label}-${index}`}
          className="wave-marker"
          data-label={marker.label}
          style={{ left: marker.x, top: marker.y, borderColor: marker.color, color: marker.color }}
          aria-label={`Dalga ${marker.label}, derece ${marker.degree}`}
        >
          {marker.label}
        </span>
      ))}
    </div>
  );
}
