const $ = (id) => document.getElementById(id);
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

let aktueller = null;
let uploadQueue = [];
let uebersichtAlle = [];

/* ---------- Router ---------- */
const ROUTES = { "/": "view-pruefen", "/pruefen": "view-pruefen", "/uebersicht": "view-uebersicht", "/einstellungen": "view-einstellungen" };

function route() {
  const p = location.pathname;
  const view = ROUTES[p] || "view-pruefen";
  document.querySelectorAll(".view").forEach((v) => (v.hidden = v.id !== view));
  document.querySelectorAll(".bottomnav a").forEach((a) =>
    a.classList.toggle("active", a.dataset.route === (p === "/pruefen" ? "/" : p)));
  if (view === "view-pruefen") { naechstenLaden(); statusLaden(); }
  if (view === "view-uebersicht") ladeUebersicht();
  if (view === "view-einstellungen") ladeSettings();
}
document.querySelectorAll(".bottomnav a").forEach((a) =>
  a.addEventListener("click", (e) => { e.preventDefault(); history.pushState({}, "", a.getAttribute("href")); route(); }));
window.addEventListener("popstate", route);

/* ---------- Setup-Assistent (First Run) ---------- */
const setupState = { step: 0, data: {} };
const SETUP_STEPS = [
  () => `<label>Wie sollen Fotos erkannt werden?
      <select id="s-engine">
        <option value="immich">📸 Immich ML-OCR (empfohlen, wenn du Immich nutzt)</option>
        <option value="tesseract">🐳 Tesseract (läuft komplett in diesem Container)</option>
        <option value="ollama">🦙 Ollama Vision-Modell (extern)</option>
      </select></label>`,
  () => `<label>Immich-Server (nur bei Immich-Engine)
      <input id="s-immich" type="text" placeholder="http://192.168.1.20:2283"></label>
    <label>Immich-API-Key
      <input id="s-key" type="password" placeholder="x-api-key …"></label>
    <label>Ollama-URL (nur bei Ollama-Engine)
      <input id="s-ollama" type="text" placeholder="http://192.168.1.20:11434"></label>`,
  () => `<label>Fächer (kommagetrennt)
      <input id="s-faecher" type="text" value="Mathematik, Deutsch, Englisch, Französisch, Latein, Biologie, Chemie, Physik, Informatik, Geschichte, Geografie, Politik, Ethik, Religion, Kunst, Musik, Sport, Wirtschaft"></label>`,
];
function renderSetupStep() {
  $("setupStep").innerHTML = SETUP_STEPS[setupState.step]();
  const dots = `<div class="setup-dots">${SETUP_STEPS.map((_, i) => `<i class="${i <= setupState.step ? "on" : ""}"></i>`).join("")}</div>`;
  $("setupStep").insertAdjacentHTML("beforeend", dots);
  $("setupNext").textContent = setupState.step === SETUP_STEPS.length - 1 ? "Fertig 🎉" : "Weiter →";
}
async function saveSetup() {
  setupState.data.ocr_engine = $("s-engine")?.value || setupState.data.ocr_engine;
  if ($("s-immich")) setupState.data.immich_url = $("s-immich").value.trim();
  if ($("s-key")) setupState.data.immich_api_key = $("s-key").value.trim();
  if ($("s-ollama")) setupState.data.ollama_url = $("s-ollama").value.trim();
  if ($("s-faecher")) setupState.data.faecher = $("s-faecher").value.split(",").map((f) => f.trim()).filter(Boolean);
  await post("/api/einstellungen", { ...setupState.data, onboarding_done: "1" });
  $("setupOverlay").hidden = true;
  toast("Eingerichtet! 🎉");
  statusLaden();
}
$("setupNext").onclick = async () => {
  if (setupState.step < SETUP_STEPS.length - 1) { setupState.step++; renderSetupStep(); }
  else await saveSetup();
};
$("setupSkip").onclick = async () => {
  await post("/api/einstellungen", { onboarding_done: "1" });
  $("setupOverlay").hidden = true;
};
async function checkOnboarding() {
  const s = await (await fetch("/api/einstellungen")).json();
  if (s.onboarding_done !== "1") { setupState.step = 0; renderSetupStep(); $("setupOverlay").hidden = false; }
  $("versionLine").textContent = "Notenmanager v" + ((await (await fetch("/api/status")).json()).version || "?");
}

