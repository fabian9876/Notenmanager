const $ = (id) => document.getElementById(id);
const $$ = (id) => { const el = $(id); return el || { hidden: true, style: {}, addEventListener() {}, set onclick(f) {}, set onsubmit(f) {}, set onchange(f) {}, click() {}, classList: { add() {}, remove() {}, toggle() {} } }; };
function openLightbox(src) {
  const lb = document.createElement("div");
  lb.className = "lightbox";
  lb.innerHTML = `<img src="${src}" alt="">`;
  lb.onclick = () => lb.remove();
  document.body.appendChild(lb);
}
document.addEventListener("click", (e) => {
  const img = e.target.closest(".doku-img-wrap img, .thumb-wrap img");
  if (img && img.src) { e.stopPropagation(); openLightbox(img.src); }
});
const fmtDatum = (iso) => {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso || "");
  return m ? `${m[3]}.${m[2]}.${m[1]}` : (iso || "");
};
window.addEventListener("error", (e) => toast("JS-Fehler: " + e.message, true));
if ("serviceWorker" in navigator) navigator.serviceWorker.register("/static/sw.js");
window.addEventListener("unhandledrejection", (e) => toast("Fehler: " + (e.reason?.message || e.reason), true));
const post = (url, data) => fetch(url, {
  method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data),
});

function toast(msg, err = false) {
  const t = document.createElement("div");
  t.className = "toast" + (err ? " err" : "");
  t.textContent = msg;
  $("toasts").appendChild(t);
  setTimeout(() => t.remove(), 3500);
}

const TYPEN = ["Klassenarbeit", "Hausaufgabe", "Zeugnis", "Notiz", "Sonstiges"];

/* ---------- Router ---------- */
let aktuelleArbeit = null;
let settingsFaecher = [];
let uebersichtAlle = [];
const FACH_VORSCHLAEGE = ["Mathematik", "Deutsch", "Englisch", "Französisch", "Spanisch", "Latein",
  "Biologie", "Chemie", "Physik", "Informatik", "Geschichte", "Geografie", "Politik",
  "Gemeinschaftskunde", "Ethik", "Religion", "Kunst", "Musik", "Sport", "Wirtschaft", "Technik"];
let aktuelleArbeitData = null;
const dirtyCards = new Set();

function route() {
  const p = location.pathname;
  document.querySelectorAll(".view").forEach((v) => (v.hidden = true));
  let view = "view-arbeiten";
  if (p === "/uebersicht") view = "view-uebersicht";
  else if (p === "/about") view = "view-about";
  else if (p === "/einstellungen") view = "view-einstellungen";
  else if (p.startsWith("/arbeiten/")) view = "view-arbeit";
  $(view).hidden = false;
  document.querySelectorAll(".bottomnav a").forEach((a) =>
    a.classList.toggle("active", a.dataset.route === (p.startsWith("/arbeiten") ? "/" : p)));
  if (view === "view-arbeiten") ladeArbeiten();
  if (view === "view-arbeit") ladeArbeit(p.split("/arbeiten/")[1]);
  if (view === "view-uebersicht") ladeUebersicht();
  if (view === "view-about") ladeAbout();
  applyI18n();
  if (view === "view-einstellungen") ladeSettings();
  statusLaden();
}
document.querySelectorAll(".bottomnav a").forEach((a) =>
  a.addEventListener("click", (e) => { e.preventDefault(); history.pushState({}, "", a.getAttribute("href")); route(); }));
$("btnZurueck").addEventListener("click", () => { history.pushState({}, "", "/"); route(); });
window.addEventListener("popstate", route);

/* ---------- Status ---------- */
async function statusLaden() {
  const s = await (await fetch("/api/status")).json();
  const engine = s.engine === "off"
    ? "✍️ manuell"
    : s.engine === "tesseract"
    ? (s.ocr_bereit ? "🟢 OCR bereit" : "🔴 Tesseract fehlt")
    : s.engine === "immich"
      ? (s.immich ? "🟢 Immich OCR" : "🔴 Immich aus")
      : (s.ollama_erreichbar ? "🟢 Ollama läuft" : "🔴 Ollama aus");
  $("status").textContent =
    `${engine}${s.worker_alive ? "" : " · ⚠ Worker"}${s.fehler_gesamt ? ` · ⚠ ${s.fehler_gesamt} Fehler` : ""}`;
  $("statOffen").textContent = s.offen;
  $("statWartend").textContent = s.wartend_im_eingang;
  fetch("/api/arbeiten").then((r) => r.json()).then((l) => { $("statArbeiten").textContent = l.length; }).catch(() => {});
}

