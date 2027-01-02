import { readLastFile, rememberFile } from "./local-gedcom.mjs";
import { createPathGraph } from "./path-graph.mjs";

const $ = id => document.getElementById(id);
const english = {
    open: "Open GEDCOM", clear: "Close file", private: "Import and calculations stay on your device.",
    relationships: "Relationships", relatives: "Find relatives", compare: "Find connections",
    kind: "Relationship", both: "Include both sexes", firstDegree: "From degree",
    lastDegree: "To degree", firstGeneration: "From generation offset", lastGeneration: "To generation offset",
    find: "Find relatives", first: "First person", second: "Second person", reference: "Starting person",
    placeholder: "Name, birth year or ID", loading: "Opening GEDCOM…", working: "Calculating…",
    empty: "No matches.", noPaths: "No ancestry paths found.", more: "Show more",
    offline: "App available offline", ancestors: "Common ancestors", graph: "connections",
    people: "people", families: "families", hits: "matches",
    remembered: "Last opened GEDCOM is stored on this device.",
    storageError: "The browser could not store this GEDCOM for the next start.",
    install: "Install app",
    legalNotice: "Legal notice", legalProvider: "Provider", legalLicense: "MIT License",
    legalIncomplete: "Provider details are incomplete. Address or country is missing.",
    legalUnavailable: "Provider details could not be loaded.",
    showGraph: "Show diagram", graphBack: "Back to list", graphOut: "Zoom out",
    graphIn: "Zoom in", graphFit: "Fit", graphCanvas: "Connection diagram, scroll to pan",
    update: "Update and restart",
    updating: "Checking for an update…",
    upToDate: "The app is already up to date.",
    updateError: "Update unavailable. Check your internet connection and try again.",
    installHelp: "iPhone: In Safari, tap Share → Add to Home Screen. Android or desktop: Open the browser menu and look for Install app or Add to Home screen.",
    showPartners: "Show spouses or partners", partners: "Spouses or partners",
    sortBy: "Sort by", calculateDna: "Calculate DNA relatedness", showInbreeding: "Show inbreeding coefficient",
    showDna: "Show DNA relatedness",
    dna: "DNA relatedness (pedigree)", inbreeding: "Inbreeding coefficient", coupleDna: "DNA relatedness of the couple",
};
const german = {
    open: "GEDCOM öffnen", clear: "Datei schließen", private: "Import und Berechnung bleiben auf deinem Gerät.",
    relationships: "Beziehungen", relatives: "Verwandtensuche", compare: "Verbindung suchen",
    kind: "Verwandtschaft", both: "Beide anzeigen", firstDegree: "Von Grad",
    lastDegree: "Bis Grad", firstGeneration: "Generationsstufe von", lastGeneration: "Generationsstufe bis",
    find: "Verwandte suchen", first: "Erste Person", second: "Zweite Person", reference: "Bezugsperson",
    placeholder: "Name, Geburtsjahr oder ID", loading: "GEDCOM wird geöffnet…", working: "Berechnung läuft…",
    empty: "Keine Treffer.", noPaths: "Keine Ahnenpfade gefunden.", more: "Weitere anzeigen",
    offline: "App offline verfügbar", ancestors: "Gemeinsame Vorfahren", graph: "Verbindungen",
    people: "Personen", families: "Familien", hits: "Treffer",
    remembered: "Das zuletzt geöffnete GEDCOM ist auf diesem Gerät gespeichert.",
    storageError: "Der Browser konnte dieses GEDCOM nicht für den nächsten Start speichern.",
    install: "App installieren",
    legalNotice: "Impressum", legalProvider: "Anbieter", legalLicense: "MIT-Lizenz",
    legalIncomplete: "Anbieterangaben unvollständig. Anschrift oder Land fehlt.",
    legalUnavailable: "Anbieterangaben konnten nicht geladen werden.",
    showGraph: "Grafik anzeigen", graphBack: "Zur Liste", graphOut: "Verkleinern",
    graphIn: "Vergrößern", graphFit: "Einpassen", graphCanvas: "Verbindungsgrafik, zum Verschieben scrollen",
    update: "Aktualisieren und neu starten",
    updating: "Suche nach einer neuen Version…",
    upToDate: "Die App ist bereits aktuell.",
    updateError: "Das Update ist nicht verfügbar. Prüfe deine Internetverbindung und versuche es erneut.",
    installHelp: "iPhone: In Safari auf Teilen → Zu Home-Bildschirm hinzufügen tippen. Android oder PC: Im Browser-Menü App installieren oder Zum Startbildschirm hinzufügen wählen.",
    showPartners: "Ehepartner anzeigen", partners: "Ehepartner",
    sortBy: "Sortierung nach", calculateDna: "DNA-Gleichheit berechnen", showInbreeding: "Inzest-Coeff. anzeigen",
    showDna: "DNA-Gleichheit anzeigen",
    dna: "DNA-Verwandtschaft (Stammbaum)", inbreeding: "Inzuchtkoeffizient", coupleDna: "DNA-Gleichheit der Ehe",
};

