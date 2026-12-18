"use strict";
const $ = (selector, root = document) => root.querySelector(selector);
const state = {
  account: null,
  tab: null,
  busy: false,
  accountVersion: 0,
  centerVersion: 0,
  centerOffset: 0,
};
const roles = {
  member: "Utente",
  patient: "Profilo paziente verificato",
  pharmacist: "Farmacista",
  clinician: "Medico ospedaliero",
  reviewer: "Revisore degli atti · farmacista o altro professionista verificato",
  director: "Direttore di struttura",
  admin: "Amministratore",
  system_demo: "Sistemista · dimostrazione",
};
const ticketStates = {
  open: "Aperta",
  triaged: "Valutata",
  in_progress: "In lavorazione",
  resolved: "Risolta",
  closed: "Chiusa",
};
const reviewStates = { draft: "Bozza", submitted: "In revisione", approved: "Approvata", rejected: "Respinta", pending: "In attesa" };
const sourceMethods = { "pdf-text": "testo del PDF", tesseract: "riconoscimento del testo", "tesseract-ita": "riconoscimento del testo" };
const searchSections = {
  pharmacy: { label: "Farmacie e medicinali", path: "/farmacie" },
  research: { label: "Studi clinici e farmaci in sviluppo", path: "/ricerca" },
};

function searchLink(section, query) {
  return section.path + "#q=" + encodeURIComponent(query);
}

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined && text !== null) node.textContent = text;
  if (className) node.className = className;
  return node;
}
function notice(message, error = false) {
  const target = $("#notice");
  target.textContent = message;
  target.classList.toggle("error", error);
  target.hidden = false;
  clearTimeout(notice.timer);
  notice.timer = setTimeout(
    () => {
      target.hidden = true;
    },
    error ? 15000 : 7000,
  );
}
function csrf() {
  return decodeURIComponent(
    document.cookie
      .split("; ")
      .find((v) => v.startsWith("health_csrf="))
      ?.split("=")
      .slice(1)
      .join("=") || "",
  );
}
async function api(path, method = "GET", body, signal) {
  const options = { method, credentials: "same-origin", headers: {} };
  if (signal) options.signal = signal;
  if (body !== undefined) {
    options.body = JSON.stringify(body);
    options.headers["Content-Type"] = "application/json";
  }
  if (method !== "GET") options.headers["X-CSRF-Token"] = csrf();
  const response = await fetch(path, options);
  const result = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = Array.isArray(result.detail)
      ? result.detail.map((v) => v.msg).join(". ")
      : result.detail;
    const error = new Error(
      detail || `Richiesta non riuscita (${response.status})`,
    );
    error.status = response.status;
    throw error;
  }
  return result;
}
function safe(action) {
  return async (event) => {
    try {
      await action(event);
    } catch (error) {
      if (error.name !== "AbortError") notice(error.message, true);
    }
  };
}
function button(text, action, secondary = true) {
  const node = el("button", text, secondary ? "secondary" : "");
  node.type = "button";
  node.addEventListener("click", safe(action));
  return node;
}
function link(text, href, className = "text-link") {
  const node = el("a", text, className);
  node.href = href;
  return node;
}
function empty(target, text) {
  target.append(el("p", text, "empty"));
}
function date(value) {
  return value
    ? new Date(value).toLocaleDateString("it-IT")
    : "Non disponibile";
}
function field(form, labelText, name, type = "text", required = true) {
  const label = el("label", labelText);
  const input = document.createElement(
    type === "textarea" ? "textarea" : type === "select" ? "select" : "input",
  );
  if (input.tagName === "INPUT") input.type = type;
  input.name = name;
  input.required = required;
  if (input.tagName === "TEXTAREA") input.rows = 4;
  label.append(input);
  form.append(label);
  return input;
}
function option(select, label, value) {
  const node = el("option", label);
  node.value = value;
  select.append(node);
}
function formSubmit(form, text, callback) {
  const submit = el("button", text);
  submit.type = "submit";
  form.append(submit);
  form.addEventListener(
    "submit",
    safe(async (event) => {
      event.preventDefault();
      submit.disabled = true;
      try {
        await callback(Object.fromEntries(new FormData(form)));
      } finally {
        submit.disabled = false;
      }
    }),
  );
}
const tableLabels = {
  id: "Identificativo", file_name: "Nome del file", row_number: "Numero di riga",
  loaded_at: "Data e ora di caricamento", reference_date: "Data di riferimento",
  action: "Operazione", created_at: "Data e ora", resource_key: "Riferimento",
  detail: "Dettaglio", province: "Provincia", municipality: "Comune", legal_nature: "Natura giuridica",
  sesso: "Sesso", data_nascita: "Data di nascita", comune: "Comune", asl: "ASL",
  data_diagnosi: "Data della diagnosi", icd: "Codice ICD-10", descrizione: "Descrizione",
  area: "Area terapeutica", codice: "Codice", posologia: "Posologia",
  data_emissione: "Emissione", data_scadenza: "Scadenza", struttura: "Struttura",
  principio: "Principio attivo", data_visita: "Data della visita", scala: "Scala",
  valore_testo: "Valore",
};
const dateOnly = new Intl.DateTimeFormat("it-IT", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
const dateTime = new Intl.DateTimeFormat("it-IT", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
const dateTimeAsIs = new Intl.DateTimeFormat("it-IT", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit", timeZone: "UTC" });
function cellText(value) {
  if (value === null || value === undefined) return "Non disponibile";
  if (typeof value === "object") return JSON.stringify(value);
  const text = String(value);
  // Date senza ora (anche con mezzanotte esplicita): giorno, mese e anno.
  const day = text.match(/^(\d{4})-(\d{2})-(\d{2})(?:T00:00:00(?:\.0+)?)?$/);
  if (day) {
    const date = new Date(Date.UTC(+day[1], +day[2] - 1, +day[3]));
    if (date.getUTCMonth() === +day[2] - 1 && date.getUTCDate() === +day[3]) return dateOnly.format(date);
    return text;
  }
  // Istanti con fuso orario: data e ora locali.
  if (/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:?\d{2})$/.test(text)) {
    const instant = new Date(text);
    if (!Number.isNaN(instant.getTime())) return dateTime.format(instant);
  }
  // Data e ora senza fuso: mostrate così come arrivano, senza conversione.
  const naive = text.match(/^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})(?::\d{2}(?:\.\d+)?)?$/);
  if (naive) {
    const date = new Date(Date.UTC(+naive[1], +naive[2] - 1, +naive[3], +naive[4], +naive[5]));
    if (date.getUTCMonth() === +naive[2] - 1 && date.getUTCDate() === +naive[3] && date.getUTCHours() === +naive[4])
      return dateTimeAsIs.format(date);
  }
  return text;
}
function columnLabel(column) {
  const label = tableLabels[column] || column.replaceAll("_", " ");
  return label.charAt(0).toUpperCase() + label.slice(1);
}
function table(rows) {
  const wrapper = el("div", null, "result-scroll");
  if (!rows.length) {
    empty(
      wrapper,
      "Nessun risultato per questi criteri. I dati disponibili potrebbero essere incompleti.",
    );
    return wrapper;
  }
  const columns = Object.keys(rows[0]);
  const node = document.createElement("table");
  const heading = document.createElement("tr");
  for (const column of columns) {
    const th = el("th", columnLabel(column));
    th.scope = "col";
    heading.append(th);
  }
  const head = document.createElement("thead");
  head.append(heading);
  node.append(head);
  const body = document.createElement("tbody");
  for (const row of rows) {
    const tr = document.createElement("tr");
    for (const column of columns) {
      const value = row[column];
      const cell = el("td", cellText(value));
      if (
        column === "atto_id" &&
        Number.isInteger(Number(value)) &&
        Number(value) > 0
      ) {
        cell.replaceChildren(
          link(
            "Atto " + value + " ↗",
            "/api/atti/" + Number(value) + "/documento",
          ),
        );
      }
      tr.append(cell);
    }
    body.append(tr);
  }
  node.append(body);
  wrapper.append(node);
  return wrapper;
}
$(".skip").addEventListener("click", (event) => {
  event.preventDefault();
  $("#main").focus({ preventScroll: true });
  $("#main").scrollIntoView();
});