/* ---------- Arbeiten-Liste ---------- */
async function ladeArbeiten() {
  const list = await (await fetch("/api/arbeiten")).json();
  const grid = $("arbeitenGrid");
  grid.innerHTML = "";
  grid.style.cssText = "display:flex;flex-direction:column;gap:14px";
  $("leerArbeiten").hidden = list.length > 0;
  const gruppen = {};
  for (const a of list) (gruppen[a.fach || "Sonstiges"] = gruppen[a.fach || "Sonstiges"] || []).push(a);
  for (const [fach, arbeiten] of Object.entries(gruppen).sort((x, y) => x[0].localeCompare(y[0]))) {
    const sec = document.createElement("div");
    sec.innerHTML = `<div class="fach-head" style="padding:0 4px 8px"><span class="fach-ico">\ud83d\udcc1</span><b>${fach}</b><span class="chip">${arbeiten.length}\u00d7</span></div>`;
    const inner = document.createElement("div");
    inner.style.cssText = "display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:14px";
    for (const a of arbeiten) {
      const card = document.createElement("div");
      card.className = "arbeit-card karte";
      const schnitt = a.durchschnitt != null ? ` \u00b7 \u00d8 ${a.durchschnitt.toFixed(2)}` : "";
      card.innerHTML = `
        <div class="thumb-wrap">${a.thumb ? `<img src="${a.thumb}" alt="" loading="lazy">` : ""}<div class="arbeit-placeholder" ${a.thumb ? "hidden" : ""}>\ud83d\uddd2</div></div>
        <div class="arbeit-meta">
          <b>${a.titel || "Ohne Titel"}</b>
          <span class="chip"><b>Datum</b>${a.datum || "\u2013"}</span>
          <span class="chip"><b>Typ</b>${a.typ || "\u2013"}</span>
          <span class="chip noten"><b>${a.anzahl} Foto(s)${a.offen ? ` \u00b7 ${a.offen} offen` : ""}${schnitt}</b></span>
        </div>
        <button type="button" class="del-btn arbeit-del" title="Arbeit löschen">\ud83d\uddd1</button>`;
      const img = card.querySelector("img");
      if (img) img.onerror = () => { img.hidden = true; card.querySelector(".arbeit-placeholder").hidden = false; };
      card.style.cursor = "pointer";
      card.onclick = () => { history.pushState({}, "", `/arbeiten/${a.id}`); route(); };
      card.querySelector(".arbeit-del").onclick = async (e) => {
        e.stopPropagation();
        if (!confirm(`Arbeit „${a.titel || a.fach}" wirklich komplett löschen (alle Fotos + Dateien)?`)) return;
        await fetch(`/api/arbeiten/${a.id}`, { method: "DELETE" });
        toast("Arbeit gelöscht");
        ladeArbeiten();
      };
      inner.appendChild(card);
    }
    sec.appendChild(inner);
    grid.appendChild(sec);
  }
}

/* Globales ＋-Popup auf jeder Seite */
function openModal(title, bodyEl) {
  $("modalTitle").textContent = title;
  const mb = $("modalBody");
  mb.innerHTML = "";
  if (bodyEl) mb.appendChild(bodyEl);
  $("modalOverlay").hidden = false;
}
function closeModal() { $("modalOverlay").hidden = true; }
$("modalClose").onclick = closeModal;
$("modalOverlay").addEventListener("click", (e) => { if (e.target === $("modalOverlay")) closeModal(); });

$("btnFab").onclick = () => {
  const sicht = document.querySelector(".view:not([hidden])");
  if (sicht?.id === "view-arbeit") {
    openModal("Hinzufügen", null);
    const mb = $("modalBody");
    mb.innerHTML = `<div class="action-col"><div class="action-group">
      <button type="button" class="action-btn" id="actFotos">📷 Fotos hinzufügen</button>
      <button type="button" class="action-btn" id="actNotiz">✍️ Notiz eintragen</button>
      <button type="button" class="action-btn" id="actEdit">✏️ Arbeit bearbeiten</button>
    </div></div>`;
    $("actFotos").onclick = () => { closeModal(); $("arFotos").click(); };
    $("actNotiz").onclick = () => { closeModal(); $("formNotiz").hidden = false; $("no-noten").focus(); };
    $("actEdit").onclick = () => { closeModal(); $("formArbeit").hidden = false; $("ar-fach").focus(); };
  } else {
    openModal("Neue Arbeit", $("formNeueArbeit"));
    $("formNeueArbeit").hidden = false;
    $("na-fach").focus();
  }
};
for (const sel of [$("na-typ"), $("ar-typ")]) {
  TYPEN.forEach((t) => { const o = document.createElement("option"); o.value = t; o.textContent = t; sel.appendChild(o); });
}
$("na-typ").value = "Klassenarbeit";
$("formNeueArbeit").onsubmit = async (e) => {
  e.preventDefault();
  const r = await post("/api/arbeiten", {
    fach: $("na-fach").value, datum: $("na-datum").value,
    typ: $("na-typ").value, titel: $("na-titel").value,
  });
  const d = await r.json();
  if (d.ok) {
    toast("Arbeit angelegt");
    $("formNeueArbeit").reset();
    closeModal();
    history.pushState({}, "", `/arbeiten/${d.arbeit.id}`); route();
  } else toast("Fehler", true);
};

