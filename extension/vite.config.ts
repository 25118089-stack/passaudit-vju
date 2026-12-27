import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { defineConfig, type Plugin } from "vite";

const extensionDir = dirname(fileURLToPath(import.meta.url));
const repoDir = resolve(extensionDir, "..");
const MAX_BLOOM_BYTES = 20_000_000;

function packageBloom(): Plugin {
  return {
    name: "passaudit-package-local-bloom",
    closeBundle() {
      const candidates = [resolve(repoDir, "data/bloom.bin"), resolve(repoDir, "data/raw/bloom.bin")];
      const source = candidates.find(existsSync);
      const dist = resolve(extensionDir, "dist");
      mkdirSync(dist, { recursive: true });

      if (!source) {
        writeFileSync(resolve(dist, "bloom-data.js"), "globalThis.PassAuditBloomData = '';\n");
        console.warn("[PassAudit] No data/bloom.bin found; built without breached-password filter.");
        return;
      }
      const bytes = readFileSync(source);
      if (bytes.byteLength > MAX_BLOOM_BYTES) {
        throw new Error(`PAFL filter is ${bytes.byteLength} bytes; maximum is ${MAX_BLOOM_BYTES}.`);
      }
      // A local script tag avoids fetch/XHR and works with connect-src 'none'.
      writeFileSync(
        resolve(dist, "bloom-data.js"),
        `globalThis.PassAuditBloomData = '${bytes.toString("base64")}';\n`,
        "utf8",
      );
      console.info(`[PassAudit] Packaged local PAFL filter: ${bytes.byteLength} bytes.`);
    },
  };
}

export default defineConfig({
  publicDir: "public",
  plugins: [packageBloom()],
  build: {
    outDir: "dist",
    emptyOutDir: true,
    sourcemap: false,
    minify: true,
    rollupOptions: {
      input: { popup: resolve(extensionDir, "popup.html") },
      output: { entryFileNames: "assets/[name].js", chunkFileNames: "assets/[name]-[hash].js" },
    },
  },
});
