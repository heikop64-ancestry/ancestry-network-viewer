const SVG = "http://www.w3.org/2000/svg";
const BOX_WIDTH = 232;
const BOX_HEIGHT = 96;
const ROW = 136;
const MARGIN = 16;
const GAP = 32;

function svgElement(name, attributes = {}) {
    const element = document.createElementNS(SVG, name);
    for (const [key, value] of Object.entries(attributes)) element.setAttribute(key, value);
    return element;
}

function nameLines(name) {
    const lines = [""];
    for (const word of name.split(/\s+/)) {
        const index = lines.length - 1;
        const joined = lines[index] ? `${lines[index]} ${word}` : word;
        if (lines[index] && joined.length > 29) lines.push(word);
        else lines[index] = joined;
    }
    return lines.length <= 3 ? lines : [...lines.slice(0, 2), `${lines[2]}…`];
}

function drawPath(path, title) {
    // Both branches and the shared ancestor group come from the Python path.
    const branches = [[...path.left].reverse(), path.right].filter(branch => branch.length);
    const width = 2 * BOX_WIDTH + GAP + 2 * MARGIN;
    const height = 2 * MARGIN + BOX_HEIGHT + ROW * Math.max(0, ...branches.map(branch => branch.length));
    const center = width / 2;
    const side = index => MARGIN + BOX_WIDTH / 2 + index * (BOX_WIDTH + GAP);
    const svg = svgElement("svg", { viewBox: `0 0 ${width} ${height}`, role: "img", "aria-label": title });
    const lines = svgElement("g", { class: "path-graph-lines" });
    svg.append(lines);

    function box(person, x, y, ancestor = false) {
        const group = svgElement("g", { class: ancestor ? "path-graph-ancestor" : "path-graph-person" });
        const tooltip = svgElement("title");
        tooltip.textContent = [person.name, person.birth, person.death].filter(Boolean).join(" · ");
        group.append(tooltip, svgElement("rect", {
            x: x - BOX_WIDTH / 2, y, width: BOX_WIDTH, height: BOX_HEIGHT, rx: 6,
        }));
        const names = nameLines(person.name);
        const dates = [person.birth && `* ${person.birth}`, person.death && `† ${person.death}`].filter(Boolean);
        for (const [index, value] of [...names, ...dates].entries()) {
            const text = svgElement("text", { x, y: y + 20 + index * 16, "text-anchor": "middle" });
            if (value.length > 29) {
                text.setAttribute("textLength", BOX_WIDTH - 18);
                text.setAttribute("lengthAdjust", "spacingAndGlyphs");
            }
            text.textContent = value;
            group.append(text);
        }
        svg.append(group);
    }

    path.ancestors.forEach((person, index) => box(person, path.ancestors.length === 1 ? center : side(index), MARGIN, true));
    const bottom = MARGIN + BOX_HEIGHT;
    const partnerLane = bottom + 10;
    const lane = bottom + 26;
    const join = svgElement("path", {
        d: path.ancestors.length === 1 ? `M ${center} ${bottom} V ${lane}`
            : `M ${side(0)} ${bottom} V ${partnerLane} H ${side(1)} V ${bottom} M ${center} ${partnerLane} V ${lane}`,
    });
    lines.append(join);
    branches.forEach((branch, index) => {
        const x = branches.length === 1 ? center : side(index);
        if (x !== center) {
            lines.append(svgElement("path", { d: `M ${center} ${lane} H ${x}` }));
        }
        branch.forEach((person, row) => {
            const y = MARGIN + (row + 1) * ROW;
            lines.append(svgElement("path", { d: `M ${x} ${row ? y - ROW + BOX_HEIGHT : lane} V ${y}` }));
            box(person, x, y);
        });
    });
    return { svg, width, height };
}

export function createPathGraph(dialog, label) {
    const canvas = dialog.querySelector(".path-graph-canvas");
    const title = dialog.querySelector("h2");
    let graph, zoom, drag;

    function resize(nextZoom, keepCenter = false) {
        const x = keepCenter ? (canvas.scrollLeft + canvas.clientWidth / 2) / zoom : 0;
        const y = keepCenter ? (canvas.scrollTop + canvas.clientHeight / 2) / zoom : 0;
        zoom = Math.min(3, Math.max(0.35, nextZoom));
        graph.svg.setAttribute("width", Math.round(graph.width * zoom));
        graph.svg.setAttribute("height", Math.round(graph.height * zoom));
        canvas.scrollLeft = keepCenter ? x * zoom - canvas.clientWidth / 2 : 0;
        canvas.scrollTop = keepCenter ? y * zoom - canvas.clientHeight / 2 : 0;
    }

    dialog.querySelector("[data-zoom=in]").onclick = () => resize(zoom * 1.25, true);
    dialog.querySelector("[data-zoom=out]").onclick = () => resize(zoom / 1.25, true);
    dialog.querySelector("[data-zoom=fit]").onclick = () => resize(Math.min(1, canvas.clientWidth / graph.width));
    dialog.querySelector("[data-graph-close]").onclick = () => dialog.close();
    canvas.addEventListener("pointerdown", event => {
        if (event.pointerType === "touch" || event.button !== 0 || !event.target.closest("svg")) return;
        drag = [event.pointerId, event.clientX, event.clientY, canvas.scrollLeft, canvas.scrollTop];
        canvas.setPointerCapture(event.pointerId);
        event.preventDefault();
    });
    canvas.addEventListener("pointermove", event => {
        if (!drag || drag[0] !== event.pointerId) return;
        canvas.scrollLeft = drag[3] + drag[1] - event.clientX;
        canvas.scrollTop = drag[4] + drag[2] - event.clientY;
    });
    canvas.addEventListener("lostpointercapture", () => { drag = null; });
    dialog.addEventListener("close", () => {
        canvas.replaceChildren();
        graph = drag = null;
    });
    return path => {
        title.textContent = path.label ? `${path.term} · ${path.label}` : path.term;
        graph = drawPath(path, title.textContent);
        canvas.replaceChildren(graph.svg);
        canvas.setAttribute("aria-label", label("graphCanvas"));
        dialog.showModal();
        resize(Math.min(1, canvas.clientWidth / graph.width));
    };
}
