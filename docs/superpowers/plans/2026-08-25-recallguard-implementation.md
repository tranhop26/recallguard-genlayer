# RecallGuard Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build, test, deploy, and verify a frozen GenLayer Intelligent Contract that decides whether a claimed product identity falls within one exact CPSC recall notice and records a safe on-chain compliance state.

**Architecture:** One Python Intelligent Contract owns immutable cases, evaluation attempts, semantic consensus, replay protection, and state transitions. Python direct and integration tests exercise contract logic and the official GenLayer workflow; TypeScript release tooling deploys, waits for finality, verifies source/schema/readback, runs the sample lifecycle, and writes evidence only from observed results.

**Tech Stack:** Python 3.12+, `genlayer-py` v0.18.0, `genlayer-test` v0.29.2, `genvm-linter` pinned commit `fa4a4d4536b28fdc2730e13a983ba01b69ccc6f3`, pytest 8.4.2, Node.js 20+, TypeScript 5.9.3, `genlayer-js` 1.1.8.

## Global Constraints

- Policy version is exactly `recallguard-cpsc-v1`; result schema version is exactly `recallguard-evaluation-v1`.
- Authority is exactly `CPSC_US_V1`; accepted evidence is canonical public HTTPS under `www.cpsc.gov/Recalls/`.
- `AFFECTED` maps to terminal `QUARANTINED`; explicit `NOT_AFFECTED` maps to terminal `RELEASED`; every unsafe or insufficient result maps to `UNRESOLVED_HOLD` or terminal `HOLD_EXHAUSTED`.
- Maximum attempts are 3 and the evaluation window is 7 days from case creation.
- Contract classification is exactly `INTENTIONALLY_FROZEN`; no owner, upgrader, proxy, pause, verdict override, reset, withdrawal, stake, escrow, token, or payment path is permitted.
- The LLM returns semantic facts; deterministic contract code validates bindings and derives the verdict.
- Equivalence compares decision-bearing facts, not JSON shape, prose summary, or confidence alone.
- No external write, GitHub push, or deployment occurs before action-time confirmation of the exact identity and action.
- Secrets remain process-only and never enter source, `.env`, manifests, logs, commits, README, or evidence.

## File Map

- `contracts/recall_guard.py`: all GenVM-safe normalization, evidence evaluation, semantic result parsing, equivalence, persistent state, transitions, and public API.
- `contracts/__init__.py`: package marker only.
- `tests/direct/conftest.py`: direct VM deployment, deterministic time, addresses, CPSC page and semantic-result builders.
- `tests/direct/test_inputs.py`: text/product/URL/notice bounds and canonicalization.
- `tests/direct/test_results.py`: strict semantic schema, deterministic verdict derivation, and semantic equivalence.
- `tests/direct/test_cases.py`: registration, immutable fields, authorization, IDs, views, and pagination.
- `tests/direct/test_evaluation.py`: web/LLM behavior, success states, safe failures, retry, deadlines, and replay.
- `tests/direct/test_frozen_and_hygiene.py`: frozen classification, absent privileged API, storage declarations, and secret/repository scan behavior.
- `tests/integration/conftest.py`: official gltest factory and endpoint-unavailable classification.
- `tests/integration/test_official_workflow.py`: deploy/register/evaluate/readback/replay lifecycle through RPC.
- `tests/integration/test_runtime_safety.py`: public CPSC URL reachability characterization without converting infrastructure failure into pass.
- `deployments/schema.json`: expected constructor and public method schema.
- `deployments/manifest.schema.json`: strict observed-manifest schema.
- `deploy/001_deploy_recall_guard.ts`: action-gated deployment and atomic manifest creation.
- `scripts/release.ts`: source hashing, config/schema/manifest validation, finality checks, and deployed-source verification.
- `scripts/run_sample_flow.ts`: Kubota registration, unrelated-wallet evaluation, finality, and readback.
- `scripts/readback.ts`: verify an existing manifest and contract without writes.
- `scripts/check_secrets.py`: repository hygiene checks.
- `tests/scripts/release.test.ts`: release helper and negative-path tests.
- `tests/scripts/sample.test.ts`: sample input/readback assertion tests without network writes.
- `requirements.txt`, `pyproject.toml`, `package.json`, `tsconfig.json`, `gltest.config.yaml`, `.env.example`, `.gitignore`: pinned project tooling.
- `README.md`, `docs/recovery-runbook.md`, `docs/evidence/proof-matrix.md`, `docs/evidence/test-results.md`: usage, recovery, and fixed evidence package.

