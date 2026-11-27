import * as esbuild from "esbuild";
import { cpSync, mkdirSync, rmSync } from "node:fs";
import { resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = dirname(fileURLToPath(import.meta.url));
const distDir = resolve(__dirname, "dist");

rmSync(distDir, { recursive: true, force: true });
mkdirSync(distDir, { recursive: true });

await esbuild.build({
  entryPoints: {
    "background/service-worker": resolve(__dirname, "background/service-worker.ts"),
    "content/observer": resolve(__dirname, "content/observer.ts"),
    "popup/popup": resolve(__dirname, "popup/popup.ts")
  },
  bundle: true,
  format: "esm",
  target: "chrome120",
  outdir: distDir,
  sourcemap: true
});

cpSync(resolve(__dirname, "manifest.json"), resolve(distDir, "manifest.json"));
cpSync(resolve(__dirname, "popup/popup.html"), resolve(distDir, "popup/popup.html"));
cpSync(resolve(__dirname, "popup/popup.css"), resolve(distDir, "popup/popup.css"));

console.log("[build] Discovery Studio MV3 extension bundled to dist/");
