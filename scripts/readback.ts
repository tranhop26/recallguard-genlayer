import { createClient } from "genlayer-js";
import { testnetBradbury } from "genlayer-js/chains";
import { DEFAULT_MANIFEST_PATH, readManifest, verifyReleaseReadback } from "./release.js";

const manifest = await readManifest(process.argv[2] ?? DEFAULT_MANIFEST_PATH);
const client = createClient({ chain: testnetBradbury, endpoint: process.env.GENLAYER_RPC_URL ?? manifest.rpcUrl });
console.log(JSON.stringify(await verifyReleaseReadback(client, manifest), null, 2));

