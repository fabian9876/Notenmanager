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

const typSelect = $("k-typ");
["Klassenarbeit", "Hausaufgabe", "Zeugnis", "Sonstiges"].forEach((t) => {
  const o = document.createElement("option");
  o.value = t; o.textContent = t;
  typSelect.appendChild(o);
});

$("uploadInput").addEventListener("change", async (e) => {
  const files = e.target.files;
  if (!files.length) return;
  $("uploadStatus").textContent = `${files.length} Foto(s) werden hochgeladen …`;
  let ok = 0;
  for (const f of files) {
    const fd = new FormData();
    fd.append("foto", f);
    const r = await fetch("/api/upload", { method: "POST", body: fd });
    if (r.ok) ok++;
  }
  $("uploadStatus").textContent = `${ok}/${files.length} hochgeladen (wartet auf Ollama)`;
  e.target.value = "";
  statusLaden();
});

naechstenLaden();
statusLaden();
setInterval(statusLaden, 10000);
