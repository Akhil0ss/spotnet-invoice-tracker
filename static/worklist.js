document.getElementById("appShell").insertAdjacentHTML("beforeend", `
<!-- TAB 4: Worklist (single-line filter + non-wrapping summary + clean 3-column table) -->
<div id="worklistTab" class="hidden wl-shell no-print">
  <div class="wl-feedback sr-only" id="wlFeedback" role="status"></div>
  <div class="wl-filters no-print">
    <input aria-label="Search work" id="wlSearch" class="input wl-search" type="search" placeholder="Search..." autocomplete="off" />
    <select aria-label="Status" id="wlStatus" class="select">
      <option value="">Status</option>
      <option value="received">Received</option>
      <option value="accepted">Accepted</option>
      <option value="in_progress">In progress</option>
      <option value="on_hold">On hold</option>
      <option value="completed">Completed</option>
      <option value="rejected">Rejected</option>
      <option value="cancelled">Cancelled</option>
      <option value="__overdue">Overdue</option>
      <option value="__archived">Archived</option>
    </select>
    <select aria-label="Category" id="wlCategory" class="select">
      <option value="">Category</option>
      <option>Broadband</option>
      <option>CCTV</option>
      <option>Website / Software</option>
      <option>Other</option>
    </select>
    <label class="wl-date-wrap"><span>From</span><input aria-label="Received from" id="wlFrom" type="date"></label>
    <label class="wl-date-wrap"><span>To</span><input aria-label="Received to" id="wlTo" type="date"></label>
  </div>
  <div id="wlMiniBar" class="ledger-mini-bar">
    <div id="wlStats" class="wl-mini-links" aria-label="Work summary"></div>
  </div>
  <div class="wl-table-wrap">
    <table class="wl-table"><thead><tr><th>Customer</th><th>Status</th><th style="text-align:right;width:1%;">Action</th></tr></thead><tbody id="wlRows"><tr><td colspan="3" class="wl-empty">Loading worklist...</td></tr></tbody></table>
  </div>
  <div class="pagination wl-pager"><span id="wlPageInfo">Showing 0-0 of 0</span><div class="page-btns"><button id="wlPrev" class="btn btn-sm" onclick="changeWorkPage(-1)">← Prev</button><span id="wlPageLabel">Page 1 / 1</span><button id="wlNext" class="btn btn-sm" onclick="changeWorkPage(1)">Next →</button></div></div>
</div>

<!-- Worklist create / edit modal -->
<div id="wlEditorModal" class="modal-backdrop hidden no-print" style="z-index:68;">
  <div class="modal wl-modal" role="dialog" aria-modal="true" aria-labelledby="wlEditorTitle">
    <button class="modal-close" title="Close" onclick="closeModal('wlEditorModal')">✕</button>
    <h2 id="wlEditorTitle">New work</h2>
    <form id="wlEditorForm" onsubmit="saveWorkItem(event)">
      <div class="wl-form-grid">
        <div class="field wl-span-2"><label for="wlTitle">Work title *</label><input class="input" id="wlTitle" maxlength="160" required /></div>
        <div class="field"><label for="wlCustomer">Customer / contact</label><input class="input" id="wlCustomer" maxlength="200" /></div>
        <div class="field"><label for="wlPhone">Phone</label><input class="input" id="wlPhone" maxlength="40" inputmode="tel" /></div>
        <div class="field"><label for="wlLocation">Address / location</label><input class="input" id="wlLocation" maxlength="500" /></div>
        <div class="field"><label for="wlCategoryEdit">Category</label><select class="select" id="wlCategoryEdit"><option>Broadband</option><option>CCTV</option><option>Website / Software</option><option selected>Other</option></select></div>
        <div class="field"><label for="wlPriorityEdit">Priority</label><select class="select" id="wlPriorityEdit"><option value="normal">Normal</option><option value="high">High</option><option value="low">Low</option></select></div>
        <div class="field"><label for="wlStatusEdit">Status</label><select class="select" id="wlStatusEdit"><option value="received">Received</option><option value="accepted">Accepted</option><option value="in_progress">In progress</option><option value="on_hold">On hold</option><option value="completed">Completed</option><option value="rejected">Rejected</option><option value="cancelled">Cancelled</option></select></div>
        <div class="field"><label for="wlProgressEdit">Progress <span id="wlProgressLabel">0%</span></label><input id="wlProgressEdit" class="input" type="range" min="0" max="99" value="0" oninput="document.getElementById('wlProgressLabel').textContent=this.value+'%'" /></div>
        <div class="field"><label for="wlAssigneeEdit">Assigned to</label><input class="input" id="wlAssigneeEdit" maxlength="200" list="wlAssigneeOptions" autocomplete="off" /><datalist id="wlAssigneeOptions"></datalist></div>
        <div class="field"><label for="wlReceived">Received on</label><input class="input" id="wlReceived" type="date" required /></div>
        <div class="field"><label for="wlDue">Deadline</label><input class="input" id="wlDue" type="date" /></div>
        <div class="field wl-span-2"><label for="wlRejectedBy">Rejected by</label><input class="input" id="wlRejectedBy" maxlength="200" /></div>
        <div class="field wl-span-2"><label for="wlDescription">Work details</label><textarea class="input" id="wlDescription" maxlength="4000" placeholder="Scope, requirements, materials..."></textarea></div>
        <div class="field wl-span-2"><label>Checklist</label><div id="wlChecklistEditor" class="wl-checklist-editor"></div><button class="btn btn-sm" type="button" style="margin-top:6px" onclick="addWorkChecklistRow()">+ Add checklist item</button></div>
        <div class="field wl-span-2"><label for="wlReason">Reason <span id="wlReasonRequired" class="text-red"></span></label><textarea class="input" id="wlReason" maxlength="1000" placeholder="Required for On hold, Rejected and Cancelled"></textarea></div>
        <div class="field wl-span-2"><label for="wlNote">Update note</label><textarea class="input" id="wlNote" maxlength="2000" placeholder="Short update recorded in work history"></textarea></div>
      </div>
      <div id="wlEditorError" role="alert" style="font-size:12px;color:var(--red);min-height:18px;margin-top:6px;"></div>
      <div class="modal-actions"><button class="btn" type="button" onclick="closeModal('wlEditorModal')">Cancel</button><button id="wlSaveButton" class="btn btn-primary" type="submit">Save work</button></div>
    </form>
  </div>
</div>

<!-- Worklist detail and change history (WA / Edit / Archive / Delete at bottom) -->
<div id="wlDetailModal" class="modal-backdrop hidden no-print" style="z-index:67;">
  <div class="modal wl-modal" role="dialog" aria-modal="true">
    <button class="modal-close" title="Close" onclick="closeModal('wlDetailModal')">✕</button>
    <div id="wlDetailContent"></div>
  </div>
</div>
`);

