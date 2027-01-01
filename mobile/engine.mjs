import { loadPyodide } from "./runtime/pyodide.mjs";

export async function createEngine(coreBytes, indexURL = new URL("./runtime/", import.meta.url).href) {
    const py = await loadPyodide({ indexURL });
    py.unpackArchive(new Uint8Array(coreBytes), "zip", { extractDir: "/app" });
    py.runPython("import sys\nsys.path.insert(0, '/app')");
    const core = py.pyimport("mobile_core");
    const run = (operation, payload) => JSON.parse(core.dispatch(operation, JSON.stringify(payload)));
    return {
        run,
        load(bytes, language) {
            const path = "/local.ged";
            py.FS.writeFile(path, new Uint8Array(bytes));
            try {
                return run("load", { path, language });
            } finally {
                py.FS.unlink(path);
            }
        },
    };
}
