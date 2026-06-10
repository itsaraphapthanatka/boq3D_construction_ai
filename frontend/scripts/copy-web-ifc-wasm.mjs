// Copies the web-ifc WASM into public/ so it is served at /web-ifc.wasm (dev) and bundled into
// dist/ (build). Runs as predev/prebuild so the in-browser IFC viewer can SetWasmPath("/").
import { copyFileSync, existsSync, mkdirSync } from "node:fs"
import { dirname, join } from "node:path"
import { fileURLToPath } from "node:url"

const root = dirname(dirname(fileURLToPath(import.meta.url)))
const src = join(root, "node_modules", "web-ifc", "web-ifc.wasm")
const destDir = join(root, "public")

if (!existsSync(src)) {
  // web-ifc is a hard dependency; if it is missing, deps just aren't installed yet — don't hard-fail.
  console.warn(`[copy-web-ifc-wasm] ${src} not found — run npm install. Skipping.`)
  process.exit(0)
}
mkdirSync(destDir, { recursive: true })
copyFileSync(src, join(destDir, "web-ifc.wasm"))
console.log("[copy-web-ifc-wasm] web-ifc.wasm -> public/")
