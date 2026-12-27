import { readFileSync, readdirSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
function filesUnder(directory: string): string[] {
  return readdirSync(directory, { withFileTypes: true }).flatMap((entry) => {
    const path = resolve(directory, entry.name);
    return entry.isDirectory() ? filesUnder(path) : path.endsWith(".ts") ? [path] : [];
  });
}

describe("extension privacy configuration", () => {
  it("keeps both manifests aligned, with connect-src none and no host permissions", () => {
    const manifestPaths = [resolve(root, "manifest.json"), resolve(root, "public/manifest.json")];
    const manifests = manifestPaths.map((path) => JSON.parse(readFileSync(path, "utf8")) as {
      content_security_policy: { extension_pages: string };
      permissions?: string[];
      host_permissions?: string[];
    });
    const securityConfig = (manifest: typeof manifests[number]) => ({
      content_security_policy: manifest.content_security_policy,
      permissions: manifest.permissions ?? [],
      host_permissions: manifest.host_permissions ?? [],
    });
    expect(securityConfig(manifests[0]!)).toEqual(securityConfig(manifests[1]!));
    for (const manifest of manifests) {
      expect(manifest.content_security_policy.extension_pages).toContain("connect-src 'none'");
      expect(manifest.permissions ?? []).toEqual([]);
      expect(manifest.host_permissions ?? []).toEqual([]);
    }
  });

  it("contains no fetch, XHR, WebSocket, or beacon call in extension TypeScript", () => {
    const source = filesUnder(resolve(root, "src")).map((path) => readFileSync(path, "utf8")).join("\n");
    expect(source).not.toMatch(/\bfetch\s*\(|\bXMLHttpRequest\b|\bWebSocket\b|\bsendBeacon\s*\(/);
  });
});