---

### Task 1: Project Tooling and Input Policy

**Files:**
- Create: `.gitignore`
- Create: `.env.example`
- Create: `requirements.txt`
- Create: `pyproject.toml`
- Create: `package.json`
- Create: `tsconfig.json`
- Create: `gltest.config.yaml`
- Create: `contracts/__init__.py`
- Create: `contracts/recall_guard.py`
- Create: `tests/__init__.py`
- Create: `tests/direct/__init__.py`
- Create: `tests/direct/conftest.py`
- Create: `tests/direct/test_inputs.py`

**Interfaces:**
- Consumes: release constants in Global Constraints.
- Produces: `_normalize_text(value: str) -> str`, `_canonical_public_cpsc_url(value: str) -> str`, `_parse_product(raw_json: str) -> str`, `_canonical_json(value) -> str`, and shared direct-test fixtures.

- [ ] **Step 1: Add pinned tool configuration and hygiene exclusions**

Create `requirements.txt` with the exact dependency pins from the Tech Stack. Create package scripts `lint`, `test:direct`, `test:integration`, `test:scripts`, `typecheck`, `deploy`, `sample`, and `readback`. Ignore only generated/local material including `.venv/`, `node_modules/`, `artifacts/`, `.pytest_cache/`, `.mypy_cache/`, `__pycache__/`, `.env`, `work/`, and `outputs/`. `.env.example` contains only:

```dotenv
GENLAYER_NETWORK=testnet-bradbury
GENLAYER_RPC_URL=https://rpc-bradbury.genlayer.com
GENLAYER_EXPLORER_URL=https://explorer-bradbury.genlayer.com
# Supply GENLAYER_PRIVATE_KEY and RECALLGUARD_TRIGGER_PRIVATE_KEY only in the process environment.
```

- [ ] **Step 2: Write failing input-policy tests**

Add tests that import the contract module through the direct harness and assert:

```python
assert module._normalize_text("  Kubota\tRTV520  ") == "Kubota RTV520"
assert module._canonical_public_cpsc_url(
    "https://www.cpsc.gov/Recalls/2025/Kubota-Tractor-Corporation-Recalls-RTV-Series-Utility-Vehicles-Due-to-Crash-Hazard"
).startswith("https://www.cpsc.gov/Recalls/2025/")
with pytest.raises(Exception):
    module._canonical_public_cpsc_url("https://example.com/Recalls/2025/fake")
with pytest.raises(Exception):
    module._parse_product('{"brand":"Kubota","model":"","serial_or_lot":"12000","manufacture_date":"","extra_id":""}')
```

Parametrize rejection of credentials, fragments, non-HTTPS, non-443 ports, encoded host/path ambiguity, localhost/private IPs, query strings, non-CPSC hosts, lowercase `/recalls/`, control characters, duplicate JSON keys, extra/missing keys, and field lengths outside release bounds.

- [ ] **Step 3: Run the focused test and verify red**

Run: `python -m pytest tests/direct/test_inputs.py -q`

Expected: collection or assertion failure because the helpers and contract file are not implemented.

- [ ] **Step 4: Implement minimal canonical input helpers**

In `contracts/recall_guard.py`, add the pinned runner header, GenLayer imports, bounded constants, NFC/whitespace normalization, duplicate-key rejection, exact product schema, ISO date/date-code normalization, canonical sorted/minified JSON, and a URL parser that accepts only public `https://www.cpsc.gov/Recalls/...` without credentials, fragment, query, non-default port, ambiguous encoding, or private-network resolution syntax.

The product schema is exact:

```python
PRODUCT_FIELDS = {"brand", "model", "serial_or_lot", "manufacture_date", "extra_id"}
```

Require non-empty `brand` and `model`; the other three values are bounded normalized strings and may be empty.

- [ ] **Step 5: Run the input tests and linter**

Run: `python -m pytest tests/direct/test_inputs.py -q`

Expected: all tests pass.

Run: `genvm-lint check contracts/recall_guard.py`

Expected: exit 0.

- [ ] **Step 6: Commit Task 1**