// --- Worklist UI and API integration ---
const WL_PAGE_SIZE = 15;
const WL_STATUS_LABEL = { received: "Received", accepted: "Accepted", in_progress: "In progress", on_hold: "On hold", completed: "Completed", rejected: "Rejected", cancelled: "Cancelled" };
const WL_WA_SVG = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12.04 2a9.9 9.9 0 0 0-8.52 14.95L2 22l5.2-1.36A9.9 9.9 0 1 0 12.04 2Zm5.78 14.07c-.24.68-1.41 1.3-1.95 1.38-.5.08-1.13.11-1.82-.11-.42-.14-.96-.32-1.66-.62-2.92-1.26-4.82-4.2-4.96-4.4-.15-.19-1.18-1.57-1.18-3s.75-2.12 1.01-2.41c.27-.29.58-.36.77-.36h.56c.18 0 .42-.07.66.5.24.58.83 2.02.9 2.17.07.14.12.31.02.5-.1.19-.15.31-.29.48-.15.17-.3.38-.44.51-.14.14-.3.3-.13.59.17.29.76 1.25 1.63 2.02 1.12 1 2.07 1.31 2.36 1.46.29.14.46.12.63-.07.17-.19.73-.85.92-1.14.19-.29.39-.24.65-.14.27.1 1.69.8 1.98.94.29.14.48.22.55.34.07.12.07.69-.17 1.37Z"/></svg>';
let wlPage = 1;
let wlPages = 1;
let wlTotal = 0;
let wlItems = [];
let wlDetailCache = null;
let wlEditing = null;
let wlFilterTimer = null;
let wlRequestSeq = 0;
let wlCreateId;
const wlBusyActions = new Set();

const wlToday = () => new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10);
function wlUuid() {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") return crypto.randomUUID();
  const buf = new Uint8Array(16);
  if (typeof crypto !== "undefined" && typeof crypto.getRandomValues === "function") {
    crypto.getRandomValues(buf);
  } else {
    for (let i = 0; i < 16; i++) buf[i] = Math.floor(Math.random() * 256);
  }
  buf[6] = (buf[6] & 0x0f) | 0x40;
  buf[8] = (buf[8] & 0x3f) | 0x80;
  const h = Array.from(buf, (b) => b.toString(16).padStart(2, "0")).join("");
  return `${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20)}`;
}

function wlField(id) { return document.getElementById(id); }
function wlLabelStatus(value) { return WL_STATUS_LABEL[value] || value; }
function wlDate(value) {
  if (!value) return "—";
  const d = new Date(`${value}T00:00:00`);
  return Number.isNaN(d.getTime()) ? value : new Intl.DateTimeFormat("en-IN", { day: "2-digit", month: "short", year: "numeric" }).format(d);
}
function wlDateTime(value) {
  if (!value) return "—";
  const d = new Date(value);
  return Number.isNaN(d.getTime()) ? value : new Intl.DateTimeFormat("en-IN", { day: "2-digit", month: "short", year: "numeric", hour: "numeric", minute: "2-digit" }).format(d);
}
function workNotice(message) {
  const fb = wlField("wlFeedback");
  if (fb) fb.textContent = message;
  if (message && typeof showToast === "function") showToast(message);
}

function _fitWlSelects() {
  // Status, Category, From, To share the 75% width cleanly via CSS flex; clear any stale fixed width
  ["wlStatus", "wlCategory"].forEach((id) => {
    const sel = wlField(id);
    if (sel) sel.style.width = "";
  });
}

async function wlJson(url, options = {}) {
  const res = await api(url, options);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const reason = Array.isArray(data.detail) ? data.detail.map((issue) => issue.msg).join(". ") : data.detail;
    throw new Error(reason || `Request failed (${res.status})`);
  }
  return data;
}

function wlQuery() {
  const params = new URLSearchParams({ page: String(wlPage), page_size: String(WL_PAGE_SIZE) });
  const q = wlField("wlSearch").value.trim();
  const st = wlField("wlStatus").value;
  const cat = wlField("wlCategory").value;
  const from = wlField("wlFrom").value.trim();
  const to = wlField("wlTo").value.trim();
  if (q) params.set("q", q);
  if (st === "__overdue") params.set("overdue", "true");
  else if (st === "__archived") params.set("archived", "true");
  else if (st) params.set("status", st);
  if (cat) params.set("category", cat);
  if (from) params.set("date_from", from);
  if (to) params.set("date_to", to);
  return params;
}

async function loadWorklist() {
  const params = wlQuery();
  const request = ++wlRequestSeq;
  const tbody = wlField("wlRows");
  tbody.innerHTML = '<tr><td colspan="3" class="wl-empty">Loading worklist...</td></tr>';
  try {
    const data = await wlJson(`/api/worklist?${params}`);
    if (request !== wlRequestSeq) return false;
    wlItems = data.items || [];
    wlTotal = data.total || 0;
    wlPages = data.pages || 1;
    wlPage = data.page || 1;

    renderWorklistStats(data.stats || {});
    renderWorklistRows();
    renderWorklistPager();
    renderWorklistAssignees(data.assignees || []);
    _fitWlSelects();
    return true;
  } catch (err) {
    if (request !== wlRequestSeq) return false;
    tbody.innerHTML = `<tr><td colspan="3" class="wl-empty">${escapeHtml(err.message)} <button class="btn btn-sm" onclick="loadWorklist()">Retry</button></td></tr>`;
    wlItems = []; wlTotal = 0; wlPage = wlPages = 1;
    wlField("wlStats").innerHTML = "";
    renderWorklistPager();
    return false;
  }
}

function toggleWorkKpiFilter(kpi) {
  const statusEl = wlField("wlStatus");
  if (kpi === "total") {
    statusEl.value = "";
  } else if (kpi === "overdue") {
    statusEl.value = statusEl.value === "__overdue" ? "" : "__overdue";
  } else if (["in_progress", "completed", "rejected"].includes(kpi)) {
    statusEl.value = statusEl.value === kpi ? "" : kpi;
  } else if (kpi === "pending") {
    statusEl.value = statusEl.value === "received" ? "" : "received";
  }
  _fitWlSelects();
  wlPage = 1;
  loadWorklist();
}

function renderWorklistStats(stats) {
  const pending = (stats.received || 0) + (stats.accepted || 0) + (stats.on_hold || 0);
  const viewStats = { ...stats, pending };
  const stVal = wlField("wlStatus").value;
  const labels = [
    ["total", "All", !stVal],
    ["pending", "Pend", stVal === "received"],
    ["in_progress", "Prog", stVal === "in_progress"],
    ["completed", "Done", stVal === "completed"],
    ["rejected", "Rej", stVal === "rejected"],
    ["overdue", "Due", stVal === "__overdue"],
  ];
  wlField("wlStats").innerHTML = labels.map(([key, label, active]) =>
    `<button type="button" class="wl-kpi-link${active ? " is-active" : ""}" data-kpi="${key}" title="Filter by ${label}" onclick="toggleWorkKpiFilter('${key}')">${label}:<strong>${Number(viewStats[key] || 0)}</strong></button>`
  ).join('<span style="color:#fdba74;">•</span>');
}

function renderWorklistAssignees(names) {
  const dl = wlField("wlAssigneeOptions");
  if (dl) dl.innerHTML = names.map((name) => `<option value="${escapeHtml(name)}"></option>`).join("");
}

