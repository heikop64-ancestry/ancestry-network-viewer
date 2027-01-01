import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { readFile } from "node:fs/promises";
import { resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const [site, python = "python"] = process.argv.slice(2);
const desktop = JSON.parse(execFileSync(python, [fileURLToPath(new URL("./native.py", import.meta.url))], {
    encoding: "utf8",
}));
const { createEngine } = await import(pathToFileURL(resolve(site, "engine.mjs")));
const zip = await readFile(resolve(site, "core.zip"));
const engine = await createEngine(zip, resolve(site, "runtime"));
const gedcom = await readFile(new URL("./synthetic.ged", import.meta.url));
const cases = JSON.parse(await readFile(new URL("./cases.json", import.meta.url), "utf8"));
const wasm = [engine.load(gedcom, "de"), ...cases.map(([op, payload]) => engine.run(op, payload))];
assert.deepEqual(wasm, desktop);
console.log(`Native Python and Pyodide: ${wasm.length} identical results, including exact person paths.`);
