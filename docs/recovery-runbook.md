# RecallGuard recovery runbook

RecallGuard is intentionally frozen. Preserve transaction hashes, receipts, source hashes, manifests, and authoritative readbacks for every incident.

## Ambiguous RPC response or timeout

Stop writes for the affected case. Record the transaction hash and public arguments without keys. Query status until the transaction is terminal. If it is `FINALIZED` with successful execution, read `get_case` and `get_attempt`. If it failed or never finalized, read state before considering another action. Never infer success or blindly resubmit.

## Validator disagreement or timeout

An undetermined or timed-out transaction is not release authorization. Read the case. If no attempt committed, retain `OPEN` or the prior `UNRESOLVED_HOLD` state and retry only after the transaction status is reconciled. If an unresolved attempt committed, preserve it and use its exact ID as the next parent.

## Unavailable, changed, or contradictory CPSC evidence

`UNRESOLVED_HOLD` is the safe outcome. Do not edit the immutable URL or product identity. Retry while the seven-day window and three-attempt limit permit. Each attempt records a new retrieval time and content hash. Exhaustion remains `HOLD_EXHAUSTED`; it cannot be overridden.

## Terminal-state reconciliation

`QUARANTINED`, `RELEASED`, and `HOLD_EXHAUSTED` reject further evaluation. External inventory systems must update only after finalized successful execution and contract readback. A UI, caller, operator, or deployer statement cannot replace readback.

## Frozen-contract replacement

Stop new registrations at the old address and retain it as read-only history. Audit and fully test a new frozen source. Obtain action-time confirmation of the exact wallet, network, constructor, RPC, and source hash. Deploy, verify source/schema/config/readback, and publish the old-to-new address mapping and cutover time. Do not claim automatic migration of old cases.

Observed Studionet lineage on 2026-08-25:

| Status | Address | Reason |
|---|---|---|
| historical, read-only | `0x008D2Bc8290d4762434A24c0197d534436543590` | HTML evidence endpoint was unavailable to validators |
| historical, read-only | `0xfBE3A6D5d6036caC8fD67b68b1551dA9E08704E9` | machine-readable API was reachable, but evaluator bindings were still delegated to the LLM |
| historical, read-only | `0x4720DD6F312D481EB43Cc67F922572917e6a167f` | v1 moved bindings and verdict derivation into deterministic code but live validators safely returned evaluation errors |
| current frozen release | `0x84b1CD7fdacD5a02B99e1Fa09FDb2d884dc438e1` | v2 restricts LLM output to ordered semantic statuses, explicitly handles contradictions, and passed the live affected-product workflow |

The v2 cutover occurred at deployment transaction time `2026-08-25T15:13:38Z`. There is no state migration or upgrade link among these intentionally frozen contracts.
