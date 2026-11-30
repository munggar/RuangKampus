import { createHash } from "node:crypto";
import { readFile } from "node:fs/promises";
import path from "node:path";

// Keep the approved logo variants and app icons versioned with the frontend.
// This avoids pulling an older brand archive during production builds.
const requiredHashes = new Map([
  ["public/brand/logo-primary.png", "a5d5a2790d2da53a0ac4e09fc9a6a0d796b43801f787ece32654ea285caaa68a"],
  ["public/brand/logo-primary-white-bg.png", "c0183d447e1f38ae815f2c8c0136dd708ab9d577db4fef027c3efe58298ae522"],
  ["public/brand/logo-primary-dark.png", "6c462c3648f909077c99632c60061b3f46b1beb3725ed03bd93a647b68ba632f"],
  ["public/brand/favicon/favicon.ico", "2786bb3130485ea1361f4d01d3480920540704dc5d40ad9ba82d4d31aac766cb"],
  ["public/brand/favicon/apple-touch-icon.png", "269ee4c7e6695dcab913ba430b90afc4c4a1ab37f0ae5871602709221f58c1ea"],
  ["public/brand/favicon/favicon-128x128.png", "ab94d9711c34d9625e79cee9afc4d88d966c917c151284d4e30385d22bc625d8"],
  ["public/brand/favicon/favicon-180x180.png", "084d067fd29c3da1b37b4ce03f9c3a324b1afc7835a1e821541bf7740bd0a72f"],
  ["public/brand/favicon/favicon-192x192.png", "5f3f09506b847a3f59831dc3c056a666a3b56bc9b27a6b1d0f225dc661d5daef"],
  ["public/brand/favicon/favicon-256x256.png", "d7091fcd2954b68eaf14074fedbcc3e95b4a2d30cff4f0829f6280af622fc010"],
  ["public/brand/favicon/favicon-32x32.png", "606b22a2a2598cb67c0ec0efcc7b3d0b4fb401e1a4e2f96f203e67872dc5541d"],
  ["public/brand/favicon/favicon-16x16.png", "c44f48d4b2391919356e5d308261d2c238f663aff4e00e10b05fb6e3adfcdb6b"],
  ["public/brand/favicon/favicon-48x48.png", "e7ba73861e67ae9d19cd751ccedb9b337941ce32465a2b63d92a720aa4b36e78"],
  ["public/brand/favicon/favicon-512x512.png", "164786949667e4c5d5323128d6046d62ce416b71ec8fa0302ce434041e3badee"],
  ["public/brand/favicon/favicon-64x64.png", "c309e13e047ebf8644e27711bd567a7dc61e834bd1d35c5c75265ac897c38bb8"],
  ["public/brand/favicon/site.webmanifest", "89aea36bfa6672353cd32d5b443399357512852c4027e6c1f6361c6952d76ea5"],
]);

for (const [assetPath, expectedHash] of requiredHashes) {
  let bytes;
  try {
    bytes = await readFile(path.resolve(assetPath));
  } catch {
    throw new Error(`Required checked-in brand asset is missing: ${assetPath}`);
  }

  const actualHash = createHash("sha256").update(bytes).digest("hex");
  if (actualHash !== expectedHash) {
    throw new Error(`Brand asset integrity check failed: ${assetPath}`);
  }
}

console.log(`Verified ${requiredHashes.size} checked-in RuangKampus brand assets.`);