async function route(event) {
  if (location.hash === "#account") history.replaceState(history.state, "", "#personal");
  const requested = location.hash.slice(1).split("?")[0] || "home";
  const destination = requested === "assistant" ? "centers" : requested;
  const page = ["home", "centers", "personal", "updates"].includes(destination) ? destination : "home";
  if (page === "home") {
    location.replace("/");
    return;
  }
  document.querySelectorAll("[data-page]").forEach((section) => {
    section.hidden = section.dataset.page !== page;
  });
  if (event?.type === "hashchange") window.scrollTo(0, 0);
  if (page !== "personal") {
    ++state.accountVersion;
    $("#personal-content").replaceChildren();
    $("#login-form").reset();
    $("#register-form").reset();
  }
  if (page !== "updates") { const updates = $("#publication-updates"); updates.dataset.publicationVersion = String(Number(updates.dataset.publicationVersion || 0) + 1); }
  if (page === "updates") {
    const target = $("#publication-updates");
    const loading = el("p", "Caricamento delle versioni…", "muted");
    loading.setAttribute("role", "status");
    target.replaceChildren(loading);
    try {
      await renderPublicationRegistry(target);
    } finally {
      loading.remove();
    }
  }
  if (page === "centers") await loadCenters();
  if (page === "personal") await loadAccount();
}
async function loadCenters(append = false) {
  const version = ++state.centerVersion;
  const q = new FormData($("#center-search")).get("q") || "";
  const offset = append ? state.centerOffset + 30 : 0;
  const data = await api(
    "/api/catalog/centers?q=" + encodeURIComponent(q) + "&offset=" + offset,
  );
  if (version !== state.centerVersion) return;
  state.centerOffset = data.offset;
  const target = $("#center-results");
  if (!append) target.replaceChildren();
  $("#center-more")?.remove();
  $("#center-status").textContent =
    `${data.total} sedi trovate. Fonte: Ministero della Salute, ${date(data.source.reference_date)}. ${data.source.region_rows} sedi / ${data.source.distinct_structures} codici struttura in Campania nella versione importata.`;
  for (const row of data.items) {
    const card = el("article", null, "surface");
    card.append(
      el("span", row.legal_nature || row.type_label, "eyebrow"),
      el("h2", row.site_name),
    );
    if (row.site_name !== row.organization_name)
      card.append(el("p", row.organization_name, "muted"));
    card.append(el("p", row.type_label, "muted"));
    card.append(
      el(
        "p",
        [row.address, row.postal_code, row.municipality, row.province]
          .filter(Boolean)
          .join(" · "),
        "muted",
      ),
    );
    const actions = el("div", null, "actions");
    actions.append(link("Fonte ufficiale ↗", data.source.url));
    if (row.address && row.municipality)
      actions.append(
        link(
          "Indicazioni ↗",
          "https://www.google.com/maps/search/?api=1&query=" +
            encodeURIComponent(
              [row.site_name, row.address, row.municipality].join(", "),
            ),
        ),
      );
    if (row.phone) {
      const phone = row.phone.replace(/[^+0-9]/g, "");
      if (phone.length >= 6)
        actions.append(link("Telefono ↗", "tel:" + phone));
    }
    actions.append(
      button("Salva", async () => {
        await api("/api/portal/saved", "POST", {
          kind: "structure",
          label: row.site_name,
          payload: {
            source: "ministero",
            site_key: row.site_key,
            name: row.site_name,
          },
        });
        notice("Centro salvato nel tuo spazio.");
      }),
    );
    card.append(
      actions,
      el(
        "p",
        "Codice " +
          row.structure_code +
          (row.subcode ? " / sede " + row.subcode : "") +
          " · riga fonte " +
          row.source_row_number,
        "muted",
      ),
    );
    target.append(card);
  }
  if (!data.items.length)
    empty(
      target,
      "Nessuna sede trovata. Prova una denominazione o un comune diverso.",
    );
  if (data.offset + data.items.length < data.total) {
    const more = button("Carica altre sedi", async () => {
      more.disabled = true;
      try {
        await loadCenters(true);
      } finally {
        more.disabled = false;
      }
    });
    more.id = "center-more";
    target.after(more);
  }
}
$("#center-search").addEventListener(
  "submit",
  safe(async (event) => {
    event.preventDefault();
    await loadCenters();
  }),
);
const registrationForm = $("#register-form");
const registrationError = $("#register-error");
const profileGuides = {
  patient: "Per collegare il tuo profilo sanitario dimostrativo, chiedi all’amministratore un invito per il profilo Paziente.",
  pharmacist: "Per accedere alla scrivania farmacia, chiedi all’amministratore un invito per il profilo Farmacista.",
  clinician: "Per accedere alla scrivania clinica, chiedi all’amministratore un invito per il profilo Medico ospedaliero.",
  reviewer: "Per accedere alla scrivania degli atti regionali, chiedi all’amministratore un invito come Revisore.",
  director: "Per aprire le analisi della tua struttura, chiedi all’amministratore un invito per il profilo Direttore.",
};
let registrationInterest;
registrationForm.addEventListener("input", () => { registrationError.hidden = true; });
registrationForm.addEventListener("reset", () => { registrationError.hidden = true; });

for (const kind of ["login", "register"]) {
  $("#" + kind + "-form").addEventListener(
    "submit",
    safe(async (event) => {
      event.preventDefault();
      const submit = $("button", event.target);
      submit.disabled = true;
      try {
        const data = Object.fromEntries(new FormData(event.target));
        if (kind === "register") {
          registrationError.hidden = true;
          data.invite = data.invite.trim() || null;
        }
        const result = await api("/api/portal/" + kind, "POST", data);
        if (kind === "register") {
          if (result.role === "member" && Object.hasOwn(profileGuides, data.profile)) {
            const key = "health-profile-interest:" + result.id;
            registrationInterest = { key, profile: data.profile };
            try { localStorage.setItem(key, data.profile); } catch { /* La guida resta disponibile nella sessione. */ }
          }
          if (["clinician", "reviewer", "director", "admin"].includes(result.role))
            state.tab = "security";
        }
        event.target.reset();
        await loadAccount();
        if (state.account) notice("Il tuo spazio è pronto.");
      } catch (error) {
        if (kind !== "register") throw error;
        registrationError.textContent = error.message;
        registrationError.hidden = false;
      } finally {
        submit.disabled = false;
      }
    }),
  );
}
async function loadAccount() {
  window.healthAssistant?.reset();
  const version = ++state.accountVersion;
  state.account = null;
  $("#personal-content").replaceChildren();
  $("#personal-intro").hidden = false;
  $("#personal-area").hidden = true;
  $("#auth-forms").hidden = true;
  let status = $("#account-status");
  if (!status) {
    status = el("div");
    status.id = "account-status";
    status.setAttribute("role", "status");
    $("#auth-forms").before(status);
  }
  status.replaceChildren(el("p", "Verifica della sessione…", "muted"));
  try {
    const account = await api("/api/portal/me");
    if (version !== state.accountVersion) return;
    state.account = account;
  } catch (error) {
    if (version !== state.accountVersion) return;
    if (error.status !== 401) {
      status.replaceChildren(
        el(
          "p",
          "Area personale momentaneamente non disponibile. La sessione sarà verificata alla ripresa.",
          "muted",
        ),
        button("Riprova", loadAccount),
      );
      return;
    }
  }
  status.replaceChildren();
  $("#personal-intro").hidden = !!state.account;
  $("#auth-forms").hidden = !!state.account;
  $("#personal-area").hidden = !state.account;
  $("#recovery-panel").hidden = !!state.account;
  if (!state.account) return;
  window.dispatchEvent(new Event('health-account-change'));
  const dashboard = $("#director-dashboard");
  dashboard.hidden = !["director", "admin"].includes(state.account.role);
  $("#greeting").textContent = "Ciao, " + state.account.display_name + ".";
  $("#account-role").textContent = roles[state.account.role] + (state.account.demo_mode && state.account.role !== "system_demo" ? " · dimostrazione" : "");
  const guide = $("#account-profile-guide");
  const guideKey = "health-profile-interest:" + state.account.id;
  let interest = registrationInterest?.key === guideKey ? registrationInterest.profile : null;
  try { interest ??= localStorage.getItem(guideKey); } catch { /* Lo storage è facoltativo. */ }
  guide.textContent = Object.hasOwn(profileGuides, interest) ? profileGuides[interest] : "";
  guide.hidden = state.account.role !== "member" || !guide.textContent;
  const staffTab = $("#staff-tab");
  staffTab.hidden = !["admin", "reviewer", "pharmacist", "clinician", "director", "system_demo"].includes(state.account.role);
  staffTab.textContent = { reviewer: "Revisione atti", pharmacist: "Farmacia", system_demo: "Manutenzione" }[state.account.role] || "Scrivania";
  for (const tab of ["notifications", "tickets", "delegations", "security"])
    $(`[data-tab=${tab}]`).hidden = Boolean(state.account.demo_mode);
  $("[data-tab=audit]").hidden = staffTab.hidden || Boolean(state.account.demo_mode);
  $("[data-tab=clinical]").hidden = !state.account.patient_code;
  const defaultTab = state.account.demo_mode && state.account.patient_code ? "clinical" : staffTab.hidden ? "searches" : "staff";
  const selectedTab = state.tab && $("[data-tab=" + state.tab + "]");
  await renderTab(selectedTab && !selectedTab.hidden ? state.tab : defaultTab);
}
$("#logout").addEventListener(
  "click",
  safe(async () => {
    window.healthAssistant?.reset();
    ++state.accountVersion;
    state.account = null;
    $("#personal-content").replaceChildren();
    $("#personal-area").hidden = true;
    await api("/api/portal/logout", "POST");
    try { sessionStorage.setItem("health-logout-notice", "1"); } catch { /* Lo storage è facoltativo. */ }
    location.reload();
  }),
);
document.querySelectorAll("[data-tab]").forEach((node) =>
  node.addEventListener(
    "click",
    safe(() => renderTab(node.dataset.tab)),
  ),
);
async function renderTab(tab) {
  state.tab = tab;
  document.querySelectorAll("[data-tab]").forEach((node) => {
    if (node.dataset.tab === tab) node.setAttribute("aria-current", "page");
    else node.removeAttribute("aria-current");
  });
  const target = el("div");
  $("#personal-content").replaceChildren(target);
  target.append(el("p", "Caricamento…", "muted"));
  try {
    if (tab === "searches") renderSearches(target);
    if (tab === "saved") await renderSaved(target);
    if (tab === "tickets") await renderTickets(target);
    if (tab === "notifications") await renderNotifications(target);
    if (tab === "clinical") await renderClinical(target, state.account.id);
    if (tab === "delegations") await renderDelegations(target);
    if (tab === "audit") {
      const rows = await api("/api/portal/audit");
      target.replaceChildren(el("h2", "Chi ha consultato cosa."), table(rows));
    }
    if (tab === "staff") await renderStaff(target);
    if (tab === "security") await renderSecurity(target);
  } catch (error) {
    target.replaceChildren(el("p", error.message, "empty"));
  }
}
function renderSearches(target) {
  const form = el("form", null, "surface");
  const section = field(form, "Cerca in", "section", "select");
  for (const [value, { label }] of Object.entries(searchSections)) option(section, label, value);
  const query = field(form, "Farmaco, AIC o termine di ricerca", "query", "search");
  query.maxLength = 100;
  const open = el("button", "Cerca");
  open.type = "submit";
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const term = query.value.trim();
    if (term) location.assign(searchLink(searchSections[section.value], term));
  });
  const save = button("Salva ricerca", async () => {
    if (!form.reportValidity() || !query.value.trim()) return;
    save.disabled = true;
    try {
      await api("/api/portal/saved", "POST", {
        kind: "search",
        label: query.value.trim(),
        payload: { section: section.value, query: query.value.trim() },
      });
      notice("Ricerca aggiunta ai salvati.");
      if (target.isConnected) await renderTab("saved");
    } finally {
      save.disabled = false;
    }
  });
  form.append(open, save);
  save.hidden = Boolean(state.account.demo_mode);
  const destinations = el("nav", null, "actions");
  destinations.setAttribute("aria-label", "Consulta le sezioni");
  for (const { path, label } of Object.values(searchSections)) destinations.append(link(label, path));
  target.replaceChildren(el("h2", "Farmacie e ricerche"), destinations, form);
}

