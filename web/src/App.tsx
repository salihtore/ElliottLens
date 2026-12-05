import { type ChangeEvent, useEffect, useState } from "react";
import { ElliottChart } from "./components/ElliottChart";
import { selectRankedCount } from "./countSelection";
import { REJECTION_REASONS } from "./reviewReasons";
import { buildSampleImpulseCandles, parseCsvCandles } from "./sampleData";
import type { AnalysisJobDto, AnalyzeResponseDto, CandleDto, ReviewDecision } from "./types";
import { DEGREE_COLORS } from "./waveOverlay";

const RULE_SUMMARIES_TR: Record<string, string> = {
  "R-IMP-1": "2. dalga, 1. dalganın başlangıcını aşamaz.",
  "R-IMP-2": "3. dalga, 1., 3. ve 5. dalgaların en kısası olamaz.",
  "R-IMP-3": "4. dalga, 1. dalganın fiyat bölgesine giremez.",
  "R-IMP-4": "İtkinin iç dalgaları doğrulanmış 5-3-5-3-5 yapısında olmalı.",
  "R-DIA-1": "Diyagonalde 3. dalga en kısa olamaz.",
  "R-DIA-2": "Bitiş diyagonali kama yapısına uymalı.",
  "R-DIA-3": "Öncü diyagonal, izin verilen iç yapıya ve kama sınırlarına uymalı.",
  "R-DIA-4": "Diyagonalin 2. ve 4. dalgaları zigzag türü düzeltme olmalı.",
  "R-DIA-5": "Bitiş diyagonali bu dalga konumunda kullanılamaz.",
  "R-DIA-6": "2. dalga, 1. dalganın başlangıcını aşamaz.",
  "R-ZZ-1": "Zigzag A ve C bacakları doğrulanmış itki veya diyagonal olmalı.",
  "R-ZZ-2": "Zigzag B dalgası, A dalgasının başlangıcını aşamaz.",
  "R-ZZ-3": "Kısalmış C dalgasının iç sayımı doğrulanamadı.",
  "R-FLT-1": "Flat yapısının A-B-C alt dalgaları doğrulanamadı.",
  "R-FLT-2": "Flat B dalgası, A dalgasının en az %80'ini geri almalı.",
  "R-FLT-3": "Flat B dalgası, A dalgasına göre izin verilen üst sınırı aşıyor.",
  "R-TRI-1": "Üçgenin A-B-C-D-E dalgaları ve trend çizgileri kurala uymalı.",
  "R-TRI-2": "Üçgen yalnızca 4, B veya X dalgası konumunda olabilir.",
  "R-WXY-1": "W-X-Y bağlantı dalgaları izin verilen düzeltme yapısında olmalı.",
  "R-WXY-2": "W, Y ve Z dalgaları basit düzeltme olmalı.",
  "R-FRC-1": "İtki bacağının iç yapısı beş alt dalga olmalı.",
  "R-FRC-2": "Bu bacağın iç yapısı doğrulanmış düzeltme olarak çözümlenemedi.",
  "R-FRC-3": "İtki etiketi için gerekli iç yapı doğrulanamadı.",
};

