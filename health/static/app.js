"use strict";

const euro = new Intl.NumberFormat("it-IT", { style: "currency", currency: "EUR", maximumFractionDigits: 0 });
const integer = new Intl.NumberFormat("it-IT", { maximumFractionDigits: 0 });
const decimal = new Intl.NumberFormat("it-IT", { maximumFractionDigits: 2 });
const dateLabel = new Intl.DateTimeFormat("it-IT", { day: "numeric", month: "long", year: "numeric" });
const form = document.querySelector("#filters");
let controller;
let authorizationOffset = 0;
let authorizationRows = [];
let authorizationVersion = 0;

function element(tag, text, className) {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    if (className) node.className = className;
    return node;
}

async function get(path, params, signal) {
    const response = await fetch(path + (params?.size ? "?" + params : ""), { signal });
    if (!response.ok) {
        const body = await response.json().catch(() => ({}));
        throw new Error(typeof body.detail === "string" ? body.detail : "Parametri non validi o risposta indisponibile.");
    }
    return response.json();
}

function filters() {
    return new URLSearchParams([...new FormData(form)].filter(([, value]) => value));
}

function subset(params, keys) {
    return new URLSearchParams([...params].filter(([key]) => keys.includes(key)));
}

function clearResults() {
    for (const node of document.querySelectorAll(".chart, .line-chart, .summary-badges")) node.replaceChildren();
    for (const node of document.querySelectorAll('[id$="-table"]:not(#sources-table):not(#issues-table)')) {
        node.replaceChildren(element("p", "Caricamento dei dati…", "empty"));
    }
    for (const node of document.querySelectorAll('[id^="kpi-"]')) node.textContent = "—";
    document.querySelector("#concentration").textContent = "Primi 5 principi attivi";
    document.querySelector("#orphan-note").textContent = "";
}

function table(target, rows, columns, pageSize = 10) {
    const root = document.querySelector(target);
    root.replaceChildren();
    if (!rows.length) {
        root.append(element("p", "Nessun risultato per i filtri selezionati.", "empty"));
        return;
    }
    let page = 0;
    const draw = () => {
        root.replaceChildren();
        const scroll = element("div", undefined, "table-scroll");
        scroll.tabIndex = 0;
        scroll.setAttribute("role", "region");
        scroll.setAttribute("aria-label", "Tabella scorrevole dei risultati");
        const grid = element("table");
        const header = element("tr");
        for (const column of columns) {
            const th = element("th", column.label, column.numeric ? "number" : "");
            th.scope = "col";
            header.append(th);
        }
        const thead = element("thead");
        thead.append(header);
        const tbody = element("tbody");
        for (const row of rows.slice(page * pageSize, (page + 1) * pageSize)) {
            const tr = element("tr");
            for (const column of columns) {
                const td = element("td", undefined, column.numeric ? "number" : "");
                const value = row[column.key];
                if (column.link && value) {
                    const a = element("a", row.protocollo || "PDF");
                    a.href = "/api/atti/" + encodeURIComponent(value) + "/documento";
                    a.target = "_blank";
                    a.rel = "noopener";
                    td.append(a);
                } else {
                    td.textContent = value === null || value === undefined
                        ? "—"
                        : column.format ? column.format(value) : String(value);
                }
                tr.append(td);
            }
            tbody.append(tr);
        }
        grid.append(thead, tbody);
        scroll.append(grid);
        const meta = element("div", undefined, "table-meta");
        meta.append(element("span", `${page * pageSize + 1}–${Math.min((page + 1) * pageSize, rows.length)} di ${integer.format(rows.length)} risultati`));
        const buttons = element("div");
        const previous = element("button", "← Precedenti", "button-secondary");
        previous.type = "button";
        previous.disabled = page === 0;
        previous.addEventListener("click", () => { page--; draw(); });
        const next = element("button", "Successivi →", "button-secondary");
        next.type = "button";
        next.disabled = (page + 1) * pageSize >= rows.length;
        next.addEventListener("click", () => { page++; draw(); });
        buttons.append(previous, next);
        meta.append(buttons);
        root.append(scroll, meta);
    };
    draw();
}