function renderWorklistRows() {
  const body = wlField("wlRows");
  const isArchived = wlField("wlStatus").value === "__archived";
  if (!wlItems.length) {
    body.innerHTML = `<tr><td colspan="3" class="wl-empty">${isArchived ? "No archived work found." : "No work found. Add your first customer work."}</td></tr>`;
    return;
  }
  body.innerHTML = wlItems.map((item) => {
    const custMain = item.customer ? `${item.customer}${item.phone ? ` · ${item.phone}` : ""}` : (item.phone || "No customer");
    const meta = [item.category, item.assigned_to ? `Assigned: ${item.assigned_to}` : "", item.due_date ? `Due ${wlDate(item.due_date)}` : ""].filter(Boolean).join(" · ");
    const rowCls = item.overdue ? "wl-row-overdue" : `wl-row-${item.status}`;
    const safeId = escapeHtml(item.id);
    const overTag = item.overdue ? `<span style="display:block;font-size:9.5px;color:#b91c1c;font-weight:700;margin-top:2px;">Overdue</span>` : "";
    return `<tr class="${escapeHtml(rowCls)}">
      <td>
        <strong class="wl-work-title" onclick="showWorkDetail('${safeId}')">${escapeHtml(custMain)} — ${escapeHtml(item.title)}</strong>
        <span class="wl-subline">${escapeHtml(meta || wlDate(item.received_on))}${item.location ? ` · ${escapeHtml(item.location)}` : ""}</span>
      </td>
      <td>
        <div class="wl-status-inline">
          <span class="wl-pill wl-status-${escapeHtml(item.status)}">${escapeHtml(wlLabelStatus(item.status))}</span>
          <span class="wl-pct">${item.progress}%</span>
        </div>
        <div class="wl-progress"><div class="wl-progress-track"><div class="wl-progress-fill" style="width:${Math.max(0, Math.min(100, item.progress))}%"></div></div></div>
        ${overTag}
      </td>
      <td style="text-align:right;white-space:nowrap;">
        <button class="btn btn-sm btn-primary wl-view-btn" type="button" onclick="showWorkDetail('${safeId}')"><span class="wl-eye" aria-hidden="true">👁</span><span>View</span></button>
      </td>
    </tr>`;
  }).join("");
}

function renderWorklistPager() {
  const first = wlTotal ? ((wlPage - 1) * WL_PAGE_SIZE + 1) : 0;
  const last = Math.min(wlPage * WL_PAGE_SIZE, wlTotal);
  wlField("wlPageInfo").textContent = `Showing ${first}–${last} of ${wlTotal}`;
  wlField("wlPageLabel").textContent = `Page ${wlPage} / ${wlPages}`;
  wlField("wlPrev").disabled = wlPage <= 1;
  wlField("wlNext").disabled = wlPage >= wlPages;
}

function workHistorySummary(changes) {
  const labels = { title: "Title", description: "Details", customer: "Customer", phone: "Phone", location: "Location", category: "Category", status: "Status", priority: "Priority", progress: "Progress", assigned_to: "Assignee", received_on: "Received date", due_date: "Deadline", reason: "Reason", rejected_by: "Rejected by", checklist: "Checklist" };
  return Object.entries(changes || {}).map(([key, value]) => {
    const fmt = (v) => {
      if (key === "status") return wlLabelStatus(v || "—");
      if (key === "progress") return `${v}%`;
      if (key === "checklist") {
        const list = Array.isArray(v) ? v : [];
        const done = list.filter((c) => c.done).length;
        return `${done}/${list.length} done`;
      }
      return String(v || "—");
    };
    return `${labels[key] || key}: ${fmt(value.from)} → ${fmt(value.to)}`;
  }).join(" · ");
}

function changeWorkPage(delta) { wlPage = Math.max(1, Math.min(wlPages, wlPage + delta)); loadWorklist(); }
function queueWorklistFilter() {
  clearTimeout(wlFilterTimer);
  wlFilterTimer = setTimeout(() => { wlPage = 1; loadWorklist(); }, 220);
}

function newWorkChecklistRow(value = "", done = false, id = wlUuid()) {
  const row = document.createElement("div");
  row.className = "wl-check-edit";
  row.dataset.id = id;
  row.innerHTML = `<input type="checkbox" aria-label="Checklist complete" ${done ? "checked" : ""}><input type="text" class="input" maxlength="200" placeholder="e.g. Site survey" value="${escapeHtml(value)}"><button class="btn btn-sm btn-danger" type="button" title="Remove checklist item">×</button>`;
  row.querySelector("button").addEventListener("click", () => row.remove());
  return row;
}
function addWorkChecklistRow() {
  wlField("wlChecklistEditor").appendChild(newWorkChecklistRow());
  wlField("wlChecklistEditor").lastElementChild.querySelector('input[type="text"]').focus();
}

function setWorkForm(data = null) {
  const fields = { wlTitle: "title", wlCustomer: "customer", wlPhone: "phone", wlLocation: "location", wlDescription: "description", wlCategoryEdit: "category", wlPriorityEdit: "priority", wlStatusEdit: "status", wlAssigneeEdit: "assigned_to", wlReceived: "received_on", wlDue: "due_date", wlReason: "reason", wlRejectedBy: "rejected_by" };
  for (const [id, key] of Object.entries(fields)) {
    wlField(id).value = data ? (data[key] || "") : ({ wlReceived: wlToday(), wlCategoryEdit: "Other", wlPriorityEdit: "normal", wlStatusEdit: "received" }[id] || "");
  }
  wlField("wlProgressEdit").value = data ? (data.progress === 100 ? 99 : data.progress) : 0;
  wlField("wlProgressLabel").textContent = `${data ? data.progress : 0}%`;
  wlField("wlNote").value = "";
  wlField("wlEditorError").textContent = "";
  const checklist = wlField("wlChecklistEditor");
  checklist.replaceChildren();
  (data?.checklist || []).forEach((c) => checklist.appendChild(newWorkChecklistRow(c.title, c.done, c.id)));
  wlField("wlEditorTitle").textContent = data ? "Update work" : "New work";
  wlField("wlSaveButton").textContent = data ? "Save changes" : "Save work";
  const status = wlField("wlStatusEdit").value;
  wlField("wlReasonRequired").textContent = ["on_hold", "rejected", "cancelled"].includes(status) ? "(required)" : "(optional)";
  wlField("wlRejectedBy").required = status === "rejected";
  wlField("wlRejectedBy").closest(".field").hidden = status !== "rejected";
  wlField("wlReason").closest(".field").hidden = !["on_hold", "rejected", "cancelled"].includes(status);
  wlField("wlReason").required = ["on_hold", "rejected", "cancelled"].includes(status);
  wlField("wlProgressEdit").disabled = status === "completed";
}

async function openWorkEditor(workId = null) {
  if (workId && wlBusyActions.has(`open:${workId}`)) return;
  if (workId) wlBusyActions.add(`open:${workId}`);
  wlEditing = null;
  try {
    const data = workId ? await wlJson(`/api/worklist/${workId}`) : null;
    wlEditing = data;
    if (!data) wlCreateId = wlUuid();
    setWorkForm(data);
    wlField("wlEditorModal").classList.remove("hidden");
    wlField("wlTitle").focus();
  } catch (err) {
    workNotice(err.message);
  } finally {
    if (workId) wlBusyActions.delete(`open:${workId}`);
  }
}

