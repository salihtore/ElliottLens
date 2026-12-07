import assert from "node:assert/strict";
import test from "node:test";
import type { CandleDto, PivotDto, RankedCountDto, WaveNodeDto } from "./types.ts";
import { selectRankedCount } from "./countSelection.ts";
import { buildInvalidationLine, endProvisionalNote, isoToUnixSeconds } from "./waveOverlay.ts";
import { buildWaveOverlay, colorForDegree, DEGREE_COLORS, UNVERIFIED_COLOR } from "./waveOverlay.ts";
import { overlayPivots } from "./waveOverlay.ts";
import { nearMissSummary, violationLocation } from "./nearMiss.ts";
import type { NearMissDto } from "./types.ts";
import { REJECTION_REASONS } from "./reviewReasons.ts";

function makeCandlesAndPivots(): { candles: CandleDto[]; pivots: PivotDto[] } {
  const baseMs = Date.UTC(2025, 0, 1, 0, 0, 0);
  const prices = [100, 120, 108, 140, 128, 150];
  const candles: CandleDto[] = [];
  const pivots: PivotDto[] = [];

  for (let i = 0; i < 6; i += 1) {
    const idx = i * 5;
    const ts = new Date(baseMs + idx * 5 * 60_000).toISOString();
    const p = prices[i];
    candles[idx] = {
      timestamp: ts,
      open: p,
      high: p,
      low: p,
      close: p,
      volume: 100,
    };
    pivots.push({
      index: idx,
      timestamp: ts,
      price: p,
      kind: i % 2 === 0 ? "L" : "H",
      scale: 4,
      tie_group: null,
    });
  }
  return { candles, pivots };
}

test("buildWaveOverlay maps the terminal degree palette and degree-zero wave labels", () => {
  const { candles, pivots } = makeCandlesAndPivots();
  const root: WaveNodeDto = {
    degree: 0,
    label: "root",
    structure: "impulse",
    start_pivot_index: 0,
    end_pivot_index: 25,
    pivot_indices: [0, 5, 10, 15, 20, 25],
    rules_used: ["R-IMP-1"],
    tentative: false,
    verified: true,
    verification_scale: 4,
    children: [
      {
        degree: 1,
        label: "1",
        structure: "impulse",
        start_pivot_index: 0,
        end_pivot_index: 5,
        pivot_indices: [0, 5],
        rules_used: ["R-MEAS-1"],
        tentative: false,
        verified: true,
        verification_scale: 4,
        children: [],
      },
      {
        degree: 1,
        label: "2",
        structure: "zigzag",
        start_pivot_index: 5,
        end_pivot_index: 10,
        pivot_indices: [5, 10],
        rules_used: ["R-MEAS-1"],
        tentative: false,
        verified: true,
        verification_scale: 4,
        children: [],
      },
      {
        degree: 1,
        label: "3",
        structure: "impulse",
        start_pivot_index: 10,
        end_pivot_index: 15,
        pivot_indices: [10, 15],
        rules_used: ["R-MEAS-1"],
        tentative: false,
        verified: true,
        verification_scale: 4,
        children: [],
      },
      {
        degree: 1,
        label: "4",
        structure: "flat",
        start_pivot_index: 15,
        end_pivot_index: 20,
        pivot_indices: [15, 20],
        rules_used: ["R-MEAS-1"],
        tentative: false,
        verified: true,
        verification_scale: 4,
        children: [],
      },
      {
        degree: 1,
        label: "5",
        structure: "impulse",
        start_pivot_index: 20,
        end_pivot_index: 25,
        pivot_indices: [20, 25],
        rules_used: ["R-MEAS-1"],
        tentative: false,
        verified: true,
        verification_scale: 4,
        children: [],
      },
    ],
  };

  const { polylines, markers } = buildWaveOverlay(root, pivots, candles);
  assert.equal(polylines.length, 1);
  assert.equal(polylines[0].degree, 0);
  assert.equal(polylines[0].color, DEGREE_COLORS[0]);
  assert.equal(polylines[0].points.length, 6);
  assert.deepEqual(
    markers.map((m) => m.text),
    ["(1)", "(2)", "(3)", "(4)", "(5)"],
  );
  assert.equal(markers[0].position, "aboveBar");
  assert.equal(markers[1].position, "belowBar");
  assert.deepEqual(DEGREE_COLORS, ["#FFD54A", "#22D3EE", "#86EFAC", "#C4B5FD", "#F9A8D4"]);
  assert.equal(colorForDegree(1), "#22D3EE");

  // R-DEC-5 (P15.2): the in_progress tail is dashed and unlabeled.
  const ongoing = buildWaveOverlay(root, pivots, candles, {
    start_bar: 20,
    end_bar: 25,
    direction: "up",
    start_price: 128,
    current_price: 130,
    rule_id: "R-DEC-5",
  });
  assert.equal(ongoing.polylines.length, 2);
  assert.equal(ongoing.polylines[1].dashed, true);
  assert.deepEqual(ongoing.polylines[1].points, [
    { time: isoToUnixSeconds(candles[20].timestamp), value: 128 },
    { time: isoToUnixSeconds(candles[25].timestamp), value: 130 },
  ]);
  assert.equal(ongoing.markers.length, markers.length);
  assert.ok(ongoing.markers.every((m) => m.text !== "?"));

  // R-DEC-5 geçici bitiş (P16.3): the count's last label carries "?"; the tail stays unlabeled.
  const provisional = buildWaveOverlay(root, pivots, candles, {
    start_bar: 20,
    end_bar: 25,
    direction: "up",
    start_price: 128,
    current_price: 130,
    rule_id: "R-DEC-5",
  }, true);
  assert.deepEqual(
    provisional.markers.map((m) => m.text),
    ["(1)", "(2)", "(3)", "(4)", "(5)?"],
  );
  assert.equal(provisional.polylines.length, 2);
  assert.equal(provisional.markers.length, markers.length);
});