```powershell
git add .gitignore .env.example requirements.txt pyproject.toml package.json tsconfig.json gltest.config.yaml contracts tests/direct
git commit -m "chore: scaffold RecallGuard input policy"
```

### Task 2: Semantic Evaluation Result and Equivalence

**Files:**
- Modify: `contracts/recall_guard.py`
- Create: `tests/direct/test_results.py`

**Interfaces:**
- Consumes: `_canonical_json`, normalized product bindings, policy constants.
- Produces: `ScopeFact`, `EvaluationResult`, `_parse_evaluation_result(raw_json: str) -> EvaluationResult`, `_derive_verdict(facts, risk_flags) -> str`, `_decision_projection(result) -> str`, and `_semantic_equivalence(leader: str, validator: str) -> bool`.

- [ ] **Step 1: Write failing verdict-derivation tests**

Cover these exact rules:

```python
assert module._derive_verdict(("MATCH", "MATCH"), ()) == "AFFECTED"
assert module._derive_verdict(("MATCH", "OUTSIDE"), ()) == "NOT_AFFECTED"
assert module._derive_verdict(("MATCH", "UNKNOWN"), ()) == "UNRESOLVED"
assert module._derive_verdict(("MATCH", "MATCH"), ("CONTRADICTORY_EVIDENCE",)) == "UNRESOLVED"
```

Reject an empty fact list, unknown fact status, unknown/duplicate risk flag, boolean confidence, inconsistent supplied verdict, changed binding, duplicate criterion, and extra JSON key.

- [ ] **Step 2: Write failing semantic-equivalence tests**

Build two valid result JSON strings and assert summary/confidence-only differences are equivalent. Assert non-equivalence for different observed recall number, content hash, retrieval time, subject hash, input hash, ordered scope fact, decisive range explanation code, risk flag, or derived verdict.

- [ ] **Step 3: Run the result tests and verify red**

Run: `python -m pytest tests/direct/test_results.py -q`

Expected: FAIL because result dataclasses, parser, derivation, and equivalence do not exist.

- [ ] **Step 4: Implement strict semantic parsing and projection**

Add frozen dataclasses and exact schema fields. Scope fact IDs are exactly `brand`, `model`, `serial_or_lot`, `manufacture_date`, and `extra_id`, with unused optional fields represented as `NOT_APPLICABLE`, never silently omitted. Accepted fact statuses are `MATCH`, `OUTSIDE`, `UNKNOWN`, and `NOT_APPLICABLE`.

Derive:

```python
if risk_flags or "UNKNOWN" in statuses:
    return "UNRESOLVED"
if "OUTSIDE" in statuses:
    return "NOT_AFFECTED"
if all(value in ("MATCH", "NOT_APPLICABLE") for value in statuses):
    return "AFFECTED"
return "UNRESOLVED"
```

Require `brand` and `model` to be `MATCH` before `NOT_AFFECTED` is possible; otherwise derive `UNRESOLVED`. Compare only canonical decision projections and catch parse failures as non-equivalent.

- [ ] **Step 5: Run focused tests**

Run: `python -m pytest tests/direct/test_results.py -q`

Expected: all tests pass.

- [ ] **Step 6: Commit Task 2**

```powershell
git add contracts/recall_guard.py tests/direct/test_results.py
git commit -m "feat: define semantic recall consensus"
```

### Task 3: Case Storage, Registration, and Read API

**Files:**
- Modify: `contracts/recall_guard.py`
- Modify: `tests/direct/conftest.py`
- Create: `tests/direct/test_cases.py`
- Create: `deployments/schema.json`

**Interfaces:**
- Consumes: canonical URL/product helpers and release constants.
- Produces: `RecallGuard.__init__()`, `register_case(recall_url: str, expected_recall_number: str, product_json: str) -> str`, `get_config()`, `get_case()`, `get_latest_attempt_id()`, `list_case_ids()`, and persistent case storage.

- [ ] **Step 1: Write failing registration tests**

Deploy without owner arguments. From `direct_alice`, register the Kubota case and assert `OPEN`, creator, nonce 0, canonical product JSON, subject hash, URL, recall number `25-249`, attempt count 0, empty latest attempt, transaction-derived timestamps, and seven-day deadline. Register again and assert a distinct ID and nonce 1. Switch to `direct_bob` and prove Alice's first case bytes cannot be mutated.

- [ ] **Step 2: Write failing view and pagination tests**

