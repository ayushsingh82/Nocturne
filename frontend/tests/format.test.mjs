import { test } from "node:test";
import assert from "node:assert/strict";
import { ACTION_LABEL, confidencePct, fmtS, pct, usd } from "../src/lib/format.ts";

test("durations switch from seconds to minutes at 90 s", () => {
  assert.equal(fmtS(null), "-");
  assert.equal(fmtS(4.5), "4.5 s");
  assert.equal(fmtS(89.9), "89.9 s");
  assert.equal(fmtS(90), "1.5 min");
});

test("percentages and money", () => {
  assert.equal(pct(null), "-");
  assert.equal(pct(0.756), "76%");
  assert.equal(usd(11231.4), "$11,231");
});

test("confidence is clamped so a bad value cannot break the layout", () => {
  assert.equal(confidencePct(0.9), 90);
  assert.equal(confidencePct(7), 100);
  assert.equal(confidencePct(-3), 0);
  assert.equal(confidencePct(null), 0);
  assert.equal(confidencePct(Number.NaN), 0);
});

test("every allowed action has a label", () => {
  for (const a of ["restart_service", "scale_out", "rollback_deployment", "escalate"]) assert.ok(ACTION_LABEL[a], a);
});