function bars(target, rows, nameKey, valueKey, format = integer.format) {
    const root = document.querySelector(target);
    root.replaceChildren();
    const top = rows.slice(0, 7);
    const max = Math.max(...top.map(row => Number(row[valueKey]) || 0), 1);
    for (const row of top) {
        const name = String(row[nameKey] ?? "Non attribuibile");
        const wrapper = element("div", undefined, "bar-row");
        const label = element("span", name, "bar-name");
        label.title = name;
        const track = element("div", undefined, "bar-track");
        const fill = element("div", undefined, "bar-fill");
        fill.style.width = Math.max(0, Number(row[valueKey]) / max * 100) + "%";
        track.append(fill);
        wrapper.append(label, track, element("span", format(row[valueKey] || 0), "bar-value"));
        root.append(wrapper);
    }
}

function lineChart(rows) {
    const root = document.querySelector("#timeline-chart");
    root.replaceChildren();
    if (!rows.length) {
        root.append(element("p", "Nessuna spesa nel periodo per i filtri selezionati.", "empty"));
        return;
    }
    const NS = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(NS, "svg");
    svg.setAttribute("viewBox", "0 0 1000 220");
    svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", "Andamento mensile della spesa. Valori completi nella tabella seguente.");
    const max = Math.max(...rows.map(row => row.spesa_euro), 1);
    const tickFormat = new Intl.NumberFormat("it-IT", { notation: "compact", maximumFractionDigits: 1 });
    const points = rows.map((row, i) => [64 + i * 884 / Math.max(1, rows.length - 1), 175 - row.spesa_euro / max * 145]);
    for (let i = 0; i <= 3; i++) {
        const y = 175 - i * 145 / 3;
        const grid = document.createElementNS(NS, "line");
        for (const [key, value] of Object.entries({ x1: 64, x2: 948, y1: y, y2: y, stroke: "#e7ebee" })) grid.setAttribute(key, value);
        svg.append(grid);
        const label = document.createElementNS(NS, "text");
        label.setAttribute("x", "2");
        label.setAttribute("y", y - 5);
        label.textContent = tickFormat.format(max * i / 3);
        svg.append(label);
    }
    const path = document.createElementNS(NS, "path");
    path.setAttribute("d", "M" + points.map(p => p.join(",")).join(" L"));
    path.setAttribute("fill", "none");
    path.setAttribute("stroke", "#26754c");
    path.setAttribute("stroke-width", "3");
    svg.append(path);
    const tickStride = Math.max(1, Math.ceil(rows.length / 7));
    for (let i = 0; i < points.length; i++) {
        const dot = document.createElementNS(NS, "circle");
        dot.setAttribute("cx", points[i][0]);
        dot.setAttribute("cy", points[i][1]);
        dot.setAttribute("r", "3");
        dot.setAttribute("fill", "#26754c");
        const title = document.createElementNS(NS, "title");
        title.textContent = rows[i].mese.slice(0, 7) + " · " + euro.format(rows[i].spesa_euro);
        dot.append(title);
        svg.append(dot);
        if (i === points.length - 1 || (i % tickStride === 0 && (i === 0 || points.length - 1 - i >= tickStride))) {
            const label = document.createElementNS(NS, "text");
            label.setAttribute("x", points[i][0] - 20);
            label.setAttribute("y", "205");
            label.textContent = rows[i].mese.slice(0, 7);
            svg.append(label);
        }
    }
    root.append(svg);
}

function numeric(key, label, currency = false) {
    return { key, label, numeric: true, format: currency ? euro.format : decimal.format };
}

