import { type ChangeEvent, type CSSProperties, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ElliottChart } from "./components/ElliottChart";
import { selectRankedCount } from "./countSelection";
import { nearMissSummary, violationLocation } from "./nearMiss";
import { REJECTION_REASONS } from "./reviewReasons";
import { parseCsvCandles } from "./sampleData";
import type { AnalysisJobDto, AnalyzeResponseDto, CandleDto, ReviewDecision } from "./types";
import { colorForDegree, DEGREE_COLORS, endProvisionalNote, overlayPivots } from "./waveOverlay";
import { pivotScaleStatus, requestPivotScale } from "./pivotScale";

const RULE_SUMMARIES_TR: Record<string, string> = {
  "R-IMP-1": "2. dalga, 1. dalganın başlangıcını aşamaz.",
  "R-IMP-2": "3. dalga, 1., 3. ve 5. dalgaların en kısası olamaz.",
  "R-IMP-3": "4. dalga, 1. dalganın fiyat bölgesine giremez.",
  "R-IMP-4": "İtkinin iç dalgaları doğrulanmış 5-3-5-3-5 yapısında olmalı; 2. dalga üçgen olamaz.",
  "R-DIA-1": "Diyagonalde 3. dalga en kısa olamaz.",
  "R-DIA-2": "Diyagonal beş bacaklı tek yapıdır.",
  "R-DIA-3": "Diyagonalin iç yapısı 5-3-5-3-5 ya da 3-3-3-3-3 olmalı.",
  "R-DIA-4": "Diyagonalin 2. ve 4. dalgaları zigzag türü ya da kombo olmalı; hiçbir bacağı üçgen olamaz.",
  "R-DIA-5": "Diyagonal bu dalga konumunda kullanılamaz ya da 3. dalgası itki değil.",
  "R-DIA-6": "2. dalga, 1. dalganın başlangıcını aşamaz.",
  "R-DIA-7": "Diyagonalde 4. dalga, 1. dalganın fiyat bölgesine girmeli.",
  "R-DIA-9": "Diyagonalde 3. dalga 1.'nin bitişini geçmeli, 4. dalga 2.'nin bitişini geçmemeli.",
  "R-ZZ-1": "Zigzag A ve C bacakları doğrulanmış itki veya diyagonal olmalı.",
  "R-ZZ-2": "Zigzag B dalgası, A dalgasının başlangıcını aşamaz.",
  "R-ZZ-3": "Kısalmış C dalgasının iç sayımı doğrulanamadı.",
  "R-FLT-1": "Flat 3-3-5 olmalı; A ve B üçgen ya da üçgenle biten kombo olamaz.",
  "R-FLT-2": "Flat B dalgası, A dalgasının en az 0,786'sını geri almalı.",
  "R-FLT-3": "Flatın türü B/A oranına uymuyor (1,236 altı koşan, üstü genişleyen).",
  "R-FLT-4": "Flatın geçersizleşme seviyesi A'nın başı ile B'nin sonundan daha uçta olanıdır.",
  "R-TRI-1": "Üçgen daralmalı; bacakları zigzag, ikili/üçlü zigzag ya da flat olmalı.",
  "R-TRI-2": "Üçgen yalnızca 4, B, X konumunda ya da kombonun son bileşeni (Y/Z) olabilir.",
  "R-WXY-1": "X ve XX düzeltme olmalı; üçlü yapıda birinci X üçgen olamaz.",
  "R-WXY-2": "W, Y ve Z tekil desen (zigzag, flat, üçgen) olmalı; W üçgen olamaz.",
  "R-WXY-3": "W, Y ve Z aynı yönde olmalı.",
  "R-WXY-4": "Kompleks düzeltmenin geçersizleşme seviyesi W'nin başlangıcıdır.",
  "R-WXY-6": "İkinci X (XX), birinci X'in bittiği yeri geçemez.",
  "R-WXY-7": "W, X, Y, XX ve Z içinde en fazla bir üçgen olabilir.",
  "R-MZZ-1": "İkili ve üçlü zigzagda W, Y ve Z zigzag olmalı.",
  "R-MZZ-2": "İkili ve üçlü zigzagda X, W'nin başlangıcını geçemez.",
  "R-CMB-1": "İkili kombonun bileşenleri izin verilen dizilimde olmalı.",
  "R-CMB-2": "Üçlü komboda en fazla bir zigzag olabilir; Y üçgen olamaz.",
  "R-CMB-3": "Komboda X, W'nin başlangıcını geçemez.",
  "R-CMB-4": "Kombo bu dalga konumunda kullanılamaz.",
  "R-FRC-1": "İtki bacağının iç yapısı beş alt dalga olmalı.",
  "R-FRC-2": "Bu bacağın iç yapısı doğrulanmış düzeltme olarak çözümlenemedi.",
  "R-FRC-3": "İtki etiketi için gerekli iç yapı doğrulanamadı.",
};

