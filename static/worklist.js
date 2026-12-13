document.getElementById("appShell").insertAdjacentHTML("beforeend", `
<!-- TAB 4: Worklist (independent field-work tracking matching SpotNet design) -->
<div id="worklistTab" class="hidden wl-shell no-print">
  <div class="wl-feedback sr-only" id="wlFeedback" role="status"></div>
  <div class="wl-filters no-print">
    <input aria-label="Search work" id="wlSearch" class="input wl-search" type="search" placeholder="Search work, customer, phone, area..." autocomplete="off" />
    <select aria-label="Status" id="wlStatus" class="select"><option value="">All Status</option><option value="received">Received</option><option value="accepted">Accepted</option><option value="in_progress">In progress</option><option value="on_hold">On hold</option><option value="completed">Completed</option><option value="rejected">Rejected</option><option value="cancelled">Cancelled</option></select>
    <select aria-label="Category" id="wlCategory" class="select"><option value="">All Category</option><option>Broadband</option><option>CCTV</option><option>Website / Software</option><option>Other</option></select>
    <select aria-label="Priority" id="wlPriority" class="select"><option value="">All Priority</option><option value="high">High</option><option value="normal">Normal</option><option value="low">Low</option></select>
    <select aria-label="Assignee" id="wlAssignee" class="select"><option value="">All Assignee</option></select>
    <label class="wl-date-wrap"><span>From</span><input aria-label="Received from" id="wlFrom" type="date"></label>
    <label class="wl-date-wrap"><span>To</span><input aria-label="Received to" id="wlTo" type="date"></label>
    <label class="wl-inline-check"><input id="wlOverdue" type="checkbox" /> Overdue</label>
    <label class="wl-inline-check"><input id="wlArchived" type="checkbox" /> Archived</label>
  </div>
  <div id="wlMiniBar" class="ledger-mini-bar">
    <div id="wlStats" class="wl-mini-links" aria-label="Work summary"></div>
    <span id="wlMiniRight" style="color:var(--orange-dark);font-size:11px;"></span>
  </div>
  <div class="wl-table-wrap">
    <table class="wl-table"><thead><tr><th class="wl-sr wl-col-hide-mob">Sr.</th><th>Work / Customer</th><th>Status</th><th class="wl-col-hide-mob">Priority</th><th class="wl-col-hide-mob">Assigned</th><th class="wl-col-hide-mob">Deadline</th><th style="text-align:right">Actions</th></tr></thead><tbody id="wlRows"><tr><td colspan="7" class="wl-empty">Loading worklist...</td></tr></tbody></table>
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

<!-- Worklist detail and change history -->
<div id="wlDetailModal" class="modal-backdrop hidden no-print" style="z-index:67;">
  <div class="modal wl-modal" role="dialog" aria-modal="true">
    <button class="modal-close" title="Close" onclick="closeModal('wlDetailModal')">✕</button>
    <div id="wlDetailContent"></div>
  </div>
</div>
`);

// --- Worklist UI and API integration ---
const WL_PAGE_SIZE = 10;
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
  for (const [key, id] of [["q", "wlSearch"], ["status", "wlStatus"], ["category", "wlCategory"], ["priority", "wlPriority"], ["assigned_to", "wlAssignee"], ["date_from", "wlFrom"], ["date_to", "wlTo"]]) {
    const value = wlField(id).value.trim();
    if (value) params.set(key, value);
  }
  if (wlField("wlOverdue").checked) params.set("overdue", "true");
  if (wlField("wlArchived").checked) params.set("archived", "true");
  return params;
}

async function loadWorklist() {
  const params = wlQuery();
  const request = ++wlRequestSeq;
  const tbody = wlField("wlRows");
  tbody.innerHTML = '<tr><td colspan="7" class="wl-empty">Loading worklist...</td></tr>';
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
    return true;
  } catch (err) {
    if (request !== wlRequestSeq) return false;
    tbody.innerHTML = `<tr><td colspan="7" class="wl-empty">${escapeHtml(err.message)} <button class="btn btn-sm" onclick="loadWorklist()">Retry</button></td></tr>`;
    wlItems = []; wlTotal = 0; wlPage = wlPages = 1;
    wlField("wlStats").innerHTML = "";
    renderWorklistPager();
    return false;
  }
}