/* ---------- Arbeits-Detail ---------- */
async function ladeArbeit(id) {
  aktuelleArbeit = id;
  const d = await (await fetch(`/api/arbeiten/${id}`)).json();
  if (!d.arbeit) { toast("Arbeit nicht gefunden", true); history.pushState({}, "", "/"); route(); return; }
  const a = d.arbeit;
  aktuelleArbeitData = a;
  dirtyCards.clear();
  $("btnSaveAll").hidden = true;
  $("ar-fach").value = a.fach; $("ar-datum").value = fmtDatum(a.datum);
  $("ar-typ").value = a.typ; $("ar-titel").value = a.titel; $("ar-noten").value = a.noten || "";
  $("arbeitHeader").innerHTML = `
    <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:10px">
      <div>
        <b style="font-size:1.2rem">${a.titel || "Ohne Titel"}</b>
        <div class="chips" style="margin-top:8px">
          <span class="chip"><b>Fach</b>${a.fach || "–"}</span>
          <span class="chip"><b>Datum</b>${a.datum || "–"}</span>
          <span class="chip"><b>Typ</b>${a.typ || "–"}</span>
          ${a.noten ? `<span class="chip noten"><b>Note</b>${a.noten}</span>` : ""}
        </div>
      </div>
      <button type="button" class="manuell-btn" id="btnArbeitEdit">✏️</button>
    </div>`;
  $("btnArbeitEdit").onclick = () => { $("formArbeit").hidden = !$("formArbeit").hidden; };
  const grid = $("dokuGrid");
  grid.innerHTML = "";
  $("leerDokus").hidden = d.dokumente.length > 0;
  for (const doc of d.dokumente) renderDokument(grid, doc);
}

function saveAll() {
  const cards = document.querySelectorAll(".doku-card.dirty");
  cards.forEach((card) => {
    const docId = card.dataset.doc;
    const felder = {};
    const dimg = card.querySelector(".doku-img-wrap img");
  if (dimg) dimg.onerror = () => {
    dimg.closest(".doku-img-wrap").outerHTML = '<div class="arbeit-placeholder" style="height:190px">\u26a0\ufe0f nicht anzeigbar</div>';
  };
  card.querySelectorAll("[data-f]").forEach((el) => { felder[el.dataset.f] = el.value; });
    post(`/api/dokumente/${docId}/felder`, felder);
  });
  if (cards.length) toast(`${cards.length} Dokument(e) gespeichert`);
  dirtyCards.clear();
  $("btnSaveAll").hidden = true;
  setTimeout(() => ladeArbeit(aktuelleArbeit), 400);
}
$("btnSaveAll").onclick = saveAll;