async function renderSaved(target) {
  const rows = await api("/api/portal/saved");
  target.replaceChildren(el("h2", "Da ritrovare, quando vuoi."));
  const alertControls = el("div");
  target.append(alertControls);
  if (!rows.length)
    empty(
      target,
      "Qui ritrovi i centri, le ricerche e le domande che salvi.",
    );
  for (const item of rows) {
    const row = el("article", null, "list-item");
    const labels = { alert: "Avvisi attivi", structure: "Struttura", question: "Domanda", search: "Ricerca" };
    row.append(el("span", labels[item.kind] || item.kind, "tag"), el("h3", item.label));
    let payload;
    try {
      payload =
        typeof item.payload === "string"
          ? JSON.parse(item.payload)
          : item.payload;
    } catch {
      payload = {};
    }
    if (!payload || typeof payload !== "object" || Array.isArray(payload))
      payload = {};
    if (item.kind === "alert" && payload.filter_version !== 1) {
      row.querySelector(".tag").textContent = "Filtro da aggiornare";
      row.append(el("p", "Ricrea questo filtro con struttura o principio per attivare gli avvisi verificati.", "muted"));
    }
    if (item.kind === "question")
      row.append(
        button("Riapri nell’assistente", () => {
          window.healthAssistant?.open(payload.text);
        }),
      );
    if (item.kind === "search" && Object.hasOwn(searchSections, payload.section) && typeof payload.query === "string")
      row.append(link("Riapri ricerca ↗", searchLink(searchSections[payload.section], payload.query)));
    if (item.kind === "structure")
      row.append(
        payload.source === "ministero"
          ? link(
              "Ritrova nel catalogo ↗",
              "/workspace?q=" +
                encodeURIComponent(payload.name || item.label) +
                "#centers",
            )
          : link(
              "Apri autorizzazioni ↗",
              "/?struttura=" +
                encodeURIComponent(payload.code) +
                "#autorizzazioni",
            ),
      );
    if (!state.account.demo_mode) row.append(
      button("Rimuovi", async () => {
        await api("/api/portal/saved/" + item.id, "DELETE");
        await renderSaved(target);
      }),
    );
    target.append(row);
  }
  try {
    if (!state.account.demo_mode) await renderAlertForm(alertControls, target);
  } catch {
    if (alertControls.isConnected)
      alertControls.append(el("p", "Creazione degli avvisi momentaneamente indisponibile.", "muted"));
  }
}
async function renderTickets(target) {
  const rows = await api("/api/portal/tickets");
  target.replaceChildren(el("h2", "Ogni richiesta, un seguito."));
  const grid = el("div", null, "content-grid");
  const form = el("form", null, "surface");
  form.append(el("h3", "Apri una richiesta"));
  const kind = field(form, "Categoria", "kind", "select");
  for (const [value, text] of Object.entries({
    bug: "Problema tecnico",
    data: "Correzione dati",
    support: "Assistenza",
    care: "Richiesta percorso",
    claim: "Verifica struttura",
  }))
    option(kind, text, value);
  field(form, "Titolo", "title").maxLength = 160;
  field(
    form,
    "Descrivi il problema, senza dati sanitari personali",
    "body",
    "textarea",
  ).maxLength = 12000;
  formSubmit(form, "Invia richiesta ↗", async (data) => {
    await api("/api/portal/tickets", "POST", data);
    await renderTickets(target);
    notice("Richiesta aperta.");
  });
  grid.append(form);
  const list = el("div");
  if (!rows.length) empty(list, "Non hai ancora richieste.");
  for (const item of rows) {
    const row = el("article", null, "list-item");
    row.append(
      el("span", ticketStates[item.state], "tag"),
      el("h3", item.title),
      el("p", date(item.updated_at), "muted"),
    );
    row.append(
      button("Apri conversazione", () => renderTicketDetail(target, item.id)),
    );
    list.append(row);
  }
  grid.append(list);
  target.append(grid);
}
async function renderTicketDetail(target, id) {
  const item = await api("/api/portal/tickets/" + id);
  target.replaceChildren(
    button("← Tutte le richieste", () => renderTickets(target)),
    el("h2", item.title),
  );
  target.append(
    el("span", ticketStates[item.state], "tag"),
    el("p", item.body),
  );
  for (const comment of item.comments) {
    const row = el("article", null, "list-item");
    row.append(
      el("p", comment.body),
      el("p", date(comment.created_at), "muted"),
    );
    target.append(row);
  }
  const form = el("form", null, "surface");
  field(form, "Aggiungi un messaggio", "body", "textarea").maxLength = 2000;
  formSubmit(form, "Invia messaggio", async (data) => {
    await api("/api/portal/tickets/" + id + "/comments", "POST", data);
    await renderTicketDetail(target, id);
  });
  target.append(form);
  if (
    ["admin", "reviewer"].includes(state.account.role) ||
    (state.account.role === "clinician" &&
      item.assigned_to === state.account.id)
  ) {
    const controls = el("div", null, "actions");
    for (const [value, text] of Object.entries(ticketStates).filter(
      ([key]) =>
        state.account.role !== "clinician" ||
        ["in_progress", "resolved"].includes(key),
    ))
      controls.append(
        button(text, async () => {
          await api("/api/portal/tickets/" + id, "PATCH", { state: value });
          await renderTicketDetail(target, id);
        }),
      );
    target.append(controls);
    if (["admin", "reviewer"].includes(state.account.role)) {
      const assign = el("form", null, "surface");
      field(assign, "Email operatore verificato", "email", "email");
      formSubmit(assign, "Assegna richiesta", async (data) => {
        const staff = await api(
          "/api/portal/staff?email=" + encodeURIComponent(data.email),
        );
        if (!staff.length) throw new Error("Operatore verificato non trovato.");
        await api("/api/portal/tickets/" + id, "PATCH", {
          state: item.state,
          assigned_to: staff[0].id,
        });
        await renderTicketDetail(target, id);
      });
      if (item.assigned_to)
        assign.append(
          button("Rimuovi assegnazione", async () => {
            await api("/api/portal/tickets/" + id, "PATCH", {
              state: item.state,
              assigned_to: null,
            });
            await renderTicketDetail(target, id);
          }),
        );
      target.append(assign);
    }
  }
}
async function renderClinical(target, id) {
  const ownerVersion = state.accountVersion;
  if (id === state.account.id && !state.account.patient_code) {
    target.replaceChildren(
      el("h2", "Un profilo verificato, prima di tutto."),
      el(
        "p",
        "Il tuo account non è associato a un paziente. L’amministratore può creare un invito collegato a un profilo dei dati sintetici. Non inserire cartelle reali in questo ambiente.",
        "muted",
      ),
    );
    return;
  }
  const data = await api("/api/portal/clinical/" + id);
  if (
    ownerVersion !== state.accountVersion ||
    !state.account ||
    location.hash !== "#personal"
  )
    return;
  target.replaceChildren(el("h2", data.name), el("p", data.dataset, "muted"));
  for (const [key, title] of [
    ["profile", "Profilo"],
    ["diagnoses", "Diagnosi sintetiche"],
    ["plans", "Piani terapeutici"],
    ["visits", "Visite"],
  ])
    target.append(el("h3", title), table(data[key]));
  target.append(el("h3", "Documenti privati"));
  for (const item of data.documents) {
    const row = el("article", null, "list-item");
    row.append(
      el("h3", item.title),
      el(
        "span",
        item.hidden ? "Oscurato" : "Visibile agli accessi autorizzati",
        "tag",
      ),
    );
    const download = link("Scarica PDF ↗", "/api/portal/documents/" + item.id);
    download.download = "atlante-del-farmaco.pdf";
    row.append(download);
    if (!data.restricted)
      row.append(
        button(item.hidden ? "Rendi visibile" : "Oscura", async () => {
          await api("/api/portal/documents/" + item.id, "PATCH", {
            hidden: !item.hidden,
          });
          await renderClinical(target, id);
        }),
      );
    target.append(row);
  }
  if (!data.documents.length)
    empty(target, "Nessun documento disponibile per questo accesso.");
  if (!data.restricted && !state.account.demo_mode) {
    const form = el("form", null, "surface");
    form.append(el("h3", "Carica un PDF sintetico"));
    field(form, "Titolo", "title").maxLength = 160;
    const file = field(form, "PDF fino a 5 MB", "file", "file");
    file.accept = "application/pdf";
    const visibility = field(form, "Visibilità", "hidden", "select");
    option(visibility, "Visibile agli accessi autorizzati", "false");
    option(visibility, "Oscurato: solo tu", "true");
    formSubmit(form, "Carica documento", async (values) => {
      const content = file.files[0];
      if (!content || content.size > 5 * 1024 * 1024)
        throw new Error("Scegli un PDF fino a 5 MB.");
      const encoded = await new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(String(reader.result).split(",")[1]);
        reader.onerror = reject;
        reader.readAsDataURL(content);
      });
      await api("/api/portal/documents", "POST", {
        title: values.title,
        content_base64: encoded,
        hidden: values.hidden === "true",
      });
      await renderClinical(target, id);
    });
    target.append(form);
  }
}
async function renderDelegations(target) {
  const account = state.account;
  const version = state.accountVersion;
  const current = () => target.isConnected && state.accountVersion === version && state.account?.id === account?.id;
  if (!account) return;
  const rows = await api("/api/portal/delegations");
  if (!current()) return;
  target.replaceChildren(
    el("h2", "Deleghe"),
    el("p", "Con una delega puoi autorizzare una persona di fiducia a consultare il tuo profilo sanitario dimostrativo, per esempio per aiutarti a leggere un piano terapeutico. Ognuno accede con il proprio account. La persona delegata può consultare i dati e i documenti visibili, ma non può modificarli né vedere i documenti che hai oscurato."),
  );
  if (!account.patient_code)
    target.append(el("p", "Con questo account puoi ricevere una delega. Per concederla ti serve un profilo paziente verificato, che puoi attivare con un invito dell’amministratore.", "muted"));

  const pairing = el("section", null, "surface");
  const receiveSteps = el("ol");
  receiveSteps.append(
    el("li", "Premi «Genera codice». Il codice dura 15 minuti e si usa una sola volta."),
    el("li", "Copia il codice e condividilo in privato con chi ti vuole delegare, insieme all’indirizzo email con cui accedi all’Atlante del farmaco."),
    el("li", "Quando l’altra persona ha confermato, riapri «Deleghe». In «Le tue deleghe», seleziona «Consulta profilo autorizzato» sulla delega ricevuta."),
  );
  pairing.append(
    el("h3", "Come ricevere una delega"),
    receiveSteps,
  );
  const result = el("div");
  result.hidden = true;
  const code = field(result, "Il tuo codice di collegamento", "pairing_code");
  code.readOnly = true;
  code.autocomplete = "off";
  code.spellcheck = false;
  const expiry = el("p", null, "muted");
  expiry.setAttribute("role", "status");
  let pairingBusy = false;
  function setPairingBusy(value) {
    pairingBusy = value;
    generate.disabled = value;
    cancel.disabled = value;
    copy.disabled = value;
  }
  const copy = button("Copia codice", async () => {
      if (pairingBusy || !current() || !pairing.isConnected || !code.value) return;
      try {
        await navigator.clipboard.writeText(code.value);
        if (current() && pairing.isConnected) notice("Codice copiato. Condividilo soltanto con la persona interessata.");
      } catch {
        if (current() && pairing.isConnected) {
          code.focus();
          code.select();
          notice("Seleziona e copia il codice dal campo.");
        }
      }
    });
  const cancel = button("Annulla codice", async () => {
      if (pairingBusy || !current() || !pairing.isConnected) return;
      setPairingBusy(true);
      try {
        await api("/api/portal/delegations/pairing", "DELETE");
        if (!current() || !pairing.isConnected) return;
        code.value = "";
        result.hidden = true;
        notice("Codice annullato.");
      } finally {
        setPairingBusy(false);
      }
    });
  result.append(expiry, copy, cancel);
  const generate = button("Genera codice", async () => {
    if (pairingBusy || !current() || !pairing.isConnected) return;
    setPairingBusy(true);
    code.value = "";
    result.hidden = true;
    try {
      const issued = await api("/api/portal/delegations/pairing", "POST");
      if (!current() || !pairing.isConnected) return;
      code.value = issued.code;
      expiry.textContent = "Valido fino alle " + new Date(issued.expires_at).toLocaleTimeString("it-IT", { hour: "2-digit", minute: "2-digit" }) + ". Se generi un altro codice, questo perde validità.";
      result.hidden = false;
    } finally {
      setPairingBusy(false);
    }
  });
  pairing.append(generate, result);
  target.append(pairing);

  if (account.patient_code) {
    const form = el("form", null, "surface");
    const grantSteps = el("ol");
    grantSteps.append(
      el("li", "Chiedi alla persona di aprire «Deleghe» dal proprio account dell’Atlante del farmaco e di condividerti in privato il codice generato e la sua email."),
      el("li", "Inserisci qui l’email e il codice che hai ricevuto. Se il codice è scaduto, chiedine uno nuovo."),
      el("li", "Scegli per quanti giorni concedere l’accesso, da 1 a 90, e premi «Crea delega»."),
      el("li", "Controlla «Le tue deleghe». L’accesso termina alla scadenza e puoi interromperlo prima con «Revoca subito»."),
    );
    form.append(el("h3", "Come concedere una delega"), grantSteps);
    field(form, "Email dell’account delegato", "email", "email");
    const recipientCode = field(form, "Codice ricevuto dal destinatario", "recipient_code");
    recipientCode.minLength = 43;
    recipientCode.maxLength = 43;
    recipientCode.pattern = "[A-Za-z0-9_-]{43}";
    recipientCode.autocomplete = "off";
    recipientCode.spellcheck = false;
    recipientCode.addEventListener("change", () => { recipientCode.value = recipientCode.value.trim(); });
    const days = field(form, "Durata in giorni (1–90)", "days", "number");
    days.min = 1;
    days.max = 90;
    days.value = 7;
    formSubmit(form, "Crea delega", async (data) => {
      data.days = Number(data.days);
      await api("/api/portal/delegations", "POST", data);
      recipientCode.value = "";
      if (current()) await renderDelegations(target);
    });
    target.append(form);
  }
  target.append(el("h3", "Le tue deleghe"));
  if (!rows.length) empty(target, "Nessuna delega presente.");
  for (const item of rows) {
    const row = el("article", null, "list-item");
    const unexpired = !item.revoked_at && new Date(item.expires_at + "Z") > new Date();
    const active = unexpired && !!item.recipient_confirmed;
    row.append(
      el("h3", item.owner_id === account.id ? "Delega a " + item.display_name : "Delega ricevuta"),
      el("p", item.revoked_at ? "Revocata" : !item.recipient_confirmed ? "Richiede un nuovo collegamento con il destinatario. L’accesso è sospeso." : "Scadenza: " + date(item.expires_at), "muted"),
    );
    if (unexpired && item.owner_id === account.id)
      row.append(button("Revoca subito", async () => {
        await api("/api/portal/delegations/" + item.id, "DELETE");
        if (current()) await renderDelegations(target);
      }));
    if (active && item.delegate_id === account.id)
      row.append(button("Consulta profilo autorizzato", () => renderClinical(target, item.owner_id)));
    target.append(row);
  }
}

