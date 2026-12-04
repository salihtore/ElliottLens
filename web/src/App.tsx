import { type ChangeEvent, useEffect, useState } from "react";
import { ElliottChart } from "./components/ElliottChart";
import { selectRankedCount } from "./countSelection";
import { buildSampleImpulseCandles, parseCsvCandles } from "./sampleData";
import type { AnalyzeResponseDto, CandleDto } from "./types";
import { DEGREE_COLORS } from "./waveOverlay";

export function App() {
  const [candles, setCandles] = useState<CandleDto[]>(() => buildSampleImpulseCandles());
  const [symbol, setSymbol] = useState("XRPUSDT");
  const [timeframe, setTimeframe] = useState("5m");
  const [pivotScale, setPivotScale] = useState(4);
  const [analysis, setAnalysis] = useState<AnalyzeResponseDto | null>(null);
  const [selectedRank, setSelectedRank] = useState<number | null>(1);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const runAnalyze = async (targetCandles: CandleDto[], n: number) => {
    setLoading(true);
    setError(null);
    try {
      const resp = await fetch("/analyze", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          symbol,
          timeframe,
          pivot_scale: n,
          max_depth: 2,
          top_k: 3,
          candles: targetCandles,
        }),
      });
      if (!resp.ok) {
        const errBody = await resp.json().catch(() => ({}));
        throw new Error(errBody?.detail?.message ?? `HTTP ${resp.status}`);
      }
      const data: AnalyzeResponseDto = await resp.json();
      setAnalysis(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Analiz sırasında hata oluştu");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void runAnalyze(candles, pivotScale);
  }, []);

  const handleFileChange = async (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) {
      return;
    }
    try {
      const text = await file.text();
      const parsed = parseCsvCandles(text);
      setCandles(parsed);
      await runAnalyze(parsed, pivotScale);
    } catch (err) {
      setError(err instanceof Error ? err.message : "CSV okunamadı");
    }
  };

  const activeCount = selectRankedCount(analysis?.ranked_counts ?? [], selectedRank);

  return (
    <main className="app-shell">
      <header className="app-header">
        <h1>ElliottLens</h1>
        <span>Kural tabanlı Elliott dalga sayımı</span>
      </header>

      <section className="controls-bar">
        <label>
          Sembol
          <input type="text" value={symbol} onChange={(e) => setSymbol(e.target.value)} />
        </label>
        <label>
          Zaman Dilimi
          <input type="text" value={timeframe} onChange={(e) => setTimeframe(e.target.value)} />
        </label>
        <label>
          Pivot N
          <input
            type="number"
            min={1}
            value={pivotScale}
            onChange={(e) => setPivotScale(Math.max(1, Number(e.target.value) || 1))}
          />
        </label>
        <label>
          CSV Yükle
          <input type="file" accept=".csv" onChange={(e) => void handleFileChange(e)} />
        </label>
        {analysis && analysis.ranked_counts.length > 1 && (
          <label>
            Alternatif Sayım
            <select
              aria-label="Alternatif sayım"
              value={activeCount?.rank ?? ""}
              onChange={(event) => setSelectedRank(Number(event.target.value))}
            >
              {analysis.ranked_counts.map((count) => (
                <option key={count.rank} value={count.rank}>
                  #{count.rank} · {count.tree.structure} · {(count.confidence * 100).toFixed(1)}%
                </option>
              ))}
            </select>
          </label>
        )}
        <button type="button" disabled={loading} onClick={() => void runAnalyze(candles, pivotScale)}>
          {loading ? "Analiz ediliyor..." : "Analiz Et"}
        </button>
      </section>

      {error && <div className="status-banner status-error">{error}</div>}

      {analysis && (
        <div className="status-banner">
          Durum: <strong>{analysis.status === "counted" ? "Sayıldı" : analysis.fallback_label}</strong>
          {" | "}Geçerli sayım: <strong>{analysis.total_valid_counts}</strong>
          {activeCount && (
            <>
              {" | "}Yapı: <strong>{activeCount.tree.structure}</strong>
              {" | "}Güven: <strong>{(activeCount.confidence * 100).toFixed(1)}%</strong>
            </>
          )}
        </div>
      )}

      <section className="chart-card">
        <ElliottChart
          candles={analysis?.candles ?? candles}
          pivots={analysis?.pivots ?? []}
          activeTree={activeCount?.tree ?? null}
          invalidationPrice={activeCount?.invalidation.price ?? null}
        />
        <div className="legend-row">
          {DEGREE_COLORS.map((color, deg) => (
            <span key={color} className="legend-badge">
              <span className="legend-swatch" style={{ backgroundColor: color }} />
              Derece {deg}
            </span>
          ))}
        </div>
      </section>
    </main>
  );
}

export default App;
