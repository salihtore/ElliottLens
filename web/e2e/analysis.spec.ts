import { existsSync } from "node:fs";
import { expect, test, type Page } from "@playwright/test";

const candles = Array.from({ length: 4 }, (_, index) => ({
  timestamp: new Date(Date.UTC(2025, 0, 1, 0, index * 5)).toISOString(),
  open: 100 + index,
  high: 101 + index,
  low: 99 + index,
  close: 100 + index,
  volume: 1,
}));

const pivot = (index: number, price: number, kind: "H" | "L") => ({
  index,
  timestamp: candles[index].timestamp,
  price,
  kind,
  scale: 1,
  tie_group: null,
});

const wave = (label: string, start: number, end: number) => ({
  degree: 1,
  label,
  structure: "corrective",
  start_pivot_index: start,
  end_pivot_index: end,
  pivot_indices: [start, end],
  rules_used: ["R-MEAS-1"],
  tentative: false,
  verified: true,
  verification_scale: 1,
  children: [],
});

function analysisResult(
  withCount: boolean,
  withAlternative = false,
  invalidatedAlternative = false,
  tiedAlternative = false,
  provisional = false,
) {
  const root = {
    degree: 0,
    label: "root",
    structure: "zigzag",
    start_pivot_index: 0,
    end_pivot_index: 3,
    pivot_indices: [0, 1, 2, 3],
    rules_used: ["R-ZZ-1", "R-ZZ-2"],
    tentative: false,
    verified: true,
    verification_scale: 1,
    children: [wave("A", 0, 1), wave("B", 1, 2), wave("C", 2, 3)],
  };
  return {
    count_id: "e2e-count",
    symbol: "XRPUSDT",
    timeframe: "5m",
    analysis_mode: "recent",
    pivot_scale: 1,
    status: withCount ? "counted" : "corrective_or_uncertain",
    fallback_label: withCount ? null : "düzeltici/belirsiz",
    tentative: false,
    total_valid_counts: withCount ? 1 : 0,
    pivots: [pivot(0, 100, "L"), pivot(1, 110, "H"), pivot(2, 105, "L"), pivot(3, 115, "H")],
    ranked_counts: withCount
      ? [
          {
            rank: 1,
            confidence: 0.8,
            score_breakdown: { total: 0.8, fibonacci: 0.8, alternation: 0.8, time_ratio: 0.8 },
            invalidation: { price: 99, rule_id: "R-ZZ-2", reason: "Test invalidation" },
            tree: root,
            in_progress: null,
            tie_group: tiedAlternative ? 1 : null,
            end_provisional: provisional,
          },
          ...(withAlternative
            ? [{
                rank: 2,
                confidence: 0.65,
                score_breakdown: { total: 0.65, fibonacci: 0.65, alternation: 0.65, time_ratio: 0.65 },
                invalidation: { price: 98, rule_id: "R-ZZ-2", reason: "Alternative invalidation" },
                tree: { ...root, structure: "flat" },
                in_progress: null,
                invalidated_by_price: invalidatedAlternative,
                tie_group: tiedAlternative ? 1 : null,
              }]
            : []),
        ]
      : [],
    verified_substructures: [],
    near_misses: withCount
      ? []
      : [
          {
            structure: "impulse",
            scale: 1,
            start_bar: 0,
            end_bar: 3,
            pivot_indices: [0, 1, 2, 3],
            violation_count: 2,
            violations: [
              { rule_id: "R-IMP-3", message: "Wave 4 end overlapped Wave 1 end", leg: "4" },
              { rule_id: "R-FRC-3", message: "Bacak 3: iç yapısı doğrulanamadı", leg: "3" },
            ],
            legs: [],
            variant_count: 2,
          },
        ],
    near_misses_truncated: !withCount,
    candles,
    diagnostics: { pivot_counts_by_scale: { 1: 4 }, attempted_groupings: 1, rejected_by_rule: [] },
  };
}

