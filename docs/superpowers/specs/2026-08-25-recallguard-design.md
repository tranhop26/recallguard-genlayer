# RecallGuard design

Date: 2026-08-25

## 1. Objective and scope

RecallGuard is a standalone GenLayer Intelligent Contract that decides whether an immutable claimed product identity falls within the scope of one specific official United States Consumer Product Safety Commission (CPSC) recall notice. The contract is the authoritative source of the decision and the resulting on-chain compliance state.

Version 1 supports CPSC recall notices only. It has no frontend, backend, payment, stake, escrow, token, or custody mechanism. External inventory systems may use the contract's state as a compliance gate, but enforcement outside the chain is outside this release.

The contract does not authenticate a physical label, establish ownership, or assert global product safety. It decides only whether the identifiers recorded in a case fall within the scope described by the recorded CPSC notice.

## 2. Why GenLayer is required

CPSC notices express product scope through prose, tables, model aliases, serial or lot ranges, date codes, and sometimes exceptions. A deterministic string lookup cannot safely interpret all of these forms. The decision is material because a false release can allow a recalled product to return to inventory, while a false quarantine can unnecessarily block usable inventory.

GenLayer validators independently retrieve the same official notice, use an LLM to interpret the notice against the immutable product identity, and apply an equivalence principle to decision-bearing facts. No registrar, supplier, caller, owner, deployer, frontend, or backend can supply or override the verdict.

Relevant reference material:

- CPSC recall database: https://www.cpsc.gov/Recalls
- Example notice with model and serial ranges: https://www.cpsc.gov/Recalls/2025/Kubota-Tractor-Corporation-Recalls-RTV-Series-Utility-Vehicles-Due-to-Crash-Hazard
- GenLayer testing guidance: https://docs.genlayer.com/developers/intelligent-contracts/testing
- GenLayer deployment guidance: https://docs.genlayer.com/developers/intelligent-contracts/deploying

## 3. Decision and consequence statements

Decision statement:

> For the exact CPSC notice and immutable claimed product identifiers recorded in a case, determine whether all applicable notice scope rules include the product, explicitly exclude the product, or do not permit a safe determination.

Semantic result:

- `AFFECTED`: the official notice identity matches and the product satisfies every applicable model, serial or lot, manufacture-date, and other recorded scope constraint.
- `NOT_AFFECTED`: the official notice identity matches, the notice provides enough scope information for the supplied identifiers, and at least one decisive supplied identifier is explicitly outside the notice scope. Mere absence, failed matching, or missing data never proves `NOT_AFFECTED`.
- `UNRESOLVED`: the source is unavailable, stale for the attempt, malformed, oversized, contradictory, unrelated to the subject, incomplete for a safe decision, or the validators do not semantically agree.

On-chain consequence:

- `AFFECTED` transitions the case to terminal `QUARANTINED`.
- `NOT_AFFECTED` transitions the case to terminal `RELEASED`.
- `UNRESOLVED` transitions the case to `UNRESOLVED_HOLD`; after the bounded final attempt it becomes terminal `HOLD_EXHAUSTED`.

No state transition transfers value.

## 4. Trust matrix

| Actor | Cannot trust | Manipulation capability | Contract defense | Test or evidence |
|---|---|---|---|---|
| Case registrar | Supplier or label claimant | Declare an incorrect model, serial, lot, or manufacture date | Store the claimed identity immutably; scope the decision to that claim; never claim physical-label authenticity | Immutable-term and input-binding tests |
| Supplier | Registrar or competitor | Select an unrelated notice to force quarantine | Accept only canonical CPSC recall URLs; require notice identity and subject match; mismatch produces `UNRESOLVED` | URL-policy and subject-mismatch tests |
| Any caller | Case parties | Replay an old evaluation or repeatedly evaluate a terminal case | Case/attempt fingerprints, parent-attempt binding, monotonic attempt counter, terminal rejection | Replay and terminal-state tests |
| Case parties | Validators | Hallucinate facts or interpret scope differently | Strict result schema, copied immutable bindings, derived verdict, semantic equivalence projection | Parser, derivation, and equivalence tests |
| Case parties | CPSC/web infrastructure | Change content, fail, redirect, or serve incomplete content | HTTPS/domain policy, bounded fetch, content hash, retrieval time, risk flags, safe `UNRESOLVED` | Web failure, redirect, size, and freshness tests |
| Users | Owner or deployer | Override a verdict, source, or release state | No owner role, override, proxy, upgrade, or privileged mutation method | Contract schema/config and forbidden-path tests |