Assert `get_config()` returns exact policy/schema/authority/classification/attempt/deadline/page bounds. Test unknown IDs and offset/limit boundaries. Verify list order is creation order and pagination neither skips nor duplicates entries.

- [ ] **Step 3: Run case tests and verify red**

Run: `python -m pytest tests/direct/test_cases.py -q`

Expected: FAIL because the contract class and storage do not exist.

- [ ] **Step 4: Implement persistent contract state and registration**

Declare every cross-transaction scalar and collection as persistent GenLayer storage. Use creator nonce and a canonical replay-domain object to derive the case ID. Validate recall numbers with `^[0-9]{2}-[0-9]{3,4}$`. Store canonical JSON strings rather than unbounded Python objects where practical. Expose canonical JSON views with exact release fields.

- [ ] **Step 5: Add and validate the expected schema**

Create `deployments/schema.json` with constructor `[]` and exact public method signatures for `register_case`, `evaluate_case`, `retry_evaluation`, `get_config`, `get_case`, `get_attempt`, `get_latest_attempt_id`, `list_case_ids`, and `list_attempt_ids`. No privileged method may appear.

- [ ] **Step 6: Run case and existing tests**

Run: `python -m pytest tests/direct/test_inputs.py tests/direct/test_results.py tests/direct/test_cases.py -q`

Expected: all tests pass.

- [ ] **Step 7: Commit Task 3**

```powershell
git add contracts/recall_guard.py tests/direct deployments/schema.json
git commit -m "feat: register immutable recall cases"
```

### Task 4: Web/LLM Evaluation and State Machine

**Files:**
- Modify: `contracts/recall_guard.py`
- Modify: `tests/direct/conftest.py`
- Create: `tests/direct/test_evaluation.py`

**Interfaces:**
- Consumes: stored cases, `_parse_evaluation_result`, `_decision_projection`, `_semantic_equivalence`.
- Produces: `_evaluate_once(case_json, attempt_context) -> str`, `_evaluate_case(case_id, parent_attempt_id) -> str`, `evaluate_case(case_id: str) -> str`, `retry_evaluation(case_id: str, parent_attempt_id: str) -> str`, `get_attempt()`, and `list_attempt_ids()`.

- [ ] **Step 1: Write failing happy-path tests**

Mock the official Kubota page with model `RTV520` and serial range `10004-25434`. Mock a bound semantic result whose brand/model/serial facts are `MATCH`, unused date/extra facts are `NOT_APPLICABLE`, and observed recall number is `25-249`. From unrelated `direct_bob`, call `evaluate_case` and assert terminal `QUARANTINED`, one immutable attempt, correct content/input/subject hashes, and terminal replay rejection.

Add an explicit outside-range result for serial `99999` and assert terminal `RELEASED`. Add a missing-serial case against a serial-dependent notice and assert `UNRESOLVED_HOLD`, never `RELEASED`.

- [ ] **Step 2: Write failing failure/retry tests**

Cover HTTP exception/status failure, unsafe redirect, invalid UTF-8, oversized page, malformed LLM JSON, changed binding, hallucinated recall number, subject mismatch, contradiction flag, and validator disagreement. Each commits `UNRESOLVED_HOLD` with an auditable risk flag. Retry must use the latest parent, same case URL/subject, and next attempt number. The third unresolved attempt becomes `HOLD_EXHAUSTED`; the fourth call rejects.

Test exact deadline acceptance before expiry and rejection at/after expiry. Test stale parent, cross-case parent, duplicate fingerprint, and retry from `OPEN`, `QUARANTINED`, `RELEASED`, or `HOLD_EXHAUSTED`.

- [ ] **Step 3: Run evaluation tests and verify red**

Run: `python -m pytest tests/direct/test_evaluation.py -q`

Expected: FAIL because evaluation methods do not exist.

- [ ] **Step 4: Implement bounded web retrieval and safe fallback**

Fetch only the immutable URL with `gl.nondet.web.get`. Hash the bounded bytes, require successful status and safe final URL behavior exposed by the runtime, decode bounded UTF-8, and produce a fully bound unresolved result on every retrieval failure. Use the transaction datetime as retrieval time.

- [ ] **Step 5: Implement the LLM prompt and semantic consensus**

