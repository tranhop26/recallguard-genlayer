import assert from "node:assert/strict";
import test from "node:test";

import {
  assertConfig,
  assertManifest,
  confirmationFingerprint,
  extractContractAddress,
  normalizedSourceHash,
} from "../../scripts/release.js";


test("source hashing normalizes line endings only", () => {
  assert.equal(normalizedSourceHash("a\r\nb\r\n"), normalizedSourceHash("a\nb\n"));
  assert.notEqual(normalizedSourceHash("a\nb\n"), normalizedSourceHash("a\nc\n"));
});

test("release config requires the exact frozen policy", () => {
  const valid = {
    authority: "CPSC_US_V1",
    contract_classification: "INTENTIONALLY_FROZEN",
    evaluation_window_seconds: 604800,
    max_attempts: 3,
    max_page_chars: 12000,
    policy_version: "recallguard-cpsc-v1",
    schema_version: "recallguard-evaluation-v1",
  };
  assert.doesNotThrow(() => assertConfig(valid));
  assert.throws(() => assertConfig({ ...valid, max_attempts: 4 }), /max_attempts/);
  assert.throws(() => assertConfig({ ...valid, owner: "0x123" }), /exactly/);
});

test("manifest rejects placeholders and altered release identity", () => {
  const valid = {
    network: "studionet",
    chainId: 61999,
    rpcUrl: "https://studio.genlayer.com/api",
    explorerUrl: "https://explorer-studio.genlayer.com/address/0x1111111111111111111111111111111111111111",
    contractAddress: "0x1111111111111111111111111111111111111111",
    deploymentTransactionHash: "0x" + "2".repeat(64),
    deployedAt: "2026-08-25T00:00:00.000Z",
    sourceSha256: "3".repeat(64),
    runnerHash: "1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6",
    policyVersion: "recallguard-cpsc-v1",
    schemaVersion: "recallguard-evaluation-v1",
    authority: "CPSC_US_V1",
    contractClassification: "INTENTIONALLY_FROZEN",
    maxAttempts: 3,
    evaluationWindowSeconds: 604800,
  };
  assert.doesNotThrow(() => assertManifest(valid));
  assert.throws(
    () => assertManifest({ ...valid, contractAddress: "0x" + "0".repeat(40) }),
    /contractAddress/,
  );
});

test("confirmation fingerprint binds public deployment context", () => {
  const first = confirmationFingerprint({
    deployer: "0x1111111111111111111111111111111111111111",
    sourceSha256: "a".repeat(64),
  });
  const second = confirmationFingerprint({
    deployer: "0x2222222222222222222222222222222222222222",
    sourceSha256: "a".repeat(64),
  });
  assert.match(first, /^[0-9a-f]{64}$/);
  assert.notEqual(first, second);
});

test("deployment address supports finalized Studionet transaction shape", () => {
  assert.equal(
    extractContractAddress({ to_address: "0x1111111111111111111111111111111111111111" }),
    "0x1111111111111111111111111111111111111111",
  );
  assert.throws(() => extractContractAddress({ to_address: null }), /contractAddress/);
});