export function App() {
  const [candles, setCandles] = useState<CandleDto[]>(() => buildSampleImpulseCandles());
  const [symbol, setSymbol] = useState("XRPUSDT");
  const [timeframe, setTimeframe] = useState("5m");
  const [pivotScale, setPivotScale] = useState(15);
  const [analysisMode, setAnalysisMode] = useState<"recent" | "full">("recent");
  const [analysis, setAnalysis] = useState<AnalyzeResponseDto | null>(null);
  const [selectedRank, setSelectedRank] = useState<number | null>(1);
  const [reviewReason, setReviewReason] = useState("");
  const [rejectionReason, setRejectionReason] = useState<string>(REJECTION_REASONS[0].value);
  const [pendingDecision, setPendingDecision] = useState<ReviewDecision | null>(null);
  const [reviewMessage, setReviewMessage] = useState<string | null>(null);
  const [reviewError, setReviewError] = useState<string | null>(null);
  const [savingDecision, setSavingDecision] = useState(false);
  const [loading, setLoading] = useState(false);
  const [analysisProgress, setAnalysisProgress] = useState<AnalysisJobDto | null>(null);
  const [error, setError] = useState<string | null>(null);

  const runAnalyze = async (targetCandles: CandleDto[], n: number) => {
    setLoading(true);
    setError(null);
    try {
      const resp = await fetch("/analysis-jobs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          symbol,
          timeframe,
          analysis_mode: analysisMode,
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
      const { job_id: jobId }: { job_id: string } = await resp.json();
      while (true) {
        const statusResponse = await fetch(`/analysis-jobs/${jobId}`);
        if (!statusResponse.ok) throw new Error(`İlerleme alınamadı: HTTP ${statusResponse.status}`);
        const job: AnalysisJobDto = await statusResponse.json();
        setAnalysisProgress(job);
        if (job.status === "failed") throw new Error(job.error ?? "Analiz başarısız oldu.");
        if (job.status === "completed" && job.result) {
          setAnalysis(job.result);
          break;
        }
        await new Promise((resolve) => window.setTimeout(resolve, 200));
      }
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

  const saveDecision = async (decision: ReviewDecision) => {
    if (!analysis || !activeCount) {
      return;
    }
    setSavingDecision(true);
    setReviewError(null);
    setReviewMessage(null);
    try {
      const response = await fetch(`/counts/${analysis.count_id}/decision`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          decision,
          reason: decision === "reject" ? rejectionReason : reviewReason.trim() || null,
        }),
      });
      if (!response.ok) {
        const errorBody = await response.json().catch(() => ({}));
        throw new Error(errorBody?.detail ?? `HTTP ${response.status}`);
      }
      setReviewMessage("Karar kaydedildi.");
      setReviewReason("");
      setPendingDecision(null);
    } catch (err) {
      setReviewError(err instanceof Error ? err.message : "Karar kaydedilemedi.");
    } finally {
      setSavingDecision(false);
    }
  };

  return (
    <main className="app-shell">
      <header className="app-header">
        <h1>ElliottLens</h1>
        <span>Kural tabanlı Elliott dalga sayımı</span>
      </header>

      <section className="workflow-guide" aria-labelledby="workflow-title">
        <h2 id="workflow-title">Sayım nasıl etiketlenir?</h2>
        <p>
          Başlangıçta örnek grafik açılır. Kendi grafiğin için CSV ile kendi verini yükle ve Analiz Et'e bas.
        </p>
        <ol>
          <li>Birden fazla sayım varsa Alternatif Sayım listesinden birini seç.</li>
          <li>Grafikte seçili alternatif gösterilir. Dalga çizgilerini ve etiketleri incele.</li>
          <li>Karar ver: Onayla kabul eder, Reddet neden etiketi ister, Düzelt değişiklik gerektiğini kaydeder.</li>
        </ol>
        <p className="workflow-note">
          Her karar seçili sayım için kaydedilir. Reddet'te önce neden seç, sonra Reddet ve kaydet'e bas.
        </p>
      </section>

      <section className="controls-bar">
        <label>
          Sembol
          <input type="text" value={symbol} onChange={(e) => setSymbol(e.target.value)} />
        </label>
        <label>
          Zaman Dilimi
          <input type="text" value={timeframe} onChange={(e) => setTimeframe(e.target.value)} />
        </label>
        <label className="pivot-scale-control">
          Pivot N
          <input
            type="number"
            min={1}
            value={pivotScale}
            onChange={(e) => setPivotScale(Math.max(1, Number(e.target.value) || 1))}
          />
          <small className="pivot-help">
            N büyüdükçe daha az pivot çıkar. Güncel mod N, 2N, 4N ölçeklerini tarar.
          </small>
        </label>
        <label>
          Analiz Aralığı
          <select
            value={analysisMode}
            onChange={(event) => setAnalysisMode(event.target.value as "recent" | "full")}
          >
            <option value="recent">Güncel yapı (önerilen)</option>
            <option value="full">Tüm veri</option>
          </select>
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
              onChange={(event) => {
                setSelectedRank(Number(event.target.value));
                setReviewMessage(null);
                setReviewError(null);
              }}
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

      {loading && analysisProgress && (
        <section className="analysis-progress" aria-live="polite" aria-label="Analiz ilerlemesi">
          <div className="analysis-progress-heading">
            <strong>
              {analysisProgress.phase === "dalga_sayımı"
                ? "Mum taraması tamamlandı · Dalga sayımı hesaplanıyor"
                : "CSV mumları analiz ediliyor"}
            </strong>
            <span>{analysisProgress.progress_percent}%</span>
          </div>
          <progress
            max={100}
            value={analysisProgress.progress_percent}
            aria-label="Analiz edilen veri yüzdesi"
          />
          <span className="analysis-progress-detail">
            {analysisProgress.processed_candles.toLocaleString("tr-TR")} / {analysisProgress.total_candles.toLocaleString("tr-TR")} mum tarandı
            {analysisProgress.total_candles > analysisProgress.processed_candles && (
              <> · {(analysisProgress.total_candles - analysisProgress.processed_candles).toLocaleString("tr-TR")} mum kaldı</>
            )}
          </span>
        </section>
      )}

      {error && <div className="status-banner status-error">{error}</div>}

      {analysis && (
        <div className="status-banner">
          Durum: <strong>{analysis.status === "counted" ? "Sayıldı" : analysis.fallback_label}</strong>
          {" | "}Geçerli sayım: <strong>{analysis.total_valid_counts}</strong>
          {" | "}Aralık: <strong>{analysis.analysis_mode === "recent" ? "Güncel yapı" : "Tüm veri"}</strong>
          {" | "}Tespit edilen pivot: <strong>{analysis.pivots.length}</strong>
          {activeCount && (
            <>
              {" | "}Yapı: <strong>{activeCount.tree.structure}</strong>
              {" | "}Güven: <strong>{(activeCount.confidence * 100).toFixed(1)}%</strong>
            </>
          )}
        </div>
      )}

      {analysis && !activeCount && (
        <section className="diagnostics-panel" aria-labelledby="diagnostics-title">
          <h2 id="diagnostics-title">Neden sayım bulunamadı?</h2>
          <p>
            {Object.entries(analysis.diagnostics.pivot_counts_by_scale)
              .map(([scale, count]) => `N=${scale}: ${count} pivot`)
              .join(" · ")}.
            {" "}{analysis.diagnostics.attempted_groupings.toLocaleString("tr-TR")} aday gruplama denendi.
          </p>
          {analysis.verified_substructures.length > 0 && (
            <p>
              Tam sayım yok. Grafikte yalnızca {analysis.verified_substructures.length} doğrulanmış alt yapı gösteriliyor;
              belirsiz bölümler etiketsiz bırakıldı.
            </p>
          )}
          {analysis.diagnostics.rejected_by_rule.length > 0 ? (
            <>
              <p>En sık ret nedenleri:</p>
              <ul>
                {[...analysis.diagnostics.rejected_by_rule]
                  .sort((a, b) => b.count - a.count)
                  .slice(0, 5)
                  .map((item) => (
                    <li key={item.rule_id}>
                      <strong>{item.rule_id}</strong> ({item.count.toLocaleString("tr-TR")}):{" "}
                      {RULE_SUMMARIES_TR[item.rule_id] ?? item.message}
                      <details>
                        <summary>Teknik ayrıntı</summary>
                        {item.message}
                      </details>
                    </li>
                  ))}
              </ul>
            </>
          ) : (
            <p>
              Kurallara göre doğrulanmış bir sayım oluşmadı. Daha küçük N daha fazla pivot çıkarabilir;
              bu da analiz süresini uzatabilir.
            </p>
          )}
        </section>
      )}

      {analysis && activeCount && (
        <section className="review-panel" aria-label="Sayım inceleme">
          <h2>Seçili sayımı etiketle</h2>
          <p className="review-summary">
            Sayım #{activeCount.rank}: <strong>{activeCount.tree.structure}</strong>
            {" · "}Güven: {(activeCount.confidence * 100).toFixed(1)}%
          </p>
          <p className="review-help">
            Onayla: sayım uygun. Reddet: sayım uygun değil. Düzelt: sayımda değişiklik gerekiyor.
          </p>
          {pendingDecision !== "reject" && (
            <label className="review-reason">
              İnceleme nedeni
              <textarea
                value={reviewReason}
                maxLength={2000}
                onChange={(event) => setReviewReason(event.target.value)}
                placeholder="İsteğe bağlı not"
              />
            </label>
          )}
          {pendingDecision === "reject" && (
            <label className="review-reason">
              Ret nedeni
              <select
                aria-label="Ret nedeni"
                value={rejectionReason}
                onChange={(event) => setRejectionReason(event.target.value)}
              >
                {REJECTION_REASONS.map((reason) => (
                  <option key={reason.value} value={reason.value}>
                    {reason.label}
                  </option>
                ))}
              </select>
              <small className="review-hint">
                Nedeni seçtikten sonra Reddet ve kaydet düğmesine bas.
              </small>
            </label>
          )}
          <div className="review-actions">
            <button
              type="button"
              className="review-approve"
              disabled={savingDecision}
              onClick={() => void saveDecision("approve")}
            >
              Onayla
            </button>
            {pendingDecision === "reject" && (
              <button
                type="button"
                className="review-reject"
                disabled={savingDecision}
                onClick={() => void saveDecision("reject")}
              >
                {savingDecision ? "Kaydediliyor..." : "Reddet ve kaydet"}
              </button>
            )}
            {pendingDecision === "reject" ? (
              <button
                type="button"
                disabled={savingDecision}
                onClick={() => setPendingDecision(null)}
              >
                Vazgeç
              </button>
            ) : (
              <button
                type="button"
                className="review-reject"
                disabled={savingDecision}
                onClick={() => {
                  setReviewMessage(null);
                  setReviewError(null);
                  setPendingDecision("reject");
                }}
              >
                Reddet
              </button>
            )}
            <button
              type="button"
              className="review-correct"
              disabled={savingDecision}
              onClick={() => void saveDecision("correct")}
            >
              Düzelt
            </button>
          </div>
          {reviewError && <div className="review-feedback review-error">{reviewError}</div>}
          {reviewMessage && <div className="review-feedback">{reviewMessage}</div>}
        </section>
      )}

      <section className="chart-card">
        <ElliottChart
          candles={analysis?.candles ?? candles}
          pivots={analysis?.pivots ?? []}
          activeTree={activeCount?.tree ?? analysis?.verified_substructures[0] ?? null}
          invalidationPrice={activeCount?.invalidation.price ?? null}
          inProgress={activeCount?.in_progress ?? null}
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