test("endProvisionalNote explains the open last wave only for provisional counts (P16.3)", () => {
  assert.equal(endProvisionalNote(false), null);
  const note = endProvisionalNote(true);
  assert.ok(note !== null && note.includes("R-DEC-5"));
  assert.ok(note !== null && note.includes("geçerli"));
});

test("a nested wave ending at the count end does not get a second question mark (P16.3)", () => {
  const { candles, pivots } = makeCandlesAndPivots();
  const leaf = (label: string, start: number, end: number): WaveNodeDto => ({
    degree: 2,
    label,
    structure: "impulse",
    start_pivot_index: start,
    end_pivot_index: end,
    pivot_indices: [start, end],
    rules_used: ["R-MEAS-1"],
    tentative: false,
    verified: true,
    verification_scale: 4,
    children: [],
  });
  const c: WaveNodeDto = {
    ...leaf("C", 10, 25),
    degree: 1,
    structure: "impulse",
    children: [leaf("i", 10, 15), leaf("ii", 15, 20), leaf("iii", 20, 25)],
  };
  const root: WaveNodeDto = {
    ...leaf("root", 0, 25),
    degree: 0,
    structure: "zigzag",
    pivot_indices: [0, 5, 10, 25],
    children: [{ ...leaf("A", 0, 5), degree: 1 }, { ...leaf("B", 5, 10), degree: 1 }, c],
  };
  const texts = buildWaveOverlay(root, pivots, candles, null, true).markers.map((m) => m.text);
  assert.ok(texts.includes("(C)?"));
  assert.ok(texts.includes("iii"));
  assert.equal(texts.filter((t) => t.endsWith("?")).length, 1);
});

test("buildWaveOverlay draws unverified base-degree sub-legs gray and unlabeled", () => {
  const { candles, pivots } = makeCandlesAndPivots();
  const leaf = (start: number, end: number): WaveNodeDto => ({
    degree: 2,
    label: "base_unverified",
    structure: "unknown",
    start_pivot_index: start,
    end_pivot_index: end,
    pivot_indices: [start, end],
    rules_used: ["R-FRC-3", "R-FRC-4"],
    tentative: false,
    verified: false,
    verification_scale: null,
    children: [],
  });
  const wave = (label: string, start: number, end: number, structure: string): WaveNodeDto => ({
    degree: 1,
    label,
    structure,
    start_pivot_index: start,
    end_pivot_index: end,
    pivot_indices: [start, end],
    rules_used: ["R-FRC-4"],
    tentative: false,
    verified: true,
    verification_scale: 4,
    children: [],
  });
  const root: WaveNodeDto = {
    degree: 0,
    label: "root",
    structure: "zigzag",
    start_pivot_index: 0,
    end_pivot_index: 25,
    pivot_indices: [0, 15, 20, 25],
    rules_used: ["R-ZZ-1"],
    tentative: false,
    verified: true,
    verification_scale: 4,
    children: [
      { ...wave("A", 0, 15, "impulse"), children: [leaf(0, 5), leaf(5, 10), leaf(10, 15)] },
      wave("B", 15, 20, "corrective"),
      wave("C", 20, 25, "impulse"),
    ],
  };

  const { polylines, markers } = buildWaveOverlay(root, pivots, candles);
  const gray = polylines.filter((line) => line.unverified);
  assert.equal(gray.length, 1);
  assert.equal(gray[0].color, UNVERIFIED_COLOR);
  assert.equal(gray[0].points.length, 4);
  assert.deepEqual(markers.map((m) => m.text), ["(A)", "(B)", "(C)"]);
  assert.ok(markers.every((m) => !m.text.includes("base_unverified")));
});