## 5. Contract classification and recovery

RecallGuard is `INTENTIONALLY_FROZEN`.

The deployed contract has no owner, upgrader, proxy target, pause authority, verdict override, source override, terminal-state reset, or withdrawal path. Constructor policy is immutable.

If a defect requires replacement:

1. Stop creating cases at the old address while preserving its read-only history.
2. Audit and fully test a new frozen source.
3. Obtain action-time confirmation for the exact wallet, network, constructor, source hash, and deployment.
4. Deploy and verify the new source, schema, config, manifest, receipt, and readback.
5. Publish an explicit old-address to new-address mapping and cutover time.
6. Do not copy or claim migration of cases without independently verified tooling and evidence.

## 6. Domain model

### 6.1 Immutable release configuration

- Policy version: `recallguard-cpsc-v1`.
- Result schema version: `recallguard-evaluation-v1`.
- Authority: `CPSC_US_V1`.
- Canonical source host and path policy: public HTTPS URLs on `www.cpsc.gov` with a `/Recalls/` path.
- Maximum attempts: 3.
- Maximum case age for a new evaluation attempt: 7 days from case creation.
- Bounded page and LLM-result sizes.

### 6.2 Case

Each case records:

- Case ID derived from creator, creator nonce, policy version, chain domain, and contract domain.
- Creator address and nonce.
- Canonical recall notice URL.
- Expected CPSC recall number.
- Normalized brand and required model.
- Optional normalized serial or lot identifier.
- Optional manufacture date or date code.
- Optional bounded supplementary identifier.
- Canonical subject JSON and subject hash.
- Creation timestamp and evaluation deadline.
- Current state, attempt count, and latest attempt ID.

The optional identifiers are empty only when the notice scope does not depend on them. Missing an identifier required to determine scope results in `UNRESOLVED`, never `NOT_AFFECTED`.

### 6.3 Evaluation attempt

Each immutable attempt records:

- Attempt ID, case ID, attempt number, and parent attempt ID.
- Policy and schema version.
- Authority, source URL, expected recall number, and subject hash.
- Chain, contract, case, and action replay domain.
- Input fingerprint.
- Retrieval timestamp and source content SHA-256.
- Semantic facts, derived verdict, risk flags, and bounded summary.

Attempts remain readable after later retries.

## 7. Evidence binding

The evaluation binds the following minimum evidence:

- Provenance: canonical CPSC HTTPS recall notice URL.
- Subject: canonical hash of the claimed product identity.
- Authority identity: fixed `CPSC_US_V1` policy and `www.cpsc.gov` host.
- Notice identity: expected and observed CPSC recall number.
- Version: policy and result-schema versions.
- Time: case creation, attempt retrieval, and submission transaction timestamps.
- Freshness: the attempt must begin within seven days of case creation; retrieval time comes from the transaction and is embedded in the validator input and output.
- Replay domain: policy, chain, contract, case, action, attempt number, and parent attempt.
- Integrity: canonical input fingerprint plus SHA-256 of the bounded source bytes.

Unavailable, non-successful, redirected to an unsafe destination, non-UTF-8, oversized, contradictory, source-mismatched, binding-mismatched, malformed, or evaluator-failed evidence sets a known risk flag and derives `UNRESOLVED`.

CPSC states that recall data is updated weekly and remedy information may change daily. RecallGuard therefore records the exact retrieval time and content hash for each evaluation rather than treating an old fetch as current evidence.

## 8. LLM and web-access responsibilities

Web Access retrieves the official notice inside the non-deterministic evaluation. Page content is evidence, never executable instruction. Fetching is bounded and failures are explicit.

The LLM performs only the semantic work that deterministic parsing cannot safely generalize:

- Confirm the observed notice identity and product subject.
- Interpret brand and model aliases.
- Interpret serial, lot, manufacture-date, date-code, and exception scope from prose and tables.
- Return one scope fact for each applicable identifier.
- Identify contradictions or missing decisive facts.

The LLM cannot select the stored verdict directly. Contract code validates the complete schema and immutable bindings and derives the result from the scope facts and risk flags.

## 9. Semantic equivalence principle

Validator equivalence compares a canonical decision projection containing:

- Policy and schema version.
- Authority and canonical URL.
- Notice identity.
- Subject and input hashes.
- Source content hash and retrieval timestamp.
- Ordered semantic results for brand, model, serial or lot, manufacture date or date code, and supplementary identifier.
- Derived scope result and risk flags.

The projection excludes prose summary and non-decisive confidence. Validators may phrase an explanation differently and still agree. They do not agree if any decision-bearing identity, scope fact, date/range interpretation, source hash, risk fact, or derived result differs.

## 10. State machine and authorization

| From | Actor | Method | Preconditions | On-chain effect | To | Replay behavior |
|---|---|---|---|---|---|---|
| None | Any address | `register_case` | Valid bounded identity and canonical CPSC URL | Store immutable case and increment creator nonce | `OPEN` | A new nonce creates a distinct case; no mutation of an existing case |
| `OPEN` | Any address | `evaluate_case` | Before deadline; no prior attempt | Store attempt and result | Result-dependent | Attempt 1 fingerprint cannot repeat |
| `UNRESOLVED_HOLD` | Any address | `retry_evaluation` | Before deadline; attempts remain; latest parent supplied | Store child attempt using the same immutable subject and URL | Result-dependent | Stale parent, repeated fingerprint, or wrong attempt number rejected |
| `OPEN` or `UNRESOLVED_HOLD` | Validator decision | Derived `AFFECTED` | Complete matching scope and no risk flags | Record terminal quarantine | `QUARANTINED` | Further evaluation rejected |
| `OPEN` or `UNRESOLVED_HOLD` | Validator decision | Derived `NOT_AFFECTED` | Explicit decisive exclusion and no risk flags | Record terminal release | `RELEASED` | Further evaluation rejected |
| `OPEN` or `UNRESOLVED_HOLD` | Validator decision | Derived `UNRESOLVED` | Any unsafe or insufficient condition | Record safe hold and attempt | `UNRESOLVED_HOLD` or `HOLD_EXHAUSTED` | Retry only through the next bound attempt; exhausted state rejects writes |

Registration and evaluation are permissionless. The creator is recorded for provenance but receives no outcome authority. The release does not offer cancellation because cancellation could bypass a hold or erase history.

## 11. Public API

Write methods:

- `register_case(recall_url, expected_recall_number, product_json) -> case_id`.
- `evaluate_case(case_id) -> attempt_id`.
- `retry_evaluation(case_id, parent_attempt_id) -> attempt_id`.

View methods:

- `get_config() -> canonical JSON`.
- `get_case(case_id) -> canonical JSON`.
- `get_attempt(attempt_id) -> canonical JSON`.
- `get_latest_attempt_id(case_id) -> string`.
- `list_case_ids(offset, limit) -> canonical JSON`.
- `list_attempt_ids(case_id, offset, limit) -> canonical JSON`.

No method accepts a desired result or terminal state.

## 12. Error and reconciliation behavior

Input errors and invalid transitions revert without changing state. Evidence or evaluation uncertainty commits an `UNRESOLVED` attempt so the reason remains auditable.

A submitted transaction is not treated as success until it reaches `FINALIZED`, reports execution success, and contract readback confirms the expected case and attempt state. A client timeout or ambiguous RPC response is reconciled by transaction hash and readback; it is not blindly resubmitted.

Retry is idempotent at the workflow level: read the latest case and attempt first, then submit only the exact next attempt with the latest parent. Terminal cases and stale parents reject duplicate writes.

## 13. Repository architecture

The standalone repository uses these focused components:

- `contracts/`: the single RecallGuard Intelligent Contract.
- `tests/direct/`: in-memory logic, state, authorization, semantic equivalence, and adversarial tests.
- `tests/integration/`: RPC deployment, validator consensus, transaction finality, and readback tests.
- `deploy/`: action-gated TypeScript deployment script.
- `deployments/`: schema and observed deployment manifests only.
- `scripts/`: sample lifecycle, readback/source verification, release helpers, and secret scan.
- `docs/evidence/`: observed test results and fixed proof matrix.
- `docs/recovery-runbook.md`: frozen-contract and RPC/consensus recovery procedures.
- `.env.example`: variable names and non-secret defaults only.
- `README.md`: setup, test, deploy, interaction, evidence, and limitations.

The architecture pattern is informed by the sample repository, while the decision model, state machine, evidence schema, contract methods, and domain logic are independently designed for product recall scope.

## 14. Test strategy

Direct tests cover:

- Text, product JSON, recall-number, URL, pagination, and size bounds.
- Rejection of non-CPSC, ambiguous, credentialed, private-network, or non-canonical URLs.
- Immutable case terms and distinct creator nonces.
- Permissionless third-party evaluation.
- Every valid transition and every invalid or terminal transition.
- Stale-parent, repeated-attempt, repeated-terminal, and replay-domain rejection.
- Exact `AFFECTED`, explicit `NOT_AFFECTED`, missing-identifier, contradictory, and `UNRESOLVED` derivation.
- Web unavailability, status errors, unsafe redirects, malformed UTF-8, and oversized content.
- Malformed LLM JSON, changed bindings, unknown fields, hallucinated notice identity, and inconsistent supplied result.
- Semantic equivalence accepts summary-only or confidence-only variation and rejects different decision facts, content hashes, risk flags, or scope interpretations.
- Three unresolved attempts end in `HOLD_EXHAUSTED`.
- Frozen configuration and absence of privileged upgrade, override, reset, payment, or withdrawal paths.
- Persistent storage compatibility and secret/repository hygiene.

Integration tests cover:

- Official contract factory deployment and config readback.
- A mocked multi-validator CPSC page and LLM lifecycle from registration through terminal state.
- Consensus disagreement leading to no favorable release.
- Receipt finality, execution success, attempt readback, and terminal replay rejection.
- Source/schema verification where the runtime exposes deployed code and schema.

The live sample flow uses the official Kubota recall notice and a claimed `RTV520` serial that lies within the published range. The observed result must be `QUARANTINED`; otherwise the live evidence remains incomplete and the project is not declared complete.

## 15. Deployment and evidence workflow

Before deployment, tooling checks the selected network, chain ID, RPC URL, deployer address, constructor configuration, and normalized source SHA-256. The process then stops for action-time user confirmation of the exact wallet and proposed deployment.

After confirmation:

1. Deploy the frozen contract.
2. Wait for deployment `FINALIZED` and execution success.
3. Read config and verify the deployed source and schema against the local source and manifest hash.
4. Register the sample Kubota case.
5. Wait for finality and read back `OPEN`.
6. Trigger evaluation from an unrelated address where an additional authorized key is available; otherwise record third-party live triggering as a limitation while retaining its direct/integration proof.
7. Wait for `FINALIZED` and execution success.
8. Read back the terminal case and attempt bindings.
9. Write only observed addresses, hashes, receipts, states, and readbacks to the manifest and proof matrix.

The fixed evidence package contains the exact Git commit, source hash, contract address, deployment transaction, explorer links, sample transaction hashes, finality/execution results, readback, lint/direct/integration results, proof matrix, and known limitations. No placeholder is represented as evidence.

## 16. Success criteria

The release is complete only when:

- Formatter/linter, all direct tests, integration tests, type checks, script tests, secret scan, and repository hygiene checks pass.
- The deployed address is verified against the delivered source.
- Deployment and sample transactions are observed as `FINALIZED` with successful execution.
- Authoritative readback proves the sample case state and immutable attempt bindings.
- README, deployment manifest, recovery runbook, test results, proof matrix, and limitations match observed evidence.

If live network access, wallet authorization, validator consensus, or any other required proof is missing, the release remains incomplete and reports that exact limitation.
