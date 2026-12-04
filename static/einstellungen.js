const $ = (id) => document.getElementById(id);

async function laden() {
  const s = await (await fetch("/api/einstellungen")).json();
  $("ollama_url").value = s.ollama_url || "";
  $("model").value = s.model || "";
  $("ocr_engine").value = s.ocr_engine || "ollama";
  $("intervall").value = s.intervall || 10;
  $("immich_url").value = s.immich_url || "";
  $("immich_api_key").value = s.immich_api_key || "";
  $("faecher").value = Array.isArray(s.faecher) ? s.faecher.join(", ") : "";
}

$("form").onsubmit = async (e) => {
  e.preventDefault();
  const r = await fetch("/api/einstellungen", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      ollama_url: $("ollama_url").value.trim(),
      model: $("model").value.trim(),
      ocr_engine: $("ocr_engine").value,
      intervall: parseInt($("intervall").value, 10) || 10,
      immich_url: $("immich_url").value.trim(),
      immich_api_key: $("immich_api_key").value,
      faecher: $("faecher").value.split(",").map((f) => f.trim()).filter(Boolean),
    }),
  });
  $("msg").textContent = r.ok ? "Gespeichert." : "Fehler beim Speichern.";
};

$("btnTest").onclick = async () => {
  const t = await (await fetch("/api/einstellungen/test")).json();
  $("msg").textContent =
    `Ollama: ${t.ollama ? "erreichbar" : "nicht erreichbar"} · ` +
    `Immich: ${t.immich ? "erreichbar (mit API-Key)" : "nicht erreichbar/konfiguriert"}`;
};

laden();
