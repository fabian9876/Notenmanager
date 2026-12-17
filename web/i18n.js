/* Notenmanager i18n — DE / EN */
const I18N = {
  de: {
    nav_arbeiten: "Arbeiten", nav_uebersicht: "Übersicht", nav_einstell: "Einstell.", nav_about: "About",
    h_arbeiten: "Arbeiten", p_arbeiten: "Fotos hochladen — die KI liest Fach, Datum und Note automatisch.",
    h_uebersicht: "Übersicht", h_einstellungen: "Einstellungen", h_about: "About",
    upload: "📷 Fotos hochladen", upload_hint: "lose Fotos → landen in „Unsortiert"",
    dropzone: "Fotos hierher legen oder tippen zum Auswählen",
    empty_arbeiten: "Noch keine Arbeiten — leg eine an oder lade Fotos hoch.",
    empty_dokus: "Noch keine Fotos — füge oben welche hinzu.",
    save_all: "💾 Alle Änderungen speichern", zurueck: "← Zurück",
    fach: "Fach", datum: "Datum", typ: "Typ", titel: "Titel", note: "Note",
    fotos: "Fotos", durchschnitt: "Ø", offen: "offen",
    uebernehmen: "✔ Übernehmen", neu_erkennen: "↻ Neu erkennen", loeschen: "🗑",
    arbeit_loeschen: "🗑 Arbeit löschen", arbeit_speichern: "Speichern",
    notiz_hinzufuegen: "✍️ Notiz eintragen", fotos_hinzufuegen: "📷 Fotos hinzufügen", arbeit_bearbeiten: "✏️ Arbeit bearbeiten",
    act_schliessen: "Fertig",
    mode_lokal: "🏠 Lokal (nur Heimnetz)", mode_cloud: "☁️ Cloud (über Internet erreichbar)",
    cloud_warn: "☁️ Cloud-Modus: Der Server ist aus dem Internet erreichbar. Nur mit VPN/Tailscale oder Reverse-Proxy mit TLS betreiben!",
    sprache: "Sprache", modus: "Zugriff", engine: "Erkennung",
    update_btn: "🔄 Update installieren & neu starten", logout: "🔒 Abmelden", daten_loeschen: "🗑 Alle Daten löschen",
    login_url: "🔒 Login-URL: ", speichern: "Speichern", test: "Verbindung testen", neu_starten: "Einrichtung neu starten",
    version: "Version", datenschutz: "Datenschutz", lokal_only: "100 % lokal — keine Cloud",
    about_text: "Notenmanager sortiert Fotos von Arbeiten, Hausaufgaben und Zeugnissen automatisch pro Fach — komplett lokal auf deinem Server (PC/Raspberry Pi). Fotos verlassen nie dein Netzwerk.",
    about_features: "Funktionen", about_security: "Sicherheit", about_license: "Lizenz",
    feat_list: "🗂 Arbeiten mit Batch-Upload & Duplikat-Erkennung · 🤖 OCR wahlweise manuell/Tesseract/Immich/Ollama · 📁 Ablage pro Fach+Jahr · 📊 Übersicht mit Durchschnitt · 📱 PWA fürs Handy · 🔒 Login per geheimer URL · 🔄 Self-Update",
    sec_list: "Geheime Login-URL + HttpOnly-Cookie (Rate-Limit, 30 Tage Session) · Secrets (z. B. Immich-Key) verschlüsselt at rest (Fernet) · ohne Login nur 404 · Healthcheck ohne Login",
    license: "MIT License",
  },
  en: {
    nav_arbeiten: "Exams", nav_uebersicht: "Overview", nav_einstell: "Settings", nav_about: "About",
    h_arbeiten: "Exams", p_arbeiten: "Upload photos — the AI reads subject, date and grade automatically.",
    h_uebersicht: "Overview", h_einstellungen: "Settings", h_about: "About",
    upload: "📷 Upload photos", upload_hint: "loose photos → go to „Unsorted"",
    dropzone: "Drop photos here or tap to choose",
    empty_arbeiten: "No exams yet — create one or upload photos.",
    empty_dokus: "No photos yet — add some above.",
    save_all: "💾 Save all changes", zurueck: "← Back",
    fach: "Subject", datum: "Date", typ: "Type", titel: "Title", note: "Grade",
    fotos: "Photos", durchschnitt: "Avg", offen: "open",
    uebernehmen: "✔ Accept", neu_erkennen: "↻ Re-scan", loeschen: "🗑",
    arbeit_loeschen: "🗑 Delete exam", arbeit_speichern: "Save",
    notiz_hinzufuegen: "✍️ Add note", fotos_hinzufuegen: "📷 Add photos", arbeit_bearbeiten: "✏️ Edit exam",
    act_schliessen: "Done",
    mode_lokal: "🏠 Local (home network only)", mode_cloud: "☁️ Cloud (reachable via internet)",
    cloud_warn: "☁️ Cloud mode: the server is reachable from the internet. Only run behind VPN/Tailscale or a reverse proxy with TLS!",
    sprache: "Language", modus: "Access", engine: "Recognition",
    update_btn: "🔄 Install update & restart", logout: "🔒 Sign out", daten_loeschen: "🗑 Delete all data",
    login_url: "🔒 Login URL: ", speichern: "Save", test: "Test connection", neu_starten: "Restart setup",
    version: "Version", datenschutz: "Privacy", lokal_only: "100 % local — no cloud",
    about_text: "Notenmanager automatically files photos of exams, homework and report cards by subject — fully local on your own server (PC/Raspberry Pi). Photos never leave your network.",
    about_features: "Features", about_security: "Security", about_license: "License",
    feat_list: "🗂 Exams with batch upload & duplicate detection · 🤖 OCR: manual/Tesseract/Immich/Ollama · 📁 Filing per subject+year · 📊 Overview with averages · 📱 PWA for your phone · 🔒 Login via secret URL · 🔄 Self-update",
    sec_list: "Secret login URL + HttpOnly cookie (rate-limited, 30-day session) · Secrets (e.g. Immich key) encrypted at rest (Fernet) · 404 without login · Healthcheck without login",
    license: "MIT License",
  },
};
let LANG = localStorage.getItem("nm_lang") || "de";
function t(key) { return (I18N[LANG] && I18N[LANG][key]) || I18N.de[key] || key; }
function setLang(l) { LANG = l; localStorage.setItem("nm_lang", l); document.documentElement.lang = l; applyI18n(); }
function applyI18n() {
  document.querySelectorAll("[data-i18n]").forEach((el) => { el.textContent = t(el.dataset.i18n); });
  document.querySelectorAll("[data-i18n-ph]").forEach((el) => { el.placeholder = t(el.dataset.i18nPh); });
}