export function App() {
  const [candles, setCandles] = useState<CandleDto[]>([]);
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [symbol, setSymbol] = useState("XRPUSDT");
  const [timeframe, setTimeframe] = useState("5m");
  const [pivotScale, setPivotScale] = useState(15);
  // P12.7 (R-PIV-5): "Oto N" sends no pivot_scale; the API selects N.
  const [autoPivot, setAutoPivot] = useState(false);
  const [analysisMode, setAnalysisMode] = useState<"recent" | "full">("recent");
  const [analysis, setAnalysis] = useState<AnalyzeResponseDto | null>(null);
  const [selectedRank, setSelectedRank] = useState<number | null>(1);
  const [focusRange, setFocusRange] = useState<[number, number] | null>(null);
  const [visibleDegrees, setVisibleDegrees] = useState<boolean[]>(() => DEGREE_COLORS.map(() => true));
  const [waveLabelsVisible, setWaveLabelsVisible] = useState(true);
  const [reviewReason, setReviewReason] = useState("");
  const [rejectionReason, setRejectionReason] = useState<string>(REJECTION_REASONS[0].value);
  const [pendingDecision, setPendingDecision] = useState<ReviewDecision | null>(null);
  const [helpOpen, setHelpOpen] = useState(false);
  const [reviewMessage, setReviewMessage] = useState<string | null>(null);
  const [reviewError, setReviewError] = useState<string | null>(null);
  const [savingDecision, setSavingDecision] = useState(false);
  const [loading, setLoading] = useState(false);
  const [analysisProgress, setAnalysisProgress] = useState<AnalysisJobDto | null>(null);
  const [error, setError] = useState<string | null>(null);

  const runAnalyze = async (targetCandles: CandleDto[], n: number | null) => {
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
        throw new Error(errBody?.detail?.message ?? errBody?.detail ?? `HTTP ${resp.status}`);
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

  const handleFileChange = async (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) {
      return;
    }
    try {
      const text = await file.text();
      const parsed = parseCsvCandles(text);
      setCandles(parsed);
      await runAnalyze(parsed, requestPivotScale(autoPivot, pivotScale));
    } catch (err) {
      setError(err instanceof Error ? err.message : "CSV okunamadı");
    }
  };

  const activeCount = selectRankedCount(analysis?.ranked_counts ?? [], selectedRank);
  // R-FRC-4: fine verification pivots resolve tree bars only; count pivots win on a shared bar.
  const analysisOverlayPivots = useMemo(
    () => overlayPivots(analysis?.pivots ?? [], analysis?.verification_pivots ?? []),
    [analysis],
  );
  const activeRuleIds = activeCount ? collectRuleIds(activeCount.tree) : [];

  const saveDecision = useCallback(async (decision: ReviewDecision) => {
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
  }, [analysis, activeCount, rejectionReason, reviewReason]);

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      const target = event.target;
      if (target instanceof HTMLElement && (target.isContentEditable || /INPUT|TEXTAREA|SELECT/.test(target.tagName))) return;

      if (event.key === "Escape" && helpOpen) {
        setHelpOpen(false);
        return;
      }
      if (event.key === "?" || (event.shiftKey && event.key === "/")) {
        event.preventDefault();
        setHelpOpen(true);
        return;
      }
      if (!analysis || !activeCount) return;

      const key = event.key.toLowerCase();
      if (key === "a") {
        event.preventDefault();
        void saveDecision("approve");
      } else if (key === "r") {
        event.preventDefault();
        setPendingDecision("reject");
      } else if (key === "e") {
        event.preventDefault();
        void saveDecision("correct");
      } else if (event.key === "Enter" && pendingDecision === "reject") {
        event.preventDefault();
        void saveDecision("reject");
      } else if (event.key === "ArrowLeft" || event.key === "ArrowRight") {
        const counts = analysis.ranked_counts;
        const currentIndex = counts.findIndex((count) => count.rank === activeCount.rank);
        const direction = event.key === "ArrowRight" ? 1 : -1;
        const nextIndex = Math.max(0, Math.min(counts.length - 1, currentIndex + direction));
        if (counts[nextIndex]) {
          event.preventDefault();
          setSelectedRank(counts[nextIndex].rank);
          setReviewMessage(null);
          setReviewError(null);
        }
      } else if (/^[1-5]$/.test(event.key)) {
        const degree = Number(event.key) - 1;
        setVisibleDegrees((current) => current.map((visible, index) => index === degree ? !visible : visible));
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [analysis, activeCount, helpOpen, pendingDecision, saveDecision]);

  return (
    <main className="app-shell">
      <header className="app-header">
        <h1>ElliottLens</h1>
        <span className="header-caption">Dalga analizi</span>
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
        <label className="pivot-scale-control">
          Pivot N
          <input
            type="number"
            min={1}
            value={pivotScale}
            disabled={autoPivot}
            onChange={(e) => setPivotScale(Math.max(1, Number(e.target.value) || 1))}
          />
        </label>
        <label className="auto-pivot-control" title="R-PIV-5: N verilmezse 1000 mumda 20–60 pivot veren en küçük N (5–30) seçilir">
          <input
            type="checkbox"
            aria-label="Oto N"
            checked={autoPivot}
            onChange={(event) => setAutoPivot(event.target.checked)}
          />
          Oto N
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
          <input ref={fileInputRef} type="file" accept=".csv" aria-label="CSV dosyası yükle" onChange={(e) => void handleFileChange(e)} />
        </label>
        <button type="button" disabled={loading || candles.length === 0} onClick={() => void runAnalyze(candles, requestPivotScale(autoPivot, pivotScale))}>
          {loading ? "Analiz ediliyor..." : "Analiz Et"}
        </button>
        <button type="button" className="help-button" aria-label="Yardım" title="Kısayollar ve kullanım bilgisi" onClick={() => setHelpOpen(true)}>
          ?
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

      {error && (
        <div className="status-banner status-error" role="alert" data-testid="analysis-error">
          <span>{error}</span>
          <button
            type="button"
            className="retry-button"
            onClick={() => candles.length > 0 ? void runAnalyze(candles, requestPivotScale(autoPivot, pivotScale)) : fileInputRef.current?.click()}
          >
            {candles.length > 0 ? "Yeniden dene" : "CSV'yi yeniden seç"}
          </button>
        </div>
      )}

      <section className="app-workspace" data-testid="app-workspace">
        <section className="chart-card" data-testid="app-chart" aria-label="Fiyat grafiği">
          {candles.length > 0 && <div className="degree-toolbar" aria-label="Grafik görünümü">
            {DEGREE_COLORS.map((color, degree) => (
              <label key={degree} className="degree-toggle" style={{ "--degree-color": color } as CSSProperties}>
                <input
                  type="checkbox"
                  aria-label={`D${degree} görünürlüğü`}
                  checked={visibleDegrees[degree] ?? true}
                  onChange={(event) =>
                    setVisibleDegrees((current) => current.map((visible, index) => index === degree ? event.target.checked : visible))
                  }
                />
                <span>D{degree}</span>
              </label>
            ))}
            <span className="toolbar-divider" />
            <label className="degree-toggle labels-toggle">
              <input
                type="checkbox"
                aria-label="Dalga etiketlerini göster"
                checked={waveLabelsVisible}
                onChange={(event) => setWaveLabelsVisible(event.target.checked)}
              />
              <span>Etiketler</span>
            </label>
          </div>}
          {candles.length > 0 ? <ElliottChart
            candles={analysis?.candles ?? candles}
            pivots={analysisOverlayPivots}
            activeTree={activeCount?.tree ?? analysis?.verified_substructures[0] ?? null}
            invalidationPrice={activeCount?.invalidation.price ?? null}
            inProgress={activeCount?.in_progress ?? null}
            endProvisional={activeCount?.end_provisional ?? false}
            visibleDegrees={visibleDegrees}
            waveLabelsVisible={waveLabelsVisible}
            focusRange={focusRange}
          /> : (
            <div className="empty-chart-state">
              <h2>CSV dosyası yükleyerek başla</h2>
              <p>Tarih, açılış, yüksek, düşük ve kapanış sütunları olan bir OHLCV CSV seç.</p>
              <button type="button" onClick={() => fileInputRef.current?.click()}>CSV dosyası seç</button>
            </div>
          )}
          {activeCount && endProvisionalNote(activeCount.end_provisional ?? false) && (
            <p className="provisional-note" role="note" data-testid="provisional-note">
              {endProvisionalNote(true)}
            </p>
          )}
          {candles.length > 0 && <div className="legend-row" aria-label="Dalga dereceleri">
            {DEGREE_COLORS.map((color, deg) => (
              <span key={color} className="legend-badge">
                <span className="legend-swatch" style={{ backgroundColor: color }} />
                Derece {deg}
              </span>
            ))}
          </div>}
        </section>

        <aside className="analysis-side-panel" data-testid="app-side-panel" aria-label="Analiz ayrıntıları">
          {analysis && analysis.ranked_counts.length > 0 && (
            <section className="count-list-panel" aria-labelledby="count-list-title">
              <h2 id="count-list-title">Sayımlar</h2>
              <div className="count-list">
                {analysis.ranked_counts.map((count) => {
                  const selected = activeCount?.rank === count.rank;
                  const scope = Math.abs(count.tree.end_pivot_index - count.tree.start_pivot_index) + 1;
                  return (
                    <button
                      type="button"
                      key={count.rank}
                      className={`count-option${selected ? " is-selected" : ""}`}
                      aria-pressed={selected}
                      data-testid={`count-option-${count.rank}`}
                      onClick={() => {
                        setSelectedRank(count.rank);
                        setReviewMessage(null);
                        setReviewError(null);
                      }}
                    >
                      <span className="count-option-heading">
                        <strong>#{count.rank} · {count.tree.structure}</strong>
                        {count.rank === 1 && !count.invalidated_by_price && <span className="recommended-badge">Önerilen</span>}
                        {count.invalidated_by_price && (
                          <span
                            className="invalidated-badge"
                            data-testid={`invalidated-badge-${count.rank}`}
                            title="R-DEC-5: son fiyat geçersizleşme seviyesini aştı"
                          >
                            Geçersiz (R-DEC-5)
                          </span>
                        )}
                        {count.end_provisional && (
                          <span
                            className="provisional-badge"
                            data-testid={`provisional-badge-${count.rank}`}
                            title="R-DEC-5: bitiş pivotu sonradan sayım yönünde aşıldı; son dalga açık (sayım geçerli)"
                          >
                            Açık ?
                          </span>
                        )}
                        {count.possible_role === "diagonal_wave_1" && (
                          <span
                            className="provisional-badge"
                            data-testid={`possible-role-badge-${count.rank}`}
                            title="R-DIA-8: bitişi geri çekilmeden sonra aşıldı; düzeltme değil, 3-3-3-3-3 diyagonalin olası 1. dalgası"
                          >
                            Olası diyagonal 1. dalgası
                          </span>
                        )}
                        {count.possible_role === "triangle_4bx" && (
                          <span
                            className="provisional-badge"
                            data-testid={`possible-role-badge-${count.rank}`}
                            title="R-TRI-2: aralık analizinde kökteki üçgen; olası 4, B ya da X dalgası"
                          >
                            Olası 4/B/X
                          </span>
                        )}
                        {count.tie_group != null && (
                          <span
                            className="tie-badge"
                            data-testid={`tie-badge-${count.rank}`}
                            title="P15.6: aynı pivotlar ve tüm puan bileşenleri eşit (birleştirilmedi)"
                          >
                            Eşit · #{count.tie_group}
                          </span>
                        )}
                      </span>
                      <span className="count-option-meta">
                        {scope.toLocaleString("tr-TR")} mum · %{(count.confidence * 100).toFixed(1)}
                      </span>
                      <span className="confidence-track">
                        <span style={{ width: `${Math.max(0, Math.min(100, count.confidence * 100))}%` }} />
                      </span>
                    </button>
                  );
                })}
              </div>
            </section>
          )}

          {analysis && activeCount && (
            <section className="tree-panel" aria-labelledby="tree-title">
              <h2 id="tree-title">Seçili sayım ağacı</h2>
              <ul className="wave-tree">
                <WaveTreeNode node={activeCount.tree} onFocus={setFocusRange} />
              </ul>
            </section>
          )}

          {analysis && activeCount && (
            <section className="rule-panel" aria-labelledby="rule-title">
              <h2 id="rule-title">Kural uyumu</h2>
              {activeRuleIds.length ? (
                <ul className="rule-list">
                  {activeRuleIds.map((ruleId) => (
                    <li key={ruleId}>
                      <details>
                        <summary><span aria-hidden="true">✓</span> {ruleId}</summary>
                        <p>{RULE_SUMMARIES_TR[ruleId] ?? "Bu kural seçili sayımın doğrulamasında kullanıldı."}</p>
                      </details>
                    </li>
                  ))}
                </ul>
              ) : <p className="muted-copy">Bu sayım için kural kimliği bildirilmedi.</p>}
            </section>
          )}

          {analysis && activeCount && (
            <section className="invalidation-panel" aria-labelledby="invalidation-title">
              <h2 id="invalidation-title">Geçersizleşme</h2>
              <strong>{activeCount.invalidation.price.toLocaleString("tr-TR")}</strong>
              <p>{activeCount.invalidation.reason}</p>
              <small>{activeCount.invalidation.rule_id} aşılırsa sayım geçersiz.</small>
              {activeCount.invalidated_by_price && (
                <p className="invalidated-warning" role="alert" data-testid="invalidated-warning">
                  R-DEC-5: Fiyat bu seviyeyi aştı; bu sayım geçersiz.
                </p>
              )}
            </section>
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
          {(analysis.near_misses ?? []).length > 0 && (
            <div className="near-miss-panel" data-testid="near-miss-panel">
              <h3>En yakın adaylar</h3>
              <p>
                Geçerli sayım değiller (R-DEC-2); grafikte çizilmezler. Her adayın ihlal ettiği tüm kurallar:
              </p>
              {analysis.near_misses_truncated && (
                <p data-testid="near-miss-truncated">
                  {analysis.near_misses_truncated_reason === "clock_ceiling"
                    ? "Arama saat güvenlik tavanına ulaştı"
                    : "Arama adım bütçesi doldu"}
                  ; liste kısmi sonuçtur (en geniş aralıklar önce tarandı).
                </p>
              )}
              <ol>
                {(analysis.near_misses ?? []).map((item) => (
                  <li key={`${item.structure}-${item.pivot_indices.join("-")}`}>
                    <strong>{nearMissSummary(item)}</strong>
                    <ul>
                      {item.violations.map((violation, index) => (
                        <li key={`${violation.rule_id}-${violation.leg ?? "all"}-${index}`}>
                          <strong>{violation.rule_id}</strong> ({violationLocation(violation)}):{" "}
                          {RULE_SUMMARIES_TR[violation.rule_id] ?? violation.message}
                          <details>
                            <summary>Teknik ayrıntı</summary>
                            {violation.message}
                          </details>
                        </li>
                      ))}
                    </ul>
                  </li>
                ))}
              </ol>
            </div>
          )}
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
              <span aria-hidden="true">✓</span> Onayla
            </button>
            {pendingDecision === "reject" && (
              <button
                type="button"
                className="review-reject"
                disabled={savingDecision}
                onClick={() => void saveDecision("reject")}
              >
                {savingDecision ? "Kaydediliyor..." : <><span aria-hidden="true">×</span> Reddet ve kaydet</>}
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
                <span aria-hidden="true">×</span> Reddet
              </button>
            )}
            <button
              type="button"
              className="review-correct"
              disabled={savingDecision}
              onClick={() => void saveDecision("correct")}
            >
              <span aria-hidden="true">✎</span> Düzelt
            </button>
          </div>
          {reviewError && <div className="review-feedback review-error">{reviewError}</div>}
          {reviewMessage && <div className="review-feedback">{reviewMessage}</div>}
        </section>
      )}
          {!analysis && loading && <div className="panel-skeleton" aria-label="Analiz yükleniyor" />}
          {!analysis && !loading && <p className="empty-state">CSV yüklendiğinde analiz ayrıntıları burada görünür.</p>}
        </aside>
      </section>

      <footer className="status-bar" data-testid="status-bar" aria-live="polite">
        <span>{analysis ? `${analysis.total_valid_counts} sayım` : "Sayım bekleniyor"}</span>
        <span>{analysis ? `${analysis.pivots.length} pivot` : "— pivot"}</span>
        <span>{analysis ? (analysis.analysis_mode === "recent" ? "Güncel yapı" : "Tüm veri") : analysisMode}</span>
        <span data-testid="pivot-scale-status">{pivotScaleStatus(autoPivot, pivotScale, analysis)}</span>
        <span className="status-diagnostic">
          {error ?? (analysis ? (analysis.status === "counted" ? "Sayıldı" : analysis.fallback_label) : loading ? "Analiz ediliyor" : "Hazır")}
        </span>
        {activeCount && <span>{activeCount.tree.structure} · %{(activeCount.confidence * 100).toFixed(1)}</span>}
      </footer>

      {helpOpen && (
        <div className="help-backdrop" onMouseDown={(event) => event.target === event.currentTarget && setHelpOpen(false)}>
          <section className="help-dialog" role="dialog" aria-modal="true" aria-labelledby="help-title">
            <div className="help-dialog-heading">
              <h2 id="help-title">Klavye kısayolları</h2>
              <button type="button" aria-label="Yardımı kapat" onClick={() => setHelpOpen(false)}>×</button>
            </div>
            <dl className="shortcut-list">
              <div><dt>A</dt><dd>Seçili sayımı onayla</dd></div>
              <div><dt>R</dt><dd>Ret nedenini aç; Enter ile kaydet</dd></div>
              <div><dt>E</dt><dd>Düzeltme gerektiğini kaydet</dd></div>
              <div><dt>← / →</dt><dd>Alternatif sayımı değiştir</dd></div>
              <div><dt>1–5</dt><dd>D0–D4 derecelerini açıp kapat</dd></div>
              <div><dt>?</dt><dd>Bu yardım penceresini aç</dd></div>
              <div><dt>Esc</dt><dd>Pencereyi kapat</dd></div>
            </dl>
            <p>Metin alanındayken kısayollar devre dışıdır.</p>
          </section>
        </div>
      )}
    </main>
  );
}

