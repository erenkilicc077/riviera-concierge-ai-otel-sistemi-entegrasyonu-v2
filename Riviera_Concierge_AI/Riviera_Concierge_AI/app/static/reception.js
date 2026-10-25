// No cookies or persistent browser token storage. Guest data is rendered as text.
const $ = (id) => document.getElementById(id);
const statuses = {
  pending_review_demo: "Bekliyor",
  approved_demo: "Onaylandı",
  rejected_demo: "Reddedildi",
};
const rooms = {standard: "Standart oda", family: "Aile odası", suite: "Süit"};
const errors = {
  reception_unauthorized: "Personel anahtarı geçersiz. Paneli başlatma dosyasıyla yeniden açın.",
  quote_expired: "Teklif süresi doldu. Misafirin güncel fiyatla yeni bir talep oluşturması gerekiyor.",
  no_availability: "Bu tarihlerde uygun oda kalmadı. Yeni teklif ve talep gerekiyor.",
  past_date: "Talebin giriş tarihi geçmişte kaldı. Güncel tarihlerle yeni bir talep gerekiyor.",
  stale_request: "Talep sürümü değişti. Ayrıntıları yenileyip tekrar inceleyin.",
  decision_conflict: "Bu talep için bir karar zaten kaydedilmiş. Güncel durumu inceleyin.",
  invalid_reason: "Lütfen 1–500 karakter arasında bir karar notu yazın.",
  database_unavailable: "Kayıt servisi şu an meşgul. Biraz sonra yeniden deneyin.",
  cross_origin_blocked: "Paneli doğrudan kendi yerel adresinden açın.",
};
const state = {token: "", filter: "pending_review_demo", offset: 0, limit: 50, requests: [],
  selectedId: null, detail: null, busy: false, refreshing: false, serverOffset: 0, drafts: new Map(), decision: null,
  selectionSequence: 0};
let toastTimer;