/* ---------- Prüfen ---------- */
async function statusLaden() {
  const s = await (await fetch("/api/status")).json();
  const engine = s.engine === "tesseract"
    ? (s.ocr_bereit ? "🟢 OCR (Tesseract) bereit" : "🔴 Tesseract fehlt")
    : s.engine === "immich"
      ? (s.immich ? "🟢 Immich OCR" : "🔴 Immich nicht erreichbar")
      : (s.ollama_erreichbar ? "🟢 Ollama läuft" : "🔴 Ollama aus");
  $("status").textContent =
    `${engine}${s.worker_alive ? "" : " · ⚠ Worker"} · offen: ${s.offen} · wartend: ${s.wartend_im_eingang}`;
  const f = (s.watcher_fehler || [])[0];
  if (f) {
    $("uploadStatus").textContent = `⚠ ${f.datei}: ${f.fehler}`;
    $("uploadStatus").style.color = "#ffb4ab";
  }
}

async function naechstenLaden() {
  const d = await (await fetch("/api/naechster")).json();
  if (d.leer) {
    $("karte").hidden = true; $("leer").hidden = false;
    $(".Knoepfe").style.display = "none";
    return;
  }
  aktueller = d;
  $("karte").hidden = false; $("leer").hidden = true;
  $(".Knoepfe").style.display = "flex";
  $("bild").src = "/bilder/" + d.datei;
  $("fach").textContent = d.fach || "?";
  $("datum").textContent = d.datum || "?";
  $("typ").textContent = d.typ || "?";
  $("titel").textContent = d.titel || "?";
  $("noten").textContent = (d.noten || []).join(", ") || "–";
  $("rohtext").textContent = d.rohtext || "(kein Text erkannt)";
  $("korrektur").hidden = true;
}

const karte = $("karte");
let startX = null, startY = null;
karte.addEventListener("pointerdown", (e) => { startX = e.clientX; startY = e.clientY; karte.setPointerCapture(e.pointerId); });
karte.addEventListener("pointermove", (e) => {
  if (startX === null) return;
  const dx = e.clientX - startX, dy = e.clientY - startY;
  karte.style.transform = `translate(${dx}px, ${dy}px) rotate(${dx / 12}deg)`;
});
karte.addEventListener("pointerup", (e) => {
  if (startX === null) return;
  const dx = e.clientX - startX;
  karte.style.transform = "";
  startX = null;
  if (dx > 120) swipe("rechts");
  else if (dx < -120) swipe("links");
});

async function swipe(richtung) {
  if (!aktueller) return;
  if (richtung === "rechts") {
    await post("/api/bestaetigen", { id: aktueller.id });
  } else {
    $("korrektur").hidden = false;
    $("k-fach").value = aktueller.fach;
    $("k-datum").value = aktueller.datum;
    $("k-typ").value = aktueller.typ;
    $("k-titel").value = aktueller.titel;
    return;
  }
  naechstenLaden(); statusLaden();
}

$("btn-rechts").onclick = () => swipe("rechts");
$("btn-links").onclick = () => { $("korrektur").hidden = !$("korrektur").hidden; };
$("btn-erneut").onclick = async () => {
  if (!aktueller) return;
  await post("/api/erneut", { id: aktueller.id });
  naechstenLaden(); statusLaden();
};

$("korrektur").onsubmit = async (e) => {
  e.preventDefault();
  const r = await post("/api/korrigieren", {
    id: aktueller.id, fach: $("k-fach").value, datum: $("k-datum").value,
    typ: $("k-typ").value, titel: $("k-titel").value,
  });
  if (r.ok) { naechstenLaden(); statusLaden(); }
};

const typen = ["Klassenarbeit", "Hausaufgabe", "Zeugnis", "Notiz", "Sonstiges"];
for (const sel of [$("k-typ"), $("m-typ")]) {
  typen.forEach((t) => { const o = document.createElement("option"); o.value = t; o.textContent = t; sel.appendChild(o); });
}
$("m-typ").value = "Notiz";

$("btnManuell").onclick = () => { $("manuell").hidden = !$("manuell").hidden; };
$("manuell").onsubmit = async (e) => {
  e.preventDefault();
  const r = await post("/api/eintragen", {
    fach: $("m-fach").value, datum: $("m-datum").value, typ: $("m-typ").value,
    titel: $("m-titel").value, noten: $("m-noten").value,
  });
  const d = await r.json();
  if (r.ok) { toast("✔ eingetragen & einsortiert"); $("manuell").reset(); $("manuell").hidden = true; }
  else toast(`⚠ ${d.fehler}`, true);
  statusLaden();
};