function workFormData() {
  const status = wlField("wlStatusEdit").value;
  const progress = status === "completed" ? 100 : Number(wlField("wlProgressEdit").value);
  const checklist = [...wlField("wlChecklistEditor").querySelectorAll(".wl-check-edit")].map((row) => ({
    id: row.dataset.id,
    title: row.querySelector('input[type="text"]').value.trim(),
    done: row.querySelector('input[type="checkbox"]').checked,
  })).filter((row) => row.title);
  return {
    title: wlField("wlTitle").value.trim(),
    customer: wlField("wlCustomer").value.trim(),
    phone: wlField("wlPhone").value.trim(),
    location: wlField("wlLocation").value.trim(),
    description: wlField("wlDescription").value.trim(),
    category: wlField("wlCategoryEdit").value,
    status,
    priority: wlField("wlPriorityEdit").value,
    progress,
    assigned_to: wlField("wlAssigneeEdit").value.trim(),
    received_on: wlField("wlReceived").value,
    due_date: wlField("wlDue").value,
    reason: wlField("wlReason").required ? wlField("wlReason").value.trim() : "",
    rejected_by: status === "rejected" ? wlField("wlRejectedBy").value.trim() : "",
    checklist,
    note: wlField("wlNote").value.trim(),
  };
}

async function saveWorkItem(event) {
  event.preventDefault();
  const button = wlField("wlSaveButton");
  if (button.disabled) return;
  const data = workFormData();
  const errors = [];
  if (["on_hold", "rejected", "cancelled"].includes(data.status) && !data.reason) errors.push("Enter the reason for this status.");
  if (data.status === "rejected" && !data.rejected_by) errors.push("Enter who rejected the work.");
  if (data.due_date && data.due_date < data.received_on) errors.push("Deadline cannot be before the received date.");
  if (data.status === "completed" && data.checklist.some((c) => !c.done)) errors.push("Finish the checklist before marking this work completed.");
  if (errors.length) { wlField("wlEditorError").textContent = errors[0]; return; }
  if (wlEditing) data.version = wlEditing.version;
  else data.request_id = wlCreateId;
  const prevTxt = button.textContent;
  button.disabled = true;
  button.textContent = "Saving...";
  try {
    await wlJson(wlEditing ? `/api/worklist/${wlEditing.id}` : "/api/worklist", { method: wlEditing ? "PUT" : "POST", body: JSON.stringify(data) });
    closeModal("wlEditorModal");
    workNotice(wlEditing ? "Work updated" : "Work added");
    wlPage = 1;
    await loadWorklist();
  } catch (err) {
    wlField("wlEditorError").textContent = err.message;
  } finally {
    button.disabled = false;
    button.textContent = prevTxt;
  }
}

async function setWorkArchived(workId, archived) {
  const lockKey = `arch:${workId}`;
  if (wlBusyActions.has(lockKey)) return;
  const item = wlItems.find((row) => row.id === workId) || (wlDetailCache && wlDetailCache.id === workId ? wlDetailCache : null);
  if (!item) return;
  wlBusyActions.add(lockKey);
  try {
    await wlJson(`/api/worklist/${workId}/archive`, { method: "POST", body: JSON.stringify({ version: item.version, archived }) });
    closeModal("wlDetailModal");
    workNotice(archived ? "Work archived" : "Work restored");
    await loadWorklist();
  } catch (err) {
    workNotice(err.message);
    if (err.message.includes("another device")) await loadWorklist();
  } finally {
    wlBusyActions.delete(lockKey);
  }
}

function confirmDeleteWork(workId) {
  const item = wlItems.find((row) => row.id === workId) || (wlDetailCache && wlDetailCache.id === workId ? wlDetailCache : null);
  if (!item) return;
  openSensitiveConfirm({
    kind: "wl_delete",
    id: item.id,
    version: item.version,
    title: "Delete Work Item?",
    sub: `"${item.title}" & all its history will be permanently deleted.`,
    danger: true,
  });
}

window._wlDeleteConfirmed = async function (workId, version) {
  try {
    await wlJson(`/api/worklist/${workId}?version=${encodeURIComponent(version)}`, { method: "DELETE" });
    closeModal("wlDetailModal");
    workNotice("Work deleted permanently");
    await loadWorklist();
  } catch (err) {
    workNotice(err.message);
    if (err.message.includes("another device")) await loadWorklist();
  }
};

function buildWorkWhatsAppText(item) {
  const bp = (typeof billProfile === "object" && billProfile) ? billProfile : {};
  const coName = String(bp.company || "SpotNet Services").trim();
  const who = String(item.customer || "Customer").trim();
  const lines = [
    `Dear ${who},`,
    "",
    `Here is the latest work update from ${coName}: 🛠️`,
    "",
    `📌 *Work:* ${item.title}`,
    `🏷️ *Category:* ${item.category}`,
    `📊 *Status:* ${wlLabelStatus(item.status)} (${item.progress}%)`,
  ];
  if (item.assigned_to) lines.push(`👷 *Assigned To:* ${item.assigned_to}`);
  if (item.location) lines.push(`📍 *Location:* ${item.location}`);
  lines.push(`📅 *Received:* ${wlDate(item.received_on)}`);
  if (item.due_date && item.status !== "completed") lines.push(`⏳ *Target Date:* ${wlDate(item.due_date)}${item.overdue ? " (Overdue)" : ""}`);
  if (item.completed_at) lines.push(`✅ *Completed:* ${wlDateTime(item.completed_at)}`);
  if (Array.isArray(item.checklist) && item.checklist.length) {
    const done = item.checklist.filter((c) => c.done).length;
    lines.push(`☑️ *Checklist:* ${done}/${item.checklist.length} done`);
  }
  if (item.reason) lines.push(`📝 *Note / Reason:* ${item.reason}`);
  lines.push("", "Thank you! 🙏", `🌐 ${coName} | 📞 9120909501`);
  return lines.join("\n");
}

function shareWorkWhatsApp(workId) {
  const item = wlItems.find((r) => r.id === workId) || (wlDetailCache && wlDetailCache.id === workId ? wlDetailCache : null);
  if (!item) return;
  const txt = buildWorkWhatsAppText(item);
  if (typeof _sendWhatsAppText === "function") {
    _sendWhatsAppText(txt, item.phone || "", `Work Update - ${item.title}`);
  }
}