async function mockAnalysisJob(
  page: Page,
  withCount: boolean,
  withAlternative = false,
  invalidatedAlternative = false,
  tiedAlternative = false,
  provisional = false,
) {
  await page.route("**/analysis-jobs", async (route) => {
    await route.fulfill({ status: 202, json: { job_id: "e2e-job" } });
  });
  await page.route("**/analysis-jobs/e2e-job", async (route) => {
    await route.fulfill({
      json: {
        job_id: "e2e-job",
        status: "completed",
        phase: "completed",
        processed_candles: candles.length,
        total_candles: candles.length,
        progress_percent: 100,
        result: analysisResult(withCount, withAlternative, invalidatedAlternative, tiedAlternative, provisional),
        error: null,
      },
    });
  });
}

/** P12.5: every UI state is captured at the desktop size of the design brief. */
async function desktopViewport(page: Page) {
  await page.setViewportSize({ width: 1440, height: 900 });
}

async function loadFixtureCsv(page: Page) {
  const rows = [
    "timestamp,open,high,low,close,volume",
    ...candles.map((candle) => [candle.timestamp, candle.open, candle.high, candle.low, candle.close, candle.volume].join(",")),
  ];
  await page.locator('input[type="file"]').setInputFiles({
    name: "fixture.csv",
    mimeType: "text/csv",
    buffer: Buffer.from(rows.join("\n")),
  });
}

