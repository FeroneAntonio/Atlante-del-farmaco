"use strict";
// Ogni diagramma (completo e semplificato) ha il suo zoom; si adatta alla prima apertura.
function setupBoard(board) {
  const viewport = board.querySelector(".er-viewport");
  const image = viewport.querySelector("img");
  const level = board.querySelector(".er-zoom output");
  const initialWidth = Number(image.getAttribute("width"));
  const details = board.closest("details");
  let zoom = 1;
  let initialized = false;

  function resize(next, centered = true) {
    const left = (viewport.scrollLeft + viewport.clientWidth / 2) / zoom;
    const top = (viewport.scrollTop + viewport.clientHeight / 2) / zoom;
    zoom = Math.min(2, Math.max(0.12, next));
    image.width = Math.round(initialWidth * zoom);
    level.textContent = Math.round(zoom * 100) + "%";
    viewport.scrollTo(centered ? left * zoom - viewport.clientWidth / 2 : 0,
      centered ? top * zoom - viewport.clientHeight / 2 : 0);
  }

  function fit() {
    resize(Math.min(viewport.clientWidth / initialWidth,
      viewport.clientHeight / Number(image.getAttribute("height"))), false);
  }

  board.querySelector(".er-zoom").hidden = false;
  board.querySelector('[data-zoom="fit"]').addEventListener("click", fit);
  board.querySelector('[data-zoom="in"]').addEventListener("click", () => resize(zoom * 1.3));
  board.querySelector('[data-zoom="out"]').addEventListener("click", () => resize(zoom / 1.3));
  board.querySelector('[data-zoom="normal"]').addEventListener("click", () => resize(1));
  function firstFit() {
    if (details && !details.open) return;
    if (!initialized) {
      fit();
      initialized = true;
    }
  }
  details?.addEventListener("toggle", firstFit);
  firstFit();
}

function openRequestedView() {
  const view = [...document.querySelectorAll(".er-view")].find(node => "#" + node.id === location.hash);
  if (view) view.open = true;
}
window.addEventListener("hashchange", openRequestedView);
openRequestedView();
document.querySelectorAll(".er-board").forEach(setupBoard);

function filterCards(searchId, selector, countId, label, filter) {
  const search = document.querySelector(searchId);
  const items = [...search.closest("section").querySelectorAll(selector)];
  const count = document.querySelector(countId);
  search.closest("label").hidden = false;
  function applyFilters() {
    const terms = search.value.toLocaleLowerCase("it").trim().split(/\s+/);
    let matched = 0;
    for (const relation of items) {
      const text = relation.textContent.toLocaleLowerCase("it").replaceAll("_", " ");
      const skip = filter?.checked && relation.dataset.foreignKeys === "0";
      relation.hidden = Boolean(skip) || !terms.every(term => text.includes(term.replaceAll("_", " ")));
      if (!relation.hidden) matched++;
    }
    count.textContent = matched ? `${matched} ${matched === 1 ? label[0] : label[1]}` : "Nessun risultato corrisponde alla ricerca.";
  }
  search.addEventListener("input", applyFilters);
  if (filter) {
    filter.closest("label").hidden = false;
    filter.addEventListener("change", applyFilters);
  }
}
filterCards("#er-search", ".er-relation", "#er-matches", ["relazione", "relazioni"]);
filterCards("#relational-search", ".relational-table", "#relational-matches", ["tabella", "tabelle"], document.querySelector("#relational-has-keys"));