function renderSourceReader(target) {
  const details = el("details");
  details.append(el("summary", "Consulta gli atti originali: pagine, testo e OCR"));
  const panel = el("section", null, "surface");
  panel.append(el("p", "Confronta sempre il testo automatico con l’anteprima. L’OCR può sbagliare nomi, codici e date.", "muted"));
  const search = el("form");
  const query = field(search, "Cerca per protocollo, oggetto o file", "q", "search", false);
  const listing = el("div");
  const viewer = el("article", null, "surface");
  let offset = 0;
  let revision = 0;
  const accountVersion = state.accountVersion;
  const current = (version) => panel.isConnected && state.accountVersion === accountVersion && revision === version;
  async function load() {
    const version = ++revision;
    const data = await api("/api/portal/sources?q=" + encodeURIComponent(query.value) + "&offset=" + offset);
    if (!current(version)) return;
    listing.replaceChildren();
    viewer.replaceChildren();
    if (!data.items.length) empty(listing, "Nessun atto trovato.");
    for (const item of data.items) {
      const row = el("article", null, "list-item");
      row.append(el("h3", item.protocollo || "Atto " + item.id), el("p", item.oggetto || item.file_origine));
      row.append(button("Apri pagine", async () => {
        const selection = ++revision;
        const metadata = await api("/api/portal/sources/" + item.id + "/metadata");
        if (!current(selection)) return;
        viewer.replaceChildren(el("h3", item.protocollo || "Atto " + item.id));
        viewer.append(el("p", metadata.source_path, "muted"), el("p", metadata.pages + " pagine · SHA-256 " + metadata.sha256, "source-hash"));
        const controls = el("form");
        const page = field(controls, "Pagina", "page", "number");
        page.min = "1"; page.max = String(metadata.pages); page.value = "1";
        const output = el("div");
        async function read(operation) {
          const number = Number(page.value);
          if (!Number.isInteger(number) || number < 1 || number > metadata.pages) throw new Error("Scegli una pagina presente nel documento.");
          const requestVersion = ++revision;
          output.replaceChildren(el("p", "Lettura della pagina in corso…", "muted"));
          let data;
          try {
            data = await api("/api/portal/sources/" + item.id + "/pages/" + number + "/" + operation);
          } catch (error) {
            if (current(requestVersion)) output.replaceChildren(el("p", error.message, "muted"));
            throw error;
          }
          if (!current(requestVersion)) return;
          output.replaceChildren(el("p", "Atto " + item.id + " · pagina " + number + " · " + (sourceMethods[data.method] || "lettura della pagina"), "muted"));
          if (operation === "render") {
            const image = el("img", null, "source-page");
            image.src = "data:image/png;base64," + data.png_base64;
            image.alt = "Pagina " + number + " dell’atto " + (item.protocollo || item.id);
            image.width = data.width; image.height = data.height;
            output.append(image);
          } else {
            const text = field(output, "Testo automatico della pagina, selezionabile per il riscontro", "source_text", "textarea", false);
            text.readOnly = true; text.rows = 14;
            text.value = data.text || "Nessun testo estratto. Prova l’OCR e verifica l’anteprima.";
            if (data.truncated) output.append(el("p", "Testo troncato: non usare questa estrazione come riscontro completo.", "muted"));
          }
        }
        controls.append(button("Anteprima", () => read("render")), button("Estrai testo", () => read("text")), button("Leggi con OCR italiano", () => read("ocr")));
        controls.addEventListener("submit", (event) => event.preventDefault());
        viewer.append(controls, output);
      }));
      listing.append(row);
    }
    if (offset) listing.append(button("Atti precedenti", async () => { offset = Math.max(0, offset - 50); await load(); }));
    if (data.has_more) listing.append(button("Altri atti", async () => { offset += 50; await load(); }));
  }
  formSubmit(search, "Cerca atti", async () => { offset = 0; await load(); });
  panel.append(search, listing, viewer); details.append(panel); target.append(details);
  details.addEventListener("toggle", safe(async () => { if (details.open && !listing.childNodes.length) await load(); }));
}

