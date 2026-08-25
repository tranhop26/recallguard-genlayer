import { createAccount, createClient } from "genlayer-js";
import { testnetBradbury } from "genlayer-js/chains";
import type { TransactionHash } from "genlayer-js/types";
import { buildManifest, confirmationFingerprint, extractContractAddress, normalizedSourceHash, readLocalContractSource, requirePrivateKey, verifyReleaseReadback, waitForFinalizedSuccess, writeManifestAtomic, DEFAULT_MANIFEST_PATH, RELEASE_RPC_URL } from "../scripts/release.js";

async function main(): Promise<void> {
  const account = createAccount(requirePrivateKey("GENLAYER_PRIVATE_KEY"));
  const source = await readLocalContractSource();
  const sourceSha256 = normalizedSourceHash(source);
  const fingerprint = confirmationFingerprint({ deployer: account.address, sourceSha256 });
  const publicContext = { deployer: account.address, network: "testnet-bradbury", chainId: 4221, rpcUrl: process.env.GENLAYER_RPC_URL ?? RELEASE_RPC_URL, constructor: [], sourceSha256, confirmationFingerprint: fingerprint };
  if (process.env.RECALLGUARD_DEPLOY_CONFIRMED !== fingerprint) {
    console.log(JSON.stringify(publicContext, null, 2));
    throw new Error("deployment confirmation fingerprint is absent or does not match");
  }
  const client = createClient({ chain: testnetBradbury, endpoint: process.env.GENLAYER_RPC_URL ?? RELEASE_RPC_URL, account });
  const hash = await client.deployContract({ code: source, args: [] });
  const receipt = await waitForFinalizedSuccess(client, hash as TransactionHash);
  const manifest = buildManifest(extractContractAddress(receipt), hash, sourceSha256);
  await verifyReleaseReadback(client, manifest);
  await writeManifestAtomic(process.argv[2] ?? DEFAULT_MANIFEST_PATH, manifest);
  console.log(JSON.stringify(manifest, null, 2));
}

await main();