async function showWorkDetail(workId) {
  try {
    const item = await wlJson(`/api/worklist/${workId}`);
    wlDetailCache = item;
    const safeId = escapeHtml(item.id);
    const checked = item.checklist.filter((c) => c.done).length;
    const checklist = item.checklist.length
      ? item.checklist.map((c) => `<label class="wl-check-view"><input type="checkbox" disabled ${c.done ? "checked" : ""}> <span>${escapeHtml(c.title)}</span></label>`).join("")
      : '<span class="wl-subline">No checklist added</span>';
    const history = item.history.length
      ? item.history.map((e) => `<div class="wl-event"><strong>${escapeHtml(e.event.replaceAll("_", " ").replace(/^./, (c) => c.toUpperCase()))}</strong>${e.note ? `<div>${escapeHtml(e.note)}</div>` : ""}${workHistorySummary(e.changes) ? `<div class="wl-subline">${escapeHtml(workHistorySummary(e.changes))}</div>` : ""}<time>${escapeHtml(wlDateTime(e.created_at))}</time></div>`).join("")
      : '<span class="wl-subline">No updates yet</span>';
    const custTop1 = [item.customer || "Customer", item.phone].filter(Boolean).join(" · ");
    const custTop2 = [item.location, `Updated ${wlDateTime(item.updated_at)}`].filter(Boolean).join("  |  ");
    const prioTxt = item.priority[0].toUpperCase() + item.priority.slice(1);
    const reasonOrComp = item.reason ? ["Reason", item.reason] : ["Completed", item.completed_at ? wlDateTime(item.completed_at) : "—"];
    const workTable = `<div class="wl-detail-table-wrap"><table class="wl-detail-table">
      <tr>
        <td style="width:36%;"><span class="wl-dt-lbl">Work Title</span><span class="wl-dt-val">${escapeHtml(item.title)}</span></td>
        <td style="width:20%;"><span class="wl-dt-lbl">Category</span><span class="wl-dt-val">${escapeHtml(item.category)}</span></td>
        <td style="width:18%;"><span class="wl-dt-lbl">Priority</span><span class="wl-dt-val">${escapeHtml(prioTxt)}</span></td>
        <td style="width:26%;"><span class="wl-dt-lbl">Assigned</span><span class="wl-dt-val">${escapeHtml(item.assigned_to || "—")}</span></td>
      </tr>
      <tr>
        <td><span class="wl-dt-lbl">Received</span><span class="wl-dt-val">${escapeHtml(wlDate(item.received_on))}</span></td>
        <td><span class="wl-dt-lbl">Deadline</span><span class="wl-dt-val">${escapeHtml(wlDate(item.due_date))}${item.overdue ? " (Overdue)" : ""}</span></td>
        <td colspan="2"><span class="wl-dt-lbl">${escapeHtml(reasonOrComp[0])}</span><span class="wl-dt-val">${escapeHtml(reasonOrComp[1])}</span></td>
      </tr>
    </table></div>`;

    const bottomFooter = `<div class="wl-detail-footer">
      <div class="wl-df-left"><button id="wlDetailWaBtn" class="btn btn-wa btn-sm" type="button" onclick="shareWorkWhatsApp('${safeId}')">${WL_WA_SVG} WhatsApp</button></div>
      <div class="wl-df-center">${item.archived
        ? `<button class="btn btn-sm" type="button" onclick="setWorkArchived('${safeId}',false)">↩ Restore</button>`
        : `<button id="wlDetailEditBtn" class="btn btn-sm" type="button" onclick="closeModal('wlDetailModal');openWorkEditor('${safeId}')">✏️ Edit</button>`}</div>
      <div class="wl-df-right">${item.archived
        ? `<button class="btn btn-danger btn-sm" type="button" onclick="confirmDeleteWork('${safeId}')">🗑 Delete</button>`
        : `<button id="wlDetailArchBtn" class="btn btn-sm" type="button" onclick="setWorkArchived('${safeId}',true)">📦 Archive</button>`}</div>
    </div>`;

    wlField("wlDetailContent").innerHTML = `
      <div class="wl-detail-head">
        <h3 class="wl-detail-cust-line1">${escapeHtml(custTop1)}</h3>
        <div class="wl-detail-cust-line2">${escapeHtml(custTop2)}</div>
      </div>
      <div class="stmt-head-grid">
        <div class="stmt-kpi"><div class="stmt-kpi-lbl">Status</div><div class="stmt-kpi-val" style="font-size:14px;">${escapeHtml(wlLabelStatus(item.status))}</div></div>
        <div class="stmt-kpi"><div class="stmt-kpi-lbl">Progress</div><div class="stmt-kpi-val" style="color:var(--orange-dark);">${item.progress}%</div></div>
        <div class="stmt-kpi"><div class="stmt-kpi-lbl">Checklist</div><div class="stmt-kpi-val">${item.checklist.length ? `${checked}/${item.checklist.length}` : "—"}</div></div>
      </div>
      ${workTable}
      <div class="wl-detail-tri">
        <div class="wl-tri-card">
          <h4>Description</h4>
          <div class="wl-detail-text">${escapeHtml(item.description || "No description provided")}</div>
        </div>
        <div class="wl-tri-card">
          <h4>Checklist · ${checked}/${item.checklist.length}</h4>
          ${checklist}
        </div>
        <div class="wl-tri-card">
          <h4>Progress Updates</h4>
          <div class="wl-history">${history}</div>
        </div>
      </div>
      ${bottomFooter}`;
    wlField("wlDetailModal").classList.remove("hidden");
  } catch (err) {
    workNotice(err.message);
  }
}

wlField("wlStatusEdit").addEventListener("change", () => {
  const status = wlField("wlStatusEdit").value;
  wlField("wlReasonRequired").textContent = ["on_hold", "rejected", "cancelled"].includes(status) ? "(required)" : "(optional)";
  wlField("wlReason").required = ["on_hold", "rejected", "cancelled"].includes(status);
  wlField("wlRejectedBy").required = status === "rejected";
  wlField("wlRejectedBy").closest(".field").hidden = status !== "rejected";
  wlField("wlReason").closest(".field").hidden = !["on_hold", "rejected", "cancelled"].includes(status);
  wlField("wlProgressEdit").disabled = status === "completed";
  wlField("wlProgressLabel").textContent = status === "completed" ? "100%" : `${wlField("wlProgressEdit").value}%`;
});
wlField("wlSearch").addEventListener("input", queueWorklistFilter);
for (const id of ["wlStatus", "wlCategory", "wlFrom", "wlTo"]) {
  wlField(id).addEventListener("change", () => { _fitWlSelects(); wlPage = 1; loadWorklist(); });
}

for (const id of ["wlFrom", "wlTo"]) {
  const input = wlField(id);
  const wrap = input.parentElement;
  const label = input.previousElementSibling;
  const caption = label.textContent;
  input.addEventListener("input", () => {
    label.textContent = input.value ? wlDate(input.value) : caption;
    wrap.classList.toggle("has-value", Boolean(input.value));
  });
}

for (const mid of ["wlEditorModal", "wlDetailModal"]) {
  wlField(mid).addEventListener("click", (e) => { if (e.target.id === mid) closeModal(mid); });
}
document.addEventListener("keydown", (e) => {
  if (e.key !== "Escape") return;
  for (const mid of ["wlEditorModal", "wlDetailModal", "wlPdfModal"]) {
    const el = wlField(mid);
    if (el && !el.classList.contains("hidden")) { closeModal(mid); break; }
  }
});