let language = "de";
const label = key => (language === "en" ? english : german)[key];
const openPathGraph = createPathGraph($("path-graph"), label);
let worker = null;
let sequence = 0;
const pending = new Map();
let activeView = "pair";
let session = 0;
let resultVersion = 0;
let documentSummary = null;
let busy = false;
let offline = false;
let initialized = false;
let storageNotice = "";
let updateNotice = "";
let relativeResults = null;
const relationshipFields = ["show-partners", "relationship-dna"];
const relativeFields = ["calculate-dna", "show-inbreeding", "search-partners"];

function node(tag, text, className) {
    const element = document.createElement(tag);
    if (text) element.textContent = text;
    if (className) element.className = className;
    return element;
}

function startWorker() {
    const instance = new Worker(new URL("./worker.mjs", import.meta.url), { type: "module" });
    worker = instance;
    instance.addEventListener("message", ({ data: { id, result, error } }) => {
        const request = pending.get(id);
        if (!request) return;
        pending.delete(id);
        if (error) request.reject(new Error(error));
        else request.resolve(result);
    });
    instance.addEventListener("error", event => {
        if (instance !== worker) return;
        const error = new Error(event.message || "Python worker could not start.");
        for (const request of pending.values()) request.reject(error);
        pending.clear();
        worker.terminate();
        worker = null;
    });
}

function call(operation, payload = {}, transfer = []) {
    const id = ++sequence;
    return new Promise((resolve, reject) => {
        pending.set(id, { resolve, reject });
        worker.postMessage({ id, operation, payload: { ...payload, language } }, transfer);
    });
}

function personText(person) {
    const years = [person.birth ? `* ${person.birth}` : "", person.death ? `† ${person.death}` : ""]
        .filter(Boolean).join(" · ");
    return years ? `${person.name} · ${years}` : person.name;
}

function makePicker(id) {
    const element = $(id);
    const field = node("input");
    field.type = "search";
    field.autocomplete = "off";
    const title = node("span");
    const fieldLabel = node("label");
    const selected = node("p", "", "selected");
    const matches = node("ul", "", "matches");
    const picker = { person: null, title, field, selected, matches, reset };
    fieldLabel.append(title, field);
    element.append(fieldLabel, selected, matches);
    let timer;
    let revision = 0;

    function reset() {
        clearTimeout(timer);
        revision++;
        picker.person = null;
        field.value = "";
        selected.textContent = "";
        matches.replaceChildren();
    }

    field.addEventListener("input", () => {
        clearTimeout(timer);
        const token = ++revision;
        const value = field.value.trim();
        picker.person = null;
        selected.textContent = "";
        matches.replaceChildren();
        clearResults();
        updateButtons();
        if (!value) return;
        timer = setTimeout(async () => {
            try {
                if (token !== revision || !worker) return;
                const list = await call("people", { query: value });
                if (token !== revision) return;
                if (!list.length) matches.append(node("li", label("empty")));
                for (const person of list) {
                    const row = node("li");
                    const choice = node("button", personText(person));
                    choice.type = "button";
                    choice.addEventListener("click", () => {
                        picker.person = person;
                        field.value = person.name;
                        selected.textContent = personText(person);
                        matches.replaceChildren();
                        clearResults();
                        updateButtons();
                        (id === "first" ? pickers.second.field : id === "second" ? $("compare") : $("kind")).focus();
                    });
                    row.append(choice);
                    matches.append(row);
                }
            } catch (error) {
                if (token === revision) $("result-status").textContent = error.message;
            }
        }, 160);
    });
    return picker;
}