function node(tag, className, value) {
  const item = document.createElement(tag);
  if (className) item.className = className;
  if (value !== undefined) item.textContent = String(value);
  return item;
}
function badge(status) { return node("span", "badge " + (statuses[status] ? status : ""), statuses[status] || status); }
function money(value) { return new Intl.NumberFormat("tr-TR", {style: "currency", currency: "TRY", maximumFractionDigits: 2}).format(Number(value)); }
function date(value, full = false) {
  return new Intl.DateTimeFormat("tr-TR", {day: "numeric", month: "short", ...(full ? {year: "numeric"} : {}), timeZone: "Europe/Istanbul"}).format(new Date(value.length === 10 ? value + "T12:00:00+03:00" : value));
}
function time(value) { return new Intl.DateTimeFormat("tr-TR", {day:"numeric", month:"short", hour:"2-digit", minute:"2-digit", timeZone:"Europe/Istanbul"}).format(new Date(value)); }
function announce(message) {
  $("toast").textContent = message;
  $("toast").hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { $("toast").hidden = true; }, 4500);
}
function alertError(error) {
  $("global-alert").textContent = error.message || "Bağlantı kurulamadı. Servisin açık olduğunu kontrol edin.";
  $("global-alert").hidden = false;
}
function lock(message = "") {
  state.token = "";
  state.requests = [];
  state.detail = null;
  state.selectedId = null;
  state.drafts.clear();
  state.decision = null;
  $("access-key").value = "";
  $("request-rows").replaceChildren();
  $("history-list").replaceChildren();
  ["detail-alias", "detail-id", "detail-room", "detail-price", "detail-checkin", "detail-checkout", "detail-nights",
    "detail-guests", "quote-note", "decision-result", "confirm-summary", "confirm-note"].forEach((id) => { $(id).textContent = ""; });
  ["count-pending", "count-approved", "count-rejected", "count-all"].forEach((id) => { $(id).textContent = "0"; });
  state.selectionSequence++;
  $("decision-reason").value = "";
  if ($("decision-dialog").open) $("decision-dialog").close();
  $("app-view").hidden = true;
  $("login-view").hidden = false;
  $("login-error").textContent = message;
  $("login-error").hidden = !message;
}
async function api(path, body) {
  const headers = {Authorization: "Bearer " + state.token};
  if (body !== undefined) headers["Content-Type"] = "application/json";
  let response;
  try {
    response = await fetch("/reception/api" + path, {method: body === undefined ? "GET" : "POST", headers,
      body: body === undefined ? undefined : JSON.stringify(body), cache:"no-store", credentials:"omit", redirect:"error"});
  } catch {
    throw new Error("Servise ulaşılamadı. Karar kaydedilmiş olabilir; aynı kararın tekrar gönderilmesi ikinci kayıt oluşturmaz.");
  }
  const result = await response.json();
  if (!response.ok) {
    const code = result.error?.code;
    const error = new Error(errors[code] || result.error?.message || "İşlem tamamlanamadı.");
    error.code = code;
    if (response.status === 401) lock(error.message);
    throw error;
  }
  return result;
}
function syncClock(serverTime) {
  state.serverOffset = Date.parse(serverTime) - Date.now();
  $("today-label").textContent = date(serverTime, true) + " · Antalya";
  $("sync-status").textContent = "Son güncelleme " + time(serverTime);
}
function isExpired(detail) { return Date.parse(detail.quote_expires_at) <= Date.now() + state.serverOffset; }
function filteredRows() {
  const query = $("search-input").value.toLocaleLowerCase("tr").trim();
  return state.requests.filter((item) => !query || [item.guest_alias, item.request_id, rooms[item.stay.room_type] || "", item.stay.check_in, item.stay.check_out]
    .join(" ").toLocaleLowerCase("tr").includes(query));
}
function renderRows() {
  const list = filteredRows();
  $("request-rows").replaceChildren();
  $("empty-state").hidden = list.length > 0;
  $("empty-state").querySelector("h3").textContent = state.requests.length && !list.length ? "Aramanızla eşleşen talep yok." : "Burada henüz talep yok.";
  for (const item of list) {
    const row = node("tr", "request-row" + (item.request_id === state.selectedId ? " selected" : ""));
    row.dataset.requestId = item.request_id;
    const guest = node("td");
    const guestCell = node("div", "guest-cell");
    guestCell.append(node("span", "guest-avatar", item.guest_alias.slice(0, 1).toLocaleUpperCase("tr")));
    const guestText = node("div");
    guestText.append(node("span", "guest-name", item.guest_alias), node("span", "request-code", item.request_id.slice(0, 12) + "…"));
    guestCell.append(guestText);
    guest.append(guestCell);
    const stay = node("td", "", date(item.stay.check_in) + " – " + date(item.stay.check_out));
    stay.append(node("span", "cell-sub", (rooms[item.stay.room_type] || item.stay.room_name) + " · " + item.stay.nights + " gece"));
    const price = node("td", "price-cell", money(item.stay.total_tl));
    price.append(node("span", "cell-sub", item.stay.guests + " kişi"));
    const status = node("td");
    status.append(badge(item.status));
    const openCell = node("td");
    const openButton = node("button", "row-open", "↗");
    openButton.setAttribute("aria-label", item.guest_alias + " talebini incele");
    openCell.append(openButton);
    row.append(guest, stay, price, status, openCell);
    row.addEventListener("click", () => selectRequest(item.request_id).catch(alertError));
    $("request-rows").append(row);
  }
}
async function selectRequest(id) {
  const sequence = ++state.selectionSequence;
  const detail = await api("/requests/" + encodeURIComponent(id));
  if (!state.token || sequence !== state.selectionSequence) return;
  state.selectedId = id;
  state.detail = detail;
  syncClock(detail.server_time);
  renderRows();
  renderDetail();
}
function renderDetail() {
  const detail = state.detail;
  $("detail-empty").hidden = Boolean(detail);
  $("detail-content").hidden = !detail;
  if (!detail) return;
  const stay = detail.stay;
  $("detail-alias").textContent = detail.guest_alias;
  $("detail-status").replaceWith(Object.assign(badge(detail.status), {id:"detail-status"}));
  $("detail-id").textContent = detail.request_id;
  $("detail-room").textContent = rooms[stay.room_type] || stay.room_name;
  $("detail-nights").textContent = stay.nights + " gece";
  $("detail-checkin").textContent = date(stay.check_in, true);
  $("detail-checkout").textContent = date(stay.check_out, true);
  $("detail-guests").textContent = stay.guests + " misafir";
  $("detail-price").textContent = money(stay.total_tl);
  const pending = detail.status === "pending_review_demo";
  const expired = isExpired(detail);
  $("quote-note").classList.toggle("expired", pending && expired);
  $("quote-note").textContent = pending ? (expired ? "Teklif süresi doldu. Onay için misafirden güncel teklifle yeni bir talep alın; mevcut talebi reddedebilirsiniz."
    : "Teklif " + time(detail.quote_expires_at) + " tarihine kadar geçerli. Onayda uygunluk yeniden kontrol edilir.")
    : "İnceleme sonucu kaydedildi · Sürüm " + detail.version;
  $("decision-form").hidden = !pending;
  $("decision-result").hidden = pending;
  $("decision-reason").value = state.drafts.get(detail.request_id) || "";
  if (!pending) $("decision-result").textContent = "Yerel resepsiyon · " + time(detail.reviewed_at) + "\n" + detail.decision_reason;
  $("history-list").replaceChildren();
  for (const event of detail.history) {
    const item = node("li");
    const title = event.event_type === "created" ? "Talep oluşturuldu" : event.event_type === "approved" ? "Demo talebi onaylandı" : "Demo talebi reddedildi";
    const actor = {agent_intake:"Agent / API · talep alımı", panel_demo:"Panel · örnek talep", reception_local:"Yerel resepsiyon", "reception-local":"Yerel resepsiyon", legacy_import:"Önceki sürümden aktarıldı"}[event.actor] || event.actor;
    item.append(node("div", "event-title", title), node("div", "event-meta", actor + " · " + time(event.created_at)));
    if (event.details.reason) item.append(node("p", "event-note", event.details.reason));
    if (event.details.migrated) item.append(node("p", "event-note", "Başlangıç olayı önceki sürümün talep kaydından oluşturuldu."));
    $("history-list").append(item);
  }
  $("event-count").textContent = detail.history.length + " olay";
  updateDecisionButtons();
}
function updateDecisionButtons() {
  const detail = state.detail;
  const hasReason = $("decision-reason").value.trim().length > 0;
  $("approve-button").disabled = state.busy || !detail || !hasReason || isExpired(detail);
  $("reject-button").disabled = state.busy || !detail || !hasReason;
}
async function refreshQueue(quiet = false) {
  if (!state.token || state.refreshing) return;
  state.refreshing = true;
  $("refresh-button").disabled = true;
  const filter = state.filter;
  const offset = state.offset;
  try {
    const result = await api("/requests?status=" + filter + "&limit=" + state.limit + "&offset=" + offset);
    if (!state.token || filter !== state.filter || offset !== state.offset) return;
    $("global-alert").hidden = true;
    state.requests = result.requests;
    syncClock(result.server_time);
    $("count-pending").textContent = result.counts.pending_review_demo;
    $("count-approved").textContent = result.counts.approved_demo;
    $("count-rejected").textContent = result.counts.rejected_demo;
    $("count-all").textContent = result.total;
    $("page-label").textContent = result.filtered_total ? (result.offset + 1) + "–" + Math.min(result.offset + result.limit, result.filtered_total) + " / " + result.filtered_total + " talep" : "0 talep";
    $("previous-button").disabled = result.offset === 0;
    $("next-button").disabled = result.offset + result.limit >= result.filtered_total;
    renderRows();
    if (state.selectedId && !state.busy && !$("decision-dialog").open) await selectRequest(state.selectedId);
    else if (!state.selectedId) renderDetail();
    if (!quiet) $("sync-status").textContent = "Liste güncellendi · " + time(result.server_time);
  } finally {
    state.refreshing = false;
    $("refresh-button").disabled = false;
    if (state.token && (filter !== state.filter || offset !== state.offset)) {
      queueMicrotask(() => refreshQueue(true).catch(alertError));
    }
  }
}
async function changeFilter(filter) {
  if (state.busy) return;
  state.filter = filter;
  state.offset = 0;
  document.querySelectorAll("[data-status]").forEach((button) => {
    const active = button.dataset.status === filter;
    button.classList.toggle(button.classList.contains("stat-card") ? "selected" : "active", active);
    button.setAttribute("aria-pressed", String(active));
  });
  // A filter click made while a refresh is in flight is handled after it settles.
  if (state.refreshing) return;
  await refreshQueue();
}
async function login(token) {
  state.token = token.trim();
  $("login-button").disabled = true;
  $("login-error").hidden = true;
  try {
    await refreshQueue(true);
    $("access-key").value = "";
    $("login-view").hidden = true;
    $("app-view").hidden = false;
  } catch (error) { lock(error.message); }
  finally { $("login-button").disabled = false; }
}
function prepareDecision(decision) {
  if (!state.detail || state.busy) return;
  const detail = state.detail;
  state.decision = {id:detail.request_id, decision, expected_version:detail.version, reason:$("decision-reason").value.trim()};
  $("confirm-title").textContent = decision === "approve" ? "Demo talebini onayla" : "Demo talebini reddet";
  $("confirm-summary").textContent = detail.guest_alias + " · " + (rooms[detail.stay.room_type] || detail.stay.room_name) + " · " + date(detail.stay.check_in, true)
    + " – " + date(detail.stay.check_out, true) + " · " + detail.stay.guests + " kişi · " + money(detail.stay.total_tl) + ". Talep sürümü: " + detail.version + ".";
  $("confirm-note").textContent = state.decision.reason;
  $("dialog-error").hidden = true;
  $("confirm-decision").className = "button " + (decision === "approve" ? "primary" : "danger");
  $("decision-dialog").showModal();
}
async function submitDecision() {
  if (!state.decision || state.busy) return;
  const proposal = {...state.decision};
  state.busy = true;
  $("confirm-decision").disabled = true;
  $("cancel-decision").disabled = true;
  $("dialog-error").hidden = true;
  updateDecisionButtons();
  try {
    const result = await api("/requests/" + encodeURIComponent(proposal.id) + "/decision",
      {decision:proposal.decision, expected_version:proposal.expected_version, reason:proposal.reason});
    state.detail = result;
    state.selectedId = result.request_id;
    state.drafts.delete(proposal.id);
    state.decision = null;
    $("decision-dialog").close();
    renderDetail();
    announce(result.replayed ? "Bu karar zaten kayıtlı; ikinci işlem oluşturulmadı." : "Karar ve işlem geçmişi kaydedildi.");
  } catch (error) {
    if (state.token) {
      $("dialog-error").textContent = error.message;
      $("dialog-error").hidden = false;
    }
  } finally {
    state.busy = false;
    $("confirm-decision").disabled = false;
    $("cancel-decision").disabled = false;
    updateDecisionButtons();
    if (state.token && !$("decision-dialog").open) refreshQueue(true).catch(alertError);
  }
}
$("login-form").addEventListener("submit", (event) => { event.preventDefault(); login($("access-key").value); });
$("logout-button").addEventListener("click", () => lock());
$("search-input").addEventListener("input", renderRows);
$("refresh-button").addEventListener("click", () => refreshQueue().catch(alertError));
document.querySelectorAll("[data-status]").forEach((button) => button.addEventListener("click", () => changeFilter(button.dataset.status).catch(alertError)));
$("previous-button").addEventListener("click", () => { state.offset = Math.max(0, state.offset - state.limit); refreshQueue().catch(alertError); });
$("next-button").addEventListener("click", () => { state.offset += state.limit; refreshQueue().catch(alertError); });
$("decision-reason").addEventListener("input", () => {
  if (state.detail) state.drafts.set(state.detail.request_id, $("decision-reason").value);
  updateDecisionButtons();
});
$("approve-button").addEventListener("click", () => prepareDecision("approve"));
$("reject-button").addEventListener("click", () => prepareDecision("reject"));
$("confirm-decision").addEventListener("click", submitDecision);
$("cancel-decision").addEventListener("click", () => { if (!state.busy) { state.decision = null; $("decision-dialog").close(); } });
$("decision-dialog").addEventListener("cancel", (event) => { if (state.busy) event.preventDefault(); else state.decision = null; });
$("copy-id-button").addEventListener("click", async () => {
  if (!state.detail) return;
  try { await navigator.clipboard.writeText(state.detail.request_id); announce("Tam talep numarası kopyalandı."); }
  catch { announce("Kopyalanamadı. Talep numarasını seçerek kopyalayabilirsiniz."); }
});
$("demo-button").addEventListener("click", async () => {
  $("demo-button").disabled = true;
  try {
    const item = await api("/demo-request", {});
    await changeFilter("pending_review_demo");
    await selectRequest(item.request_id);
    announce("Bir sentetik örnek talep eklendi.");
  } catch (error) { alertError(error); }
  finally { $("demo-button").disabled = false; }
});
// Fragment credentials never reach HTTP logs and are immediately removed from the address bar.
function consumeLaunchToken() {
  const token = new URLSearchParams(window.location.hash.slice(1)).get("token");
  if (window.location.hash) history.replaceState(null, "", window.location.pathname);
  if (token) login(token);
}
window.addEventListener("hashchange", consumeLaunchToken);
consumeLaunchToken();
setInterval(() => {
  if (state.token && !document.hidden && !state.busy && !$("decision-dialog").open) refreshQueue(true).catch(alertError);
}, 15000);
