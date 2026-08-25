# RecallGuard test results

Observed locally on 2026-08-25. Final commands must be rerun after every evidence/document change.

| Gate | Result | Evidence |
|---|---|---|
| GenVM lint | PASS | 3 checks; contract validation passed; 9 public methods |
| Direct tests | PASS | 85 passed |
| Integration tests | PARTIAL + LIVE | Official CPSC web test passes; two local-RPC tests skip because no local node is running. Live Studionet deployment, consensus, calls, rollback and readback are captured in `proof-matrix.md`. |
| TypeScript script tests | PASS | 7 passed |
| TypeScript typecheck | PASS | exit 0 |
| Secret scan | PASS | exit 0 |
| Live Studionet readback | PASS | v2 manifest, config, deployment transaction address, schema and deployed/local normalized source SHA-256 verified by `npm run readback -- deployments/studionet-v2.json` |

The two local-RPC skips are not represented as passing tests. They are supplemented, not relabeled, by the observed Studionet integration flow. The deployed source correspondence was verified by hashing Explorer `contract_code` after normalizing line endings.
