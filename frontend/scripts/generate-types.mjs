import { execFileSync } from "node:child_process"
import { readFileSync, writeFileSync } from "node:fs"
import { fileURLToPath } from "node:url"
import openapiTS, { astToString } from "openapi-typescript"

const root = new URL("../../", import.meta.url)
const interpreter = process.platform === "win32" ? "Scripts/python.exe" : "bin/python"
const python = fileURLToPath(new URL(`.venv/${interpreter}`, root))
const schema = execFileSync(python, [
  "-c", "import json; from backend.main import app; print(json.dumps(app.openapi()))",
], { cwd: root, encoding: "utf8" })

const output = new URL("../src/lib/api.d.ts", import.meta.url)
const header = "// Generated from FastAPI by npm run types:generate. Do not edit.\n"
const generated = header + astToString(await openapiTS(JSON.parse(schema)))
if (process.argv.includes("--check")) {
  const committed = readFileSync(output, "utf8").replaceAll("\r\n", "\n")
  if (committed !== generated) {
    console.error("API types are stale. Run npm run types:generate.")
    process.exitCode = 1
  }
} else {
  writeFileSync(output, generated)
}