const pickers = Object.fromEntries(["first", "second", "reference"].map(id => [id, makePicker(id)]));

function updateButtons() {
    const { first, second, reference } = pickers;
    $("compare").disabled = busy || !first.person || !second.person || first.person.id === second.person.id;
    $("find").disabled = busy || !reference.person || !$("kind").value;
    $("sort-order").disabled = busy;
    for (const id of [...relationshipFields, ...relativeFields]) $(id).disabled = busy;
}

function updateSortOptions() {
    const select = $("sort-order");
    for (const option of select.options) {
        option.disabled = ["dna", "inbreeding"].includes(option.value)
            && !relativeResults?.orders[option.value];
    }
    if (select.selectedOptions[0]?.disabled) select.value = "degree";
}

function clearResults() {
    resultVersion++;
    relativeResults = null;
    updateSortOptions();
    $("results").replaceChildren();
    $("result-status").textContent = "";
}

function selectView(next) {
    activeView = next;
    for (const [view, toggle] of [["pair", "pair-tab"], ["search", "search-tab"]]) {
        $(view).hidden = activeView !== view;
        $(toggle).setAttribute("aria-pressed", String(activeView === view));
    }
    clearResults();
}

function resetSession() {
    session++;
    if (worker) worker.terminate();
    worker = null;
    for (const request of pending.values()) request.reject(new Error("Session closed"));
    pending.clear();
    for (const picker of Object.values(pickers)) picker.reset();
    documentSummary = null;
    busy = false;
    initialized = false;
    $("gedcom").value = "";
    $("workspace").hidden = true;
    $("clear").hidden = true;
    $("file-status").textContent = "";
    clearResults();
}

function showImportSummary() {
    if (!documentSummary) return;
    const { people, families, version } = documentSummary;
    $("file-status").textContent = [
        `${people} ${label("people")}`, `${families} ${label("families")}`, version ? `GEDCOM ${version}` : "",
    ].filter(Boolean).join(" · ");
}

function showStorageNotice(notice) {
    storageNotice = notice;
    $("storage-status").textContent = notice ? label(notice) : "";
}

function updateRanges() {
    const kind = $("kind").value;
    const cousin = kind.startsWith("cousin_");
    $("degrees").hidden = !cousin && !["uncle", "aunt", "niece", "nephew"].includes(kind);
    $("generations").hidden = cousin;
}

function setOptions(id, options, initial) {
    const select = $(id);
    const current = select.value;
    select.replaceChildren(...options.map(([value, name]) => new Option(name, value)));
    if (options.some(([value]) => String(value) === current)) select.value = current;
    else select.value = initial;
}

const direct = new Set(["grandfather", "grandmother", "father", "mother", "son", "daughter"]);

async function loadOptions() {
    const current = session;
    const requestedLanguage = language;
    const config = await call("settings");
    if (current !== session || requestedLanguage !== language) return;
    setOptions("kind", config.relations, "cousin_m");
    setOptions("sort-order", config.sortOrders, "degree");
    updateSortOptions();
    for (const [range, minimum, maximum] of [
        ["degree", 1, config.maxDegree], ["generation", 0, config.maxGeneration],
    ]) {
        const options = Array.from({ length: maximum - minimum + 1 }, (_, index) => {
            const value = minimum + index;
            return [value, range === "generation" && value > 0 ? `+${value}` : String(value)];
        });
        for (const end of ["from", "to"]) setOptions(`${range}-${end}`, options, minimum);
    }
    updateRanges();
}