test("starts with an empty CSV prompt and does not analyze data before upload", async ({ page }) => {
  let analysisRequests = 0;
  await page.route("**/analysis-jobs", async (route) => {
    analysisRequests += 1;
    await route.fulfill({ status: 500, json: { detail: "Unexpected analysis request" } });
  });
  await desktopViewport(page);
  await page.goto("/");

  await expect(page.getByRole("heading", { name: "CSV dosyası yükleyerek başla" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Analiz Et" })).toBeDisabled();
  expect(analysisRequests).toBe(0);
  await expect(page).toHaveScreenshot("state-empty.png");
});

test("renders validated wave labels when the API returns a count", async ({ page }) => {
  await mockAnalysisJob(page, true);
  await page.goto("/");
  await loadFixtureCsv(page);

  const chart = page.getByTestId("elliott-chart");
  await expect(chart).toHaveAttribute("data-marker-count", "3");
  await expect(chart.locator("canvas").first()).toBeVisible();
  await expect(page.getByRole("heading", { name: "Seçili sayımı etiketle" })).toBeVisible();
  await expect(page.getByTestId("count-option-1")).toContainText("Önerilen");
  await expect(page.getByRole("heading", { name: "Seçili sayım ağacı" })).toBeVisible();
  await expect(page.getByText("R-ZZ-1")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Geçersizleşme" })).toBeVisible();
});

test("shows diagnostics without wave markers when no count exists", async ({ page }) => {
  await mockAnalysisJob(page, false);
  await desktopViewport(page);
  await page.goto("/");
  await loadFixtureCsv(page);

  await expect(page.getByRole("heading", { name: "Neden sayım bulunamadı?" })).toBeVisible();
  await expect(page.getByTestId("elliott-chart")).toHaveAttribute("data-marker-count", "0");
  // P13.2: near misses with every violated rule and the leg it concerns.
  const nearMiss = page.getByTestId("near-miss-panel");
  await expect(nearMiss.getByRole("heading", { name: "En yakın adaylar" })).toBeVisible();
  await expect(nearMiss).toContainText("impulse · bar 0–3 · N=1 · 2 ihlal");
  // P14.2: pivots and merged variants in the summary, partial-result note when truncated.
  await expect(nearMiss).toContainText("pivotlar 0-1-2-3 · 2 varyant");
  await expect(page.getByTestId("near-miss-truncated")).toBeVisible();
  await expect(nearMiss).toContainText("R-IMP-3");
  await expect(nearMiss).toContainText("4. bacak");
  await expect(nearMiss).toContainText("R-FRC-3");
  await expect(nearMiss).toContainText("3. bacak");
  await expect(page).toHaveScreenshot("state-diagnostics.png");
});

test("shows a recoverable inline error when the analysis request fails", async ({ page }) => {
  let attempts = 0;
  await page.route("**/analysis-jobs", async (route) => {
    attempts += 1;
    if (attempts === 1) {
      await route.fulfill({ status: 503, json: { detail: "Test service unavailable" } });
    } else {
      await route.fulfill({ status: 202, json: { job_id: "retry-job" } });
    }
  });
  await page.route("**/analysis-jobs/retry-job", async (route) => {
    await route.fulfill({
      json: {
        job_id: "retry-job",
        status: "completed",
        phase: "completed",
        processed_candles: candles.length,
        total_candles: candles.length,
        progress_percent: 100,
        result: analysisResult(true),
        error: null,
      },
    });
  });
  await desktopViewport(page);
  await page.goto("/");
  await loadFixtureCsv(page);
  await expect(page.getByTestId("analysis-error")).toContainText("Test service unavailable");
  await expect(page).toHaveScreenshot("state-error.png");
  await page.getByRole("button", { name: "Yeniden dene" }).click();
  await expect(page.getByTestId("analysis-error")).toHaveCount(0);
  await expect(page.getByRole("heading", { name: "Seçili sayımı etiketle" })).toBeVisible();
});

test("shows the percentage progress and a panel skeleton while analysis is running", async ({ page }) => {
  await page.route("**/analysis-jobs", async (route) => {
    await route.fulfill({ status: 202, json: { job_id: "slow-job" } });
  });
  await page.route("**/analysis-jobs/slow-job", async (route) => {
    await route.fulfill({
      json: {
        job_id: "slow-job",
        status: "running",
        phase: "mumları_tarama",
        processed_candles: 50,
        total_candles: 100,
        progress_percent: 50,
        result: null,
        error: null,
      },
    });
  });
  await desktopViewport(page);
  await page.goto("/");
  await loadFixtureCsv(page);
  await expect(page.getByRole("progressbar", { name: "Analiz edilen veri yüzdesi" })).toHaveAttribute("value", "50");
  await expect(page.getByLabel("Analiz yükleniyor")).toBeVisible();
  await expect(page).toHaveScreenshot("state-loading.png");
});

test("keyboard A saves an approval decision", async ({ page }) => {
  await mockAnalysisJob(page, true);
  let savedDecision = "";
  await page.route("**/counts/e2e-count/decision", async (route) => {
    savedDecision = route.request().postDataJSON().decision;
    await route.fulfill({
      status: 201,
      json: {
        decision_id: 1,
        count_id: "e2e-count",
        decision: savedDecision,
        reason: null,
        created_at: new Date().toISOString(),
      },
    });
  });
  await page.goto("/");
  await loadFixtureCsv(page);
  await expect(page.getByRole("heading", { name: "Seçili sayımı etiketle" })).toBeVisible();
  await page.keyboard.press("a");

  await expect.poll(() => savedDecision).toBe("approve");
  await expect(page.getByText("Karar kaydedildi.")).toBeVisible();
});

test("keyboard arrows switch alternatives and help opens with the question mark", async ({ page }) => {
  await mockAnalysisJob(page, true, true);
  await page.goto("/");
  await loadFixtureCsv(page);
  await expect(page.getByTestId("count-option-2")).toBeVisible();
  await page.keyboard.press("ArrowRight");
  await expect(page.getByTestId("count-option-2")).toHaveAttribute("aria-pressed", "true");
  await page.getByTestId("count-option-1").click();
  await expect(page.getByText("Sayım #1:", { exact: false })).toBeVisible();
  await page.getByTestId("count-option-2").click();
  await expect(page.getByText("Sayım #2:", { exact: false })).toBeVisible();
  await page.keyboard.press("?");
  await expect(page.getByRole("dialog", { name: "Klavye kısayolları" })).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).toHaveCount(0);
});

test("keyboard R opens the reason picker and Enter saves the rejection", async ({ page }) => {
  await mockAnalysisJob(page, true);
  let savedPayload: { decision: string; reason: string } | null = null;
  await page.route("**/counts/e2e-count/decision", async (route) => {
    savedPayload = route.request().postDataJSON();
    await route.fulfill({
      status: 201,
      json: { decision_id: 2, count_id: "e2e-count", ...savedPayload, created_at: new Date().toISOString() },
    });
  });
  await page.goto("/");
  await loadFixtureCsv(page);
  await expect(page.getByRole("heading", { name: "Seçili sayımı etiketle" })).toBeVisible();
  await page.keyboard.press("r");
  await expect(page.getByLabel("Ret nedeni")).toBeVisible();
  await page.keyboard.press("Enter");
  await expect.poll(() => savedPayload?.decision).toBe("reject");
  await expect.poll(() => savedPayload?.reason).toBe("fractal_violation");
});

test("adapts the terminal to mobile and keeps the analysis panel below the chart", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await mockAnalysisJob(page, true);
  await page.goto("/");
  await loadFixtureCsv(page);

  const chart = page.getByTestId("app-chart");
  const panel = page.getByTestId("app-side-panel");
  await expect(chart).toBeVisible();
  await expect(panel).toBeVisible();
  const chartBox = await chart.boundingBox();
  const panelBox = await panel.boundingBox();
  expect(chartBox?.height ?? 0).toBeGreaterThanOrEqual(844 * 0.55);
  expect(panelBox?.y ?? 0).toBeGreaterThan((chartBox?.y ?? 0) + (chartBox?.height ?? 0) - 1);
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await expect(page).toHaveScreenshot("mobile-terminal.png", { fullPage: true });
});

test("analyzes the supplied XRP 5m CSV and renders its wave labels", async ({ page }) => {
  const csvPath = process.env.ELLIOTTLENS_E2E_CSV;
  test.skip(!csvPath || !existsSync(csvPath), "Set ELLIOTTLENS_E2E_CSV to a local OHLCV CSV file.");

  await page.goto("/");
  await page.locator('input[type="file"]').setInputFiles(csvPath!);

  const chart = page.getByTestId("elliott-chart");
  await expect(page.getByTestId("status-bar")).toContainText("37 pivot", { timeout: 30_000 });
  await expect(chart).toHaveAttribute("data-marker-count", "4");
});

test("renders the professional terminal shell without page overflow at 1440x900", async ({ page }) => {
  const consoleErrors: string[] = [];
  page.on("console", (message) => {
    if (message.type() === "error") consoleErrors.push(message.text());
  });
  await page.setViewportSize({ width: 1440, height: 900 });
  await mockAnalysisJob(page, true);
  await page.goto("/");
  await loadFixtureCsv(page);

  await expect(page.getByTestId("app-workspace")).toBeVisible();
  await expect(page.getByTestId("app-chart")).toBeVisible();
  await expect(page.getByTestId("app-side-panel")).toBeVisible();
  await expect(page.getByTestId("status-bar")).toBeVisible();
  const chart = page.getByTestId("elliott-chart");
  await expect(chart).toHaveAttribute("data-marker-count", "3");
  await page.getByRole("checkbox", { name: "D0 görünürlüğü" }).uncheck();
  await expect(chart).toHaveAttribute("data-marker-count", "0");
  await page.getByRole("checkbox", { name: "D0 görünürlüğü" }).check();
  await page.getByRole("checkbox", { name: "Dalga etiketlerini göster" }).uncheck();
  await expect(chart).toHaveAttribute("data-marker-count", "0");
  await page.getByRole("checkbox", { name: "Dalga etiketlerini göster" }).check();
  const chartBox = await page.getByTestId("app-chart").boundingBox();
  expect(chartBox?.height ?? 0).toBeGreaterThanOrEqual(630);
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollHeight <= window.innerHeight)).toBe(true);
  await expect(page).toHaveScreenshot("terminal-shell.png", { fullPage: true });
  expect(consoleErrors).toEqual([]);
});

