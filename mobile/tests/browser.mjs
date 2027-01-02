import assert from "node:assert/strict";
import { createServer } from "node:http";
import { readFile } from "node:fs/promises";
import { extname, resolve, sep } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const [site, driver, executablePath, updatedSite] = process.argv.slice(2);
const { chromium } = driver ? await import(pathToFileURL(resolve(driver))) : await import("playwright");
let root = resolve(site);
const mime = {
    ".html": "text/html", ".wasm": "application/wasm", ".js": "text/javascript",
    ".mjs": "text/javascript", ".json": "application/json", ".css": "text/css",
    ".webmanifest": "application/manifest+json", ".svg": "image/svg+xml",
};
const server = createServer(async (request, response) => {
    let path = new URL(request.url, "http://localhost").pathname;
    if (path === "/mobile/") path = "/mobile/index.html";
    const file = resolve(root, path.slice("/mobile/".length));
    try {
        if (!path.startsWith("/mobile/") || !file.startsWith(root + sep)) {
            response.writeHead(404).end();
            return;
        }
        const content = await readFile(file);
        response.writeHead(200, {
            "Content-Type": mime[extname(file)] ?? "application/octet-stream",
        }).end(content);
    } catch {
        response.writeHead(404).end();
    }
});
await new Promise(resolve => server.listen(0, "127.0.0.1", resolve));
const url = `http://127.0.0.1:${server.address().port}/mobile/`;
let browser;
try {
    browser = await chromium.launch({ executablePath });
    const context = await browser.newContext({
        viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true,
    });
    const page = await context.newPage();
    const requests = [];
    context.on("request", request => requests.push([request.method(), request.url()]));
    await page.goto(url);
    await page.getByText("App offline verfügbar").waitFor();
    assert.ok(await page.getByRole("button", { name: "App installieren" }).isVisible());
    await page.evaluate(async () => {
        await navigator.serviceWorker.ready;
        if (navigator.serviceWorker.controller) return;
        await new Promise(resolve => navigator.serviceWorker.addEventListener("controllerchange", resolve, { once: true }));
    });
    await context.setOffline(true);
    await page.reload();
    await page.getByText("Impressum", { exact: true }).click();
    const notice = page.locator(".legal-notice");
    await notice.getByRole("link", { name: /@/ }).waitFor();
    assert.match(await notice.getByRole("link", { name: /@/ }).getAttribute("href"), /^mailto:/);
    await notice.getByRole("link", { name: "MIT-Lizenz" }).waitFor();
    await page.locator("#language").selectOption("en");
    await notice.getByText("Legal notice", { exact: true }).waitFor();
    await page.locator("#language").selectOption("de");
    await page.locator("#gedcom").setInputFiles(fileURLToPath(new URL("./synthetic.ged", import.meta.url)));
    await page.getByText("11 Personen · 8 Familien · GEDCOM 5.5.1").waitFor();
    await page.getByText("Das zuletzt geöffnete GEDCOM ist auf diesem Gerät gespeichert.").waitFor();

    async function select(picker, search, person) {
        const area = page.locator(`#${picker}`);
        await area.getByRole("searchbox").fill(search);
        await area.getByRole("button", { name: person }).click();
    }
    await select("first", "Gesa-Muster", /Gesa Muster/);
    await select("second", "Irma", /Irma Wald/);
    await page.getByRole("button", { name: "Verbindung suchen" }).click();
    await page.locator("#results summary").filter({ hasText: "Halb-Cousine 1. Grades" }).click();
    await page.locator("#results li.ancestor").getByText("Anton Muster").waitFor();
    await page.getByRole("button", { name: "Grafik anzeigen" }).click();
    const graph = page.getByRole("dialog");
    const canvas = graph.locator(".path-graph-canvas");
    await graph.getByRole("img").waitFor();
    const names = await graph.locator("svg title").allTextContents();
    assert.ok(names.some(name => name.includes("Anton Muster")));
    assert.ok(names.some(name => name.includes("Irma Wald")));
    assert.ok(names.every(name => !name.includes("Hanno Berg")));
    const initialWidth = Number(await graph.locator("svg").getAttribute("width"));
    await graph.getByRole("button", { name: "Vergrößern" }).click();
    assert.ok(Number(await graph.locator("svg").getAttribute("width")) > initialWidth);
    await canvas.evaluate(element => { element.scrollLeft = 100; });
    assert.ok(await canvas.evaluate(element => element.scrollLeft > 0));
    await graph.getByRole("button", { name: "Einpassen" }).click();
    assert.equal(Number(await graph.locator("svg").getAttribute("width")), initialWidth);
    await graph.getByRole("button", { name: "Zur Liste" }).click();
    await graph.waitFor({ state: "hidden" });
    await page.locator("#results li.ancestor").getByText("Anton Muster").waitFor();
    await select("second", "Hanno", /Hanno Berg/);
    await page.getByRole("checkbox", { name: "Ehepartner anzeigen" }).check();
    await page.getByRole("button", { name: "Verbindung suchen" }).click();
    const partners = page.locator("#results > .result-pair").getByRole("region", { name: "Ehepartner" });
    await partners.locator("summary").filter({ hasText: /Irma Wald.*Halb-Cousine 1\. Grades/ }).click();
    await partners.locator("li.ancestor").getByText("Anton Muster").waitFor();
    await page.locator(".result-pair").getByRole("heading", { name: "Hanno Berg" }).waitFor();
    assert.equal(await partners.getByText("DNA-Gleichheit der Ehe").count(), 0);
    await page.getByRole("checkbox", { name: "DNA-Gleichheit anzeigen" }).check();
    await partners.getByText("DNA-Gleichheit der Ehe").first().waitFor();
    const paths = page.locator("#results > details");
    await paths.first().locator("summary").first().click();
    const daniel = paths.locator("li").filter({ has: page.getByText("Daniel Muster", { exact: true }) });
    await daniel.getByText("Vater", { exact: true }).waitFor();
    await daniel.getByText(/Selma Weg/).waitFor();
    await daniel.getByText("50 %", { exact: true }).waitFor();
    await page.getByRole("checkbox", { name: "DNA-Gleichheit anzeigen" }).uncheck();
    await paths.first().locator("summary").first().click();
    await daniel.getByText(/Selma Weg/).waitFor();
    assert.equal(await daniel.getByText("DNA-Gleichheit der Ehe").count(), 0);
    await page.getByRole("checkbox", { name: "Ehepartner anzeigen" }).uncheck();
    await page.getByRole("heading", { name: "Ehepartner" }).waitFor({ state: "hidden" });

    await page.getByRole("button", { name: "Verwandtensuche" }).click();
    await select("reference", "Gesa", /Gesa Muster/);
    await page.locator("#kind").selectOption("cousin_m");
    await page.getByRole("checkbox", { name: "Beide anzeigen" }).check();
    await page.locator("#degree-to").selectOption("2");
    const sort = page.getByLabel("Sortierung nach");
    assert.ok(await sort.locator("option[value=dna]").evaluate(option => option.disabled));
    await page.getByRole("button", { name: "Verwandte suchen" }).click();
    await page.getByText("2 Treffer", { exact: true }).waitFor();
    await page.locator("#results summary").filter({ hasText: "Hanno Berg" }).click();
    await page.locator("#results summary").filter({ hasText: "Cousin 1. Grades · MRCA" }).click();
    await page.locator("#results li.ancestor").getByText("Berta Muster").waitFor();
    await sort.selectOption("birth");
    assert.match(await page.locator("#results summary").first().innerText(), /Irma Wald/);
    await page.getByRole("checkbox", { name: "DNA-Gleichheit berechnen" }).check();
    await page.getByText("12,5 %", { exact: true }).waitFor();
    await sort.selectOption("dna");
    assert.match(await page.locator("#results summary").first().innerText(), /Hanno Berg/);
    await page.getByRole("checkbox", { name: "Inzest-Coeff. anzeigen" }).check();
    await page.getByText("Inzuchtkoeffizient").first().waitFor();
    assert.ok(await sort.locator("option[value=inbreeding]").evaluate(option => option.disabled));
    await page.getByRole("checkbox", { name: "Ehepartner anzeigen" }).check();
    const hanno = page.locator(".result-pair").filter({ has: page.locator(".result-side:first-child summary", { hasText: "Hanno Berg" }) });
    const hannoPartners = hanno.getByRole("region", { name: "Ehepartner" });
    await hannoPartners.getByText("DNA-Gleichheit der Ehe").first().waitFor();
    await hannoPartners.getByText(/Irma Wald.*Halb-Cousine 1\. Grades/).waitFor();
    assert.equal(await sort.inputValue(), "dna");
    await page.getByRole("checkbox", { name: "DNA-Gleichheit berechnen" }).uncheck();
    await hannoPartners.getByText(/Irma Wald.*Halb-Cousine 1\. Grades/).waitFor();
    assert.equal(await hannoPartners.getByText("DNA-Gleichheit der Ehe").count(), 0);
    assert.ok(await sort.locator("option[value=dna]").evaluate(option => option.disabled));
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    assert.ok(requests.every(([method, path]) => method === "GET" && path.startsWith(url)));
    await page.getByRole("button", { name: "Datei schließen" }).click();
    assert.equal(await page.locator("#workspace").isVisible(), false);
    await page.close();
    const reopened = await context.newPage();
    await reopened.goto(url);
    await reopened.getByText("11 Personen · 8 Familien · GEDCOM 5.5.1").waitFor();
    const original = await readFile(new URL("./synthetic.ged", import.meta.url), "utf8");
    await reopened.locator("#gedcom").setInputFiles({
        name: "replacement.ged", mimeType: "text/plain",
        buffer: Buffer.from(original.replace("Gesa /Muster/", "Gerda /Muster-Wald/")),
    });
    await reopened.getByText("Das zuletzt geöffnete GEDCOM ist auf diesem Gerät gespeichert.").waitFor();
    await reopened.reload();
    await reopened.getByText("11 Personen · 8 Familien · GEDCOM 5.5.1").waitFor();
    await reopened.locator("#first").getByRole("searchbox").fill("Gerda Muster Wald");
    await reopened.getByRole("button", { name: /Gerda Muster-Wald/ }).waitFor();
    if (updatedSite) {
        await context.setOffline(false);
        const update = reopened.getByRole("button", { name: "Aktualisieren und neu starten" });
        await update.click();
        await reopened.getByText("Die App ist bereits aktuell.").waitFor();
        root = resolve(updatedSite);
        const { revision } = JSON.parse(await readFile(resolve(root, "version.json"), "utf8"));
        await update.click();
        await reopened.getByText(`Build ${revision.slice(0, 12)}`).waitFor();
        await reopened.getByText("11 Personen · 8 Familien · GEDCOM 5.5.1").waitFor();
        console.log("Update button activates a waiting build, reloads and restores the local GEDCOM.");
    }
    assert.ok(requests.every(([method, path]) => method === "GET" && path.startsWith(url)));
    console.log("Mobile browser, offline: both lists, remembered GEDCOM across restarts and local-only requests passed.");
} finally {
    if (browser) await browser.close();
    server.close();
}