async function authorizationSearch(reset = true, signal) {
    const version = ++authorizationVersion;
    if (reset) {
        authorizationOffset = 0;
        authorizationRows = [];
        document.querySelector("#more-authorizations").hidden = true;
    }
    const params = subset(filters(), ["al", "struttura"]);
    if (document.querySelector("#principle").value.trim()) params.set("principio", document.querySelector("#principle").value.trim());
    if (document.querySelector("#indication").value.trim()) params.set("indicazione", document.querySelector("#indication").value.trim());
    params.set("offset", authorizationOffset);
    params.set("limit", 50);
    const rows = await get("/api/autorizzazioni", params, signal);
    if (version !== authorizationVersion) return;
    authorizationRows.push(...rows);
    authorizationOffset += rows.length;
    table("#authorization-table", authorizationRows, [
        { key: "struttura", label: "Struttura" }, { key: "principio", label: "Principio attivo" },
        { key: "indicazione_codice", label: "Indicazione" },
        { key: "data_inizio", label: "Dal", format: v => v.slice(0, 10) },
        { key: "data_fine", label: "Al", format: v => v.slice(0, 10) },
        { key: "atto_id", label: "Atto", link: true },
    ]);
    document.querySelector("#more-authorizations").hidden = rows.length < 50;
}