test("marks a count invalidated by later price with a warning badge (R-DEC-5)", async ({ page }) => {
  await mockAnalysisJob(page, true, true, true);
  await page.goto("/");
  await loadFixtureCsv(page);

  await expect(page.getByTestId("count-option-2")).toBeVisible();
  await expect(page.getByTestId("invalidated-badge-2")).toContainText("Geçersiz (R-DEC-5)");
  await expect(page.getByTestId("invalidated-badge-1")).toHaveCount(0);
  await expect(page.getByTestId("invalidated-warning")).toHaveCount(0);
  await page.getByTestId("count-option-2").click();
  await expect(page.getByTestId("invalidated-warning")).toContainText("R-DEC-5");
});

test("marks counts with equal pivots and scores with a shared tie badge (P15.6)", async ({ page }) => {
  await mockAnalysisJob(page, true, true, false, true);
  await page.goto("/");
  await loadFixtureCsv(page);

  await expect(page.getByTestId("tie-badge-1")).toContainText("Eşit · #1");
  await expect(page.getByTestId("tie-badge-2")).toContainText("Eşit · #1");
  await expect(page.getByTestId("count-option-2")).toBeVisible();
});

test("draws no tie badge for counts without an equal partner (P15.6)", async ({ page }) => {
  await mockAnalysisJob(page, true, true);
  await page.goto("/");
  await loadFixtureCsv(page);

  await expect(page.getByTestId("count-option-2")).toBeVisible();
  await expect(page.getByTestId("tie-badge-1")).toHaveCount(0);
  await expect(page.getByTestId("tie-badge-2")).toHaveCount(0);
});

