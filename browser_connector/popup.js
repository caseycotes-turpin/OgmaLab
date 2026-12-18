// OgmaLab connector – popup: pairing, metadata review and sending to the local OgmaLab server.
const SERVER = "http://127.0.0.1:8000/api/connector";
const $ = (id) => document.getElementById(id);
const t = (key, ...subs) => chrome.i18n.getMessage(key, subs) || key;
let token = null;
let tabId = null;
let pdfUrl = "";

function show(view) {
  for (const v of ["offline", "pair", "form"]) $(`view-${v}`).hidden = v !== view;
  $("unpair").hidden = view !== "form";
}

async function api(path, options = {}) {
  const headers = { "Content-Type": "application/json" };
  if (token) headers["X-OgmaLab-Token"] = token;
  const resp = await fetch(SERVER + path, { ...options, headers });
  let body = {};
  try { body = await resp.json(); } catch (e) { body = {}; }
  return { status: resp.status, body };
}

async function start() {
  document.querySelectorAll("[data-i18n]").forEach((el) => { el.textContent = t(el.dataset.i18n); });
  ({ token } = await chrome.storage.local.get("token"));
  try {
    await api("/ping");
  } catch (e) {
    show("offline");
    return;
  }
  if (!token) {
    show("pair");
    $("code").focus();
    return;
  }
  const st = await api("/status");
  if (st.status === 401) {
    token = null;
    await chrome.storage.local.remove("token");
    show("pair");
    return;
  }
  $("project").textContent = t("project", st.body.project || "");
  await loadPage();
}

async function loadPage() {
  show("form");
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  tabId = tab.id;
  let meta = null;
  try {
    const [res] = await chrome.scripting.executeScript({ target: { tabId }, func: ogmaExtractMetadata });
    meta = res.result;
  } catch (e) {
    meta = { title: tab.title || "", authors: [], date: "", journal: "", doi: "", url: tab.url || "", pdf_url: "",
      abstract: "", is_article: false };
  }
  $("title").value = meta.title || "";
  $("authors").value = (meta.authors || []).join("\n");
  $("year").value = ((meta.date || "").match(/\d{4}/) || [""])[0];
  $("journal").value = meta.journal || "";
  $("doi").value = (((meta.doi || "").match(/10\.\d{4,9}\/[^\s"<>]+/) || [""])[0]).replace(/[.,;)\]]+$/, "");
  $("url").value = meta.url || tab.url || "";
  $("not-article").hidden = !!meta.is_article;
  $("result").textContent = "";
  $("result").className = "";
  window.ogmaAbstract = meta.abstract || "";
  pdfUrl = meta.pdf_url || "";
  $("import-pdf").checked = !!pdfUrl;
  $("import-pdf").disabled = !pdfUrl;
  $("pdf-label").textContent = pdfUrl ? t("pdfFound", new URL(pdfUrl).hostname) : t("pdfNone");
}

async function pair() {
  const code = $("code").value.replace(/\D/g, "");
  $("pair-msg").textContent = "";
  if (code.length !== 6) {
    $("pair-msg").textContent = t("codeSix");
    return;
  }
  const r = await api("/pair", { method: "POST", body: JSON.stringify({ code }) });
  if (r.status !== 200 || !r.body.token) {
    $("pair-msg").textContent = r.body.error === "no_pairing" ? t("noPairing") : t("badCode");
    return;
  }
  token = r.body.token;
  await chrome.storage.local.set({ token });
  $("project").textContent = t("project", r.body.project || "");
  await loadPage();
}

async function fetchPdf() {
  // 1) inside the page, with the reader's own access (institution, subscription)
  try {
    const [res] = await chrome.scripting.executeScript({ target: { tabId }, func: ogmaFetchPdf, args: [pdfUrl] });
    if (res.result && res.result.data) return res.result.data;
  } catch (e) {
    console.warn("OgmaLab: PDF fetch in page failed", e);
  }
  // 2) from the extension itself (open-access PDF on another site)
  const r = await ogmaFetchPdf(pdfUrl);
  return r.data || null;
}

async function save(force = false) {
  const btn = $("save");
  btn.disabled = true;
  $("force").hidden = true;
  $("result").className = "";
  $("result").textContent = t("sending");
  const payload = {
    title: $("title").value.trim(),
    authors: $("authors").value.split("\n").map((s) => s.trim()).filter(Boolean),
    year: $("year").value.trim(),
    journal: $("journal").value.trim(),
    doi: $("doi").value.trim(),
    url: $("url").value.trim(),
    abstract: window.ogmaAbstract || "",
    import_pdf: $("import-pdf").checked,
    pdf_url: $("import-pdf").checked ? pdfUrl : "",
    force,
  };
  try {
    if (payload.import_pdf && pdfUrl) {
      $("result").textContent = t("downloadingPdf");
      const data = await fetchPdf();
      if (data) payload.pdf_base64 = data;
      $("result").textContent = t("sending");
    }
    const r = await api("/capture", { method: "POST", body: JSON.stringify(payload) });
    if (r.status === 200) {
      $("result").className = "ok";
      let msg = t("saved");
      if (payload.import_pdf) msg += " " + (r.body.pdf ? t("pdfImported") : t("pdfFailed", r.body.pdf_error || ""));
      $("result").textContent = msg;
    } else if (r.status === 409) {
      $("result").className = "warn";
      $("result").textContent = t("duplicate");
      $("force").hidden = false;
    } else if (r.status === 401) {
      token = null;
      await chrome.storage.local.remove("token");
      show("pair");
    } else {
      $("result").className = "warn";
      $("result").textContent = r.body.message || t("error", String(r.status));
    }
  } catch (e) {
    $("result").className = "warn";
    $("result").textContent = t("offline");
  } finally {
    btn.disabled = false;
  }
}

$("retry").addEventListener("click", start);
$("pair").addEventListener("click", pair);
$("code").addEventListener("keydown", (e) => { if (e.key === "Enter") pair(); });
$("save").addEventListener("click", () => save(false));
$("force").addEventListener("click", () => save(true));
$("unpair").addEventListener("click", async (e) => {
  e.preventDefault();
  token = null;
  await chrome.storage.local.remove("token");
  $("project").textContent = "";
  show("pair");
});
start();
