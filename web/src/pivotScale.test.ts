import assert from "node:assert/strict";
import test from "node:test";
import { pivotScaleStatus, requestPivotScale } from "./pivotScale.ts";

test("Oto N sends no pivot_scale so the API selects N (R-PIV-5, P12.7)", () => {
  assert.equal(requestPivotScale(true, 15), null);
  assert.equal(requestPivotScale(false, 15), 15);
});

test("status shows the user N, or Oto with the N the API selected (P12.7)", () => {
  assert.equal(pivotScaleStatus(false, 15, null), "N 15");
  assert.equal(pivotScaleStatus(true, 15, null), "N oto");
  assert.equal(pivotScaleStatus(true, 15, { pivot_scale: 10, pivot_scale_auto: true }), "N oto → 10");
  // A user-given N is never replaced by the automatic choice.
  assert.equal(pivotScaleStatus(false, 15, { pivot_scale: 15, pivot_scale_auto: false }), "N 15");
});
