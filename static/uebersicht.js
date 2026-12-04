const $ = (id) => document.getElementById(id);
let alle = [];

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
  line.setAttribute("fill", "none");
  line.setAttribute("stroke", "#d8f34e");
  line.setAttribute("stroke-width", "3");
  line.setAttribute("stroke-linecap", "round");
  svg.appendChild(line);
  for (const p of pts) {
    const [x, y] = p.split(",").map(Number);
    const c = document.createElementNS("http://www.w3.org/2000/svg", "circle");
    c.setAttribute("cx", x); c.setAttribute("cy", y); c.setAttribute("r", 3.5);
    c.setAttribute("fill", "#cfbcff");
    svg.appendChild(c);
  }
}

function zeigeVerlauf(fach, info) {
  $("verlaufBox").hidden = false;
  $("verlaufTitel").textContent = `${fach} — Verlauf (${info.anzahl} Einträge, Ø ${info.durchschnitt ?? "–"})`;
  sparkline(info.verlauf);
}

function filterUndRender() {
  const text = $("fText").value.toLowerCase();
  const fach = $("fFach").value, typ = $("fTyp").value;
  const rows = alle.filter((e) =>
    (!fach || e.fach === fach) && (!typ || e.typ === typ) &&
    (!text || `${e.titel} ${e.noten}`.toLowerCase().includes(text)));
  const body = $("tabelleBody");
  body.innerHTML = "";
  $("leerUe").hidden = rows.length > 0;
  for (const e of rows) {
    const tr = document.createElement("tr");
    tr.innerHTML = `<td>${e.datum || "–"}</td><td>${e.fach}</td><td>${e.typ}</td>` +
      `<td>${e.titel}</td><td class="noten-zelle">${e.noten || "–"}</td>`;
    const td = document.createElement("td");
    const btn = document.createElement("button");
    btn.className = "del-btn";
    btn.textContent = "🗑";
    btn.title = "Löschen";
    btn.onclick = async () => {
      if (!confirm(`„${e.titel}" wirklich löschen?`)) return;
      await fetch("/api/loeschen", { method: "DELETE", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ dateipfad: e.dateipfad }) });
      laden();
    };
    td.appendChild(btn);
    tr.appendChild(td);
    body.appendChild(tr);
  }
}

async function laden() {
  const d = await (await fetch("/api/uebersicht")).json();
  alle = [...d.eintraege].sort((a, b) => (b.datum || "").localeCompare(a.datum || ""));
  const chips = $("fachChips");
  chips.innerHTML = "";
  for (const [fach, info] of Object.entries(d.faecher).sort((a, b) => a[0].localeCompare(b[0]))) {
    const c = document.createElement("button");
    c.type = "button";
    c.className = "chip chip-btn";
    const schnitt = info.durchschnitt != null ? ` · Ø ${info.durchschnitt.toFixed(2)}` : "";
    c.innerHTML = `<b>${fach}</b>${info.anzahl}×${schnitt}`;
    c.onclick = () => zeigeVerlauf(fach, info);
    chips.appendChild(c);
  }
  const fFach = $("fFach"), fTyp = $("fTyp");
  const facherVorher = fFach.value, typVorher = fTyp.value;
  fFach.innerHTML = '<option value="">alle Fächer</option>';
  for (const fach of Object.keys(d.faecher).sort()) {
    const o = document.createElement("option"); o.value = fach; o.textContent = fach; fFach.appendChild(o);
  }
  fFach.value = facherVorher;
  const typen = [...new Set(alle.map((e) => e.typ))].sort();
  fTyp.innerHTML = '<option value="">alle Typen</option>';
  for (const t of typen) {
    const o = document.createElement("option"); o.value = t; o.textContent = t; fTyp.appendChild(o);
  }
  fTyp.value = typVorher;
  filterUndRender();
}

$("fText").oninput = filterUndRender;
$("fFach").onchange = filterUndRender;
$("fTyp").onchange = filterUndRender;
$("verlaufZu").onclick = () => { $("verlaufBox").hidden = true; };

laden();