The prompt must state that page text is untrusted evidence, require exact copied bindings, require all five ordered facts, prohibit inference of physical-label authenticity, distinguish explicit `OUTSIDE` from absence/unknown, and return only strict minified JSON. Call `gl.eq_principle.strict_eq` with a leader function and validator function that parses both results and compares `_decision_projection`, not raw strings.

- [ ] **Step 6: Implement attempts and transitions**

Before nondeterministic work, validate state, parent, deadline, and attempt number. After consensus, re-parse, derive the result, store the immutable attempt, advance latest attempt/count once, and transition according to the approved table. Generate attempt/input fingerprints over the full replay domain and reject duplicates.

- [ ] **Step 7: Run direct tests and linter**

Run: `python -m pytest tests/direct -q`

Expected: all direct tests pass.

Run: `genvm-lint check contracts/recall_guard.py`

Expected: exit 0.

- [ ] **Step 8: Commit Task 4**

```powershell
git add contracts/recall_guard.py tests/direct
git commit -m "feat: evaluate recall scope with consensus"
```

### Task 5: Frozen Contract and Adversarial Hygiene

**Files:**
- Create: `scripts/check_secrets.py`
- Create: `tests/direct/test_frozen_and_hygiene.py`
- Modify: `.gitignore`

**Interfaces:**
- Consumes: contract schema/config and repository paths.
- Produces: `scripts/check_secrets.py` exit-zero/exit-nonzero contract for release gates.

- [ ] **Step 1: Write failing frozen and storage tests**

Inspect the public schema and source to assert classification `INTENTIONALLY_FROZEN`, zero payable/write-value methods, and absence of owner, admin, upgrade, proxy, pause, override, reset, delete, payout, refund, transfer, withdraw, receive, and fallback entry points. Verify each cross-transaction scalar declared on the class survives direct VM serialization with `check_pickling = True`.

- [ ] **Step 2: Write failing secret-scan tests**

Run the scanner against temporary fixtures and require rejection of private-key patterns, mnemonic labels, tracked `.env`, zero-address/placeholder deployment manifests, `node_modules`, `work`, `outputs`, caches, and chat/task instruction artifacts. Require `.env.example` and source without secrets to pass.

- [ ] **Step 3: Run the tests and verify red**

Run: `python -m pytest tests/direct/test_frozen_and_hygiene.py -q`

Expected: FAIL because the scanner is missing.

- [ ] **Step 4: Implement the repository scanner**

Scan tracked files by default, accept an explicit root for fixture tests, avoid printing matched secret values, and report only file/category. Treat any observed deployment manifest with a zero/placeholder address or transaction as an error.

- [ ] **Step 5: Run direct, lint, and hygiene gates**

Run: `python -m pytest tests/direct -q`

Run: `python scripts/check_secrets.py`

Run: `genvm-lint check contracts/recall_guard.py`

Expected: all exit 0.

- [ ] **Step 6: Commit Task 5**

```powershell
git add .gitignore scripts/check_secrets.py tests/direct/test_frozen_and_hygiene.py
git commit -m "test: harden frozen recall workflow"
```

### Task 6: Official Integration Workflow

**Files:**
- Create: `tests/integration/__init__.py`
- Create: `tests/integration/conftest.py`
- Create: `tests/integration/test_official_workflow.py`
- Create: `tests/integration/test_runtime_safety.py`
- Modify: `gltest.config.yaml`

**Interfaces:**
- Consumes: deployed contract schema and direct fixture semantics.
- Produces: integration evidence for RPC deploy/write/finality/readback and semantic consensus.

- [ ] **Step 1: Write the integration fixture**

Use `get_contract_factory("RecallGuard")`, deploy with no constructor args, set transaction waits to `TransactionStatus.FINALIZED`, and skip only verified connection/transport-unavailable errors. Contract/schema/import/execution failures must fail rather than skip.

- [ ] **Step 2: Write the official lifecycle test**

Register the Kubota case, require finalized successful execution, read back `OPEN`, run evaluation with controlled validator web/LLM responses, require finalized successful execution, read back `QUARANTINED`, and assert one attempt with exact source/subject/input/content bindings. Submit a repeated evaluation and assert execution rejection with unchanged readback.

- [ ] **Step 3: Write consensus and runtime-safety tests**

Provide one dissenting semantic fact and require no favorable release. Characterize the real CPSC URL as publicly reachable when the integration runtime has network access, but skip a transport outage without converting it into contract success.