function buildProposalForm(proposal, save, title) {
  const details = el("details"); details.append(el("summary", title));
  const form = el("form", null, "surface");
  for (const [name, label, type] of [
    ["title", "Titolo", "text"], ["structure", "Codice struttura", "text"],
    ["principle_id", "ID principio attivo", "number"], ["indication", "Codice indicazione", "text"],
    ["source_act_id", "ID atto fonte", "number"], ["target_authorization_id", "ID autorizzazione da chiudere (solo chiusura)", "number"],
    ["starts", "Data inizio efficacia", "date"], ["ends", "Data fine, facoltativa", "date"],
    ["rationale", "Motivazione e riscontro alla fonte", "textarea"],
  ]) {
    const input = field(form, label, name, type, !["ends", "target_authorization_id"].includes(name));
    if (proposal) input.value = proposal[name] ?? "";
  }
  const operation = field(form, "Operazione proposta", "operation", "select");
  option(operation, "Nuova autorizzazione", "add"); option(operation, "Chiusura autorizzazione", "close");
  if (proposal) operation.value = proposal.operation;
  formSubmit(form, proposal ? "Salva correzione e invalida i riscontri" : "Salva bozza", async data => {
    data.principle_id = Number(data.principle_id); data.source_act_id = Number(data.source_act_id);
    data.ends ||= null; data.target_authorization_id = data.target_authorization_id ? Number(data.target_authorization_id) : null;
    await save(data);
  });
  details.append(form); return details;
}

async function renderReviewEvidence(row, item, target) {
  const revision = Number(row.dataset.evidenceRequest || 0) + 1;
  row.dataset.evidenceRequest = String(revision);
  const accountVersion = state.accountVersion;
  const current = () => row.isConnected && state.accountVersion === accountVersion && Number(row.dataset.evidenceRequest) === revision;
  const detail = await api("/api/portal/reviews/" + item.id);
  if (!current()) return;
  row.querySelector(".review-evidence")?.remove();
  const panel = el("section", null, "review-evidence surface");
  const proposal = typeof detail.proposal === "string" ? JSON.parse(detail.proposal) : detail.proposal;
  const evidence = detail.evidence;
  panel.append(el("h4", "Riscontro dei campi · versione " + detail.version));
  const values = el("dl");
  for (const name of evidence.required_fields) {
    const reference = {structure: "structure_label", principle_id: "principle_label", indication: "indication_label"}[name];
    values.append(el("dt", evidence.field_labels[name]), el("dd", String(proposal[name]) + (reference && detail.references[reference] ? " — " + detail.references[reference] : "")));
  }
  panel.append(values, el("p", evidence.complete ? "Tutti i campi hanno un riscontro dichiarato dall’autore." : "Da confermare: " + evidence.missing_fields.map(name => evidence.field_labels[name]).join(", "), "muted"));
  for (const entry of evidence.items) {
    const citation = el("blockquote");
    citation.append(el("p", entry.quotation), el("p", evidence.field_labels[entry.field_name] + " · pagina " + entry.page_number + " · " + entry.method, "muted"), el("p", entry.explanation), el("p", "SHA-256 " + entry.source_sha256, "source-hash"));
    panel.append(citation);
  }
  panel.append(el("p", "Nessuna confidenza automatica stimata. Il riscontro è una dichiarazione umana, da controllare sulla pagina.", "muted"));
  let metadata = null;
  try { metadata = await api("/api/portal/sources/" + proposal.source_act_id + "/metadata"); }
  catch (error) { if (current()) panel.append(el("p", "Fonte non disponibile: " + error.message, "muted")); }
  if (!current()) return;
  if (metadata) {
    panel.append(el("p", "Fonte: " + metadata.source_path, "muted"));
    const controls = el("form");
    const page = field(controls, "Pagina da confrontare", "page", "number");
    page.min = "1"; page.max = String(metadata.pages);
    page.value = row.dataset.evidenceAct === String(proposal.source_act_id) ? row.dataset.evidencePage || "1" : "1";
    const pageOutput = el("div");
    let serial = 0;
    async function read(operation) {
      const number = Number(page.value);
      if (!Number.isInteger(number) || number < 1 || number > metadata.pages) throw new Error("Scegli una pagina del documento.");
      const requestVersion = ++serial;
      pageOutput.replaceChildren(el("p", "Lettura in corso…", "muted"));
      try {
        const data = await api("/api/portal/sources/" + proposal.source_act_id + "/pages/" + number + "/" + operation);
        if (!current() || serial !== requestVersion) return;
        pageOutput.replaceChildren(el("p", "Pagina " + number + " · " + (sourceMethods[data.method] || "lettura della pagina"), "muted"));
        if (operation === "render") {
          const image = el("img", null, "source-page");
          image.src = "data:image/png;base64," + data.png_base64;
          image.alt = "Pagina " + number + " dell’atto " + proposal.source_act_id;
          image.width = data.width; image.height = data.height; pageOutput.append(image);
        } else {
          const text = field(pageOutput, "Testo automatico della pagina", "page_text", "textarea", false);
          text.readOnly = true; text.rows = 10; text.value = data.text || "Testo vuoto: prova l’OCR e l’anteprima.";
          if (data.truncated) pageOutput.append(el("p", "Testo troncato; confronta l’originale.", "muted"));
        }
      } catch (error) {
        if (current() && serial === requestVersion) pageOutput.replaceChildren(el("p", error.message, "muted"));
        throw error;
      }
    }
    controls.append(button("Anteprima originale", () => read("render")), button("Testo della pagina", () => read("text")), button("OCR della pagina", () => read("ocr")));
    controls.addEventListener("submit", event => event.preventDefault());
    panel.append(controls, pageOutput);
    if (detail.state === "draft" && detail.author_id === state.account.id) {
      const form = el("form");
      form.append(el("h4", "Conferma un campo dopo il confronto"));
      const selected = field(form, "Campo e valore proposto", "field", "select");
      for (const name of evidence.required_fields) option(selected, evidence.field_labels[name] + ": " + proposal[name], name);
      selected.value = evidence.missing_fields[0] || evidence.required_fields[0];
      const method = field(form, "Tipo di riscontro", "method", "select");
      option(method, "Citazione dal testo incorporato", "text"); option(method, "Citazione dall’OCR italiano", "ocr"); option(method, "Trascrizione visiva motivata dall’anteprima", "visual");
      field(form, "Citazione dalla pagina selezionata", "quotation", "textarea").maxLength = 2000;
      field(form, "Spiega il collegamento fra citazione e valore, comprese eventuali normalizzazioni di codici o date", "explanation", "textarea").maxLength = 1000;
      const confirmed = field(form, "Ho confrontato il valore con questa pagina e confermo il riscontro", "confirmed", "checkbox");
      if (row.dataset.evidenceMethod) method.value = row.dataset.evidenceMethod;
      formSubmit(form, "Conferma campo e conserva versione", async data => {
        row.dataset.evidencePage = page.value; row.dataset.evidenceMethod = method.value; row.dataset.evidenceAct = String(proposal.source_act_id);
        await api("/api/portal/reviews/" + item.id + "/evidence", "POST", {
          version: detail.version, field: data.field, method: data.method, quotation: data.quotation,
          explanation: data.explanation, page: Number(page.value), source_sha256: metadata.sha256, confirmed: confirmed.checked,
        });
        if (current()) await renderReviewEvidence(row, item, target);
        notice("Campo confermato. Continua con il prossimo valore.");
      });
      panel.append(form);
    }
  }
  if (detail.state === "draft" && detail.author_id === state.account.id) {
    const submit = button("Invia la bozza al secondo revisore", async () => {
      await api("/api/portal/reviews/" + item.id, "PATCH", {version: detail.version, state: "submitted"});
      if (current()) await renderStaff(target);
    });
    submit.disabled = !evidence.complete || !metadata;
    panel.append(submit, buildProposalForm(proposal, async updated => {
      await api("/api/portal/reviews/" + item.id + "/proposal", "PUT", {version: detail.version, proposal: updated});
      if (current()) await renderStaff(target);
      notice("Proposta corretta: i riscontri precedenti restano nello storico e vanno rinnovati.");
    }, "Correggi proposta e rinnova i riscontri"));
  }
  if (detail.state === "submitted" && detail.author_id !== state.account.id) {
    const decision = el("form");
    decision.append(el("h4", "Decisione del secondo revisore"));
    const choice = field(decision, "Decisione", "state", "select");
    option(choice, "Approva dopo il confronto delle fonti", "approved"); option(choice, "Rifiuta motivando", "rejected");
    field(decision, "Motivazione della decisione", "rationale", "textarea").minLength = 20;
    const checked = field(decision, "Ho confrontato tutti i valori, le citazioni e le pagine originali", "confirm_source_review", "checkbox", false);
    formSubmit(decision, "Registra decisione", async data => {
      await api("/api/portal/reviews/" + item.id, "PATCH", {version: detail.version, state: data.state, rationale: data.rationale, confirm_source_review: checked.checked});
      if (current()) await renderStaff(target);
    });
    panel.append(decision);
  }
  if (detail.state === "approved" && detail.approved_by === state.account.id) {
    if (detail.attestation[0]?.proposal_snapshot) {
      const publishForm = el("form");
      publishForm.append(el("h4", "Pubblica la versione verificata"));
      const confirm = field(publishForm, "Confermo la pubblicazione e gli avvisi agli utenti che seguono l’elemento", "confirmed", "checkbox");
      formSubmit(publishForm, "Pubblica versione approvata", async () => {
        if (!current() || !publishForm.isConnected) return;
        const result = await api("/api/portal/reviews/" + item.id + "/publish", "POST", {version: detail.version, confirmed: confirm.checked});
        if (!current()) return;
        await renderStaff(target);
        if (target.isConnected && state.accountVersion === accountVersion)
          notice(result.publication.withdrawn_revision ? "Questa pubblicazione risulta già ritirata." : "Versione " + result.publication.revision + " pubblicata con gli avvisi.");
      });panel.append(publishForm);
    } else panel.append(el("p", "Approvazione precedente al registro: serve una nuova bozza con attestazione completa.", "muted"));
  }
  if (detail.attestation.length) panel.append(el("p", "Secondo riscontro registrato sulla versione " + detail.attestation[0].reviewed_version + ".", "muted"));
  const history = el("details"); history.append(el("summary", "Ultime 100 revisioni dei riscontri e delle correzioni"));
  for (const event of detail.evidence_history) {
    history.append(el("h4", "Versione " + event.review_version + " · " + event.field_name), el("pre", JSON.stringify(typeof event.snapshot === "string" ? JSON.parse(event.snapshot) : event.snapshot, null, 2)));
  }
  panel.append(history);row.append(panel);
}