function connectionDetails(path, people = {}) {
    const details = node("details");
    details.append(node("summary", path.label ? `${path.term} · ${path.label}` : path.term));
    const list = node("ol", "", "path");
    for (const person of path.left) list.append(pathPerson(person, people));
    for (const person of path.ancestors) {
        list.append(node("li", personText(person), "ancestor"));
    }
    for (const person of path.right) list.append(pathPerson(person, people));
    const graph = node("button", label("showGraph"));
    graph.type = "button";
    graph.addEventListener("click", () => openPathGraph(path));
    details.append(graph, list);
    return details;
}

function pathPerson(person, people) {
    const row = node("li");
    const data = people[person.id];
    if (!data) {
        row.textContent = personText(person);
        return row;
    }
    const content = node("div");
    content.append(node("strong", personText(person)));
    if (data.term) content.append(node("div", data.term));
    addMetrics(content, data);
    row.append(pairResult(content, data.partners));
    return row;
}

function renderPages(items, render, container = $("results")) {
    const more = node("button", label("more"), "more");
    let offset = 0;
    const append = () => {
        more.remove();
        for (const item of items.slice(offset, offset + 30)) container.append(render(item));
        offset += 30;
        if (offset < items.length) container.append(more);
    };
    more.addEventListener("click", append);
    append();
}

function addMetrics(container, data) {
    const list = node("dl", "", "result-metrics");
    for (const key of ["dna", "inbreeding", "coupleDna"]) {
        if (data[key] === undefined) continue;
        const row = node("div");
        row.append(node("dt", label(key)), node("dd", data[key]));
        list.append(row);
    }
    if (list.childElementCount) container.append(list);
}

function partnerDetails(partner) {
    const item = node("div", "", "partner");
    const title = `${personText(partner.person)} · ${partner.term}`;
    if (partner.path) {
        const details = connectionDetails(partner.path);
        details.querySelector("summary").textContent = title;
        item.append(details);
    } else {
        item.append(node("p", title));
    }
    addMetrics(item, partner);
    return item;
}

function pairResult(content, partners) {
    if (!partners) return content;
    const result = node("article", "", "view result-pair");
    const left = node("div", "", "result-side");
    left.append(content);
    const right = node("section", "", "result-side");
    right.setAttribute("aria-label", label("partners"));
    right.append(node("h2", label("partners")));
    if (partners.length) renderPages(partners, partnerDetails, right);
    else right.append(node("p", "–"));
    result.append(left, right);
    return result;
}

async function calculate(operation, payload, render) {
    clearResults();
    const current = session;
    const version = resultVersion;
    busy = true;
    updateButtons();
    $("result-status").textContent = label("working");
    try {
        const result = await call(operation, payload);
        if (current === session && version === resultVersion) render(result);
    } catch (error) {
        if (current === session && version === resultVersion) $("result-status").textContent = error.message;
    } finally {
        if (current === session) {
            busy = false;
            updateButtons();
        }
    }
}

async function openGedcom(file, restore = false) {
    resetSession();
    showStorageNotice("");
    const current = session;
    $("clear").hidden = false;
    $("file-status").textContent = label("loading");
    try {
        const bytes = await file.arrayBuffer();
        if (current !== session) return;
        startWorker();
        const summary = await call("load", { bytes }, [bytes]);
        if (current !== session) return;
        documentSummary = summary;
        initialized = true;
        await loadOptions();
        if (current !== session) return;
        showImportSummary();
        $("workspace").hidden = false;
        selectView("pair");
        updateButtons();
        if (restore) {
            showStorageNotice("remembered");
        } else {
            try {
                await rememberFile(file);
                if (current === session) showStorageNotice("remembered");
            } catch {
                if (current === session) showStorageNotice("storageError");
            }
        }
    } catch (error) {
        if (current === session) {
            resetSession();
            $("file-status").textContent = error.message;
        }
    }
}