async function refresh(event) {
    event?.preventDefault();
    if (!form.checkValidity()) {
        form.closest("details").open = true;
        form.reportValidity();
        return;
    }
    const params = filters();
    if (params.get("dal") > params.get("al")) {
        form.closest("details").open = true;
        showError("La data iniziale deve precedere la data finale.");
        return;
    }
    controller?.abort();
    controller = new AbortController();
    const current = controller;
    const signal = current.signal;
    const submit = form.querySelector('button[type="submit"]');
    submit.disabled = true;
    document.querySelector("#error").hidden = true;
    document.querySelector("#status").textContent = "Aggiornamento delle analisi…";
    clearResults();
    const group = document.querySelector("#group").value;
    const complianceGroup = document.querySelector("#compliance-group").value;
    try {
        const [kpi, patients, spending, timeline, compliance, receipts, registries, dispensing] = await Promise.all([
            get("/api/indicatori", params, signal),
            get("/api/pazienti-spesa", new URLSearchParams([...params, ["gruppo", group]]), signal),
            get("/api/spesa", params, signal),
            get("/api/andamento", params, signal),
            get("/api/conformita", new URLSearchParams([...params, ["gruppo", complianceGroup]]), signal),
            get("/api/recepimenti", subset(params, ["dal", "al", "area"]), signal),
            get("/api/registri", subset(params, ["al", "struttura"]), signal),
            get("/api/erogazioni-struttura", params, signal),
        ]);
        if (current !== controller) return;
        table("#dispensing-table", dispensing, [
            { key: "principio", label: "Principio attivo" }, numeric("erogazioni", "Erogazioni"),
            numeric("confezioni", "Confezioni"), { key: "ultima_erogazione", label: "Ultima erogazione", format: value => value?.slice(0, 10) },
            numeric("giorni_prescrizione_erogazione", "Giorni medi dalla prescrizione")
        ]);
        document.querySelector("#kpi-pazienti").textContent = integer.format(kpi.pazienti_attivi);
        document.querySelector("#kpi-piani").textContent = integer.format(kpi.piani_attivi);
        document.querySelector("#kpi-spesa").textContent = euro.format(kpi.spesa_euro);
        document.querySelector("#kpi-erogazioni").textContent = integer.format(kpi.erogazioni);
        document.querySelector("#patients-heading").textContent = group === "asl"
            ? "Spesa per ASL di residenza" : "Spesa per struttura prescrivente";
        bars("#patients-chart", patients, "gruppo", "spesa_euro", euro.format);
        table("#patients-table", patients, [
            { key: "gruppo", label: group === "asl" ? "ASL" : "Struttura" },
            numeric("pazienti_attivi", "Attivi"), numeric("pazienti_periodo", "Con erogazioni"),
            numeric("spesa_euro", "Spesa", true), numeric("media_paziente", "Media", true),
        ]);
        bars("#spending-chart", spending, "principio", "spesa_euro", euro.format);
        table("#spending-table", spending, [
            { key: "principio", label: "Principio attivo" }, { key: "area", label: "Area" },
            numeric("spesa_euro", "Spesa", true), numeric("quota_percento", "Quota %"),
        ]);
        const byPrinciple = new Map();
        for (const row of spending) byPrinciple.set(row.principio, (byPrinciple.get(row.principio) || 0) + row.spesa_euro);
        const values = [...byPrinciple.values()].sort((a, b) => b - a);
        const total = values.reduce((a, b) => a + b, 0);
        document.querySelector("#concentration").textContent = "Top 5 · " + (total ? decimal.format(100 * values.slice(0, 5).reduce((a, b) => a + b, 0) / total) + "%" : "—");
        lineChart(timeline);
        table("#timeline-table", timeline, [
            { key: "mese", label: "Mese", format: v => v.slice(0, 7) },
            numeric("erogazioni", "Erogazioni"), numeric("spesa_euro", "Spesa", true),
            numeric("piani_emessi", "Piani emessi"), numeric("piani_in_scadenza", "In scadenza"),
        ]);
        bars("#compliance-chart", compliance, "gruppo", "percentuale_erogazioni", v => decimal.format(v) + "%");
        table("#compliance-table", compliance, [
            { key: "gruppo", label: complianceGroup === "asl" ? "ASL" : "Struttura" },
            numeric("piani", "Piani"), numeric("piani_non_conformi", "Non conformi"),
            numeric("percentuale_piani", "% piani"), numeric("erogazioni", "Erogazioni"),
            numeric("erogazioni_non_conformi", "Non conformi"),
            numeric("percentuale_erogazioni", "% erogazioni"),
            numeric("fuori_piano", "Fuori validità"), numeric("senza_autorizzazione", "Senza autorizzazione"),
        ]);
        document.querySelector("#orphan-note").textContent = integer.format(kpi.orfane) + " erogazioni orfane nel periodo, esposte separatamente dai tassi per ASL e struttura.";
        bars("#receipts-chart", receipts, "area", "media_giorni", v => decimal.format(v) + " gg");
        table("#receipts-table", receipts, [
            { key: "area", label: "Area terapeutica" },
            numeric("osservazioni", "Coppie"), numeric("media_giorni", "Media giorni"),
            numeric("minimo", "Min."), numeric("massimo", "Max."),
        ]);
        const counts = new Map();
        for (const row of registries) counts.set(row.stato, (counts.get(row.stato) || 0) + 1);
        const summaries = document.querySelector("#registries-summary");
        for (const [name, count] of counts) summaries.append(element("span", name.replaceAll("_", " ") + " · " + count, "badge"));
        table("#registries-table", registries, [
            { key: "struttura", label: "Struttura" }, { key: "registro_codice", label: "Registro" },
            { key: "stato", label: "Confronto" },
        ]);
        const from = dateLabel.format(new Date(params.get("dal") + "T12:00:00"));
        const observed = dateLabel.format(new Date(params.get("al") + "T12:00:00"));
        const selected = ["area", "struttura", "asl"]
            .map(key => form.elements[key].selectedOptions[0])
            .filter(option => option?.value)
            .map(option => option.textContent);
        document.querySelector("#active-filters").textContent = selected.join(" · ") || "Tutte le aree, strutture e ASL";
        document.querySelector("#observed-date").textContent = observed;
        document.querySelector("#status").textContent = `${from} – ${observed} · Dati clinici sintetici`;
        document.querySelector("#connection").textContent = "Oracle connesso";
        document.querySelector("#connection").classList.remove("error");

        try {
            await authorizationSearch(true, signal);
        } catch (error) {
            if (error.name !== "AbortError" && current === controller) showAuthorizationError(error);
        }
    } catch (error) {
        if (error.name !== "AbortError" && current === controller) showError(error.message);
    } finally {
        if (current === controller) submit.disabled = false;
    }
}

function showAuthorizationError(error) {
    document.querySelector("#authorization-table").replaceChildren(
        element("p", "Autorizzazioni non disponibili. " + error.message, "empty")
    );
}

