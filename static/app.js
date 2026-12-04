let aktueller = null;

const $ = (id) => document.getElementById(id);

async function statusLaden() {
  const s = await (await fetch("/api/status")).json();
  const engine = s.engine === "tesseract"
    ? (s.ocr_bereit ? "🟢 OCR (Tesseract) bereit" : "🔴 Tesseract fehlt")
    : (s.ollama_erreichbar ? "🟢 Ollama läuft" : "🔴 Ollama aus");
  $("status").textContent = `${engine} · offen: ${s.offen} · wartend: ${s.wartend_im_eingang}`;
  const f = (s.watcher_fehler || [])[0];
  if (f) {
    $("uploadStatus").textContent = `⚠ ${f.datei}: ${f.fehler}`;
    $("uploadStatus").style.color = "#ffb4ab";
  }
}

async function naechstenLaden() {
  const d = await (await fetch("/api/naechster")).json();
  if (d.leer) {
    $("karte").hidden = true;
    $("leer").hidden = false;
    aktueller = null;
    return;
  }
  aktueller = d.eintrag;
  $("leer").hidden = true;
  $("karte").hidden = false;
  $("korrektur").hidden = true;
  $("bild").src = d.bild_url;
  $("fach").textContent = aktueller.fach;
  $("datum").textContent = aktueller.datum || "unbekannt";
  $("typ").textContent = aktueller.typ;
  $("titel").textContent = aktueller.titel;
  $("noten").textContent = (aktueller.noten || []).join(", ") || "–";
  $("rohtext").textContent = aktueller.rohtext || "(kein Text erkannt)";
  $("k-fach").value = aktueller.fach;
  $("k-datum").value = aktueller.datum;
  $("k-titel").value = aktueller.titel;
  $("k-typ").value = aktueller.typ;
  const karte = $("karte");
  karte.style.transform = "";
}

async function post(url, body) {
  return await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body || {}),
  });
}

$("btn-rechts").onclick = async () => {
  if (!aktueller) return;
  await post("/api/bestaetigen", { id: aktueller.id });
  await naechstenLaden();
  statusLaden();
};

$("btn-links").onclick = () => { $("korrektur").hidden = !$("korrektur").hidden; };

$("btnManuell").onclick = () => { $("manuell").hidden = !$("manuell").hidden; };

$("manuell").onsubmit = async (e) => {
  e.preventDefault();
  const r = await post("/api/eintragen", {
    fach: $("m-fach").value, datum: $("m-datum").value, typ: $("m-typ").value,
    titel: $("m-titel").value, noten: $("m-noten").value,
  });
  const d = await r.json();
  $("uploadStatus").style.color = "#d8f34e";
  $("uploadStatus").textContent = r.ok ? `✔ eingetragen: ${d.ziel.split(/[\\/]/).slice(-3).join("/")}` : `⚠ ${d.fehler}`;
  if (r.ok) { $("manuell").reset(); $("manuell").hidden = true; }
  statusLaden();
};

$("korrektur").onsubmit = async (e) => {
  e.preventDefault();
  if (!aktueller) return;
  await post("/api/korrigieren", {
    id: aktueller.id,
    fach: $("k-fach").value,
    datum: $("k-datum").value,
    typ: $("k-typ").value,
    titel: $("k-titel").value,
  });
  await naechstenLaden();
  statusLaden();
};

$("btn-erneut").onclick = async () => {
  if (!aktueller) return;
  const r = await post("/api/erneut", { id: aktueller.id });
  if (r.status === 503) { alert("Ollama ist gerade nicht erreichbar."); return; }
  await naechstenLaden();
};

(function swipe() {
  const karte = $("karte");
  let startX = 0, startY = 0, dragging = false;
  karte.addEventListener("pointerdown", (e) => {
    dragging = true; startX = e.clientX; startY = e.clientY;
    karte.setPointerCapture(e.pointerId);
  });
  karte.addEventListener("pointermove", (e) => {
    if (!dragging) return;
    const dx = e.clientX - startX, dy = e.clientY - startY;
    karte.style.transform = `translate(${dx}px, ${dy}px) rotate(${dx / 20}deg)`;
  });
  karte.addEventListener("pointerup", (e) => {
    if (!dragging) return;
    dragging = false;
    const dx = e.clientX - startX;
    if (dx > 100) $("btn-rechts").click();
    else if (dx < -100) $("btn-links").click();
    else karte.style.transform = "";
  });
})();

const typen = ["Klassenarbeit", "Hausaufgabe", "Zeugnis", "Notiz", "Sonstiges"];
for (const sel of [$("k-typ"), $("m-typ")]) {
  typen.forEach((t) => {
    const o = document.createElement("option");
    o.value = t; o.textContent = t;
    sel.appendChild(o);
  });
}
$("m-typ").value = "Notiz";

let uploadQueue = [];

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
    li.appendChild(x);
    ul.appendChild(li);
  });
  $("btnUploadAll").textContent = `Alle hochladen (${uploadQueue.length})`;
  $("btnUploadAll").disabled = uploadQueue.length === 0;
}

$("uploadInput").addEventListener("change", (e) => {
  uploadQueue.push(...e.target.files);
  e.target.value = "";
  renderQueue();
});

$("btnUploadAll").onclick = async () => {
  const files = uploadQueue;
  if (!files.length) return;
  $("uploadStatus").style.color = "#d8f34e";
  $("uploadStatus").textContent = `0/${files.length} hochgeladen …`;
  let ok = 0, dup = 0;
  await Promise.all(files.map(async (f, i) => {
    const fd = new FormData();
    fd.append("foto", f);
    const r = await fetch("/api/upload", { method: "POST", body: fd });
    const d = await r.json().catch(() => ({}));
    if (r.ok) ok++; else if (d.duplikat) dup++;
    $("uploadStatus").textContent = `${i + 1}/${files.length} hochgeladen …`;
  }));
  uploadQueue = [];
  renderQueue();
  $("uploadStatus").textContent =
    `${ok} hochgeladen${dup ? `, ${dup} Duplikat(e) übersprungen` : ""} — OCR startet sofort`;
  statusLaden();
  naechstenLaden();
};

document.addEventListener("keydown", (e) => {
  if (e.target.tagName === "INPUT" || e.target.tagName === "SELECT" || e.target.tagName === "TEXTAREA") return;
  if (e.key === "ArrowRight") $("btn-rechts").click();
  else if (e.key === "ArrowLeft") $("btn-links").click();
  else if (e.key.toLowerCase() === "e") $("btn-erneut").click();
});

naechstenLaden();
statusLaden();
setInterval(statusLaden, 10000);
