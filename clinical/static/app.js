"use strict";
const $ = id => document.getElementById(id);
let token = "", mode = "local", generation = 0;
const status = (text, error = false) => { $("status").textContent = text; $("status").className = error ? "error" : ""; };
const headers = () => ({ "Content-Type": "application/json", ...(token ? { Authorization: "Bearer " + token, "X-Organization-Id": $("organization").value } : {}) });
function node(tag, text, parent) { const el = document.createElement(tag); el.textContent = text; parent.append(el); return el; }
function clearCase() { generation++; $("case-form").reset(); $("result").replaceChildren(); $("result").hidden = true; status(""); }
function show(data) {
  const root = $("result"); root.replaceChildren(); root.hidden = false;
  node("h2", data.status === "suggestions" ? "Posibilidades para valorar" : "Evidencia insuficiente", root);
  node("p", data.warning, root).className = "notice";
  for (const h of data.hypotheses) {
    const card = node("article", "", root); card.className = "hypothesis";
    node("h3", h.possibility, card); node("p", h.rationale, card);
    node("p", "Límites: " + h.limitations, card);
    for (const e of h.evidence) node("blockquote", "[" + e.source_id + "] " + e.quote, card);
  }
  node("h3", "Datos que faltan", root);
  const missing = node("ul", "", root); data.missing_information.forEach(x => node("li", x, missing));
  node("h3", "Alcance de esta búsqueda", root);
  const limits = node("ul", "", root); data.limitations.forEach(x => node("li", x, limits));
  if (data.sources.length) node("h3", "Fuentes citadas", root);
  for (const s of data.sources) {
    const item = node("div", "", root); item.className = "source";
    const link = node("a", "[" + s.id + "] " + s.title, item);
    const url = new URL(s.url); if (url.protocol === "https:") link.href = url.href;
    link.target = "_blank"; link.rel = "noopener noreferrer";
    node("p", s.article_id + " · " + s.section + " · " + s.license.toUpperCase() + " · " +
      (s.reviewed ? "Revisión registrada" : "Pendiente de revisión veterinaria"), item);
  }
  root.focus();
}
$("case-form").addEventListener("submit", async event => {
  event.preventDefault();
  if (mode === "superkanes" && !token) { status("Inicie sesión para consultar.", true); return; }
  const current = ++generation;
  $("submit").disabled = true; $("result").hidden = true;
  status("Buscando antecedentes publicados y verificando referencias…");
  try {
    const response = await fetch("/clinical/consultations", { method: "POST", headers: headers(),
      body: JSON.stringify({species: $("species").value, signs: $("signs").value, history: $("history").value,
        age: $("age").value, duration: $("duration").value}) });
    const data = await response.json();
    if (current !== generation) return;
    if (!response.ok) {
      if (response.status === 401) { token = ""; $("login").hidden = false; $("session").hidden = true; }
      throw new Error(data.detail || "No se pudo completar la consulta.");
    }
    show(data); status("Consulta completada. Revise las fuentes y las limitaciones.");
  } catch (error) { if (current === generation) status(error.message, true); }
  finally { $("submit").disabled = false; }
});
$("clear").addEventListener("click", clearCase);
$("login-form").addEventListener("submit", async event => {
  event.preventDefault(); const button = event.submitter; button.disabled = true;
  try {
    const response = await fetch("/session", {method:"POST", headers:{"Content-Type":"application/json"},
      body:JSON.stringify({email:$("email").value,password:$("password").value})});
    $("password").value = "";
    const data = await response.json(); if (!response.ok) throw new Error(data.detail || "No se pudo iniciar sesión.");
    token = data.accessToken; $("organization").replaceChildren();
    for (const o of data.organizations) {
      const option = node("option", o.nombre || o.name || "Organización", $("organization"));
      option.value = o.id || o.organizacion_id;
    }
    $("login").hidden = true; $("session").hidden = false; clearCase();
    status("Sesión iniciada. Seleccione su organización.");
  } catch(error) { status(error.message, true); } finally { button.disabled = false; }
});
$("organization").addEventListener("change", clearCase);
$("logout").addEventListener("click", async () => {
  try { await fetch("/session/logout", {method:"POST",headers:headers()}); }
  finally { token = ""; clearCase(); $("session").hidden = true; $("login").hidden = false; }
});
fetch("/healthz").then(r => r.json()).then(data => {
  mode = data.auth_mode; $("mode").textContent = mode === "local" ? "Acceso local · sin historial" : "Acceso profesional";
  $("login").hidden = mode !== "superkanes";
}).catch(() => status("El asistente no está disponible.", true));
window.addEventListener("pagehide", () => { token = ""; clearCase(); });