// Export / Print Worklist modal
function printWorklist() {
  let modal = wlField("wlPdfModal");
  if (!modal) {
    modal = document.createElement("div");
    modal.id = "wlPdfModal";
    modal.className = "modal-backdrop hidden no-print";
    modal.style.zIndex = "66";
    modal.innerHTML = `<section class="modal wl-export" role="dialog" aria-modal="true" aria-labelledby="wlPdfTitle">
      <button type="button" class="modal-close" title="Close" onclick="closeModal('wlPdfModal')">✕</button>
      <h2 id="wlPdfTitle">🖨 Export / Print Worklist</h2>
      <form id="wlPdfForm">
        <div class="wl-export-fields"></div>
        <p role="status"></p>
        <div class="modal-actions" style="flex-wrap:wrap;justify-content:space-between;">
          <button type="button" class="btn" data-reset>Clear filters</button>
          <div style="display:flex;gap:6px;">
            <button type="button" id="wlPrintReportBtn" class="btn">🖨 Print</button>
            <button type="submit" id="wlDownloadPdfBtn" class="btn btn-primary">⬇ Download PDF</button>
          </div>
        </div>
      </form>
    </section>`;
    document.body.appendChild(modal);
    modal.addEventListener("click", (e) => { if (e.target === modal) closeModal("wlPdfModal"); });
    modal.querySelector("#wlPdfForm").addEventListener("submit", (e) => handleWorklistExport(e, "pdf"));
    modal.querySelector("#wlPrintReportBtn").addEventListener("click", (e) => handleWorklistExport(e, "print"));
    modal.querySelector("[data-reset]").onclick = () => {
      for (const input of modal.querySelectorAll("[name]")) input.value = "";
      modal.querySelector('[role="status"]').textContent = "";
    };
  }
  const fields = modal.querySelector(".wl-export-fields");
  fields.replaceChildren();
  const defs = [
    ["q", "Search", wlField("wlSearch"), true],
    ["status", "Status / Filter", wlField("wlStatus"), false],
    ["category", "Category", wlField("wlCategory"), false],
    ["date_from", "From", wlField("wlFrom"), false],
    ["date_to", "To", wlField("wlTo"), false],
  ];
  for (const [key, title, orig, wide] of defs) {
    const input = orig.cloneNode(true);
    input.removeAttribute("id");
    input.name = key;
    input.value = orig.value;
    input.style.width = "100%";
    input.className = orig.tagName === "SELECT" ? "select" : "input";
    const label = document.createElement("label");
    if (wide) label.className = "wl-export-search";
    label.append(title, input);
    fields.append(label);
  }
  modal.querySelector('[role="status"]').textContent = "";
  modal.classList.remove("hidden");
  fields.querySelector("input")?.focus();
}

function _computeRowsSummary(rows) {
  const s = { total: rows.length, pending: 0, in_progress: 0, completed: 0, closed: 0, overdue: 0 };
  for (const r of rows) {
    if (["received", "accepted", "on_hold"].includes(r.status)) s.pending++;
    else if (r.status === "in_progress") s.in_progress++;
    else if (r.status === "completed") s.completed++;
    else s.closed++;
    if (r.overdue) s.overdue++;
  }
  return s;
}

function _workReportLines(row) {
  const contact = [row.customer, row.phone].filter(Boolean).join(" · ") || "No customer";
  const c1L1 = `${contact} — ${row.title}`;
  const c1L2 = `${row.category}${row.location ? ` · ${row.location}` : ""}${row.reason ? ` · ${row.reason}` : ""}`;
  const stL1 = `${wlLabelStatus(row.status)} · ${row.progress}%`;
  const stL2 = row.overdue ? "Overdue" : (row.completed_at ? `Done ${wlDate(row.completed_at.slice(0, 10))}` : "");
  const asL1 = row.assigned_to || "—";
  const asL2 = row.priority[0].toUpperCase() + row.priority.slice(1);
  const dtL1 = `Rec: ${wlDate(row.received_on)}`;
  const dtL2 = `Due: ${wlDate(row.due_date)}`;
  return [
    [c1L1, c1L2],
    [stL1, stL2],
    [asL1, asL2],
    [dtL1, dtL2],
  ];
}

function _renderWorklistPrintReport(rows, subtitle) {
  let host = wlField("wlPrintReport");
  if (!host) {
    host = document.createElement("div");
    host.id = "wlPrintReport";
    document.body.appendChild(host);
  }
  const sum = _computeRowsSummary(rows);
  const kpis = [
    ["TOTAL", sum.total, "tot"],
    ["PENDING", sum.pending, "pend"],
    ["IN PROG", sum.in_progress, "prog"],
    ["DONE", sum.completed, "done"],
    ["OVERDUE", sum.overdue, "due"],
  ];
  const logoUrl = (typeof _waAssets === "object" && _waAssets?.logo) ? _waAssets.logo : "/static/spotnet-logo.png";
  host.innerHTML = `
    <div class="wl-pr-banner">
      <img src="${escapeHtml(logoUrl)}" alt="" />
      <div class="wl-pr-titles"><div class="wl-pr-co">SPOTNET SERVICES</div><div class="wl-pr-h1">WORKLIST REPORT</div></div>
      <div class="wl-pr-date">Printed: ${escapeHtml(wlDate(wlToday()))}</div>
    </div>
    <p class="wl-pr-sub">${escapeHtml(subtitle)}</p>
    <div class="wl-pr-kpis">${kpis.map(([k, v, dk]) => `<div class="wl-pr-kpi" data-k="${dk}"><span>${k}</span><strong>${v}</strong></div>`).join("")}</div>
    <table>
      <thead>
        <tr><th style="width:24px;text-align:center;">Sr</th><th>Customer / Work / Details</th><th style="width:92px;">Status / %</th><th style="width:78px;">Assigned / Prio</th><th style="width:82px;">Dates</th></tr>
      </thead>
      <tbody>
        ${rows.map((r, i) => {
          const [c1, c2, c3, c4] = _workReportLines(r);
          const cls = r.overdue ? "wl-row-overdue" : `wl-row-${r.status}`;
          return `<tr class="${escapeHtml(cls)}">
            <td style="text-align:center;font-weight:700;color:#9a3412;">${i + 1}</td>
            <td><span class="wl-pr-l1">${escapeHtml(c1[0])}</span><span class="wl-pr-l2">${escapeHtml(c1[1])}</span></td>
            <td><span class="wl-pr-l1">${escapeHtml(c2[0])}</span>${c2[1] ? `<span class="wl-pr-l2" style="color:${r.overdue ? "#b91c1c" : "#6e3c1e"}">${escapeHtml(c2[1])}</span>` : ""}</td>
            <td><span class="wl-pr-l1">${escapeHtml(c3[0])}</span><span class="wl-pr-l2">${escapeHtml(c3[1])}</span></td>
            <td><span class="wl-pr-l1" style="font-weight:400;">${escapeHtml(c4[0])}</span><span class="wl-pr-l2" style="color:${r.overdue ? "#b91c1c" : "#6e3c1e"}">${escapeHtml(c4[1])}</span></td>
          </tr>`;
        }).join("")}
      </tbody>
    </table>
    <div class="wl-pr-foot">SpotNet Services &nbsp;|&nbsp; Contact: 9120909501 &nbsp;|&nbsp; Computer generated worklist report</div>
  `;
}