$("btnUpload").onclick = () => { $("uploadPanel").hidden = !$("uploadPanel").hidden; };
function renderQueue() {
  const ul = $("uploadList");
  ul.innerHTML = "";
  uploadQueue.forEach((f, i) => {
    const li = document.createElement("li");
    li.textContent = f.name;
    const x = document.createElement("button");
    x.type = "button"; x.textContent = "✕"; x.className = "del-btn";
    x.onclick = () => { uploadQueue.splice(i, 1); renderQueue(); };
    li.appendChild(x); ul.appendChild(li);
  });
  $("btnUploadAll").textContent = `Alle hochladen (${uploadQueue.length})`;
  $("btnUploadAll").disabled = uploadQueue.length === 0;
}
$("uploadInput").addEventListener("change", (e) => { uploadQueue.push(...e.target.files); e.target.value = ""; renderQueue(); });
$("btnUploadAll").onclick = async () => {
  const files = uploadQueue;
  if (!files.length) return;
  $("uploadStatus").style.color = "#d8f34e";
  let ok = 0, dup = 0;
  await Promise.all(files.map(async (f, i) => {
    const fd = new FormData();
    fd.append("foto", f);
    const r = await fetch("/api/upload", { method: "POST", body: fd });
    const d = await r.json().catch(() => ({}));
    if (r.ok) ok++; else if (d.duplikat) dup++;
    $("uploadStatus").textContent = `${i + 1}/${files.length} hochgeladen …`;
  }));
  uploadQueue = []; renderQueue();
  toast(`${ok} hochgeladen${dup ? `, ${dup} Duplikat(e)` : ""} — Worker verarbeitet`);
  statusLaden(); naechstenLaden();
};

document.addEventListener("keydown", (e) => {
  if (e.target.tagName === "INPUT" || e.target.tagName === "SELECT" || e.target.tagName === "TEXTAREA") return;
  if (e.key === "ArrowRight") $("btn-rechts").click();
  else if (e.key === "ArrowLeft") $("btn-links").click();
  else if (e.key.toLowerCase() === "e") $("btn-erneut").click();
});

/* ---------- Übersicht ---------- */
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
    c.setAttribute("fill", "#cfbcff");
    svg.appendChild(c);
  }
}

function filterUndRender() {
  const text = $("fText").value.toLowerCase();
  const fach = $("fFach").value, typ = $("fTyp").value;
  const rows = uebersichtAlle.filter((e) =>
    (!fach || e.fach === fach) && (!typ || e.typ === typ) &&
    (!text || `${e.titel} ${e.noten}`.toLowerCase().includes(text)));
  const body = $("tabelleBody");
  body.innerHTML = "";
  $("leerUe").hidden = rows.length > 0;
  for (const e of rows) {
    const tr = document.createElement("tr");
    tr.innerHTML = `<td>${e.datum || "–"}</td><td>${e.fach}</td><td>${e.typ}</td>` +
      `<td>${e.titel}</td><td class="noten-zelle">${(e.noten || []).join(", ") || "–"}</td>`;
    const td = document.createElement("td");
    const btn = document.createElement("button");
    btn.className = "del-btn"; btn.textContent = "🗑"; btn.title = "Löschen";
    btn.onclick = async () => {
      if (!confirm(`„${e.titel}" wirklich löschen?`)) return;
      await fetch("/api/loeschen", { method: "DELETE", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id: e.id }) });
      ladeUebersicht();
    };
    td.appendChild(btn); tr.appendChild(td); body.appendChild(tr);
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
      $("verlaufTitel").textContent = `${fach} — Verlauf (${info.anzahl} Einträge, Ø ${info.durchschnitt ?? "–"})`;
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
async function ladeSettings() {
  const s = await (await fetch("/api/einstellungen")).json();
  $("ollama_url").value = s.ollama_url || "";
  $("model").value = s.model || "";
  $("ocr_engine").value = s.ocr_engine || "tesseract";
  $("intervall").value = s.intervall || 10;
  $("faecher").value = Array.isArray(s.faecher) ? s.faecher.join(", ") : "";
  $("immich_url").value = s.immich_url || "";
  $("immich_api_key").value = s.immich_api_key || "";
}

$("formSettings").onsubmit = async (e) => {
  e.preventDefault();
  const r = await post("/api/einstellungen", {
    ollama_url: $("ollama_url").value.trim(),
    model: $("model").value.trim(),
    ocr_engine: $("ocr_engine").value,
    intervall: parseInt($("intervall").value, 10) || 10,
    faecher: $("faecher").value.split(",").map((f) => f.trim()).filter(Boolean),
    immich_url: $("immich_url").value.trim(),
    immich_api_key: $("immich_api_key").value,
  });
  $("msg").textContent = r.ok ? "Gespeichert." : "Fehler beim Speichern.";
};

$("btnTest").onclick = async () => {
  const t = await (await fetch("/api/einstellungen/test")).json();
  $("msg").textContent =
    `Ollama: ${t.ollama ? "erreichbar" : "nicht erreichbar"} · ` +
    `Immich: ${t.immich ? "erreichbar (mit API-Key)" : "nicht erreichbar/konfiguriert"}`;
};

/* ---------- Start ---------- */
route();
checkOnboarding();
setInterval(() => { if (!document.getElementById("view-pruefen").hidden) statusLaden(); }, 10000);