function toggleWorkKpiFilter(kpi) {
  const statusEl = wlField("wlStatus");
  const overEl = wlField("wlOverdue");
  if (kpi === "total") {
    statusEl.value = "";
    overEl.checked = false;
  } else if (kpi === "overdue") {
    overEl.checked = !overEl.checked;
    if (overEl.checked) statusEl.value = "";
  } else if (["in_progress", "completed", "rejected"].includes(kpi)) {
    overEl.checked = false;
    statusEl.value = statusEl.value === kpi ? "" : kpi;
  } else if (kpi === "pending") {
    overEl.checked = false;
    statusEl.value = statusEl.value === "received" ? "" : "received";
  }
  wlPage = 1;
  loadWorklist();
}

function renderWorklistStats(stats) {
  const pending = (stats.received || 0) + (stats.accepted || 0) + (stats.on_hold || 0);
  const viewStats = { ...stats, pending };
  const stVal = wlField("wlStatus").value;
  const isOver = wlField("wlOverdue").checked;
  const labels = [
    ["total", "Total", !stVal && !isOver],
    ["pending", "Pending", stVal === "received"],
    ["in_progress", "In progress", stVal === "in_progress"],
    ["completed", "Completed", stVal === "completed"],
    ["rejected", "Rejected", stVal === "rejected"],
    ["overdue", "Overdue", isOver],
  ];
  wlField("wlStats").innerHTML = labels.map(([key, label, active]) =>
    `<button type="button" class="wl-kpi-link${active ? " is-active" : ""}" data-kpi="${key}" title="Filter by ${label}" onclick="toggleWorkKpiFilter('${key}')">${label}: <strong>${Number(viewStats[key] || 0)}</strong></button>`
  ).join('<span style="color:#fdba74;">•</span>');
  const rightEl = wlField("wlMiniRight");
  if (rightEl) {
    rightEl.textContent = wlField("wlArchived").checked ? "Archived Work" : `${wlTotal} showing`;
  }
}

function renderWorklistAssignees(names) {
  const filter = wlField("wlAssignee");
  const current = filter.value;
  filter.innerHTML = '<option value="">All Assignee</option>' + names.map((name) => `<option value="${escapeHtml(name)}">${escapeHtml(name)}</option>`).join("");
  if (names.includes(current)) filter.value = current;
  wlField("wlAssigneeOptions").innerHTML = names.map((name) => `<option value="${escapeHtml(name)}"></option>`).join("");
}