// Clip text strictly to 1 line width so every row is strictly 2 lines max across both PDF & Print
function _clipOneLine(doc, text, maxMm, fontPt, bold) {
  const s = String(text || "").replace(/\s+/g, " ").trim();
  if (!s) return "";
  if (!/[^\x20-\x7E]/.test(s)) {
    doc.setFont("helvetica", bold ? "bold" : "normal");
    doc.setFontSize(fontPt);
    if (doc.getTextWidth(s) <= maxMm) return s;
    let lo = 0, hi = s.length;
    while (lo < hi) {
      const mid = (lo + hi + 1) >> 1;
      if (doc.getTextWidth(s.slice(0, mid) + "...") <= maxMm) lo = mid;
      else hi = mid - 1;
    }
    return s.slice(0, lo) + "...";
  }
  const cvs = _clipOneLine._c || (_clipOneLine._c = document.createElement("canvas"));
  const ctx = cvs.getContext("2d");
  ctx.font = `${bold ? "700 " : ""}${fontPt * 1.3333}px sans-serif`;
  const maxPx = maxMm * 3.7795;
  if (ctx.measureText(s).width <= maxPx) return s;
  let out = "";
  for (const ch of Array.from(s)) {
    if (ctx.measureText(out + ch + "...").width > maxPx) return out + "...";
    out += ch;
  }
  return out;
}

// Draw small single-line Unicode bitmap cleanly ONLY when text has non-ASCII (e.g. Hindi), keeping English pure crisp vector!
function _renderTextPng(text, fontPt, bold, colorHex) {
  try {
    const cvs = document.createElement("canvas");
    const px = Math.round(fontPt * 2.8);
    const ctx = cvs.getContext("2d");
    const fontStr = `${bold ? "700 " : ""}${px}px sans-serif`;
    ctx.font = fontStr;
    const tw = Math.ceil(ctx.measureText(text).width) + 6;
    const th = Math.ceil(px * 1.35);
    cvs.width = Math.max(8, tw);
    cvs.height = Math.max(8, th);
    ctx.font = fontStr;
    ctx.fillStyle = colorHex || "#222222";
    ctx.textBaseline = "alphabetic";
    ctx.fillText(text, 1, Math.round(px * 0.98));
    const mmH = fontPt * 0.352778 * 1.15;
    return { url: cvs.toDataURL("image/png"), w: mmH * (cvs.width / cvs.height), h: mmH };
  } catch (_) {
    return null;
  }
}

function _pdfTextLine(doc, text, x, y, fontPt, bold, colorRgb) {
  const s = String(text || "");
  doc.setFont("helvetica", bold ? "bold" : "normal");
  doc.setFontSize(fontPt);
  doc.setTextColor(...colorRgb);
  if (!/[^\x20-\x7E]/.test(s)) {
    doc.text(s, x, y);
    return;
  }
  const hex = "#" + colorRgb.map((v) => Math.max(0, Math.min(255, v)).toString(16).padStart(2, "0")).join("");
  const glyph = _renderTextPng(s, fontPt, bold, hex);
  if (glyph) {
    const baselineOff = glyph.h * 0.72;
    doc.addImage(glyph.url, "PNG", x, y - baselineOff, glyph.w, glyph.h);
  } else {
    doc.text(s.replace(/[^\x20-\x7E]+/g, " ").trim() || "-", x, y);
  }
}

// Pure Crisp Vector jsPDF Report (never blanks out on any viewer, with Hindi fallback glyph rendering!)
function buildWorklistPdf(rows, subtitle) {
  if (!window.jspdf?.jsPDF) throw Error("PDF generator still loading — please wait a second.");
  if (typeof _preloadWaAssets === "function") _preloadWaAssets();
  const { jsPDF } = window.jspdf;
  const doc = new jsPDF({ orientation: "portrait", unit: "mm", format: "a4" });
  const left = 12, right = 198, pageW = right - left, cx = 105;
  const cols = [left, left + 10, left + 10 + 76, left + 10 + 76 + 34, left + 10 + 76 + 34 + 32, right];
  const sum = _computeRowsSummary(rows);

  let y = 11;
  const drawHeader = (firstPage) => {
    y = 11;
    doc.setFillColor(255, 247, 237);
    doc.setDrawColor(253, 186, 116);
    doc.setLineWidth(0.35);
    doc.rect(left, y, pageW, 20, "FD");
    if (typeof _waAssets === "object" && _waAssets?.logo) {
      try { doc.addImage(_waAssets.logo, "PNG", left + 3, y + 2.5, 15, 15); } catch (_) {}
    }
    doc.setTextColor(154, 52, 18);
    doc.setFont("helvetica", "bold");
    doc.setFontSize(9.5);
    doc.text("SPOTNET SERVICES", cx, y + 6.5, { align: "center" });
    doc.setTextColor(67, 20, 7);
    doc.setFontSize(14.5);
    doc.text("WORKLIST REPORT", cx, y + 13, { align: "center" });
    doc.setFont("helvetica", "normal");
    doc.setFontSize(8.2);
    doc.setTextColor(120, 60, 20);
    doc.text(`Printed: ${wlDate(wlToday())}`, right - 3, y + 17.8, { align: "right" });
    y += 23;

    if (firstPage) {
      doc.setFont("helvetica", "normal");
      doc.setFontSize(8.5);
      doc.setTextColor(80, 50, 30);
      doc.splitTextToSize(subtitle, pageW).forEach((ln) => {
        doc.text(ln, cx, y, { align: "center" });
        y += 4;
      });
      y += 1.5;

      const kpis = [
        ["TOTAL", sum.total, [255, 247, 237], [253, 186, 116], [67, 20, 7]],
        ["PENDING", sum.pending, [255, 251, 235], [252, 211, 77], [180, 83, 9]],
        ["IN PROG", sum.in_progress, [239, 246, 255], [147, 197, 253], [29, 78, 216]],
        ["DONE", sum.completed, [240, 253, 244], [134, 239, 172], [21, 128, 61]],
        ["OVERDUE", sum.overdue, [254, 242, 242], [252, 165, 165], [185, 28, 28]],
      ];
      const gap = 2.5;
      const bw = (pageW - gap * 4) / 5;
      kpis.forEach(([lbl, val, fill, brd, clr], idx) => {
        const bx = left + idx * (bw + gap);
        doc.setFillColor(...fill);
        doc.setDrawColor(...brd);
        doc.setLineWidth(0.35);
        doc.rect(bx, y, bw, 11, "FD");
        doc.setFont("helvetica", "bold");
        doc.setFontSize(7.2);
        doc.setTextColor(100, 60, 30);
        doc.text(lbl, bx + bw / 2, y + 3.8, { align: "center" });
        doc.setFontSize(10.5);
        doc.setTextColor(...clr);
        doc.text(String(val), bx + bw / 2, y + 9.1, { align: "center" });
      });
      y += 14;
    }

    doc.setFillColor(255, 237, 213);
    doc.setDrawColor(120, 90, 60);
    doc.setLineWidth(0.35);
    doc.rect(left, y, pageW, 7.2, "FD");
    cols.slice(1, -1).forEach((xv) => doc.line(xv, y, xv, y + 7.2));
    doc.setFont("helvetica", "bold");
    doc.setFontSize(8.2);
    doc.setTextColor(154, 52, 18);
    doc.text("Sr", left + 5, y + 4.9, { align: "center" });
    doc.text("Customer / Work / Details", cols[1] + 2, y + 4.9);
    doc.text("Status / %", cols[2] + 2, y + 4.9);
    doc.text("Assigned / Prio", cols[3] + 2, y + 4.9);
    doc.text("Dates", cols[4] + 2, y + 4.9);
    y += 7.2;
  };

  drawHeader(true);
  const rowH = 10.6;
  rows.forEach((row, idx) => {
    const [c1, c2, c3, c4] = _workReportLines(row);
    const stClr = row.overdue || row.status === "rejected" || row.status === "cancelled"
      ? [185, 28, 28]
      : row.status === "completed" ? [21, 128, 61] : row.status === "on_hold" ? [146, 64, 14] : [29, 78, 216];

    const colPairs = [
      [{ ln: _clipOneLine(doc, c1[0], cols[2] - cols[1] - 3.5, 8.2, true), c: [67, 20, 7], b: true }, { ln: _clipOneLine(doc, c1[1], cols[2] - cols[1] - 3.5, 7.6, false), c: [110, 60, 30], b: false }],
      [{ ln: _clipOneLine(doc, c2[0], cols[3] - cols[2] - 3.5, 8.2, true), c: stClr, b: true }, ...(c2[1] ? [{ ln: _clipOneLine(doc, c2[1], cols[3] - cols[2] - 3.5, 7.6, row.overdue), c: row.overdue ? [185, 28, 28] : [90, 60, 40], b: Boolean(row.overdue) }] : [])],
      [{ ln: _clipOneLine(doc, c3[0], cols[4] - cols[3] - 3.5, 8.2, true), c: [67, 20, 7], b: true }, { ln: _clipOneLine(doc, c3[1], cols[4] - cols[3] - 3.5, 7.6, row.priority === "high"), c: row.priority === "high" ? [185, 28, 28] : [90, 60, 40], b: row.priority === "high" }],
      [{ ln: _clipOneLine(doc, c4[0], cols[5] - cols[4] - 3.5, 7.8, false), c: [67, 20, 7], b: false }, { ln: _clipOneLine(doc, c4[1], cols[5] - cols[4] - 3.5, 7.6, row.overdue), c: row.overdue ? [185, 28, 28] : [90, 60, 40], b: Boolean(row.overdue) }],
    ];

    if (y + rowH > 278) {
      doc.addPage();
      drawHeader(false);
    }

    const fill = row.overdue || row.status === "rejected" || row.status === "cancelled"
      ? [254, 242, 242]
      : row.status === "completed" ? [240, 253, 244] : row.status === "on_hold" ? [255, 251, 235] : [255, 255, 255];
    doc.setFillColor(...fill);
    doc.setDrawColor(130, 120, 110);
    doc.setLineWidth(0.28);
    doc.rect(left, y, pageW, rowH, "FD");
    cols.slice(1, -1).forEach((xv) => doc.line(xv, y, xv, y + rowH));

    doc.setFont("helvetica", "bold");
    doc.setFontSize(8.2);
    doc.setTextColor(154, 52, 18);
    doc.text(String(idx + 1), left + 5, y + 6.3, { align: "center" });

    colPairs.forEach((lines, ci) => {
      lines.forEach((seg, li) => {
        if (seg.ln) _pdfTextLine(doc, seg.ln, cols[ci + 1] + 1.8, y + 4.4 + li * 3.9, li === 0 ? 8.2 : 7.6, seg.b, seg.c);
      });
    });
    y += rowH;
  });

  const totalP = doc.getNumberOfPages();
  for (let p = 1; p <= totalP; p++) {
    doc.setPage(p);
    doc.setFont("helvetica", "normal");
    doc.setFontSize(8);
    doc.setTextColor(120, 70, 40);
    doc.text(`SpotNet Services  |  Contact: 9120909501  |  Page ${p} of ${totalP}`, cx, 290, { align: "center" });
  }
  return doc;
}

