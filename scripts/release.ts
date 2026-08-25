import { createHash } from "node:crypto";
import { access, mkdir, readFile, rename, rm, writeFile } from "node:fs/promises";
import { basename, dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { ExecutionResult, TransactionStatus, type Address, type TransactionHash } from "genlayer-js/types";

const __dirname = dirname(fileURLToPath(import.meta.url));
export const REPO_ROOT = resolve(__dirname, "..");
export const CONTRACT_SOURCE_PATH = resolve(REPO_ROOT, "contracts", "recall_guard.py");
export const SCHEMA_PATH = resolve(REPO_ROOT, "deployments", "schema.json");
export const DEFAULT_MANIFEST_PATH = resolve(REPO_ROOT, "deployments", "studionet-v2.json");
export const RELEASE_NETWORK = "studionet";
export const RELEASE_CHAIN_ID = 61999;
export const RELEASE_RPC_URL = "https://studio.genlayer.com/api";
export const RELEASE_EXPLORER = "https://explorer-studio.genlayer.com";
export const RUNNER_HASH = "1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6";

export interface DeploymentManifest {
  network: typeof RELEASE_NETWORK;
  chainId: typeof RELEASE_CHAIN_ID;
  rpcUrl: typeof RELEASE_RPC_URL;
  explorerUrl: string;
  contractAddress: Address;
  deploymentTransactionHash: `0x${string}`;
  deployedAt: string;
  sourceSha256: string;
  runnerHash: typeof RUNNER_HASH;
  policyVersion: "recallguard-cpsc-v2";
  schemaVersion: "recallguard-evaluation-v2";
  authority: "CPSC_US_V1";
  contractClassification: "INTENTIONALLY_FROZEN";
  maxAttempts: 3;
  evaluationWindowSeconds: 604800;
}

function invariant(condition: unknown, message: string): asserts condition {
  if (!condition) throw new Error(message);
}

function exactKeys(value: Record<string, unknown>, keys: string[], label: string): void {
  const actual = Object.keys(value).sort();
  const expected = [...keys].sort();
  invariant(actual.length === expected.length && actual.every((key, i) => key === expected[i]), `${label} must contain exactly release keys`);
}

export function normalizedSourceHash(source: string): string {
  return createHash("sha256").update(source.replace(/\r\n/g, "\n"), "utf8").digest("hex");
}

export function assertConfig(value: unknown): void {
  invariant(typeof value === "object" && value !== null && !Array.isArray(value), "config must be an object");
  const config = value as Record<string, unknown>;
  exactKeys(config, ["authority", "contract_classification", "evaluation_window_seconds", "max_attempts", "max_page_chars", "policy_version", "schema_version"], "config");
  invariant(config.authority === "CPSC_US_V1", "config authority is invalid");
  invariant(config.contract_classification === "INTENTIONALLY_FROZEN", "config classification is invalid");
  invariant(config.evaluation_window_seconds === 604800, "config evaluation_window_seconds is invalid");
  invariant(config.max_attempts === 3, "config max_attempts is invalid");
  invariant(config.max_page_chars === 12000, "config max_page_chars is invalid");
  invariant(config.policy_version === "recallguard-cpsc-v2", "config policy_version is invalid");
  invariant(config.schema_version === "recallguard-evaluation-v2", "config schema_version is invalid");
}

export function assertManifest(value: unknown): asserts value is DeploymentManifest {
  invariant(typeof value === "object" && value !== null && !Array.isArray(value), "manifest must be an object");
  const item = value as Record<string, unknown>;
  exactKeys(item, ["network", "chainId", "rpcUrl", "explorerUrl", "contractAddress", "deploymentTransactionHash", "deployedAt", "sourceSha256", "runnerHash", "policyVersion", "schemaVersion", "authority", "contractClassification", "maxAttempts", "evaluationWindowSeconds"], "manifest");
  invariant(item.network === RELEASE_NETWORK && item.chainId === RELEASE_CHAIN_ID && item.rpcUrl === RELEASE_RPC_URL, "manifest network identity is invalid");
  invariant(/^0x[0-9a-fA-F]{40}$/.test(String(item.contractAddress)) && !/^0x0{40}$/.test(String(item.contractAddress)), "manifest contractAddress is invalid");
  invariant(/^0x[0-9a-fA-F]{64}$/.test(String(item.deploymentTransactionHash)) && !/^0x0{64}$/.test(String(item.deploymentTransactionHash)), "manifest deploymentTransactionHash is invalid");
  invariant(/^[0-9a-f]{64}$/.test(String(item.sourceSha256)), "manifest sourceSha256 is invalid");
  invariant(item.runnerHash === RUNNER_HASH, "manifest runnerHash is invalid");
  invariant(item.explorerUrl === `${RELEASE_EXPLORER}/address/${item.contractAddress}`, "manifest explorerUrl is invalid");
  invariant(!Number.isNaN(Date.parse(String(item.deployedAt))), "manifest deployedAt is invalid");
  assertConfig({ authority: item.authority, contract_classification: item.contractClassification, evaluation_window_seconds: item.evaluationWindowSeconds, max_attempts: item.maxAttempts, max_page_chars: 12000, policy_version: item.policyVersion, schema_version: item.schemaVersion });
}

export function confirmationFingerprint(context: { deployer: string; sourceSha256: string }): string {
  const payload = JSON.stringify({ chainId: RELEASE_CHAIN_ID, constructor: [], deployer: context.deployer.toLowerCase(), network: RELEASE_NETWORK, rpcUrl: RELEASE_RPC_URL, sourceSha256: context.sourceSha256 });
  return createHash("sha256").update(payload).digest("hex");
}

export function requirePrivateKey(name: string): `0x${string}` {
  const value = process.env[name];
  invariant(/^0x[0-9a-fA-F]{64}$/.test(value ?? ""), `${name} must be supplied only in the process environment`);
  return value as `0x${string}`;
}

export async function readLocalContractSource(): Promise<string> { return readFile(CONTRACT_SOURCE_PATH, "utf8"); }

export async function waitForFinalizedSuccess(client: any, hash: TransactionHash): Promise<any> {
  const receipt = await client.waitForTransactionReceipt({ hash, status: TransactionStatus.FINALIZED });
  invariant(receipt.statusName === TransactionStatus.FINALIZED, "transaction did not reach FINALIZED");
  invariant(receipt.txExecutionResultName === ExecutionResult.FINISHED_WITH_RETURN, `transaction execution failed: ${receipt.txExecutionResultName ?? "unknown"}`);
  return receipt;
}

export function extractContractAddress(receipt: any): Address {
  const address = receipt?.txDataDecoded?.contractAddress ?? receipt?.to_address;
  invariant(typeof address === "string" && /^0x[0-9a-fA-F]{40}$/.test(address), "deployment receipt contractAddress is invalid");
  return address as Address;
}

export async function readManifest(path: string): Promise<DeploymentManifest> {
  const value = JSON.parse(await readFile(path, "utf8"));
  assertManifest(value);
  return value;
}

export async function writeManifestAtomic(path: string, manifest: DeploymentManifest): Promise<void> {
  assertManifest(manifest);
  await mkdir(dirname(path), { recursive: true });
  await access(path).then(() => { throw new Error(`refusing to overwrite observed manifest ${path}`); }).catch((error: any) => { if (error?.code !== "ENOENT") throw error; });
  const temporary = resolve(dirname(path), `${basename(path)}.${process.pid}.tmp`);
  await writeFile(temporary, JSON.stringify(manifest, null, 2) + "\n", { flag: "wx" });
  try { await rename(temporary, path); } finally { await rm(temporary, { force: true }).catch(() => undefined); }
}

export function buildManifest(address: Address, transaction: `0x${string}`, sourceSha256: string): DeploymentManifest {
  const manifest: DeploymentManifest = { network: RELEASE_NETWORK, chainId: RELEASE_CHAIN_ID, rpcUrl: RELEASE_RPC_URL, explorerUrl: `${RELEASE_EXPLORER}/address/${address}`, contractAddress: address, deploymentTransactionHash: transaction, deployedAt: new Date().toISOString(), sourceSha256, runnerHash: RUNNER_HASH, policyVersion: "recallguard-cpsc-v2", schemaVersion: "recallguard-evaluation-v2", authority: "CPSC_US_V1", contractClassification: "INTENTIONALLY_FROZEN", maxAttempts: 3, evaluationWindowSeconds: 604800 };
  assertManifest(manifest);
  return manifest;
}

export async function verifyReleaseReadback(client: any, manifest: DeploymentManifest): Promise<any> {
  assertManifest(manifest);
  const [local, deployed, configRaw, schema, transaction, expectedSchema] = await Promise.all([
    readLocalContractSource(), client.getContractCode(manifest.contractAddress), client.readContract({ address: manifest.contractAddress, functionName: "get_config", args: [] }), client.getContractSchema(manifest.contractAddress), client.getTransaction({ hash: manifest.deploymentTransactionHash }), readFile(SCHEMA_PATH, "utf8").then(JSON.parse),
  ]);
  const config = JSON.parse(String(configRaw));
  assertConfig(config);
  invariant(normalizedSourceHash(local) === manifest.sourceSha256, "local source does not match manifest");
  invariant(normalizedSourceHash(deployed) === manifest.sourceSha256, "deployed source does not match manifest");
  invariant(extractContractAddress(transaction).toLowerCase() === manifest.contractAddress.toLowerCase(), "deployment transaction address mismatch");
  invariant(JSON.stringify(schema?.ctor?.params) === JSON.stringify(expectedSchema.ctor.params), "deployed constructor schema mismatch");
  for (const name of Object.keys(expectedSchema.methods)) invariant(name in schema.methods, `deployed schema missing ${name}`);
  return { manifest, config, sourceSha256: normalizedSourceHash(deployed) };
}