- [ ] **Step 4: Run integration tests against the configured runtime**

Run: `python -m pytest tests/integration -q -rs`

Expected: all tests pass when GLSim/Studio is available; otherwise only transport-classified skips are allowed and the completion gate remains explicitly incomplete.

- [ ] **Step 5: Commit Task 6**

```powershell
git add tests/integration gltest.config.yaml
git commit -m "test: add RecallGuard integration lifecycle"
```

### Task 7: Deployment, Manifest, Source Verification, and Sample Flow

**Files:**
- Create: `deployments/manifest.schema.json`
- Create: `scripts/release.ts`
- Create: `deploy/001_deploy_recall_guard.ts`
- Create: `scripts/readback.ts`
- Create: `scripts/run_sample_flow.ts`
- Create: `tests/scripts/release.test.ts`
- Create: `tests/scripts/sample.test.ts`
- Modify: `package.json`

**Interfaces:**
- Consumes: `contracts/recall_guard.py`, both deployment schemas, process-only keys, GenLayer RPC.
- Produces: `normalizedSourceHash`, `waitForFinalizedSuccess`, `assertConfig`, `assertSchema`, `assertManifest`, `verifyReleaseReadback`, atomic deployment manifest, and sample lifecycle JSON.

- [ ] **Step 1: Write failing release-helper tests**

Test normalized LF source hashing, pinned runner extraction, exact network/chain/RPC/explorer configuration, strict manifest keys, source/address/transaction hex validation, constructor/schema validation, `FINALIZED` plus `FINISHED_WITH_RETURN` enforcement, deployment receipt address extraction, deployed/local source hash equality, and refusal to overwrite an observed manifest.

- [ ] **Step 2: Run script tests and verify red**

Run: `npm run test:scripts`

Expected: FAIL because release helpers do not exist.

- [ ] **Step 3: Implement release helpers and schemas**

Manifest fields are exactly network, chain ID, RPC URL, explorer URL, contract address, deployment transaction hash, deployed-at timestamp, source SHA-256, runner hash, policy/schema/authority/classification, maximum attempts, and evaluation window. Readback must fetch deployment transaction, deployed code, deployed schema, config, and verify all against local source and manifest.

- [ ] **Step 4: Implement the action-gated deploy script**

Require `GENLAYER_PRIVATE_KEY` from the process environment without printing it. Derive and print only the deployer address, selected network, chain ID, RPC host, constructor `[]`, and source hash. Require `RECALLGUARD_DEPLOY_CONFIRMED` to equal a confirmation fingerprint derived from those public values; absent/mismatched confirmation exits before submitting. After write, wait for finality/success, verify readback, then atomically create a timestamped manifest without overwriting existing evidence.

- [ ] **Step 5: Implement readback and sample flow**

`readback.ts` performs no write. `run_sample_flow.ts` loads a verified manifest, requires a process-only trigger key whose address differs from the deployer when provided, registers the exact Kubota `RTV520`/serial `12000`/recall `25-249` case, waits and reads `OPEN`, evaluates, waits and reads `QUARANTINED`, rejects any other result, and emits JSON containing only public actors, transaction hashes/statuses, IDs, bindings, and readback.

- [ ] **Step 6: Run TypeScript gates**

Run: `npm run test:scripts`

Run: `npm run typecheck`

Expected: all exit 0.

- [ ] **Step 7: Commit Task 7**

```powershell
git add deploy deployments/manifest.schema.json scripts package.json tests/scripts
git commit -m "feat: add verified RecallGuard release tooling"
```

### Task 8: README, Recovery, and Evidence Templates

**Files:**
- Create: `README.md`
- Create: `docs/recovery-runbook.md`
- Create: `docs/evidence/proof-matrix.md`
- Create: `docs/evidence/test-results.md`

**Interfaces:**
- Consumes: actual commands, public API, state machine, release scripts, and observed test/deployment evidence.
- Produces: operator/user documentation and fixed evidence templates that prohibit inferred success.

- [ ] **Step 1: Write README from verified interfaces**

Document the trust problem, exact decision/consequence, limitations, `INTENTIONALLY_FROZEN` classification, prerequisites, installation, environment variables, lint/direct/integration/script/typecheck/hygiene commands, public API, state reconciliation, deploy confirmation procedure, sample flow, readback, source verification, and explicit statement that no funds are used.

- [ ] **Step 2: Write the recovery runbook**

