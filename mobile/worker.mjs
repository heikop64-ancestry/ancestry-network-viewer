import { createEngine } from "./engine.mjs";

let engine;

self.addEventListener("message", async ({ data: { id, operation, payload } }) => {
    try {
        engine ??= fetch(new URL("./core.zip", import.meta.url)).then(async response => {
            if (!response.ok) throw new Error("Python-Modul konnte nicht geladen werden.");
            return createEngine(await response.arrayBuffer());
        });
        const runtime = await engine;
        const result = operation === "load"
            ? runtime.load(payload.bytes, payload.language)
            : runtime.run(operation, payload);
        self.postMessage({ id, result });
    } catch (error) {
        self.postMessage({ id, error: String(error.message).trim().split("\n").at(-1) });
    }
});