function renderDokument(grid, doc) {
  const a = aktuelleArbeitData || {};
  const card = document.createElement("div");
  card.className = "doku-card karte";
  card.dataset.doc = doc.id;
  const offen = doc.status === "pruefung";
  const esc = (s) => String(s ?? "").replace(/"/g, "&quot;");
  card.innerHTML = `
    ${doc.bild ? `<div class="doku-img-wrap"><img src="${doc.bild}" alt=""></div>` : `<div class="arbeit-placeholder">🗒</div>`}
    <div class="doku-felder">
      <div class="chips" style="margin-top:8px">
        <span class="chip"><b>Fach</b>${esc(doc.fach || a.fach || "–")}</span>
        <span class="chip"><b>Datum</b>${esc(doc.datum || a.datum || "–")}</span>
        <span class="chip"><b>Typ</b>${esc(doc.typ || a.typ || "–")}</span>
      </div>
      <input type="hidden" data-f="fach" value="${esc(doc.fach || a.fach)}">
      <input type="hidden" data-f="datum" value="${esc(doc.datum || a.datum)}">
      <input type="hidden" data-f="typ" value="${esc(doc.typ || a.typ)}">
      <input data-f="titel" value="${esc(doc.titel || "")}" placeholder="Bereich / Seite (z. B. Grammatik, Vokabeln, S. 2)">
      <input data-f="noten" value="${(doc.noten && doc.noten.length ? doc.noten.join(", ") : (a.noten || ""))}" placeholder="Note (z. B. 2)">
    </div>
    <div class="doku-hint">Fach/Datum/Typ kommen aus der Arbeit — pro Foto nur Bereich + Note</div>
    ${doc.rohtext ? `<details class="rohtext"><summary>Erkannter Text</summary><pre>${doc.rohtext}</pre></details>` : ""}
    <div class="doku-actions">
      ${offen ? `<button type="button" class="btn-ok">✔ Übernehmen</button>` : ""}
      <button type="button" class="btn-re">🤖 Erneut</button>
      <button type="button" class="btn-del">🗑</button>
    </div>`;
  card.querySelectorAll("[data-f]").forEach((el) => {
    el.addEventListener("input", () => {
      card.classList.add("dirty");
      dirtyCards.add(doc.id);
      $("btnSaveAll").hidden = dirtyCards.size === 0;
      $("btnSaveAll").textContent = `💾 ${dirtyCards.size} Änderung(en) speichern`;
    });
  });
  const ok = card.querySelector(".btn-ok");
  if (ok) ok.onclick = async () => {
    await post(`/api/dokumente/${doc.id}/uebernehmen`, {});
    toast("Übernommen ✔");
    ladeArbeit(aktuelleArbeit); ladeArbeiten(); ladeUebersicht();
  };
  card.querySelector(".btn-re").onclick = async () => {
    const r = await post(`/api/dokumente/${doc.id}/erneut`, {});
    toast(r.ok ? "Neu erkannt" : (r.fehler || "Fehler"), !r.ok);
    if (r.ok) ladeArbeit(aktuelleArbeit);
  };
  card.querySelector(".btn-del").onclick = async () => {
    if (!confirm("Dieses Dokument löschen?")) return;
    await fetch(`/api/dokumente/${doc.id}`, { method: "DELETE" });
    toast("Gelöscht");
    ladeArbeit(aktuelleArbeit); ladeArbeiten();
  };
  grid.appendChild(card);
}

$("formArbeit").onsubmit = async (e) => {
  e.preventDefault();
  await post(`/api/arbeiten/${aktuelleArbeit}`, {
    fach: $("ar-fach").value, datum: $("ar-datum").value, typ: $("ar-typ").value,
    titel: $("ar-titel").value, noten: $("ar-noten").value,
  });
  toast("Arbeit gespeichert — Note auf alle offenen Fotos übernommen");
  ladeArbeiten();
  ladeArbeit(aktuelleArbeit);
};
$("btnArbeitLoeschen").onclick = async () => {
  if (!confirm("Diese Arbeit inkl. aller Fotos löschen?")) return;
  await fetch(`/api/arbeiten/${aktuelleArbeit}`, { method: "DELETE" });
  toast("Arbeit gelöscht");
  history.pushState({}, "", "/"); route();
};
$("fotosGlobal").addEventListener("change", async (e) => {
  const files = [...e.target.files];
  if (!files.length) return;
  $("uploadStatus").textContent = `${files.length} Foto(s) werden hochgeladen …`;
  for (const f of files) {
    const fd = new FormData();
    fd.append("foto", f);
    await fetch("/api/upload", { method: "POST", body: fd });
  }
  $("uploadStatus").textContent = `\u2714 ${files.length} hochgeladen`;
  e.target.value = "";
  ladeArbeiten();
  setTimeout(() => { $("uploadStatus").textContent = ""; }, 4000);
});

const dz = $("dropzone");
if (dz) {
  dz.onclick = () => $("arFotos").click();
  ["dragover", "dragenter"].forEach((ev) => dz.addEventListener(ev, (e) => { e.preventDefault(); dz.classList.add("over"); }));
  ["dragleave", "drop"].forEach((ev) => dz.addEventListener(ev, (e) => { e.preventDefault(); dz.classList.remove("over"); }));
  dz.addEventListener("drop", (e) => {
    if (e.dataTransfer.files.length) $("arFotos").files = e.dataTransfer.files;
    $("arFotos").dispatchEvent(new Event("change"));
  });
}

$("arFotos").addEventListener("change", async (e) => {
  const files = e.target.files;
  if (!files.length) return;
  const fd = new FormData();
  for (const f of files) fd.append("fotos", f);
  const r = await fetch(`/api/arbeiten/${aktuelleArbeit}/fotos`, { method: "POST", body: fd });
  const d = await r.json();
  toast(r.ok ? `${d.hochgeladen} Foto(s) hochgeladen${d.duplikate ? `, ${d.duplikate} Duplikat(e)` : ""} — Worker verarbeitet` : "Fehler", !r.ok);
  e.target.value = "";
  statusLaden();
  setTimeout(() => ladeArbeit(aktuelleArbeit), 1500);
});

$("formNotiz").onsubmit = async (e) => {
  e.preventDefault();
  const r = await post(`/api/arbeiten/${aktuelleArbeit}/notiz`, {
    titel: $("no-titel").value, noten: $("no-noten").value,
  });
  if (r.ok) { toast("Notiz eingetragen ✔"); $("formNotiz").reset(); $("formNotiz").hidden = true; ladeArbeit(aktuelleArbeit); }
  else toast("Fehler", true);
};

/* ---------- Übersicht (unverändert) ---------- */
function sparkline(verlauf) {
  const svg = $("verlaufSvg");
  svg.innerHTML = "";
  if (!verlauf || verlauf.length < 2) return;
  const w = 300, h = 80, pad = 6;
  const werte = verlauf.map((v) => v.wert);
  const min = Math.min(...werte, 1), max = Math.max(...werte, 6);
  const pts = verlauf.map((v, i) => {
    const x = pad + (i / (verlauf.length - 1)) * (w - 2 * pad);
    const y = h - pad - ((v.wert - min) / (max - min || 1)) * (h - 2 * pad);
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  });
  const line = document.createElementNS("http://www.w3.org/2000/svg", "polyline");
  line.setAttribute("points", pts.join(" "));
  line.setAttribute("fill", "none"); line.setAttribute("stroke", "#d8f34e");
  line.setAttribute("stroke-width", "3"); line.setAttribute("stroke-linecap", "round");
  svg.appendChild(line);
  for (const p of pts) {
    const [x, y] = p.split(",").map(Number);
    const c = document.createElementNS("http://www.w3.org/2000/svg", "circle");
    c.setAttribute("cx", x); c.setAttribute("cy", y); c.setAttribute("r", 3.5);
    c.setAttribute("fill", "#ffb26b");
    svg.appendChild(c);
  }
}
function filterUndRender() {
  const text = $("fText").value.toLowerCase();
  const fach = $("fFach").value, typ = $("fTyp").value;
  const rows = uebersichtAlle.filter((e) =>
    (!fach || e.fach === fach) && (!typ || e.typ === typ) &&
    (!text || `${e.titel} ${Array.isArray(e.noten) ? e.noten.join(" ") : e.noten}`.toLowerCase().includes(text)));
  const cont = $("fachGruppen");
  cont.innerHTML = "";
  $("leerUe").hidden = rows.length > 0;
  const gruppen = {};
  for (const e of rows) (gruppen[e.fach || "Sonstiges"] = gruppen[e.fach || "Sonstiges"] || []).push(e);
  for (const [f, eintraege] of Object.entries(gruppen).sort((a, b) => a[0].localeCompare(b[0]))) {
    const sec = document.createElement("div");
    sec.className = "fach-section karte";
    sec.innerHTML = `<div class="fach-head"><span class="fach-ico">📁</span><b>${f}</b><span class="chip">${eintraege.length}×</span></div>
      <table><thead><tr><th>Datum</th><th>Typ</th><th>Titel</th><th>Noten</th><th></th></tr></thead>
      <tbody></tbody></table>`;
    const body = sec.querySelector("tbody");
    for (const e of eintraege) {
      const noten = Array.isArray(e.noten) ? e.noten.join(", ") : (e.noten || "–");
      const tr = document.createElement("tr");
      tr.innerHTML = `<td>${e.datum || "–"}</td><td>${e.typ}</td><td>${e.titel}</td><td class="noten-zelle">${noten || "–"}</td>`;
      const td = document.createElement("td");
      const btn = document.createElement("button");
      btn.className = "del-btn"; btn.textContent = "🗑"; btn.title = "Löschen";
      btn.onclick = async () => {
        if (!confirm(`„${e.titel}" löschen?`)) return;
        await fetch(`/api/dokumente/${e.id}`, { method: "DELETE" });
        ladeUebersicht();
      };
      td.appendChild(btn); tr.appendChild(td); body.appendChild(tr);
    }
    cont.appendChild(sec);
  }
}
async function ladeUebersicht() {
  const d = await (await fetch("/api/uebersicht")).json();
  uebersichtAlle = [...d.eintraege].sort((a, b) => (b.datum || "").localeCompare(a.datum || ""));
  const chips = $("fachChips");
  chips.innerHTML = "";
  for (const [fach, info] of Object.entries(d.faecher).sort((a, b) => a[0].localeCompare(b[0]))) {
    const c = document.createElement("button");
    c.type = "button"; c.className = "chip chip-btn";
    const schnitt = info.durchschnitt != null ? ` · Ø ${info.durchschnitt.toFixed(2)}` : "";
    c.innerHTML = `<b>${fach}</b>${info.anzahl}×${schnitt}`;
    c.onclick = () => {
      $("verlaufBox").hidden = false;
      $("verlaufTitel").textContent = `${fach} — Verlauf (${info.anzahl}, Ø ${info.durchschnitt ?? "–"})`;
      sparkline(info.verlauf);
    };
    chips.appendChild(c);
  }
  const fFach = $("fFach"), fTyp = $("fTyp");
  const fv = fFach.value, tv = fTyp.value;
  fFach.innerHTML = '<option value="">alle Fächer</option>';
  for (const fach of Object.keys(d.faecher).sort()) {
    const o = document.createElement("option"); o.value = fach; o.textContent = fach; fFach.appendChild(o);
  }
  fFach.value = fv;
  fTyp.innerHTML = '<option value="">alle Typen</option>';
  for (const t of [...new Set(uebersichtAlle.map((e) => e.typ))].sort()) {
    const o = document.createElement("option"); o.value = t; o.textContent = t; fTyp.appendChild(o);
  }
  fTyp.value = tv;
  filterUndRender();
}
$("fText").oninput = filterUndRender;
$("fFach").onchange = filterUndRender;
$("fTyp").onchange = filterUndRender;
$("verlaufZu").onclick = () => { $("verlaufBox").hidden = true; };

/* ---------- Einstellungen ---------- */

function renderFachChips() {
  const c = $("faecherChips");
  c.innerHTML = "";
  for (const f of settingsFaecher) {
    const chip = document.createElement("span");
    chip.className = "chip fach-chip";
    chip.innerHTML = `<b>${f}</b>`;
    const x = document.createElement("button");
    x.type = "button"; x.className = "chip-x"; x.textContent = "✕";
    x.onclick = () => { settingsFaecher = settingsFaecher.filter((g) => g !== f); renderFachChips(); };
    chip.appendChild(x);
    c.appendChild(chip);
  }
}

$("btnFachAdd").onclick = () => {
  const v = $("faecherNeu").value.trim();
  if (v && !settingsFaecher.includes(v)) { settingsFaecher.push(v); renderFachChips(); }
  $("faecherNeu").value = "";
};
$("faecherNeu").addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); $("btnFachAdd").click(); } });

