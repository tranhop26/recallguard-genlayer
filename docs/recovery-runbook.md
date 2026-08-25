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