test("selectRankedCount switches to a selected rank and falls back to the first count", () => {
  const counts = [1, 2].map((rank) => ({ rank }) as RankedCountDto);

  assert.equal(selectRankedCount(counts, 2)?.rank, 2);
  assert.equal(selectRankedCount(counts, 3)?.rank, 1);
  assert.equal(selectRankedCount([], 1), null);
});

test("buildInvalidationLine maps a finite invalidation price to a labeled level", () => {
  assert.deepEqual(buildInvalidationLine(123.45), {
    price: 123.45,
    color: "#f97316",
    title: "Geçersizleşme",
  });
  assert.equal(buildInvalidationLine(null), null);
  assert.equal(buildInvalidationLine(Number.NaN), null);
});

test("overlayPivots adds fine verification pivots for lookup; count pivots win (R-FRC-4)", () => {
  const { candles, pivots } = makeCandlesAndPivots();
  const fineTs = new Date(Date.UTC(2025, 0, 1, 0, 10, 0)).toISOString();
  const fine: PivotDto[] = [
    { index: 2, timestamp: fineTs, price: 113, kind: "H", scale: 2, tie_group: null },
    { index: 5, timestamp: fineTs, price: 999, kind: "L", scale: 2, tie_group: null },
  ];
  const merged = overlayPivots(pivots, fine);
  assert.equal(merged.length, pivots.length + 1);
  assert.equal(merged.find((p) => p.index === 5)?.price, 120);

  const root: WaveNodeDto = {
    degree: 0,
    label: "root",
    structure: "zigzag",
    start_pivot_index: 0,
    end_pivot_index: 5,
    pivot_indices: [0, 2, 3, 5],
    rules_used: [],
    tentative: false,
    verified: true,
    verification_scale: 2,
    children: [],
  };
  const parent: WaveNodeDto = {
    ...root,
    children: [
      { ...root, degree: 1, label: "A", pivot_indices: [0, 2], end_pivot_index: 2 },
      { ...root, degree: 1, label: "B", pivot_indices: [2, 5], start_pivot_index: 2 },
    ],
  };
  const { polylines } = buildWaveOverlay(parent, merged, candles);
  // Bar 2 has no candle in the fixture: its point only resolves through the fine pivot.
  assert.deepEqual(polylines[0].points.map((p) => p.value), [100, 113, 120]);
});

test("near-miss helpers name the violated leg and summarize the candidate (P13.2)", () => {
  assert.equal(violationLocation({ rule_id: "R-IMP-3", message: "m", leg: "4" }), "4. bacak");
  assert.equal(violationLocation({ rule_id: "R-ZZ-2", message: "m", leg: "B" }), "B bacağı");
  assert.equal(violationLocation({ rule_id: "R-TRI-1", message: "m", leg: null }), "tüm yapı");
  const item: NearMissDto = {
    structure: "impulse",
    scale: 30,
    start_bar: 99,
    end_bar: 876,
    pivot_indices: [99, 234, 326, 385, 447, 876],
    violation_count: 1,
    violations: [{ rule_id: "R-FRC-3", message: "m", leg: "5" }],
    legs: [],
  };
  assert.equal(
    nearMissSummary(item),
    "impulse · bar 99–876 · N=30 · 1 ihlal · pivotlar 99-234-326-385-447-876",
  );
});

test("near-miss summary shows merged inner-pivot variants (P14.2)", () => {
  const item: NearMissDto = {
    structure: "leading_diagonal",
    scale: 30,
    start_bar: 41,
    end_bar: 876,
    pivot_indices: [41, 70, 234, 326, 385, 876],
    violation_count: 1,
    violations: [{ rule_id: "R-FRC-3", message: "m", leg: "5" }],
    legs: [],
    variant_count: 4,
  };
  assert.equal(
    nearMissSummary(item),
    "leading_diagonal · bar 41–876 · N=30 · 1 ihlal · pivotlar 41-70-234-326-385-876 · 4 varyant",
  );
});

test("rejection reasons are selected from the supported labels", () => {
  assert.deepEqual(
    REJECTION_REASONS.map((reason) => reason.value),
    ["fractal_violation", "wrong_pivot", "structure_mismatch", "incomplete_data", "other"],
  );
  assert.ok(REJECTION_REASONS.every((reason) => reason.label.length > 0));
});
