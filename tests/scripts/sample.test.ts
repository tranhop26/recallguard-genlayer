import assert from "node:assert/strict";
import test from "node:test";

import { KUBOTA_PRODUCT, KUBOTA_URL, assertSampleReadback } from "../../scripts/sample.js";


test("sample is pinned to the official recall and an in-range serial", () => {
  assert.match(KUBOTA_URL, /^https:\/\/www\.cpsc\.gov\/Recalls\/2025\/Kubota-/);
  assert.deepEqual(JSON.parse(KUBOTA_PRODUCT), {
    brand: "Kubota",
    extra_id: "",
    manufacture_date: "",
    model: "RTV520",
    serial_or_lot: "12000",
  });
});

test("sample readback must prove quarantine and affected verdict", () => {
  assert.doesNotThrow(() => assertSampleReadback(
    { state: "QUARANTINED", latest_attempt_id: "a".repeat(64) },
    { attempt_id: "a".repeat(64), verdict: "AFFECTED", expected_recall_number: "25-249", source_url: KUBOTA_URL },
  ));
  assert.throws(() => assertSampleReadback(
    { state: "UNRESOLVED_HOLD", latest_attempt_id: "a".repeat(64) },
    { attempt_id: "a".repeat(64), verdict: "UNRESOLVED", expected_recall_number: "25-249", source_url: KUBOTA_URL },
  ), /QUARANTINED/);
});