async function renderPublicationRegistry(target, manage = false, before = null) {
  const version = state.accountVersion;
  const requestVersion = before ? Number(target.dataset.publicationVersion || 0) : Number(target.dataset.publicationVersion || 0) + 1;
  if (!before) target.dataset.publicationVersion = String(requestVersion);
  const current = () => target.isConnected && Number(target.dataset.publicationVersion) === requestVersion && (!manage || version === state.accountVersion);
  const data = await api("/api/publications" + (before ? "?before_revision=" + before : ""));
  if (!current()) return;
  const section = el("section", null, "surface");
  section.append(el("h3", "Registro delle versioni · " + data.revision), el("p", data.scope, "muted"));
  if (!data.items.length) empty(section, "Nessuna versione regolatoria pubblicata. Le bozze restano nella scrivania.");
  for (const item of data.items) {
    const row = el("article", null, "list-item");
    row.append(el("h4", "Versione " + item.revision + " · " + (item.operation === "add" ? "Nuova autorizzazione" : "Chiusura autorizzazione")),
      el("p", item.structure_name + " · " + item.principle_name + " · " + item.indication_code),
      el("p", "Efficacia: " + date(item.starts) + (item.ends ? " – " + date(item.ends) : ""), "muted"),
      el("p", "Atto " + (item.protocollo || item.source_act_id) + " · SHA-256 " + item.source_sha256, "source-hash"));
    row.append(link("Scarica atto originale ↗", "/api/atti/" + item.source_act_id + "/documento"));
    if (item.withdrawn_revision) row.append(el("p", "Ritirata nella versione " + item.withdrawn_revision + ". La cronologia resta disponibile.", "muted"));
    else if (manage) {
      const details = el("details");details.append(el("summary", "Richiedi un ritiro motivato"));
      const form = el("form");field(form, "Motivo del ritiro, da sottoporre a un secondo revisore", "rationale", "textarea").minLength = 20;
      formSubmit(form, "Invia richiesta di ritiro", async payload => {
        if (!current() || !form.isConnected) return;
        await api("/api/portal/publications/" + item.id + "/withdrawals", "POST", payload);
        if (version === state.accountVersion) await renderStaff(target);
      });details.append(form);row.append(details);
    }
    section.append(row);
  }
  if (data.has_more) section.append(button("Mostra versioni precedenti", async event => {
    if (!current()) return;
    const control = event.currentTarget; control.disabled = true;
    try { const last = data.items.at(-1); await renderPublicationRegistry(target, manage, last.withdrawn_revision || last.revision); control.remove(); }
    catch (error) { control.disabled = false; throw error; }
  }));
  target.append(section);
}

async function renderWithdrawalRequests(target) {
  const version = state.accountVersion;
  const items = await api("/api/portal/withdrawals");
  if (!target.isConnected || version !== state.accountVersion || !items.length) return;
  const section = el("section", null, "surface");section.append(el("h3", "Richieste di ritiro"));
  for (const item of items) {
    const row = el("article", null, "list-item");row.append(el("h4", "Versione " + item.publication_revision + " · " + (item.state === "pending" ? "Ritiro in attesa" : reviewStates[item.state])), el("p", item.structure_name + " · " + item.principle_name), el("p", item.rationale), el("p", "SHA-256 " + item.source_sha256, "source-hash"));
    if (item.state === "pending" && item.author_id !== state.account.id) {
      const form = el("form");const decision = field(form, "Decisione del secondo revisore", "decision", "select");
      option(decision, "Rifiuta la richiesta", "reject");option(decision, "Approva e registra il ritiro", "approve");
      field(form, "Motivazione della decisione", "rationale", "textarea").minLength = 20;
      formSubmit(form, "Conferma decisione", async payload => {
        if (!target.isConnected || version !== state.accountVersion || !form.isConnected) return;
        await api("/api/portal/withdrawals/" + item.id, "PATCH", {version: item.version, approve: payload.decision === "approve", rationale: payload.rationale});
        if (version === state.accountVersion) await renderStaff(target);
      });row.append(form);
    }
    section.append(row);
  }
  target.append(section);
}

async function renderNotifications(target, before = null, continuationVersion = null) {
  const version = state.accountVersion;
  const requestVersion = before ? continuationVersion : Number(target.dataset.notificationVersion || 0) + 1;
  if (!before) target.dataset.notificationVersion = String(requestVersion);
  const current = () => target.isConnected && version === state.accountVersion && Number(target.dataset.notificationVersion) === requestVersion;
  const data = await api("/api/portal/notifications" + (before ? "?before_revision=" + before : ""));
  if (!current()) return;
  if (!before) target.replaceChildren(el("h2", "Gli aggiornamenti che segui."),el("p", data.unread + " avvisi da leggere", "muted"));
  if (!data.items.length) empty(target, "Nessun nuovo avviso. Crea un filtro nei Salvati per seguire una struttura o un principio.");
  for (const item of data.items) {
    const row = el("article", null, "list-item");row.append(el("h3", item.title),el("p", item.body),el("p", "Versione " + item.revision + " · " + date(item.created_at), "muted"));
    row.append(button("Consulta la modifica", async () => {
      if (!current()) return;
      const publication = await api("/api/publications/" + item.publication_id);
      if (!current()) return;
      row.querySelector(".notification-detail")?.remove();
      const detail = el("div", null, "notification-detail");detail.append(el("p", publication.structure_name + " · " + publication.principle_name),el("p", "Efficacia " + date(publication.starts) + (publication.withdrawn_revision ? " · ritirata nella versione " + publication.withdrawn_revision : "")),el("p", "SHA-256 " + publication.source_sha256, "source-hash"), link("Scarica atto originale ↗", "/api/atti/" + publication.source_act_id + "/documento"));row.append(detail);
    }));
    if (!item.read_at) row.append(button("Segna come letto", async () => {
      if (!current()) return;
      await api("/api/portal/notifications/" + item.id + "/read", "PATCH", {});
      if (version === state.accountVersion) await renderNotifications(target);
    }));
    target.append(row);
  }
  if (data.has_more) target.append(button("Mostra avvisi precedenti", async event => {
    if (!current()) return;
    const control = event.currentTarget; control.disabled = true;
    try { await renderNotifications(target, data.items.at(-1).revision, requestVersion); control.remove(); }
    catch (error) { control.disabled = false; throw error; }
  }));
}