async function handleWorklistExport(event, mode = "pdf") {
  event.preventDefault();
  const modal = wlField("wlPdfModal");
  const form = wlField("wlPdfForm");
  const pdfBtn = wlField("wlDownloadPdfBtn");
  const prnBtn = wlField("wlPrintReportBtn");
  const message = form.querySelector('[role="status"]');
  if (pdfBtn.disabled || prnBtn.disabled) return;
  pdfBtn.disabled = true;
  prnBtn.disabled = true;
  message.textContent = mode === "print" ? "Preparing print report..." : "Preparing PDF...";
  try {
    const params = new URLSearchParams();
    const summary = [];
    const stVal = form.elements.namedItem("status")?.value || "";
    const qVal = form.elements.namedItem("q")?.value.trim() || "";
    const catVal = form.elements.namedItem("category")?.value.trim() || "";
    const dfVal = form.elements.namedItem("date_from")?.value.trim() || "";
    const dtVal = form.elements.namedItem("date_to")?.value.trim() || "";
    if (qVal) { params.set("q", qVal); summary.push(`Search: ${qVal}`); }
    if (stVal === "__overdue") { params.set("overdue", "true"); summary.push("Overdue only"); }
    else if (stVal === "__archived") { params.set("archived", "true"); summary.push("Archived work"); }
    else if (stVal) { params.set("status", stVal); summary.push(`Status: ${wlLabelStatus(stVal)}`); }
    if (catVal) { params.set("category", catVal); summary.push(`Category: ${catVal}`); }
    if (dfVal) { params.set("date_from", dfVal); summary.push(`From: ${dfVal}`); }
    if (dtVal) { params.set("date_to", dtVal); summary.push(`To: ${dtVal}`); }

    if (dfVal && dtVal && dfVal > dtVal) throw Error("To date must be on or after From date.");
    params.set("page_size", "100");
    const rows = [];
    let page = 1;
    while (true) {
      params.set("page", String(page));
      const result = await wlJson(`/api/worklist?${params}`);
      rows.push(...result.items);
      if (page >= result.pages) break;
      page++;
    }
    if (!rows.length) throw Error("No work matches these filters.");
    if (wlField("appShell").classList.contains("hidden") || modal.classList.contains("hidden")) return;

    const subtitle = [`${rows.length} work items`, ...summary].join("  ·  ");
    if (mode === "print") {
      _renderWorklistPrintReport(rows, subtitle);
      closeModal("wlPdfModal");
      document.body.classList.add("printing-worklist");
      _runPrintWithCleanup(() => document.body.classList.remove("printing-worklist"), 80);
      return;
    }

    const pdf = buildWorklistPdf(rows, subtitle);
    const filename = `SpotNet-Worklist-${wlToday()}.pdf`;
    if (typeof window.AndroidBridge?.sharePdfAndText === "function") {
      window.AndroidBridge.sharePdfAndText(pdf.output("datauristring").split(",")[1], filename, `SpotNet Worklist Report (${rows.length} items)`, "");
    } else {
      pdf.save(filename);
    }
    closeModal("wlPdfModal");
    workNotice(`Worklist PDF ready · ${rows.length} items`);
  } catch (error) {
    message.textContent = error.message;
  } finally {
    pdfBtn.disabled = false;
    prnBtn.disabled = false;
  }
}

window.addEventListener("beforeprint", () => {
  if (typeof activeTab !== "undefined" && activeTab === "worklist" && !document.body.classList.contains("printing-worklist") && wlItems.length) {
    _renderWorklistPrintReport(wlItems, `${wlItems.length} work items`);
    document.body.classList.add("printing-worklist");
  }
});
window.addEventListener("afterprint", () => {
  document.body.classList.remove("printing-worklist");
});

_fitWlSelects();