$("gedcom").addEventListener("change", event => {
    const file = event.target.files[0];
    if (file) void openGedcom(file);
});

$("clear").addEventListener("click", resetSession);
$("pair-tab").addEventListener("click", () => selectView("pair"));
$("search-tab").addEventListener("click", () => selectView("search"));
$("kind").addEventListener("change", updateRanges);
for (const range of ["degree", "generation"]) {
    for (const [left, right, bound] of [["from", "to", "max"], ["to", "from", "min"]]) {
        $(`${range}-${left}`).addEventListener("change", event => {
            const other = $(`${range}-${right}`);
            other.value = Math[bound](Number(other.value), Number(event.target.value));
        });
    }
}

function comparePeople() {
    calculate("relationships", {
        first: pickers.first.person.id,
        second: pickers.second.person.id,
        show_partners: $("show-partners").checked,
        calculate_dna: $("relationship-dna").checked,
    }, ({ summary, paths, comparison, details }) => {
        $("result-status").textContent = paths.length ? `${summary} · ${paths.length} ${label("graph")}` : summary;
        if (comparison) {
            const overview = node("div");
            overview.append(node("h2", personText(pickers.second.person)));
            if (comparison.term) overview.append(node("div", comparison.term));
            addMetrics(overview, comparison);
            $("results").append(pairResult(overview, comparison.partners));
        }
        renderPages(paths, path => connectionDetails(path, details));
    });
}
$("compare").addEventListener("click", comparePeople);
for (const id of relationshipFields) {
    $(id).addEventListener("change", () => {
        if (!$("compare").disabled && $("result-status").textContent) comparePeople();
    });
}

function renderRelatives() {
    const { people, orders } = relativeResults;
    const ids = orders[$("sort-order").value];
    $("results").replaceChildren();
    $("result-status").textContent = ids.length ? `${ids.length} ${label("hits")}` : label("empty");
    renderPages(ids, pid => {
        const group = people[pid];
        const details = node("details");
        const terms = [...new Set(group.paths.map(path => path.term))].join(", ");
        details.append(node("summary", `${personText(group.person)} · ${terms}`),
            ...group.paths.map(path => connectionDetails(path)));
        const content = node("div");
        content.append(details);
        addMetrics(content, group);
        return pairResult(content, group.partners);
    });
}

function findRelatives() {
    const kind = $("kind").value;
    const value = id => Number($(id).value);
    const options = {
        kind, both: $("both").checked,
        first_degree: direct.has(kind) ? 1 : value("degree-from"),
        last_degree: direct.has(kind) ? 1 : value("degree-to"),
        generation: kind.startsWith("cousin_") ? 0 : value("generation-from"),
        last_generation: kind.startsWith("cousin_") ? 0 : value("generation-to"),
        calculate_dna: $("calculate-dna").checked,
    };
    const order = $("sort-order").value;
    calculate("relatives", {
        start: pickers.reference.person.id, options,
        show_partners: $("search-partners").checked,
        show_inbreeding: $("show-inbreeding").checked,
    }, result => {
        relativeResults = result;
        if ($("sort-order").value === "degree" && result.orders[order]) $("sort-order").value = order;
        updateSortOptions();
        renderRelatives();
    });
}
$("find").addEventListener("click", findRelatives);
$("sort-order").addEventListener("change", () => {
    if (relativeResults) renderRelatives();
});
for (const id of relativeFields) {
    $(id).addEventListener("change", () => {
        if (relativeResults && !$("find").disabled) findRelatives();
    });
}

