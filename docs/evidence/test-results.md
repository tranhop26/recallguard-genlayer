# RecallGuard test results

Observed locally on 2026-08-25 before deployment preflight:

| Gate | Result | Evidence |
|---|---|---|
| GenVM lint | PASS | 3 checks; contract validation passed; 9 public methods |
| Direct tests | PASS | 74 passed |
| Integration tests | INCOMPLETE | 3 skipped: local RPC unavailable; direct CPSC request returned HTTP 403 |
| TypeScript script tests | PASS | 6 passed |
| TypeScript typecheck | PASS | exit 0 |
| Secret scan | PASS | exit 0 |

The integration skips are not represented as passing integration evidence. The live deployment, sample transaction, finality, execution, source correspondence, and readback gates remain incomplete until the action-time deployment confirmation and observed lifecycle.