$("btnLogout").onclick = () => { location.href = "/api/logout"; };
$("btnReset").onclick = async () => {
  if (!confirm("WIRKLICH alles zurücksetzen? Alle Arbeiten, Fotos, Einstellungen — Login bleibt. Danach startet die Einrichtung neu.")) return;
  if (!confirm("Letzte Warnung: nicht rückgängig!")) return;
  const r = await post("/api/reset", {});
  if (r.ok) { toast("Zurückgesetzt — Einrichtung startet"); setTimeout(() => { $("setupOverlay").hidden = false; setupState.step = 0; renderSetup(); }, 800); }
  else toast("Fehler", true);
};
$("btnDatenLoeschen").onclick = async () => {
  if (!confirm("WIRKLICH ALLE Daten löschen? Alle Arbeiten, Fotos und Einträge sind danach weg!")) return;
  if (!confirm("Letzte Warnung: nicht rückgängig zu machen. Wirklich löschen?")) return;
  const r = await fetch("/api/daten", { method: "DELETE" });
  toast(r.ok ? "Alle Daten gelöscht" : "Fehler", !r.ok);
  ladeArbeiten(); ladeUebersicht();
};

async function ladeAbout() {
  $("aboutText").textContent = t("about_text");
  $("aboutFeat").textContent = t("feat_list");
  $("aboutSec").textContent = t("sec_list");
  const st = await (await fetch("/api/status")).json();
  $("aboutVersion").textContent = `${t("version")} ${st.version} · ${st.engine} · ${st.plan === "cloud" ? t("plan_cloud_t") : t("plan_lokal_t")}`;
  const liz = await (await fetch("/api/lizenz")).json();
  $("planLine").textContent = liz.plan === "cloud"
    ? `${t("plan_active")}: ${t("plan_cloud_t")} — ${t("plan_valid")} ${new Date(liz.gueltig_bis * 1000).toLocaleDateString(LANG === "en" ? "en-GB" : "de-DE")}`
    : `${t("plan_active")}: ${t("plan_lokal_t")} (0 €)`;
}

