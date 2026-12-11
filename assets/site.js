// Search, filters and pages for the term lists. State is kept in the address, so a view can be shared.
(() => {
  const table = document.getElementById("terms"), view = table.dataset.view, SIZE = 50;
  const q = document.getElementById("q"), category = document.getElementById("category"),
        status = document.getElementById("status");
  const params = new URLSearchParams(location.search);
  q.value = params.get("q") || "";
  category.value = params.get("category") || "";
  if (status) status.value = params.get("status") || "";
  let page = Math.max(parseInt(params.get("page"), 10) || 1, 1);

  const plain = s => s.toLowerCase().replace(/[ً-ٰٟـ]/g, "").replace(/[أإآ]/g, "ا");
  const TERMS = window.TERMS.filter(t => view === "red" ? t.red : view === "green" ? t.chosen : true);
  TERMS.forEach(t => t.search = plain([t.en, t.meaning, ...t.options].join("\n")));
  const tests = {red: t => t.red, not_chosen: t => !t.chosen, chosen: t => t.chosen,
                 confirmed: t => t.confirmed, unconfirmed: t => !t.confirmed};

  function el(tag, cls, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text) e.textContent = text;
    return e;
  }

  function row(t) {
    const tr = el("tr", view === "all" ? (t.red ? "red-row" : t.chosen ? "green-row" : "") : "");
    const first = el("td"), link = el("a"), name = el("bdi", "", t.en);
    link.href = "term/" + t.id + ".html";
    link.append(name);
    first.append(link);
    if (view === "all" && !t.confirmed) first.append(" ", el("span", "tag p", "مقترح"));
    const meaning = el("div", "muted small", t.meaning);
    meaning.dir = "auto";
    first.append(meaning);
    tr.append(first, el("td", "small", t.catAr));
    if (view !== "green") {
      const more = t.options.length > 4 ? " (+" + (t.options.length - 4) + ")" : "";
      tr.append(el("td", "ar", t.options.slice(0, 4).join(" · ") + more));
    }
    if (view !== "red") {
      const why = el("td", "small lines", view === "green" ? [...t.refs, t.reason].filter(Boolean).join("\n") : t.reason);
      why.dir = "auto";
      tr.append(el("td", "ar chosen", t.chosen), why);
    }
    if (view === "green") tr.append(el("td", "small", t.date));
    return tr;
  }

  function show() {
    const words = plain(q.value.trim());
    const found = TERMS.filter(t => (!words || t.search.includes(words)) &&
      (!category.value || t.cat === category.value) && (!status || !status.value || tests[status.value](t)));
    const pages = Math.max(Math.ceil(found.length / SIZE), 1);
    page = Math.min(page, pages);
    const body = table.tBodies[0];
    body.replaceChildren(...found.slice((page - 1) * SIZE, page * SIZE).map(row));
    if (!found.length) {
      const td = el("td", "muted", "لا توجد مصطلحات.");
      td.colSpan = table.tHead.rows[0].cells.length;
      body.append(el("tr"));
      body.rows[0].append(td);
    }
    document.getElementById("total").textContent = "عدد النتائج: " + found.length;
    document.getElementById("page").textContent = "الصفحة " + page + " من " + pages;
    document.getElementById("pager").hidden = pages === 1;
    document.getElementById("prev").disabled = page === 1;
    document.getElementById("next").disabled = page === pages;
    const url = new URLSearchParams();
    if (q.value) url.set("q", q.value);
    if (category.value) url.set("category", category.value);
    if (status && status.value) url.set("status", status.value);
    if (page > 1) url.set("page", page);
    history.replaceState(null, "", url.toString() ? "?" + url : location.pathname);
  }

  [q, category, status].filter(Boolean).forEach(e => e.addEventListener("input", () => { page = 1; show(); }));
  document.getElementById("prev").onclick = () => { page--; show(); scrollTo(0, 0); };
  document.getElementById("next").onclick = () => { page++; show(); scrollTo(0, 0); };
  show();
})();