function translate() {
    document.documentElement.lang = language;
    for (const element of document.querySelectorAll("[data-label]")) {
        element.textContent = label(element.dataset.label);
    }
    for (const [key, picker] of Object.entries(pickers)) {
        picker.title.textContent = label(key);
        picker.field.placeholder = label("placeholder");
    }
    if (offline) $("offline-status").textContent = label("offline");
    if ($("install-status").textContent) $("install-status").textContent = label("installHelp");
    $("update-status").textContent = updateNotice ? label(updateNotice) : "";
    showImportSummary();
    showStorageNotice(storageNotice);
}
$("language").addEventListener("change", async event => {
    language = event.target.value;
    translate();
    clearResults();
    if (!initialized) return;
    try {
        await loadOptions();
    } catch (error) {
        if (initialized) $("result-status").textContent = error.message;
    }
});
translate();
const installButton = $("install");
let installPrompt = null;
installButton.hidden = matchMedia("(display-mode: standalone)").matches || navigator.standalone === true;
window.addEventListener("beforeinstallprompt", event => {
    event.preventDefault();
    installPrompt = event;
});
window.addEventListener("appinstalled", () => {
    installPrompt = null;
    installButton.hidden = true;
    $("install-status").textContent = "";
});
installButton.addEventListener("click", async () => {
    const prompt = installPrompt;
    installPrompt = null;
    if (prompt) {
        try {
            await prompt.prompt();
            return;
        } catch {
            // The browser menu remains available if a prompt cannot be shown.
        }
    }
    $("install-status").textContent = label("installHelp");
});
const startupSession = session;
readLastFile().then(file => {
    if (file instanceof Blob && startupSession === session) return openGedcom(file, true);
}).catch(() => {
    if (startupSession === session) showStorageNotice("storageError");
});
fetch("version.json").then(response => response.json()).then(({ revision }) => {
    $("version").textContent = `Build ${revision.slice(0, 12)}`;
}).catch(() => {});
fetch("legal_metadata.json").then(response => response.json()).then(({ provider }) => {
    const address = $("legal-address");
    const lines = (provider.address_lines || []).filter(Boolean);
    for (const value of [provider.name, ...lines, provider.country].filter(Boolean)) {
        address.append(node("div", value));
    }
    if (provider.email) {
        const contact = node("a", provider.email);
        contact.href = `mailto:${provider.email}`;
        address.append(contact);
    }
    $("legal-incomplete").hidden = Boolean(lines.length && provider.country);
}).catch(() => {
    const incomplete = $("legal-incomplete");
    incomplete.dataset.label = "legalUnavailable";
    incomplete.textContent = label("legalUnavailable");
    incomplete.hidden = false;
});
function waitForUpdate(target, event, check) {
    return new Promise((resolve, reject) => {
        const timer = setTimeout(() => finish(new Error("Update timed out")), 60000);
        function finish(error) {
            clearTimeout(timer);
            target.removeEventListener(event, changed);
            if (error) reject(error);
            else resolve();
        }
        function changed() {
            if (check()) finish();
        }
        target.addEventListener(event, changed);
        changed();
    });
}

async function updateApp(registration) {
    const report = key => {
        updateNotice = key;
        $("update-status").textContent = label(key);
    };
    $("update").disabled = true;
    report("updating");
    try {
        if (!registration.waiting && !registration.installing) await registration.update();
        const candidate = registration.waiting || registration.installing;
        if (!candidate) {
            report("upToDate");
            return;
        }
        await waitForUpdate(candidate, "statechange", () =>
            ["installed", "activating", "activated", "redundant"].includes(candidate.state));
        if (candidate.state === "redundant") throw new Error("Installation failed");
        const activated = waitForUpdate(navigator.serviceWorker, "controllerchange", () =>
            navigator.serviceWorker.controller === candidate);
        candidate.postMessage("activate-update");
        await activated;
        location.reload();
    } catch {
        report("updateError");
    } finally {
        $("update").disabled = false;
    }
}

if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("./sw.js", { updateViaCache: "none" })
        .then(() => navigator.serviceWorker.ready).then(registration => {
        offline = true;
        $("offline-status").textContent = label("offline");
        $("update").hidden = false;
        $("update").addEventListener("click", () => void updateApp(registration));
    }).catch(() => {});
}