function showError(message) {
    const box = document.querySelector("#error");
    box.hidden = false;
    box.replaceChildren(element("span", message));
    const link = element("a", "Verifica stato Oracle ↗");
    link.href = "/api/ready";
    link.target = "_blank";
    link.rel = "noopener";
    box.append(link);
    document.querySelector("#status").textContent = "Analisi non disponibili. Apri i filtri per riprovare.";
    document.querySelector("#connection").textContent = "Oracle da collegare";
    document.querySelector("#connection").classList.add("error");
}

async function initialize() {
    const access = document.querySelector("#analytics-access");
    try {
        const verification = await fetch("/api/analisi/accesso", { cache: "no-store" });
        if (!verification.ok) {
            document.querySelector("#analytics-access-message").textContent = verification.status === 401
                ? "Accedi con il profilo verificato della struttura." : verification.status === 403
                ? "Questa scrivania richiede il ruolo Direttore di struttura o Amministratore e la protezione richiesta per il profilo."
                : "Verifica dei permessi momentaneamente indisponibile.";
            return;
        }
        const data = await get("/api/filtri");
        if (data.warehouse?.aggiornato_il) {
            const refresh = document.querySelector("#warehouse-refresh");
            const when = new Intl.DateTimeFormat("it-IT", {
                dateStyle: "medium", timeStyle: "short", timeZone: "Europe/Rome",
            }).format(new Date(data.warehouse.aggiornato_il));
            refresh.textContent = `Archivio analitico aggiornato il ${when} (ora italiana). Alimenta spesa, andamento e conformità.`;
            refresh.hidden = false;
        }
        for (const row of data.aree) {
            const option = element("option", row.area);
            option.value = row.area;
            document.querySelector("#area").append(option);
        }
        for (const row of data.strutture) {
            const option = element("option", row.denominazione);
            option.value = row.codice;
            document.querySelector("#struttura").append(option);
        }
        for (const row of data.asl) {
            const option = element("option", row.asl);
            option.value = row.asl;
            document.querySelector("#asl").append(option);
        }
        const shared = new URLSearchParams(location.search);
        for (const key of ["struttura", "area", "asl", "dal", "al"]) {
            const value = shared.get(key);
            const input = form.elements.namedItem(key);
            if (value && input) input.value = value;
        }
        if (data.struttura_autorizzata) {
            const selection = document.querySelector("#struttura");
            selection.value = data.struttura_autorizzata;
            for (const option of [...selection.options]) if (option.value !== selection.value) option.remove();
            document.querySelector("#analytics-structure").textContent = selection.selectedOptions[0].textContent;
            document.querySelector("#qualita").hidden = true;
            document.querySelector('a[href="#qualita"]').hidden = true;
        }
        const quality = await get("/api/qualita");
        table("#sources-table", quality.fonti, [{ key: "file_name", label: "Nome del file" }, numeric("righe", "Righe")]);
        table("#issues-table", quality.anomalie, [{ key: "code", label: "Anomalia" }, numeric("righe", "Righe")]);
        access.hidden = true;
        document.querySelector("#contenuto").hidden = false;
    } catch (error) {
        document.querySelector("#analytics-access-message").textContent = "Le analisi non sono disponibili. Riprova tra poco.";
        return;
    }
    await refresh();
}

form.addEventListener("submit", refresh);
document.querySelector("#group").addEventListener("change", refresh);
document.querySelector("#compliance-group").addEventListener("change", refresh);
document.querySelector("#authorization-search").addEventListener("submit", async event => {
    event.preventDefault();
    try { await authorizationSearch(); } catch (error) { showAuthorizationError(error); }
});
document.querySelector("#more-authorizations").addEventListener("click", async event => {
    const button = event.currentTarget;
    button.disabled = true;
    try { await authorizationSearch(false); } catch (error) { showAuthorizationError(error); }
    finally { button.disabled = false; }
});
initialize();