test("shows the open last wave with a question mark and a short note (R-DEC-5, P16.3)", async ({ page }) => {
  await mockAnalysisJob(page, true, true, false, false, true);
  await page.goto("/");
  await loadFixtureCsv(page);

  const chart = page.getByTestId("elliott-chart");
  await expect(chart).toHaveAttribute("data-marker-count", "3");
  await expect(chart.locator(".wave-marker[data-label=\"(C)?\"]")).toHaveCount(1);
  await expect(chart.locator(".wave-marker[data-label=\"(A)?\"]")).toHaveCount(0);
  await expect(page.getByTestId("provisional-badge-1")).toContainText("Açık");
  await expect(page.getByTestId("provisional-badge-2")).toHaveCount(0);
  await expect(page.getByTestId("provisional-note")).toContainText("R-DEC-5");
  await expect(page.getByTestId("provisional-note")).toContainText("geçerli");

  await page.getByTestId("count-option-2").click();
  await expect(page.getByTestId("provisional-note")).toHaveCount(0);
  await expect(chart.locator(".wave-marker[data-label=\"(C)\"]")).toHaveCount(1);
});

test("Oto N lets the API choose the pivot scale and shows its choice (R-PIV-5, P12.7)", async ({ page }) => {
  const requested: Array<number | null | undefined> = [];
  await page.route("**/analysis-jobs", async (route) => {
    requested.push(route.request().postDataJSON()?.pivot_scale);
    await route.fulfill({ status: 202, json: { job_id: "e2e-job" } });
  });
  await page.route("**/analysis-jobs/e2e-job", async (route) => {
    const result = { ...analysisResult(true), pivot_scale: requested.at(-1) ?? 10, pivot_scale_auto: requested.at(-1) == null };
    await route.fulfill({
      json: {
        job_id: "e2e-job",
        status: "completed",
        phase: "completed",
        processed_candles: candles.length,
        total_candles: candles.length,
        progress_percent: 100,
        result,
        error: null,
      },
    });
  });
  await page.goto("/");

  await expect(page.getByTestId("pivot-scale-status")).toHaveText("N 15");
  await page.getByRole("checkbox", { name: "Oto N" }).check();
  await expect(page.getByTestId("pivot-scale-status")).toHaveText("N oto");
  await expect(page.getByRole("spinbutton")).toBeDisabled();
  await loadFixtureCsv(page);
  await expect(page.getByTestId("pivot-scale-status")).toHaveText("N oto → 10");
  expect(requested).toEqual([null]);

  await page.getByRole("checkbox", { name: "Oto N" }).uncheck();
  await page.getByRole("button", { name: "Analiz Et" }).click();
  await expect(page.getByTestId("pivot-scale-status")).toHaveText("N 15");
  await expect.poll(() => requested).toEqual([null, 15]);
});