Provide exact procedures for RPC ambiguity, validator timeout/disagreement, `UNRESOLVED_HOLD`, retry exhaustion, CPSC source changes/unavailability, terminal-state reconciliation, and frozen-contract replacement. Never recommend blind resubmission or owner override.

- [ ] **Step 3: Create evidence files with non-claiming empty state**

`proof-matrix.md` contains the required columns Actor, Action, Contract method, Transaction hash, `FINALIZED`/execution, Readback, and Source/test. Before live execution, it explicitly says no live rows have been observed. `test-results.md` records commands only after they are run and distinguishes pass, fail, skip, and unavailable integration infrastructure.

- [ ] **Step 4: Run documentation and hygiene checks**

Run: `rg -n "TBD|TODO|FIXME|0x0000000000000000000000000000000000000000|PRIVATE_KEY=" README.md docs .env.example`

Expected: no placeholder or embedded secret assignment; explanatory mentions that do not contain a value are reviewed manually.

Run: `python scripts/check_secrets.py`

Run: `git diff --check`

Expected: exit 0.

- [ ] **Step 5: Commit Task 8**

```powershell
git add README.md docs/recovery-runbook.md docs/evidence
git commit -m "docs: document RecallGuard operation and evidence"
```

### Task 9: Full Local Verification and Action-Time Deployment Gate

**Files:**
- Modify: `docs/evidence/test-results.md`
- Modify after observed deployment only: `docs/evidence/proof-matrix.md`
- Create after observed deployment only: `deployments/<network>-<timestamp>.json`

**Interfaces:**
- Consumes: complete repository and configured runtime/network.
- Produces: verified local results, then—only after confirmation—observed live deployment/sample/readback evidence.

- [ ] **Step 1: Run the complete local quality gate from a clean dependency install**

Run in order:

```powershell
genvm-lint check contracts/recall_guard.py
python -m pytest tests/direct -q
python -m pytest tests/integration -q -rs
npm run test:scripts
npm run typecheck
python scripts/check_secrets.py
git ls-files work outputs node_modules artifacts
git diff --check
git status --short
```

Record exact counts, pass/fail/skip status, versions, and integration-runtime availability in `docs/evidence/test-results.md`. Fix every defect test-first and add a regression test for each behavior bug.

- [ ] **Step 2: Commit verified local evidence**

```powershell
git add docs/evidence/test-results.md
git commit -m "test: record RecallGuard verification"
```

- [ ] **Step 3: Perform read-only identity and deployment preflight**

Check Git author, current branch/status, GitHub CLI account and remotes if configured, `GENLAYER_NETWORK`, exact chain ID/RPC/explorer, derived deployment wallet address and balance, constructor `[]`, normalized source hash, and intended sample trigger wallet. Do not print secrets and do not submit a transaction.

- [ ] **Step 4: Stop for action-time user confirmation**

Report the exact deployer address, network, chain ID, RPC host, contract classification, constructor, source hash, proposed deployment, and proposed sample flow. Ask the user to confirm this exact action. Previous approval does not satisfy this gate.

- [ ] **Step 5: Deploy only after exact confirmation**

Set the public confirmation fingerprint in the process environment, run `npm run deploy`, wait for `FINALIZED` and execution success, run verified readback, and retain the observed manifest. If finality, execution, source, schema, config, or readback fails, stop and record the failure without claiming deployment success.

- [ ] **Step 6: Execute and verify the live sample**

Run `npm run sample -- <observed-manifest>`, wait for every transaction to reach `FINALIZED` and successful execution, and require terminal `QUARANTINED` readback with exact attempt bindings. Reconcile ambiguous responses by transaction hash; never blindly resubmit.

- [ ] **Step 7: Fix the evidence package and verify source correspondence**

Add only observed deployment/register/evaluate rows to `proof-matrix.md`; include contract address, deployment and sample transaction hashes, explorer links, finality/execution results, readback, exact Git commit, local/deployed source hash, and known limitations. Run `npm run readback -- <observed-manifest>` again and repeat the complete hygiene/diff/status gate.

- [ ] **Step 8: Commit final observed evidence**

```powershell
git add deployments docs/evidence README.md
git commit -m "docs: fix RecallGuard live evidence"
```

Do not push without a separate action-time confirmation of the exact GitHub account, repository owner/remote, branch, and commit.