async function ladeSettings() {
  const s = await (await fetch("/api/einstellungen")).json();
  $("ollama_url").value = s.ollama_url || "";
  $("model").value = s.model || "";
  $("ocr_engine").value = s.ocr_engine || "tesseract";
  $("intervall").value = s.intervall || 10;
  settingsFaecher = Array.isArray(s.faecher) ? [...s.faecher] : [];
  renderFachChips();
  const dl = $("fachVorschlaege");
  dl.innerHTML = "";
  for (const f of FACH_VORSCHLAEGE) {
    if (!settingsFaecher.includes(f)) {
      const o = document.createElement("option"); o.value = f; dl.appendChild(o);
    }
  }
  $("language").value = s.language || LANG || "de";
  $("setup_immer").value = s.setup_immer || "1";
  $("mode").value = s.mode || "lokal";
  $("cloudWarn").hidden = $("mode").value !== "cloud";
  $("cloudWarn").textContent = t("cloud_warn");
  $("immich_url").value = s.immich_url || "";
  $("immich_api_key").value = s.immich_api_key || "";
  $("gateLine").textContent = "🔒 " + (LANG === "en" ? "Signed in as: " : "Angemeldet als: ") + (s.admin_user || "admin");
}
$("formSettings").onsubmit = async (e) => {
  e.preventDefault();
  const r = await post("/api/einstellungen", {
    language: $("language").value, mode: $("mode").value, setup_immer: $("setup_immer").value,
    ollama_url: $("ollama_url").value.trim(), model: $("model").value.trim(),
    ocr_engine: $("ocr_engine").value, intervall: parseInt($("intervall").value, 10) || 10,
    faecher: settingsFaecher,
    immich_url: $("immich_url").value.trim(), immich_api_key: $("immich_api_key").value,
  });
  $("msg").textContent = r.ok ? (LANG === "en" ? "Saved." : "Gespeichert.") : (LANG === "en" ? "Save failed." : "Fehler beim Speichern.");
  if (r.ok && $("language").value !== LANG) { setLang($("language").value); }
};
$("mode").onchange = () => { $("cloudWarn").hidden = $("mode").value !== "cloud"; $("cloudWarn").textContent = t("cloud_warn"); };
$("language").onchange = () => setLang($("language").value);
$("btnPw").onclick = async () => {
  const s = await (await fetch("/api/einstellungen")).json();
  const r = await post("/api/passwort", { user: s.admin_user, alt: $("pw_alt").value, neu: $("pw_neu").value });
  toast(r.ok ? (LANG === "en" ? "Password changed — please sign in again" : "Passwort geändert — bitte neu anmelden") : (r.fehler || "Fehler"), !r.ok);
  if (r.ok) setTimeout(() => { location.href = "/api/logout"; }, 1200);
};
$("btnTess").onclick = async () => {
  $("btnTess").disabled = true;
  const r = await post("/api/tesseract/install", {});
  if (r.ok && r.installiert) toast(t("tess_ok"));
  else if (r.anleitung) toast(t("tess_anleitung") + r.anleitung, true);
  else toast(r.fehler || "Fehler", true);
  $("btnTess").disabled = false;
  statusLaden();
};
$("btnLicense").onclick = async () => {
  const r = await post("/api/lizenz", { key: $("license_key").value });
  toast(r.ok ? t("license_set_ok") : t("license_bad"), !r.ok);
};
$("btnTest").onclick = async () => {
  const t = await (await fetch("/api/einstellungen/test")).json();
  $("msg").textContent = `Ollama: ${t.ollama ? "erreichbar" : "nicht erreichbar"} · Immich: ${t.immich ? "erreichbar" : "nicht erreichbar"}`;
};
$("btnSetupNeu").onclick = async () => {
  await post("/api/einstellungen", { onboarding_done: "0" });
  location.reload();
};
async function checkUpdate() {
  try {
    const r = await fetch("/api/update/check");
    const d = await r.json();
    $("updateDot").hidden = !(d.ok && d.update_verfuegbar);
    if (d.ok && d.update_verfuegbar) {
      $("btnUpdate").textContent = `🔄 Update verfügbar (${d.remote}) — jetzt installieren`;
    }
  } catch {}
}

