// Incident data includes log lines and alarm names from customer systems. React escapes text children, so the only way
// to break that is a raw-HTML API. This test fails the build if anyone introduces one.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";

const BANNED = ["dangerouslySetInnerHTML", "innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function("];

function files(dir) {
  return readdirSync(dir).flatMap((n) => {
    const p = join(dir, n);
    return statSync(p).isDirectory() ? files(p) : /\.(tsx?|jsx?|css|html)$/.test(n) ? [p] : [];
  });
}

test("no source file uses a raw-HTML or code-evaluating API", () => {
  const all = files("src");
  assert.ok(all.length > 10, "expected to scan the whole src tree");
  for (const f of all) {
    const text = readFileSync(f, "utf8");
    for (const b of BANNED) assert.ok(!text.includes(b), `${f} uses ${b}`);
  }
});