function renderWorklistRows() {
  const body = wlField("wlRows");
  if (!wlItems.length) {
    const archived = wlField("wlArchived").checked;
    body.innerHTML = `<tr><td colspan="7" class="wl-empty">${archived ? "No archived work found." : "No work found. Add your first customer request."}</td></tr>`;
    return;
  }
  body.innerHTML = wlItems.map((item, idx) => {
    const sr = (wlPage - 1) * WL_PAGE_SIZE + idx + 1;
    const contact = [item.customer, item.phone].filter(Boolean).join(" · ") || "No customer details";
    const rowCls = item.overdue ? "wl-row-overdue" : `wl-row-${item.status}`;
    const dueLabel = item.overdue ? `<span class="wl-pill wl-status-rejected">${escapeHtml(wlDate(item.due_date))} · overdue</span>` : escapeHtml(wlDate(item.due_date));
    const safeId = escapeHtml(item.id);
    const mobInfo = [item.assigned_to, item.due_date ? `Due ${wlDate(item.due_date)}${item.overdue ? " !" : ""}` : ""].filter(Boolean).join(" · ");
    const actions = `<div class="wl-row-actions">
      <button class="btn btn-wa btn-sm wl-wa-btn" type="button" title="Send Status on WhatsApp" onclick="shareWorkWhatsApp('${safeId}')">${WL_WA_SVG}</button>
      <button class="btn btn-sm" type="button" onclick="showWorkDetail('${safeId}')">View</button>
      ${item.archived
        ? `<button class="btn btn-sm" type="button" onclick="setWorkArchived('${safeId}',false)">Restore</button><button class="btn btn-danger btn-sm" type="button" title="Delete permanently" onclick="confirmDeleteWork('${safeId}')">🗑</button>`
        : `<button class="btn btn-sm" type="button" onclick="openWorkEditor('${safeId}')">Edit</button><button class="btn btn-sm" type="button" title="Archive" onclick="setWorkArchived('${safeId}',true)">Archive</button>`}
    </div>`;
    return `<tr class="${escapeHtml(rowCls)}">
      <td class="wl-sr wl-col-hide-mob">${sr}</td>
      <td><strong class="wl-work-title" onclick="showWorkDetail('${safeId}')">${escapeHtml(item.title)}</strong><span class="wl-subline">${escapeHtml(contact)}${item.location ? ` · ${escapeHtml(item.location)}` : ""}</span><span class="wl-subline">${escapeHtml(item.category)} · ${escapeHtml(wlDate(item.received_on))}</span>${mobInfo ? `<span class="wl-mob-extra">${escapeHtml(mobInfo)}</span>` : ""}</td>
      <td><span class="wl-pill wl-status-${escapeHtml(item.status)}">${escapeHtml(wlLabelStatus(item.status))}</span><div class="wl-progress" style="margin-top:4px;"><div class="wl-progress-track"><div class="wl-progress-fill" style="width:${Math.max(0, Math.min(100, item.progress))}%"></div></div><small>${item.progress}%</small></div></td>
      <td class="wl-col-hide-mob"><span class="wl-pill wl-priority-${escapeHtml(item.priority)}">${escapeHtml(item.priority[0].toUpperCase() + item.priority.slice(1))}</span></td>
      <td class="wl-col-hide-mob">${escapeHtml(item.assigned_to || "—")}</td>
      <td class="wl-col-hide-mob">${dueLabel}</td>
      <td style="text-align:right">${actions}</td>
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
    const attrs = [
      ["Category", item.category],
      ["Customer", item.customer || "—"],
      ["Phone", item.phone || "—"],
      ["Location", item.location || "—"],
      ["Assigned to", item.assigned_to || "—"],
      ["Received", wlDate(item.received_on)],
      ["Deadline", wlDate(item.due_date)],
      ["Priority", item.priority[0].toUpperCase() + item.priority.slice(1)],
      ["Completed on", item.completed_at ? wlDateTime(item.completed_at) : "—"],
    ];
    const detailActs = `<div class="wl-detail-actions">
      <button class="btn btn-wa btn-sm" type="button" onclick="shareWorkWhatsApp('${safeId}')">${WL_WA_SVG} WhatsApp</button>
      ${item.archived
        ? `<button class="btn btn-sm" type="button" onclick="setWorkArchived('${safeId}',false)">Restore</button><button class="btn btn-danger btn-sm" type="button" onclick="confirmDeleteWork('${safeId}')">🗑 Delete</button>`
        : `<button class="btn btn-sm" type="button" onclick="closeModal('wlDetailModal');openWorkEditor('${safeId}')">Edit</button><button class="btn btn-sm" type="button" onclick="setWorkArchived('${safeId}',true)">Archive</button>`}
    </div>`;
    wlField("wlDetailContent").innerHTML = `
      <div class="wl-detail-head">
        <div>
          <h3>${escapeHtml(item.title)}</h3>
          <span class="wl-subline">${escapeHtml(item.category)} · Updated ${escapeHtml(wlDateTime(item.updated_at))}</span>
        </div>
        ${detailActs}
      </div>
      <div class="stmt-head-grid">
        <div class="stmt-kpi"><div class="stmt-kpi-lbl">Status</div><div class="stmt-kpi-val" style="font-size:14px;">${escapeHtml(wlLabelStatus(item.status))}</div></div>
        <div class="stmt-kpi"><div class="stmt-kpi-lbl">Progress</div><div class="stmt-kpi-val" style="color:var(--orange-dark);">${item.progress}%</div></div>
        <div class="stmt-kpi"><div class="stmt-kpi-lbl">Checklist</div><div class="stmt-kpi-val">${item.checklist.length ? `${checked}/${item.checklist.length}` : "—"}</div></div>
      </div>
      <div class="wl-detail-columns">
        <div class="wl-detail-section">
          <h4>Work details</h4>
          <div class="wl-form-grid">${attrs.map(([k, v]) => `<div class="field"><label>${escapeHtml(k)}</label><div class="wl-detail-text">${escapeHtml(v)}</div></div>`).join("")}</div>
          <h4 style="margin-top:12px;">Description</h4>
          <div class="wl-detail-text">${escapeHtml(item.description || "No description provided")}</div>
          ${item.reason ? `<h4 style="margin-top:12px;">Reason${item.rejected_by ? ` · ${escapeHtml(item.rejected_by)}` : ""}</h4><div class="wl-detail-text">${escapeHtml(item.reason)}</div>` : ""}
          <h4 style="margin-top:14px;">Checklist · ${checked}/${item.checklist.length} done</h4>
          ${checklist}
        </div>
        <div class="wl-detail-section">
          <h4>Progress updates</h4>
          <div class="wl-history">${history}</div>
        </div>
      </div>`;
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
for (const id of ["wlStatus", "wlCategory", "wlPriority", "wlAssignee", "wlOverdue", "wlArchived", "wlFrom", "wlTo"]) {
  wlField(id).addEventListener("change", () => { wlPage = 1; loadWorklist(); });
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

// Close Worklist modals cleanly on backdrop click or Escape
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

// Export / Print Worklist modal (inherits active filters cleanly)
const wlPdfFields = {
  q: ["Search", "wlSearch"],
  status: ["Status", "wlStatus"],
  category: ["Category", "wlCategory"],
  priority: ["Priority", "wlPriority"],
  assigned_to: ["Assigned to", "wlAssignee"],
  date_from: ["Received from", "wlFrom"],
  date_to: ["Received to", "wlTo"],
  overdue: ["Overdue only", "wlOverdue"],
  archived: ["Archived work", "wlArchived"],
};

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
      for (const input of modal.querySelectorAll("[name]")) {
        if (input.type === "checkbox") input.checked = false;
        else input.value = "";
      }
      modal.querySelector('[role="status"]').textContent = "";
    };
  }
  const fields = modal.querySelector(".wl-export-fields");
  fields.replaceChildren();
  for (const [key, [title, id]] of Object.entries(wlPdfFields)) {
    const original = wlField(id);
    const input = original.cloneNode(true);
    input.removeAttribute("id");
    input.name = key;
    input.value = original.value;
    const label = document.createElement("label");
    if (key === "q") label.className = "wl-export-search";
    if (input.type === "checkbox") {
      input.checked = original.checked;
      label.className = "wl-export-check";
      label.append(input, title);
    } else {
      input.className = original.tagName === "SELECT" ? "select" : "input";
      label.append(title, input);
    }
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

function _renderWorklistPrintReport(rows, subtitle) {
  let host = wlField("wlPrintReport");
  if (!host) {
    host = document.createElement("div");
    host.id = "wlPrintReport";
    document.body.appendChild(host);
  }
  const sum = _computeRowsSummary(rows);
  const kpis = [
    ["Total", sum.total],
    ["Pending", sum.pending],
    ["In Progress", sum.in_progress],
    ["Completed", sum.completed],
    ["Rej/Can", sum.closed],
    ["Overdue", sum.overdue],
  ];
  host.innerHTML = `
    <div class="wl-pr-head">
      <h1>SPOTNET SERVICES — WORKLIST REPORT</h1>
      <p class="wl-pr-sub">${escapeHtml(subtitle)} &nbsp;|&nbsp; Printed: ${escapeHtml(wlDate(wlToday()))}</p>
    </div>
    <div class="wl-pr-kpis">${kpis.map(([k, v]) => `<div class="wl-pr-kpi"><span>${k}</span><strong>${v}</strong></div>`).join("")}</div>
    <table>
      <thead>
        <tr><th style="width:28px;text-align:center;">Sr.</th><th>Work / Customer / Details</th><th style="width:88px;">Status</th><th style="width:88px;">Assigned</th><th style="width:92px;">Dates</th></tr>
      </thead>
      <tbody>
        ${rows.map((r, i) => {
          const contact = [r.customer, r.phone].filter(Boolean).join(" · ") || "—";
          const cls = r.overdue ? "wl-row-overdue" : `wl-row-${r.status}`;
          return `<tr class="${escapeHtml(cls)}">
            <td style="text-align:center;">${i + 1}</td>
            <td><strong>${escapeHtml(r.title)}</strong><div>${escapeHtml(contact)}${r.location ? ` · ${escapeHtml(r.location)}` : ""}</div><div>${escapeHtml(r.category)}${r.reason ? ` · Note: ${escapeHtml(r.reason)}` : ""}</div></td>
            <td><strong>${escapeHtml(wlLabelStatus(r.status))}</strong><div>${r.progress}% · ${escapeHtml(r.priority)}</div></td>
            <td>${escapeHtml(r.assigned_to || "—")}</td>
            <td>Rec: ${escapeHtml(wlDate(r.received_on))}<div>Due: ${escapeHtml(wlDate(r.due_date))}</div></td>
          </tr>`;
        }).join("")}
      </tbody>
    </table>
    <div class="wl-pr-foot">SpotNet Services &nbsp;|&nbsp; Contact: 9120909501 &nbsp;|&nbsp; Computer generated worklist report</div>
  `;
}

let _wlLogoEl = null;
function _preloadWorklistLogo() {
  if (_wlLogoEl && _wlLogoEl.complete && _wlLogoEl.naturalWidth > 0) return Promise.resolve(_wlLogoEl);
  return new Promise((resolve) => {
    const img = new Image();
    img.onload = () => { _wlLogoEl = img; resolve(img); };
    img.onerror = () => resolve(null);
    img.src = (typeof _waAssets === "object" && _waAssets?.logo) ? _waAssets.logo : "/static/spotnet-logo.png";
  });
}

// High-DPI (225 DPI) branded report PDF using browser font shaping for English & Hindi.
function buildWorklistPdf(rows, subtitle) {
  if (!window.jspdf?.jsPDF) throw Error("PDF generator still loading — please wait a second.");
  if (typeof _preloadWaAssets === "function") _preloadWaAssets();
  const doc = new window.jspdf.jsPDF({ unit: "mm", format: "a4", compress: true });
  const scale = 1.5;
  const W = 1240, H = 1754;
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(W * scale);
  canvas.height = Math.round(H * scale);
  const ctx = canvas.getContext("2d");
  ctx.scale(scale, scale);

  const left = 56, right = 1184, bottom = 1648;
  const cols = [56, 114, 540, 745, 975, 1184];
  const sum = _computeRowsSummary(rows);
  const pageImgs = [];
  let y = 0;

  const logoImg = _wlLogoEl;

  function ink(value, x, baseline, size = 21, color = "#431407", bold = false, align = "left") {
    ctx.font = `${bold ? "700 " : ""}${size}px sans-serif`;
    ctx.fillStyle = color;
    ctx.textAlign = align;
    ctx.fillText(String(value ?? ""), x, baseline);
    ctx.textAlign = "left";
  }

  function wrapWords(value, maxW) {
    const raw = String(value || "—").trim() || "—";
    const out = [];
    for (const para of raw.split("\n")) {
      let line = "";
      for (const word of para.split(/\s+/)) {
        const test = line ? `${line} ${word}` : word;
        if (ctx.measureText(test).width <= maxW) {
          line = test;
          continue;
        }
        if (line) { out.push(line); line = ""; }
        if (ctx.measureText(word).width <= maxW) {
          line = word;
        } else {
          for (const ch of Array.from(word)) {
            if (line && ctx.measureText(line + ch).width > maxW) { out.push(line); line = ""; }
            line += ch;
          }
        }
      }
      if (line) out.push(line);
    }
    return out.length ? out : ["—"];
  }

  function drawHeader() {
    ctx.fillStyle = "#ffffff";
    ctx.fillRect(0, 0, W, H);

    // Branded SpotNet header strip
    ctx.fillStyle = "#fff7ed";
    ctx.fillRect(0, 0, W, 148);
    ctx.fillStyle = "#ea580c";
    ctx.fillRect(0, 0, W, 10);
    if (logoImg && logoImg.complete && logoImg.naturalWidth > 0) {
      ctx.drawImage(logoImg, left, 28, 86, 86);
    }
    ink("SPOTNET SERVICES", W / 2, 54, 24, "#9a3412", true, "center");
    ink("Worklist Report", W / 2, 102, 42, "#431407", true, "center");
    ink(`Printed: ${wlDate(wlToday())}`, right, 132, 18, "#9a3412", false, "right");
    ctx.fillStyle = "#9a3412";
    ctx.fillRect(left, 146, right - left, 2);

    y = 178;
    ctx.font = "20px sans-serif";
    for (const ln of wrapWords(subtitle, right - left)) {
      ink(ln, W / 2, y, 20, "#431407", false, "center");
      y += 26;
    }
    y += 10;

    // 5-card KPI summary strip on page 1
    if (pageImgs.length === 0) {
      const kpis = [
        ["TOTAL", sum.total, "#fff7ed", "#fdba74", "#431407"],
        ["PENDING", sum.pending, "#fffbeb", "#fcd34d", "#b45309"],
        ["IN PROGRESS", sum.in_progress, "#eff6ff", "#93c5fd", "#1d4ed8"],
        ["COMPLETED", sum.completed, "#f0fdf4", "#86efac", "#15803d"],
        ["OVERDUE", sum.overdue, "#fef2f2", "#fca5a5", "#b91c1c"],
      ];
      const gap = 12;
      const bw = (right - left - gap * 4) / 5;
      kpis.forEach(([lbl, val, fill, brd, clr], idx) => {
        const bx = left + idx * (bw + gap);
        ctx.fillStyle = fill;
        ctx.fillRect(bx, y, bw, 66);
        ctx.strokeStyle = brd;
        ctx.lineWidth = 2;
        ctx.strokeRect(bx, y, bw, 66);
        ink(lbl, bx + bw / 2, y + 24, 16, "#79462e", true, "center");
        ink(String(val), bx + bw / 2, y + 54, 26, clr, true, "center");
      });
      y += 82;
    }

    // Table header with crisp vertical column dividers
    const hh = 46;
    ctx.fillStyle = "#ffedd5";
    ctx.fillRect(left, y, right - left, hh);
    ctx.strokeStyle = "#82786e";
    ctx.lineWidth = 1.6;
    ctx.strokeRect(left, y, right - left, hh);
    cols.slice(1, -1).forEach((xv) => {
      ctx.beginPath(); ctx.moveTo(xv, y); ctx.lineTo(xv, y + hh); ctx.stroke();
    });
    const hdrs = [
      ["Sr.", cols[0] + (cols[1] - cols[0]) / 2, "center"],
      ["Work / Customer / Details", cols[1] + 10, "left"],
      ["Status & Progress", cols[2] + 10, "left"],
      ["Assignee & Priority", cols[3] + 10, "left"],
      ["Received / Due", cols[4] + 10, "left"],
    ];
    hdrs.forEach(([txt, hx, al]) => ink(txt, hx, y + 30, 19, "#9a3412", true, al));
    y += hh;
  }

  function flushPage() {
    pageImgs.push(canvas.toDataURL("image/jpeg", 0.93));
  }

  drawHeader();
  rows.forEach((row, idx) => {
    const contact = [row.customer, row.phone].filter(Boolean).join(" · ") || "No customer";
    const col1 = [
      { t: row.title, c: "#431407", b: true },
      { t: `${contact}${row.location ? ` · ${row.location}` : ""}`, c: "#6b3a1f", b: false },
      { t: row.category + (row.reason ? ` · ${row.reason}` : ""), c: "#9a3412", b: false },
    ];
    const stClr = row.overdue || row.status === "rejected" || row.status === "cancelled"
      ? "#b91c1c"
      : row.status === "completed"
        ? "#15803d"
        : row.status === "on_hold" ? "#92400e" : "#1d4ed8";
    const col2 = [
      { t: wlLabelStatus(row.status), c: stClr, b: true },
      { t: `${row.progress}% complete`, c: "#6b3a1f", b: false },
    ];
    const col3 = [
      { t: row.assigned_to || "Unassigned", c: "#431407", b: true },
      { t: `Priority: ${row.priority[0].toUpperCase() + row.priority.slice(1)}`, c: row.priority === "high" ? "#b91c1c" : "#6b3a1f", b: row.priority === "high" },
    ];
    const col4 = [
      { t: `Rec: ${wlDate(row.received_on)}`, c: "#431407", b: false },
      { t: `Due: ${wlDate(row.due_date)}${row.overdue ? " !" : ""}`, c: row.overdue ? "#b91c1c" : "#6b3a1f", b: Boolean(row.overdue) },
    ];

    const wrappedCols = [col1, col2, col3, col4].map((items, ci) => {
      const avail = cols[ci + 2] - cols[ci + 1] - 20;
      return items.flatMap((seg) => {
        ctx.font = `${seg.b ? "700 " : ""}19px sans-serif`;
        return wrapWords(seg.t, avail).map((line) => ({ line, c: seg.c, b: seg.b }));
      });
    });

    const maxLines = Math.max(...wrappedCols.map((arr) => arr.length), 1);
    const rowH = maxLines * 26 + 20;
    if (y + rowH > bottom) {
      flushPage();
      drawHeader();
    }

    ctx.fillStyle = row.overdue || row.status === "rejected" || row.status === "cancelled"
      ? "#fef2f2"
      : row.status === "completed"
        ? "#f0fdf4"
        : row.status === "on_hold" ? "#fffbeb" : "#ffffff";
    ctx.fillRect(left, y, right - left, rowH);

    ctx.strokeStyle = "#82786e";
    ctx.lineWidth = 1.2;
    ctx.strokeRect(left, y, right - left, rowH);
    cols.slice(1, -1).forEach((xv) => {
      ctx.beginPath(); ctx.moveTo(xv, y); ctx.lineTo(xv, y + rowH); ctx.stroke();
    });

    ink(String(idx + 1), cols[0] + (cols[1] - cols[0]) / 2, y + 32, 19, "#9a3412", true, "center");
    wrappedCols.forEach((lines, ci) => {
      lines.forEach((seg, li) => ink(seg.line, cols[ci + 1] + 10, y + 30 + li * 26, 19, seg.c, seg.b));
    });
    y += rowH;
  });
  flushPage();

  const totalPages = pageImgs.length;
  pageImgs.forEach((imgData, idx) => {
    if (idx > 0) doc.addPage();
    doc.addImage(imgData, "JPEG", 0, 0, 210, 297);
    doc.setFont("helvetica", "normal");
    doc.setFontSize(8.5);
    doc.setTextColor(120, 70, 40);
    doc.text(`SpotNet Services  |  Contact: 9120909501  |  Page ${idx + 1} of ${totalPages}`, 105, 291, { align: "center" });
  });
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
    for (const [key, [label]] of Object.entries(wlPdfFields)) {
      const input = form.elements.namedItem(key);
      if (input.type === "checkbox" ? !input.checked : !input.value.trim()) continue;
      params.set(key, input.type === "checkbox" ? "true" : input.value.trim());
      summary.push(input.type === "checkbox" ? label : `${label}: ${key === "status" ? wlLabelStatus(input.value) : input.value.trim()}`);
    }
    if (params.get("date_from") && params.get("date_to") && params.get("date_from") > params.get("date_to")) {
      throw Error("Received to must be on or after Received from.");
    }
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

    await _preloadWorklistLogo();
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
