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
  children: [],
});

function analysisResult(withCount: boolean) {
  const root = {
    degree: 0,
    label: "root",
    structure: "zigzag",
    start_pivot_index: 0,
    end_pivot_index: 3,
    pivot_indices: [0, 1, 2, 3],
    rules_used: ["R-ZZ-1", "R-ZZ-2"],
    tentative: false,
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
          },
        ]
      : [],
    verified_substructures: [],
    candles,
    diagnostics: { pivot_counts_by_scale: { 1: 4 }, attempted_groupings: 1, rejected_by_rule: [] },
  };
}

async function mockAnalysisJob(page: Page, withCount: boolean) {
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
        result: analysisResult(withCount),
        error: null,
      },
    });
  });
}

test("renders validated wave labels when the API returns a count", async ({ page }) => {
  await mockAnalysisJob(page, true);
  await page.goto("/");

  const chart = page.getByTestId("elliott-chart");
  await expect(chart).toHaveAttribute("data-marker-count", "3");
  await expect(chart.locator("canvas").first()).toBeVisible();
  await expect(page.getByRole("heading", { name: "Seçili sayımı etiketle" })).toBeVisible();
});

test("shows diagnostics without wave markers when no count exists", async ({ page }) => {
  await mockAnalysisJob(page, false);
  await page.goto("/");

  await expect(page.getByRole("heading", { name: "Neden sayım bulunamadı?" })).toBeVisible();
  await expect(page.getByTestId("elliott-chart")).toHaveAttribute("data-marker-count", "0");
});

test("analyzes the supplied XRP 5m CSV and renders its wave labels", async ({ page }) => {
  const csvPath = process.env.ELLIOTTLENS_E2E_CSV;
  test.skip(!csvPath || !existsSync(csvPath), "Set ELLIOTTLENS_E2E_CSV to a local OHLCV CSV file.");

  await page.goto("/");
  const chart = page.getByTestId("elliott-chart");
  await expect(page.getByText("Tespit edilen pivot:", { exact: false })).toBeVisible({ timeout: 30_000 });
  await page.locator('input[type="file"]').setInputFiles(csvPath!);

  await expect(page.getByText("Tespit edilen pivot: 37", { exact: false })).toBeVisible({ timeout: 30_000 });
  await expect(chart).toHaveAttribute("data-marker-count", "4");
});
