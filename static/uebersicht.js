const $ = (id) => document.getElementById(id);

async function laden() {
  const d = await (await fetch("/api/uebersicht")).json();
  const chips = $("fachChips");
  chips.innerHTML = "";
  const faecher = Object.entries(d.faecher).sort((a, b) => a[0].localeCompare(b[0]));
  for (const [fach, info] of faecher) {
    const c = document.createElement("span");
    c.className = "chip";
    const schnitt = info.durchschnitt != null ? ` · Ø ${info.durchschnitt.toFixed(2)}` : "";
    c.innerHTML = `<b>${fach}</b>${info.anzahl}×${schnitt}`;
    chips.appendChild(c);
  }
  const body = $("tabelleBody");
  body.innerHTML = "";
  const rows = [...d.eintraege].sort((a, b) => (b.datum || "").localeCompare(a.datum || ""));
  $("leerUe").hidden = rows.length > 0;
  for (const e of rows) {
    const tr = document.createElement("tr");
    tr.innerHTML = `<td>${e.datum || "–"}</td><td>${e.fach}</td><td>${e.typ}</td>` +
      `<td>${e.titel}</td><td class="noten-zelle">${e.noten || "–"}</td>`;
    body.appendChild(tr);
  }
}

laden();
