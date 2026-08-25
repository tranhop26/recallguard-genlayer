# RecallGuard

RecallGuard is an `INTENTIONALLY_FROZEN` GenLayer Intelligent Contract that decides whether an immutable claimed product identity falls within one exact official CPSC recall notice. It records `QUARANTINED`, `RELEASED`, `UNRESOLVED_HOLD`, or `HOLD_EXHAUSTED` as the authoritative on-chain compliance state.

The registrar and supplier cannot safely choose the result themselves. Validators retrieve the machine-readable CPSC Recall API record derived by contract code from the immutable recall number, verify that its notice URL, recall number, publication time, and retrieval time match the case, then semantically compare brand, model, serial or lot, manufacture date, and supplementary identifier. The LLM returns only ordered semantic facts, confidence, risk flags, and a short explanation; contract code supplies every source/time/hash/subject binding and derives the verdict deterministically. Missing, stale, inaccessible, malformed, contradictory, or non-consensual evidence never releases a product.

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
npm run sample -- deployments/testnet-bradbury.json
npm run readback -- deployments/testnet-bradbury.json
```

The sample is successful only when registration and evaluation are `FINALIZED` with successful execution and readback proves `QUARANTINED` plus `AFFECTED` for CPSC recall `25-249`.

## Recovery and evidence

See `docs/recovery-runbook.md` for RPC, consensus, source, retry, and frozen-contract recovery. `docs/evidence/proof-matrix.md` contains only observed live receipts and readbacks. Studionet/testnet GEN, if any is consumed as gas, is simulated test value and not production settlement.