function collectRuleIds(node: AnalyzeResponseDto["ranked_counts"][number]["tree"]): string[] {
  const ids = new Set<string>();
  const visit = (wave: typeof node) => {
    wave.rules_used.forEach((ruleId) => ids.add(ruleId));
    wave.children.forEach(visit);
  };
  visit(node);
  return [...ids].sort();
}

function WaveTreeNode({
  node,
  onFocus,
}: {
  node: AnalyzeResponseDto["ranked_counts"][number]["tree"];
  onFocus: (range: [number, number]) => void;
}) {
  return (
    <li>
      <details open>
        <summary
          className="wave-tree-node"
          onClick={() => onFocus([node.start_pivot_index, node.end_pivot_index])}
          aria-label={`${node.label}, ${node.structure}, ${node.start_pivot_index} ile ${node.end_pivot_index} mumları`}
        >
          <span className="tree-degree-dot" style={{ backgroundColor: colorForDegree(node.degree) }} />
          <strong>{node.label}</strong>
          <span>{node.structure}</span>
          <small>{node.start_pivot_index}–{node.end_pivot_index}</small>
          {node.verified_scale != null && (
            <small className="wave-tree-scale" title="R-FRC-4: bacağın doğrulandığı ölçek (verified_scale)">
              N={node.verified_scale}
            </small>
          )}
        </summary>
        {node.children.some((child) => child.verified) && (
          <ul>
            {node.children.map((child, index) =>
              child.verified ? (
                <WaveTreeNode key={`${child.label}-${index}`} node={child} onFocus={onFocus} />
              ) : null,
            )}
          </ul>
        )}
        {node.children.some((child) => !child.verified) && (
          <small className="wave-tree-unverified" title="R-FRC-4: iç pivotu olmayan taban derece">
            {node.children.filter((child) => !child.verified).length} alt bacak doğrulanmamış (etiketsiz)
          </small>
        )}
      </details>
    </li>
  );
}

export default App;