$("btnUpdate").onclick = async () => {
  $("btnUpdate").disabled = true;
  $("updateMsg").textContent = "Update läuft — baut Image neu und startet Container neu …";
  try {
    const r = await post("/api/update", {});
    const d = await r.json();
    $("updateMsg").textContent = d.ok
      ? "✔ Update fertig — Container startet neu, Seite lädt gleich neu …"
      : "⚠ " + (d.fehler || "unbekannter Fehler");
    if (d.ok) setTimeout(() => location.reload(), 12000);
  } catch (e) {
    $("updateMsg").textContent = "⚠ " + e.message;
  } finally {
    $("btnUpdate").disabled = false;
  }
};

/* ---------- Setup-Assistent ---------- */
const setupState = { step: 0, engine: "tesseract", lang: "de", mode: "lokal", user: "", pass: "" };
const SETUP_STEPS = 7;
const FACH_DEFAULT = "Mathematik, Deutsch, Englisch, Französisch, Latein, Biologie, Chemie, Physik, Informatik, Geschichte, Geografie, Politik, Ethik, Religion, Kunst, Musik, Sport, Wirtschaft";
function setupSlide(html) {
  $("setupBody").innerHTML = `<div class="setup-slide">${html}</div>`;
  $("setupBar").style.width = `${((setupState.step + 1) / SETUP_STEPS) * 100}%`;
  $("setupBack").disabled = setupState.step === 0;
}
function renderSetup() {
  const s = setupState.step;
  if (s === 0) {
    setupSlide(`<div class="setup-hero">📚</div><h2>Willkommen beim Notenmanager</h2>
      <p class="sub">Fotos von Arbeiten automatisch erkennen, pro Fach ablegen und alles wiederfinden. Richtet sich in einer Minute ein.</p>
      <label>Sprache / Language
        <select id="s-lang"><option value="de">🇩🇪 Deutsch</option><option value="en">🇬🇧 English</option></select>
      </label>`);
    $("s-lang").value = setupState.lang;
    $("s-lang").onchange = () => { setupState.lang = $("s-lang").value; setLang(setupState.lang); };
    $("setupNext").textContent = "Los geht's →";
  } else if (s === 1) {
    setupSlide(`<h2>🔒 Zugang festlegen</h2><p class="sub">Benutzername & Passwort für den Login — mínimo 8 Zeichen:</p>
      <label>Benutzername<input id="s-user" type="text" placeholder="z. B. fabian" autocomplete="username"></label>
      <label>Passwort<input id="s-pass" type="password" placeholder="mind. 8 Zeichen" autocomplete="new-password"></label>`);
    $("s-user").value = setupState.user; $("s-pass").value = setupState.pass;
    $("s-user").oninput = () => setupState.user = $("s-user").value;
    $("s-pass").oninput = () => setupState.pass = $("s-pass").value;
    $("setupNext").textContent = "Weiter →";
  } else if (s === 2) {
    setupSlide(`<h2>Zugriff: lokal oder Cloud?</h2><p class="sub">Wie soll der Notenmanager erreichbar sein?</p>
      <button type="button" class="setup-option ${setupState.mode === "lokal" ? "sel" : ""}" data-mode="lokal">
        <span class="ico">🏠</span><span><b>Lokal</b><small>Nur im Heimnetz — empfohlen, maximal sicher</small></span></button>
      <button type="button" class="setup-option ${setupState.mode === "cloud" ? "sel" : ""}" data-mode="cloud">
        <span class="ico">☁️</span><span><b>Cloud</b><small>Über Internet erreichbar — nur mit VPN/Tailscale oder TLS-Reverse-Proxy!</small></span></button>`);
    document.querySelectorAll("[data-mode]").forEach((b) =>
      b.onclick = () => { setupState.mode = b.dataset.mode;
        document.querySelectorAll("[data-mode]").forEach((x) => x.classList.toggle("sel", x === b)); });
    $("setupNext").textContent = "Weiter →";
  } else if (s === 3) {
    const opts = [
      ["off", "✍️", "Nur manuell", "Fotos sammeln, alles selbst eintragen — am schnellsten"],
      ["immich", "📸", "Immich ML-OCR", "Nutzt deinen Immich-Server — beste Erkennung"],
      ["tesseract", "🐳", "Tesseract (lokal)", "Läuft komplett in diesem Container"],
      ["ollama", "🦙", "Ollama Vision", "Externes Vision-Modell auf deinem PC"],
    ];
    setupSlide(`<h2>Wie sollen Fotos erkannt werden?</h2><p class="sub">Wähle die OCR-Engine:</p>` +
      opts.map(([v, ico, b, sm]) =>
        `<button type="button" class="setup-option ${setupState.engine === v ? "sel" : ""}" data-engine="${v}">
           <span class="ico">${ico}</span><span><b>${b}</b><small>${sm}</small></span></button>`).join(""));
    document.querySelectorAll(".setup-option").forEach((b) =>
      b.onclick = () => { setupState.engine = b.dataset.engine;
        document.querySelectorAll(".setup-option").forEach((x) => x.classList.toggle("sel", x === b)); });
    $("setupNext").textContent = "Weiter →";
  } else if (s === 4) {
    setupSlide(`<h2>Dienste verbinden</h2><p class="sub">Optional — leer lassen zum Überspringen:</p>
      <label>Immich-Server<input id="s-immich" type="text" placeholder="http://192.168.1.20:2283"></label>
      <label>Immich-API-Key<input id="s-key" type="password" placeholder="x-api-key …"></label>
      <label>Ollama-URL<input id="s-ollama" type="text" placeholder="http://192.168.1.20:11434"></label>`);
    $("setupNext").textContent = "Weiter →";
  } else if (s === 5) {
    setupSlide(`<h2>Deine Fächer</h2><p class="sub">Kommagetrennt — die OCR erkennt daraus das Fach:</p>
      <label>Fächer<input id="s-faecher" type="text" value="${FACH_DEFAULT}"></label>`);
    $("setupNext").textContent = "Fertig 🎉";
  }
}
async function closeSetup(finished) {
  try {
    if (finished) {
      if (setupState.user && setupState.pass) {
        await post("/api/setup/zugang", { user: setupState.user, pass: setupState.pass }).catch(() => {});
      }
      const st = await (await fetch("/api/status")).json();
      const d = { ocr_engine: setupState.engine, language: setupState.lang, mode: setupState.mode,
                 last_seen_version: st.version };
      if ($("s-immich")) d.immich_url = $("s-immich").value.trim();
      if ($("s-key")) d.immich_api_key = $("s-key").value.trim();
      if ($("s-ollama")) d.ollama_url = $("s-ollama").value.trim();
      if ($("s-faecher")) d.faecher = $("s-faecher").value.split(",").map((f) => f.trim()).filter(Boolean);
      await post("/api/einstellungen", { ...d, onboarding_done: "1" });
    } else {
      await post("/api/einstellungen", { onboarding_done: "1" }).catch(() => {});
    }
  } finally {
    $("setupOverlay").hidden = true;
  }
  toast(finished ? "Alles eingerichtet! 🎉" : "Setup übersprungen");
  statusLaden();
}
$("setupNext").onclick = async () => {
  if (setupState.step < SETUP_STEPS - 1) { setupState.step++; renderSetup(); }
  else {
    setupSlide(`<div class="setup-success"><div class="check">✓</div>
      <h2>Alles bereit!</h2><p class="sub">Viel Spaß mit dem Notenmanager!</p></div>`);
    $("setupNext").style.visibility = "hidden";
    $("setupBar").style.width = "100%";
    setTimeout(() => closeSetup(true), 1400);
  }
};
$("setupBack").onclick = () => { if (setupState.step > 0) { setupState.step--; renderSetup(); } };
$("setupClose").onclick = () => closeSetup(false);
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && !$("setupOverlay").hidden) closeSetup(false);
});
async function checkOnboarding() {
  try {
    const st = await (await fetch("/api/status")).json();
    const s = await (await fetch("/api/einstellungen")).json();
    const neu = !st.admin_set || s.onboarding_done !== "1" || (s.setup_immer !== "0" && s.last_seen_version !== st.version);
    if (neu) { $("setupOverlay").hidden = false; setupState.step = 0; renderSetup(); }
    return;
  } catch (e) { /* ... */ }
}
async function checkOnboardingAlt() {
  const s = await (await fetch("/api/einstellungen")).json();
  if (s.onboarding_done !== "1") { setupState.step = 0; $("setupOverlay").hidden = false; renderSetup(); }
  const st = await (await fetch("/api/status")).json();
  $("versionLine").textContent = "Notenmanager v" + (st.version || "?");
}

/* ---------- Start ---------- */
setLang(localStorage.getItem("nm_lang") || "de");
route();
checkOnboarding();
checkUpdate();
setInterval(checkUpdate, 60000);
setInterval(() => {
  statusLaden();
  // nicht neu laden, während der Nutzer tippt oder ungespeicherte Änderungen offen sind
  const tippt = ["INPUT", "SELECT", "TEXTAREA"].includes(document.activeElement?.tagName);
  if (tippt || dirtyCards.size > 0) return;
  const sicht = document.querySelector(".view:not([hidden])");
  if (sicht?.id === "view-uebersicht") ladeUebersicht();
  if (sicht?.id === "view-arbeiten") ladeArbeiten();
  if (sicht?.id === "view-arbeit" && aktuelleArbeit) ladeArbeit(aktuelleArbeit);
}, 10000);
