# RecallGuard

> The `master` release evidence below refers to frozen v1. Branch `codex/recallguard-v2-evaluator` contains an undeployed v2 candidate that narrows LLM output to five ordered semantic statuses and moves all non-decisive fields into deterministic contract code. V2 requires a new deployment confirmation and address.

RecallGuard is an `INTENTIONALLY_FROZEN` GenLayer Intelligent Contract that decides whether an immutable claimed product identity falls within one exact official CPSC recall notice. It records `QUARANTINED`, `RELEASED`, `UNRESOLVED_HOLD`, or `HOLD_EXHAUSTED` as the authoritative on-chain compliance state.

The registrar and supplier cannot safely choose the result themselves. Validators retrieve the machine-readable CPSC Recall API record derived by contract code from the immutable recall number, verify that its notice URL, recall number, publication time, and retrieval time match the case, then semantically compare brand, model, serial or lot, manufacture date, and supplementary identifier. In v2 the LLM returns only five ordered semantic statuses, including an explicit contradiction status; contract code supplies bases, risk flags, summary, every source/time/hash/subject binding, and derives the verdict deterministically. Missing, stale, inaccessible, malformed, contradictory, or non-consensual evidence never releases a product.

## Scope and limitations

Version 1 accepts canonical `https://www.cpsc.gov/Recalls/...` notice URLs and retrieves the corresponding official JSON record from `https://www.saferproducts.gov/RestWebServices/Recall` using an API URL derived internally from the exact recall number. The caller cannot supply or redirect that evidence endpoint. It does not authenticate a physical label, prove ownership, or claim global product safety. It makes no payment and contains no stake, escrow, token, custody, withdrawal, owner, upgrade, pause, reset, or verdict-override path.

## Requirements

- Python 3.12 or newer.
- Node.js 20 or newer.
- A GenLayer-compatible runtime for integration tests.
- Process-only testnet keys for an explicitly confirmed deployment.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
npm install
```

`.env.example` documents public network variables. Never store a key in `.env`, source, logs, README, commits, manifests, or evidence.

## Verify locally

```powershell
$env:PYTHONUTF8='1'
genvm-lint check contracts/recall_guard.py
python -m pytest tests/direct -q
python -m pytest tests/integration -q -rs
npm run test:scripts
npm run typecheck
python scripts/check_secrets.py
git diff --check
```

Integration tests use the configured GenLayer RPC and only skip verified transport unavailability. A skipped integration suite is not a passing integration gate.

## Contract workflow

1. `register_case(recall_url, expected_recall_number, product_json)` creates immutable `OPEN` state.
2. Any address may call `evaluate_case(case_id)`; this proves the trigger is neutral and cannot choose the verdict.
3. `AFFECTED` produces terminal `QUARANTINED`.
4. Explicit `NOT_AFFECTED` produces terminal `RELEASED`. Absence or a missing identifier cannot produce release.
5. Unsafe evidence produces `UNRESOLVED_HOLD`. Anyone may call `retry_evaluation(case_id, latest_attempt_id)` with the same immutable source and subject.
6. Three unresolved attempts produce terminal `HOLD_EXHAUSTED`.

View methods are `get_config`, `get_case`, `get_attempt`, `get_latest_attempt_id`, `list_case_ids`, and `list_attempt_ids`.

Transaction submission is not success. Wait for `FINALIZED`, require successful execution, then read the case and attempt back from the contract. Reconcile an ambiguous RPC response by transaction hash; do not blindly resubmit.

## Deploy and sample

Deployment is action-gated. First provide keys only in the current process environment, then run the deploy command without the confirmation fingerprint. It prints the public deployer, network, chain, RPC, constructor, source hash, and required fingerprint and exits before writing.

```powershell
npm run deploy
```

After the user confirms that exact public context, set `RECALLGUARD_DEPLOY_CONFIRMED` to the printed fingerprint in the current process and rerun. The script waits for finality, verifies deployed source/schema/config, and atomically writes a non-placeholder manifest.

Run the fixed Kubota sample only after deployment confirmation and with a distinct process-only trigger key:

```powershell
npm run sample -- deployments/studionet.json
npm run readback -- deployments/studionet.json
```

The automated happy-path sample is successful only when registration and evaluation are `FINALIZED` with successful execution and readback proves `QUARANTINED` plus `AFFECTED` for CPSC recall `25-249`. A live safe-failure flow is also valid evidence when validators cannot evaluate semantics: it must remain on hold, exhaust only through parent-bound retries, and reject any post-terminal retry.

## Observed Studionet release

- Contract: [`0x4720DD6F312D481EB43Cc67F922572917e6a167f`](https://explorer-studio.genlayer.com/address/0x4720DD6F312D481EB43Cc67F922572917e6a167f)
- Deployment: [`0x4667...59293`](https://explorer-studio.genlayer.com/tx/0x4667aaa96e7365b1872bea1c9e143a66fa70e085b2af44e27eebcb753ba59293), `FINALIZED` / `SUCCESS`
- Audited case: `dbff5ece...b1d775`
- Sample evaluation: [`0xa97c...d330`](https://explorer-studio.genlayer.com/tx/0xa97cee1f9e0fc4618e696b24ae74674a3999c158d4e21c884712339bb7d2d330), `FINALIZED` / `SUCCESS`
- Final safe state after three bounded attempts: `HOLD_EXHAUSTED`, attempt count 3. Validators consistently reported `EVALUATION_ERROR`, so no product release was permitted.
- Replay proof: [`0x277f...5725`](https://explorer-studio.genlayer.com/tx/0x277ff869e719a2103b38be8ffea14a22a8d229e605a04181da6fd4090f6c5725) finalized with rollback; readback remained unchanged.

See `deployments/studionet.json` and `docs/evidence/proof-matrix.md` for the exact public evidence. The remaining limitation is that this live run demonstrated the safe unresolved branch, not an affected/not-affected classification.

## Recovery and evidence

See `docs/recovery-runbook.md` for RPC, consensus, source, retry, and frozen-contract recovery. `docs/evidence/proof-matrix.md` contains only observed live receipts and readbacks. Studionet/testnet GEN, if any is consumed as gas, is simulated test value and not production settlement.
