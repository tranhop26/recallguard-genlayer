# RecallGuard proof matrix

Rows are added only after a real receipt, execution result, and authoritative contract readback are observed. The Studionet deployment was confirmed for deployer `0x21b45103dd05c43969daF3CbB4277391777e2eC7` before submission.

## Current frozen v2

| Actor | Action | Contract method | Transaction hash | `FINALIZED` / execution | Readback | Source/test |
|---|---|---|---|---|---|---|
| deployer `0x21b4...e2eC7` | Deploy frozen v2 source | constructor `[]` | [`0xd74d...c88e`](https://explorer-studio.genlayer.com/tx/0xd74d65abeca7103db2a3c06ca1e6e83cf492652368d7a2db08f488a72de1c88e) | FINALIZED / SUCCESS | address `0x84b1...38e1`; deployed/local normalized SHA-256 `869070...e598` | Explorer source and `deployments/studionet-v2.json` |
| deployer `0x21b4...e2eC7` | Register Kubota case | `register_case` | [`0x4aa6...4a26`](https://explorer-studio.genlayer.com/tx/0x4aa6f62c4983191278fe3902c1ccce82a69ffe7c8c5e69a84df395b50aed4a26) | FINALIZED / SUCCESS | case `25d366...0aaef`, initially `OPEN` | Explorer transaction and RPC readback |
| neutral trigger `0x94db...ef46` | Evaluate official CPSC record | `evaluate_case` | [`0x2837...e3dd`](https://explorer-studio.genlayer.com/tx/0x2837320c12a4d1ed51c4720bd45df298b9b9b985106373b30e1c4365c34ce3dd) | FINALIZED / SUCCESS; consensus Accepted | `QUARANTINED`; attempt `0059...ec71`; verdict `AFFECTED`; five ordered semantic statuses and all source/time/hash bindings persisted | Explorer consensus plus RPC `get_case`/`get_attempt` |
| neutral trigger `0x94db...ef46` | Repeat terminal evaluation | `evaluate_case` | [`0x6f33...9ffc`](https://explorer-studio.genlayer.com/tx/0x6f334dcce8afd387787a6e81393042c0877d3fb41f7161d9ebbb6db0e6259ffc) | FINALIZED / ERROR + rollback: `case is not open for first evaluation` | unchanged `QUARANTINED`, attempt count 1, same latest attempt | Finalized receipt plus post-rollback RPC readback |

The live v2 sample proves the complete happy path: official web retrieval, semantic validator decision, equivalence consensus, terminal on-chain transition, readback, and terminal replay rejection.

## Frozen v1 history

| Actor | Action | Contract method | Transaction hash | `FINALIZED` / execution | Readback | Source/test |
|---|---|---|---|---|---|---|
| deployer `0x21b4...e2eC7` | Deploy frozen source | constructor `[]` | [`0x4667...59293`](https://explorer-studio.genlayer.com/tx/0x4667aaa96e7365b1872bea1c9e143a66fa70e085b2af44e27eebcb753ba59293) | FINALIZED / SUCCESS | address `0x4720...a167f`; Explorer source hash equals local normalized SHA-256 `a98c...61db` | Explorer contract code and `deployments/studionet.json` |
| deployer `0x21b4...e2eC7` | Register Kubota case | `register_case` | [`0xbc16...9ac3`](https://explorer-studio.genlayer.com/tx/0xbc16fd83183522430c8a8214ef9098d771425264ca843c48aa05682a539a9ac3) | FINALIZED / SUCCESS | case `dbff...d775`, state `OPEN`, attempt count 0 | Studio finalized readback |
| neutral trigger `0x94db...ef46` | Evaluate official CPSC record | `evaluate_case` | [`0xa97c...d330`](https://explorer-studio.genlayer.com/tx/0xa97cee1f9e0fc4618e696b24ae74674a3999c158d4e21c884712339bb7d2d330) | FINALIZED / SUCCESS | attempt 1 `b981...5594`; `UNRESOLVED_HOLD`; CPSC URL, recall `25-249`, timestamps and hashes persisted | Explorer EP output plus Studio readback |
| neutral trigger `0x94db...ef46` | Bound retry | `retry_evaluation` | [`0x078b...2049`](https://explorer-studio.genlayer.com/tx/0x078b6caf262d81ed87a2b25e6df3b8219a7d507a0b6219f94b45556e78bd2049) | FINALIZED / SUCCESS | attempt 2 `de71...8f3f`; still `UNRESOLVED_HOLD` | Explorer EP output plus Studio readback |
| neutral trigger `0x94db...ef46` | Final bounded retry | `retry_evaluation` | [`0xc49c...0077`](https://explorer-studio.genlayer.com/tx/0xc49c7ce8051a109d84ae6974f76649bf9be8e16a444524855547d6712afa0077) | FINALIZED / SUCCESS | attempt 3 `cab7...822b`; terminal `HOLD_EXHAUSTED` | Explorer EP output plus Studio readback |
| neutral trigger `0x94db...ef46` | Retry after terminal state | `retry_evaluation` | [`0x277f...5725`](https://explorer-studio.genlayer.com/tx/0x277ff869e719a2103b38be8ffea14a22a8d229e605a04181da6fd4090f6c5725) | FINALIZED / ERROR + rollback: `case is not open for retry` | unchanged `HOLD_EXHAUSTED`, attempt count 3, same latest attempt | Explorer execution plus post-rollback Studio readback |

All three validator decisions returned semantic `UNRESOLVED` with `EVALUATION_ERROR`; this is a demonstrated safe failure, not a successful affected/not-affected classification. An earlier evaluation `0xf3bd...0995` timed out without committing state. A UI mis-selection also registered a separate case in `0x6303...a4c7`; it did not mutate the audited case above.