async function renderAlertForm(controls, target) {
  const version = state.accountVersion;const references = await api("/api/publications/references");
  if (!controls.isConnected || version !== state.accountVersion) return;
  const details = el("details");details.append(el("summary", "Segui una struttura o un principio attivo"));
  const form = el("form", null, "surface");field(form, "Nome del filtro", "label").maxLength = 200;
  const structure = field(form, "Struttura dei dati regolatori, facoltativa", "structure", "select", false);option(structure, "Tutte le strutture", "");
  for (const item of references.structures) option(structure, item.name, item.code);
  const principle = field(form, "Principio attivo, facoltativo", "principle_id", "select", false);option(principle, "Tutti i principi", "");
  for (const item of references.principles) option(principle, item.name, String(item.id));
  form.append(el("p", "Scegli almeno un elemento. Riceverai avvisi qui dopo pubblicazioni e ritiri verificati. Con entrambi i filtri devono coincidere struttura e principio.", "muted"));
  formSubmit(form, "Attiva avvisi", async payload => {
    if (!target.isConnected || version !== state.accountVersion || !form.isConnected) return;
    await api("/api/portal/saved", "POST", {kind: "alert", label: payload.label, payload: {filter_version: 1, structure: payload.structure || null, principle_id: payload.principle_id ? Number(payload.principle_id) : null}});
    if (version === state.accountVersion) await renderSaved(target);
  });details.append(form);controls.append(details);
}

async function renderStaff(target) {
  target.replaceChildren(el("h2", state.account.role === "reviewer" ? "Revisione degli atti regionali" : "La scrivania dell’Atlante del farmaco"));
  if (state.account.role === "system_demo") {
    const status = el("p", "Controllo dimostrativo: una riga di importazione è duplicata e il riepilogo è da aggiornare.");
    status.setAttribute("role", "status");
    const runs = el("ul");
    target.replaceChildren(el("h2", "Manutenzione database"), el("p", "Esercitazione in memoria su dati di esempio."), status, runs);
    target.append(button("Simula deduplicazione e ricalcolo", () => {
      status.textContent = "Controllo dimostrativo: nessun duplicato. Riepilogo aggiornato.";
      runs.replaceChildren(el("li", "Deduplicazione completata · 1 riga di esempio"), el("li", "Ricalcolo dello snapshot completato"));
    }));
    target.append(button("Ripristina l’esercitazione", () => renderStaff(target)));
    return;
  }
  if (state.account.role === "pharmacist") {
    target.replaceChildren(el("h2", "Scrivania farmacia"), link("Cerca farmaci e farmacie ↗", "/farmacie"));
    renderSourceReader(target);
    if (!state.account.demo_mode)
      target.append(button("Segnala un problema nei dati", () => renderTab("tickets")));
    return;
  }
  if (state.account.role === "director") {
    target.append(el("p", "Analisi della struttura " + state.account.director_structure + ".", "muted"));
    if (state.account.demo_mode) target.append(link("Apri la scrivania della struttura ↗", "/analisi"));
    else renderAnalystPanel(target);
    return;
  }
  if (state.account.role === "clinician") {
    if (state.account.demo_mode) {
      const sample = el("section", null, "surface");
      target.replaceChildren(el("h2", "Scrivania medico"), el("p", "Caso dimostrativo per provare la consultazione clinica."));
      target.append(button("Apri il caso di esempio", () => {
        sample.replaceChildren(el("h3", "Paziente di esempio · DEMO-01"),
          el("p", "Piano terapeutico in corso. Visita di controllo da programmare."),
          link("Consulta i percorsi terapeutici ↗", "/percorsi"));
      }), sample);
      return;
    }
    const form = el("form", null, "surface");
    form.append(
      el("h3", "Accesso straordinario — dati sintetici"),
      el(
        "p",
        "Il permesso dura 30 minuti. Ogni accesso è registrato e i documenti oscurati restano protetti.",
        "muted",
      ),
    );
    field(
      form,
      "Codice fiscale del profilo verificato",
      "codice_fiscale",
    ).maxLength = 16;
    field(
      form,
      "Motivazione, almeno 30 caratteri",
      "reason",
      "textarea",
    ).minLength = 30;
    formSubmit(form, "Apri accesso motivato", async (data) => {
      const grant = await api("/api/portal/emergencies", "POST", data);
      await renderClinical(target, grant.patient_id);
    });
    target.append(form);
    return;
  }
  if (state.account.role === "admin") {
    const voiceControls = document.createElement("details");
    voiceControls.append(
      el("summary", "Gestisci la voce sintetica autorizzata"),
    );
    const voiceProfile = await api("/api/voice/profile").catch(() => null);
    const voiceStatus = el(
      "p",
      !voiceProfile
        ? "Servizio voce momentaneamente non disponibile."
        : voiceProfile.enabled
          ? "Profilo attivo. Le nuove risposte possono essere sintetizzate."
          : "Profilo disattivato. Le nuove sintesi sono bloccate.",
      "muted",
    );
    voiceControls.append(voiceStatus);
    if (voiceProfile)
      voiceControls.append(
        button(
          voiceProfile.enabled
            ? "Disattiva nuove sintesi"
            : "Riattiva il profilo autorizzato",
          async () => {
            await api("/api/voice/profile", "PATCH", {
              enabled: !voiceProfile.enabled,
            });
            await renderStaff(target);
          },
        ),
      );
    voiceControls.append(
      el(
        "p",
        "La disattivazione blocca anche la consegna di una sintesi in corso. Non può cancellare i file già scaricati.",
        "muted",
      ),
    );
    target.append(voiceControls);
    const recovery = document.createElement("details");
    recovery.append(
      el("summary", "Genera recupero account dopo verifica d’identità"),
    );
    const recoveryForm = el("form", null, "surface");
    field(recoveryForm, "Email titolare verificato", "email", "email");
    formSubmit(recoveryForm, "Genera codice di 30 minuti", async (data) => {
      const result = await api("/api/portal/recovery/issue", "POST", data);
      recovery.append(
        el("p", result.delivery, "muted"),
        el("pre", result.token),
      );
    });
    recovery.append(recoveryForm);
    target.append(recovery);
    const details = document.createElement("details");
    details.append(el("summary", "Invita un profilo verificato"));
    const form = el("form", null, "surface");
    field(form, "Email del destinatario", "email", "email");
    const role = field(form, "Ruolo verificato", "role", "select");
    for (const [value, text] of Object.entries(roles))
      if (value !== "system_demo") option(role, text, value);
    field(
      form,
      "Codice paziente della traccia (per pazienti)",
      "patient_code",
      "text",
      false,
    );
    field(
      form,
      "Codice medico della traccia (per medici)",
      "clinician_code",
      "text",
      false,
    );
    const structure = field(form, "Struttura del direttore", "director_structure", "select", false);
    option(structure, "Seleziona la struttura della traccia", "");
    for (const row of await api("/api/centers")) option(structure, row.denominazione, row.codice);
    structure.parentElement.hidden = true;
    role.addEventListener("change", () => {
      structure.parentElement.hidden = role.value !== "director";
      if (role.value !== "director") structure.value = "";
      structure.required = role.value === "director";
    });
    field(
      form,
      "Codice fiscale verificato, facoltativo",
      "codice_fiscale",
      "text",
      false,
    ).maxLength = 16;
    formSubmit(form, "Genera invito privato", async (data) => {
      for (const key of ["patient_code", "clinician_code", "director_structure", "codice_fiscale"])
        if (!data[key]) data[key] = null;
      const result = await api("/api/portal/invites", "POST", data);
      details.append(
        el("p", result.delivery, "muted"),
        el("pre", result.invite),
      );
      notice("Invito creato: scade tra 7 giorni.");
    });
    details.append(form);
    target.append(details);
  }
  await renderPublicationRegistry(target, true);
  await renderWithdrawalRequests(target);
  renderSourceReader(target);
  if (state.account.role === "admin") renderAnalystPanel(target);
  const reviews = await api("/api/portal/reviews");
  target.append(
    el("h3", "Revisione degli atti"),
    el(
      "p",
      "Le bozze e le simulazioni sono separate dallo storico. Invio e approvazione richiedono riscontri per campo e confronto con un secondo revisore. La pubblicazione richiede la versione approvata corrente e registra gli avvisi nella stessa transazione.",
      "muted",
    ),
  );
  if (!reviews.length) empty(target, "Non ci sono bozze.");
  for (const item of reviews) {
    const row = el("article", null, "list-item");
    row.append(el("h3", item.title), el("span", reviewStates[item.state] || "Stato non disponibile", "tag"));
    row.append(
      button("Simula impatto", async () => {
        const result = await api(
          "/api/portal/reviews/" + item.id + "/simulate",
          "POST",
        );
        row.append(el("pre", JSON.stringify(result, null, 2)));
      }),
    );
    row.append(button("Campi, fonti e decisione", () => renderReviewEvidence(row, item, target)));
    target.append(row);
  }
  target.append(buildProposalForm(null, async data => {
    await api("/api/portal/reviews", "POST", data);
    await renderStaff(target);
  }, "Prepara una bozza regolatoria"));
}
window.addEventListener("hashchange", safe(route));
const initialCenter = new URLSearchParams(location.search).get("q");
if (initialCenter)
  $("#center-search").elements.q.value = initialCenter.slice(0, 100);
