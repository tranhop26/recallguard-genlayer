# RecallGuard v2 evaluator delta

The parties and on-chain consequences remain unchanged from v1: a registrar and a product supplier cannot be trusted to select recall scope; the contract is the source of truth; `AFFECTED` quarantines, explicit `NOT_AFFECTED` releases, and uncertainty holds. Evidence remains bound to the official CPSC authority, exact notice URL and recall number, retrieval time, publication/recall timestamps, content hash, input hash, subject hash, and freshness window.

## Reason for replacement

The frozen v1 deployment safely returned `EVALUATION_ERROR` on three live attempts. Its LLM response contract requested five structured fact objects plus free-form bases, confidence, risk flags, and summary. Those non-decisive fields increased parse and consensus failure surface.

## V2 decision boundary

- The LLM performs the necessary semantic task: classify the immutable product's brand, model, serial/lot, manufacture date, and extra identifier against the official record.
- It returns one fixed object containing only five ordered status enums. `CONTRADICTORY` is an explicit semantic channel; contract code converts it to `UNKNOWN` plus `CONTRADICTORY_EVIDENCE`.
- Contract code deterministically maps each status to a bounded basis, derives verdict and summary, and supplies every source/time/hash binding.
- Validator equivalence compares the meaning-bearing status projection, risk flags, verdict, source, subject, time, and hashes. It ignores basis wording, confidence, and summary.
- Malformed output, missing evidence, stale or contradictory evidence, inaccessible web data, or insufficient consensus remains `UNRESOLVED`; no fallback can release a product.

V2 remains `INTENTIONALLY_FROZEN`, has no owner/override/upgrade path, and requires a new deployment address. V1 state is not migrated.
