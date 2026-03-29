const state = {
  page: 1,
  total: 0,
  activeMode: "text",
};

const el = {
  textQ: document.getElementById("text_q"),
  textScope: document.getElementById("text_scope"),
  etymology: document.getElementById("etymology"),
  excludeQ: document.getElementById("exclude_q"),
  grammar: document.getElementById("grammar"),
  hasEtymology: document.getElementById("has_etymology"),
  minSenses: document.getElementById("min_senses"),
  sort: document.getElementById("sort"),
  order: document.getElementById("order"),
  pageSize: document.getElementById("page_size"),
  textSearchBtn: document.getElementById("text_search_btn"),
  etymologySearchBtn: document.getElementById("etymology_search_btn"),
  resetBtn: document.getElementById("reset_btn"),
  prevBtn: document.getElementById("prev_btn"),
  nextBtn: document.getElementById("next_btn"),
  pageLabel: document.getElementById("page_label"),
  stats: document.getElementById("stats"),
  status: document.getElementById("status"),
  results: document.getElementById("results"),
  pageIndex: document.getElementById("page_index"),
};

function setStatus(text) {
  el.status.textContent = text;
}

function getSearchCore() {
  if (state.activeMode === "etymology") {
    return { field: "all", q: "", etymology: el.etymology.value };
  }
  return { field: el.textScope.value, q: el.textQ.value.trim(), etymology: "" };
}

function getParams() {
  const core = getSearchCore();
  const params = new URLSearchParams({
    q: core.q,
    exclude_q: el.excludeQ.value.trim(),
    field: core.field,
    grammar: el.grammar.value,
    etymology: core.etymology,
    has_etymology: el.hasEtymology.value,
    min_senses: el.minSenses.value || "0",
    sort: el.sort.value,
    order: el.order.value,
    page: String(state.page),
    page_size: el.pageSize.value,
  });
  return params;
}

function renderResults(items) {
  if (!items.length) {
    el.results.innerHTML = '<div class="card">No results found.</div>';
    return;
  }

  const html = items
    .map((item) => {
      const tags = [];
      if (item.grammars?.length) {
        tags.push(...item.grammars.map((g) => `<span class="tag">${escapeHtml(g)}</span>`));
      }
      if (item.etymology_tags?.length) {
        tags.push(...item.etymology_tags.map((t) => `<span class="tag">${escapeHtml(t)}</span>`));
      }
      tags.push(`<span class="tag">Senses: ${item.senses_count}</span>`);
      tags.push(`<span class="tag">Etymology: ${item.has_etymology ? "Yes" : "No"}</span>`);

      const defs = (item.definitions || [])
        .map((d) => {
          const grammar = d.grammar ? `<strong>${escapeHtml(d.grammar)}</strong>` : "";
          const etymology = d.etymology ? `<div><em>${escapeHtml(d.etymology)}</em></div>` : "";
          const senses = (d.senses || []).map((s) => `<li>${escapeHtml(s)}</li>`).join("");
          return `<div class="def">${grammar}${etymology}<ul>${senses}</ul></div>`;
        })
        .join("");

      return `
        <article class="card">
          <h2 class="word">${escapeHtml(item.word)}</h2>
          <div class="tags">${tags.join("")}</div>
          ${defs}
        </article>
      `;
    })
    .join("");

  el.results.innerHTML = html;
}

function renderPageIndex(pageIndex = [], currentPage = 1) {
  if (!Array.isArray(pageIndex) || !pageIndex.length) {
    el.pageIndex.innerHTML = "";
    return;
  }

  const html = pageIndex
    .map((item) => {
      const isActive = item.page === currentPage;
      const disabled = isActive ? "disabled" : "";
      const activeClass = isActive ? "active" : "";
      return `<button class="${activeClass}" data-page="${item.page}" ${disabled}>${escapeHtml(
        item.letter
      )}</button>`;
    })
    .join("");

  el.pageIndex.innerHTML = html;

  for (const btn of el.pageIndex.querySelectorAll("button[data-page]")) {
    btn.addEventListener("click", () => {
      const page = Number(btn.dataset.page);
      if (!isNaN(page) && page > 0) {
        state.page = page;
        fetchSearch();
      }
    });
  }
}

function escapeHtml(s) {
  return String(s)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

async function fetchSearch() {
  const params = getParams();
  const modeLabel = state.activeMode === "etymology" ? "Etymology" : "Text";
  setStatus(`${modeLabel} search...`);

  const response = await fetch(`/api/search?${params.toString()}`);
  const data = await response.json();

  state.total = data.total;
  const pageCount = Math.max(1, Math.ceil(data.total / data.page_size));
  el.pageLabel.textContent = `Page ${data.page} / ${pageCount}`;

  renderResults(data.items || []);
  renderPageIndex(data.page_index, data.page);
  setStatus(`${modeLabel}: ${data.total} results, ${data.took_ms} ms`);

  el.prevBtn.disabled = data.page <= 1;
  el.nextBtn.disabled = data.page >= pageCount;
}

async function loadGrammars() {
  const response = await fetch("/api/grammars");
  const data = await response.json();

  for (const item of data.items || []) {
    const option = document.createElement("option");
    option.value = item.value;
    option.textContent = `${item.value} (${item.count})`;
    el.grammar.appendChild(option);
  }
}

async function loadEtymologies() {
  const response = await fetch("/api/etymologies");
  const data = await response.json();

  for (const item of data.items || []) {
    const option = document.createElement("option");
    option.value = item.value;
    option.textContent = `${item.value} (${item.count})`;
    el.etymology.appendChild(option);
  }
}

async function loadStats() {
  const response = await fetch("/api/stats");
  const data = await response.json();
  el.stats.textContent = `${data.entries} entries, ${data.grammars} grammar tags, ${data.etymologies} etymology origins`;
}

function runSearch(mode) {
  state.activeMode = mode;
  state.page = 1;
  fetchSearch();
}

function wireEvents() {
  el.textSearchBtn.addEventListener("click", () => runSearch("text"));
  el.etymologySearchBtn.addEventListener("click", () => runSearch("etymology"));

  el.resetBtn.addEventListener("click", () => {
    el.textQ.value = "";
    el.textScope.value = "all";
    el.etymology.value = "";
    el.excludeQ.value = "";
    el.grammar.value = "";
    el.hasEtymology.value = "any";
    el.minSenses.value = "0";
    el.sort.value = "word";
    el.order.value = "asc";
    el.pageSize.value = "20";
    runSearch("text");
  });

  el.prevBtn.addEventListener("click", () => {
    if (state.page > 1) {
      state.page -= 1;
      fetchSearch();
    }
  });

  el.nextBtn.addEventListener("click", () => {
    const pageSize = Number(el.pageSize.value || 20);
    const pageCount = Math.max(1, Math.ceil(state.total / pageSize));
    if (state.page < pageCount) {
      state.page += 1;
      fetchSearch();
    }
  });

  el.textQ.addEventListener("keydown", (event) => {
    if (event.key === "Enter") {
      runSearch("text");
    }
  });

  el.excludeQ.addEventListener("keydown", (event) => {
    if (event.key === "Enter") {
      fetchSearch();
    }
  });
}

async function init() {
  wireEvents();
  await Promise.all([loadStats(), loadGrammars(), loadEtymologies()]);
  await fetchSearch();
}

init().catch((err) => {
  console.error(err);
  setStatus("Failed to load app data");
});