safe(route)();
try {
  if (sessionStorage.getItem("health-logout-notice")) {
    sessionStorage.removeItem("health-logout-notice");
    notice("Hai effettuato l’uscita.");
  }
} catch { /* Lo storage è facoltativo. */ }

async function renderSecurity(target) {
  const ownerVersion = state.accountVersion;
  const showSessionList = !$("#staff-tab").hidden;
  const [status, sessions] = await Promise.all([
    api("/api/portal/mfa"),
    showSessionList ? api("/api/portal/sessions") : null,
  ]);
  if (ownerVersion !== state.accountVersion || !state.account) return;
  target.replaceChildren(el("h2", "Il controllo del tuo account."));
  target.append(
    el(
      "p",
      status.enabled
        ? `Due fattori attivi. Codici di recupero rimasti: ${status.recovery_remaining}.`
        : "Autenticazione a due fattori da configurare.",
      "muted",
    ),
  );
  if (status.required_for_role)
    target.append(
      el(
        "p",
        "Il tuo ruolo richiede due fattori per le operazioni professionali e amministrative.",
        "tag",
      ),
    );
  const grid = el("div", null, "content-grid");
  const enroll = el("form", null, "surface");
  enroll.append(
    el(
      "h3",
      status.enabled ? "Sostituisci autenticatore" : "Collega un autenticatore",
    ),
  );
  field(enroll, "Password attuale", "password", "password").autocomplete =
    "current-password";
  if (status.enabled)
    field(
      enroll,
      "Codice autenticatore attuale o recupero",
      "code",
    ).autocomplete = "one-time-code";
  const enrollment = el("div");
  formSubmit(enroll, "Prepara configurazione", async (data) => {
    const result = await api("/api/portal/mfa/enroll", "POST", data);
    enroll.reset();
    if (ownerVersion !== state.accountVersion) return;
    const qr = document.createElement("img");
    qr.src = result.qr_data_url;
    qr.width = 220;
    qr.height = 220;
    qr.alt = "QR per configurare Atlante del farmaco nel tuo autenticatore";
    enrollment.replaceChildren(
      el("p", result.next, "muted"),
      qr,
      el("p", "Codice per inserimento manuale:", "muted"),
      el("pre", result.secret),
    );
    const confirm = el("form");
    const code = field(confirm, "Codice a sei cifre", "code");
    code.inputMode = "numeric";
    code.autocomplete = "one-time-code";
    code.maxLength = 6;
    code.pattern = "[0-9]{6}";
    formSubmit(confirm, "Conferma due fattori", async (values) => {
      const enabled = await api("/api/portal/mfa/enable", "POST", values);
      if (ownerVersion !== state.accountVersion) return;
      enrollment.replaceChildren(
        el("h3", "Due fattori attivi."),
        el("p", enabled.notice, "muted"),
        el("pre", enabled.recovery_codes.join("\n")),
      );
      enrollment.append(
        button("Scarica i codici di recupero", () => {
          const file = new Blob(
            [
              "Atlante del farmaco — codici di recupero monouso\nConservare privatamente.\n\n" +
                enabled.recovery_codes.join("\n"),
            ],
            { type: "text/plain;charset=utf-8" },
          );
          const url = URL.createObjectURL(file);
          const anchor = document.createElement("a");
          anchor.href = url;
          anchor.download = "atlante-del-farmaco-codici-recupero.txt";
          anchor.click();
          setTimeout(() => URL.revokeObjectURL(url), 1000);
        }),
      );
      enrollment.append(
        button("Ho conservato i codici · torna a Protezione", () =>
          renderSecurity(target),
        ),
      );
    });
    enrollment.append(confirm);
  });
  enroll.append(enrollment);
  grid.append(enroll);
  const password = el("form", null, "surface");
  password.append(el("h3", "Cambia password"));
  field(password, "Password attuale", "password", "password").autocomplete =
    "current-password";
  const next = field(
    password,
    "Nuova password, almeno 12 caratteri",
    "new_password",
    "password",
  );
  next.minLength = 12;
  next.maxLength = 128;
  next.autocomplete = "new-password";
  if (status.enabled)
    field(password, "Codice autenticatore o recupero", "code").autocomplete =
      "one-time-code";
  formSubmit(password, "Aggiorna password", async (data) => {
    await api("/api/portal/password", "POST", data);
    password.reset();
    notice("Password aggiornata e altre sessioni revocate.");
    await renderSecurity(target);
  });
  grid.append(password);
  target.append(grid);
  if (showSessionList)
    target.append(el("h3", "Sessioni attive"), table(sessions));
  target.append(
    button("Revoca le altre sessioni", async () => {
      const result = await api("/api/portal/sessions/revoke-others", "POST");
      notice(`${result.revoked} sessioni revocate.`);
      await renderSecurity(target);
    }),
  );
  if (status.enabled && !status.required_for_role) {
    const details = document.createElement("details");
    details.append(el("summary", "Disattiva i due fattori"));
    const form = el("form", null, "surface");
    field(form, "Password attuale", "password", "password");
    field(form, "Codice autenticatore o recupero", "code");
    formSubmit(form, "Disattiva autenticatore", async (data) => {
      await api("/api/portal/mfa/disable", "POST", data);
      await renderSecurity(target);
    });
    details.append(form);
    target.append(details);
  }
  if (state.account.role === "member") {
    const invite = el("form", null, "surface");
    invite.append(
      el("h3", "Hai ricevuto un invito verificato?"),
      el(
        "p",
        "Puoi attivarlo sul tuo account esistente. Il codice deve essere associato alla tua email.",
        "muted",
      ),
    );
    field(invite, "Codice invito", "invite").maxLength = 100;
    field(invite, "Password attuale", "password", "password");
    formSubmit(invite, "Attiva il profilo invitato", async (data) => {
      await api("/api/portal/invites/redeem", "POST", data);
      await loadAccount();
      notice(
        "Profilo attivato. Verifica la protezione richiesta dal nuovo ruolo.",
      );
    });
    target.append(invite);
  }
}
$("#recovery-form").addEventListener(
  "submit",
  safe(async (event) => {
    event.preventDefault();
    const submit = $("button", event.target);
    submit.disabled = true;
    try {
      const data = Object.fromEntries(new FormData(event.target));
      if (!data.code) data.code = null;
      await api("/api/portal/recovery/complete", "POST", data);
      event.target.reset();
      notice(
        "Password aggiornata. Accedi con le nuove credenziali; i due fattori restano attivi se configurati.",
      );
      await loadAccount();
    } finally {
      submit.disabled = false;
    }
  }),
);
window.addEventListener("pageshow", (event) => {
  if (event.persisted) {
    ++state.accountVersion;
    state.account = null;
    $("#personal-content").replaceChildren();
    window.healthAssistant?.reset();
    if (location.hash === "#personal") safe(loadAccount)();
  }
});

function renderAnalystPanel(target) {
  const owner = state.account.id;
  const version = state.accountVersion;
  const panel = document.createElement("details");
  const form = el("form", null, "surface");
  const output = el("div");
  const current = () =>
    panel.isConnected &&
    state.account?.id === owner &&
    state.accountVersion === version;
  panel.append(el("summary", "Analista SQL · esplora gli aggregati"));
  form.append(
    el(
      "p",
      "Descrivi un confronto. L’Atlante del farmaco genera una SELECT sulle viste aggregate: la puoi verificare prima dell’esecuzione. La domanda resta sul server locale.",
      "muted",
    ),
  );
  const input = field(form, "Domanda di analisi", "text", "textarea");
  input.maxLength = 1200;
  input.placeholder = "Qual è la spesa totale per area terapeutica nel 2026?";
  formSubmit(form, "Genera anteprima SQL", async (data) => {
    if (!current()) return;
    output.replaceChildren(
      el("p", "Il modello locale sta preparando l’interrogazione…", "muted"),
    );
    try {
      const proposal = await api("/api/analyst/generate", "POST", data);
      if (!current()) return;
      output.replaceChildren(
        el("h3", "Controlla la proposta"),
        el("p", proposal.explanation),
        el("pre", proposal.sql),
        el("pre", JSON.stringify(proposal.parameters, null, 2)),
        el("p", proposal.notice, "muted"),
      );
      const result = el("div");
      const execute = button("Esegui questa interrogazione", async () => {
        if (!current()) return;
        execute.disabled = true;
        try {
          const response = await api("/api/analyst/execute", "POST", {
            ticket: proposal.ticket,
          });
          if (!current()) return;
          result.replaceChildren(
            el(
              "p",
              `${response.rows.length} righe · ${response.elapsed_ms} ms${response.has_more ? " · risultato limitato alle prime 100 righe" : ""}`,
              "muted",
            ),
            table(response.rows),
            el("p", response.scope, "muted"),
          );
        } finally {
          if (current()) execute.disabled = false;
        }
      });
      output.append(execute, result);
    } catch (error) {
      if (current()) output.replaceChildren(el("p", error.message, "muted"));
      throw error;
    }
  });
  panel.append(form, output);
  target.append(panel);
}
