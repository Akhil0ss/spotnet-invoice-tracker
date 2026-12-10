document.getElementById("appShell").insertAdjacentHTML("beforeend", `
<!-- TAB 4: Worklist (independent field-work tracking) -->
<div id="worklistTab" class="hidden wl-shell no-print">
  <div id="wlStats" class="wl-stats" aria-label="Work summary"></div>
  <div class="wl-feedback" id="wlFeedback" role="status"></div>
  <div class="wl-filters no-print">
    <div class="wl-filter-row wl-first">
    <input aria-label="Search work" id="wlSearch" class="input wl-search" type="search" placeholder="Search…" autocomplete="off" />
    <select aria-label="Status" id="wlStatus" class="select"><option value="">Status</option><option value="received">Received</option><option value="accepted">Accepted</option><option value="in_progress">In progress</option><option value="on_hold">On hold</option><option value="completed">Completed</option><option value="rejected">Rejected</option><option value="cancelled">Cancelled</option></select>
    <select aria-label="Category" id="wlCategory" class="select"><option value="">Category</option><option>Broadband</option><option>CCTV</option><option>Website / Software</option><option>Other</option></select>
    <select aria-label="Priority" id="wlPriority" class="select"><option value="">Priority</option><option value="high">High</option><option value="normal">Normal</option><option value="low">Low</option></select>
    <select aria-label="Assignee" id="wlAssignee" class="select"><option value="">Assignee</option></select>
    </div>
    <div class="wl-filter-row wl-second">
<label class="wl-date"><span>Received from</span><input aria-label="Received from" id="wlFrom" type="date"></label>
<label class="wl-date"><span>To</span><input aria-label="Received to" id="wlTo" type="date"></label>
    <label class="wl-filter-check"><input id="wlOverdue" type="checkbox" /> Overdue</label>
    <label class="wl-filter-check"><input id="wlArchived" type="checkbox" /> Archived</label>
    </div>
  </div>
  <div class="wl-table-wrap">
    <table class="wl-table"><thead><tr><th>Work / customer</th><th>Status</th><th>Priority</th><th>Progress</th><th>Assigned</th><th>Deadline</th><th>Actions</th></tr></thead><tbody id="wlRows"><tr><td colspan="7" class="wl-empty">Loading worklist…</td></tr></tbody></table>
  </div>
  <div class="wl-pager"><span id="wlPageInfo">—</span><div class="page-btns"><button id="wlPrev" class="btn btn-sm" onclick="changeWorkPage(-1)">← Prev</button><span id="wlPageLabel">Page 1 / 1</span><button id="wlNext" class="btn btn-sm" onclick="changeWorkPage(1)">Next →</button></div></div>
</div>

<!-- Worklist create / edit modal -->
<div id="wlEditorModal" class="modal-backdrop hidden no-print" style="z-index:68;">
  <div class="modal wl-modal" role="dialog" aria-modal="true">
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
        <div class="field wl-span-2"><label for="wlDescription">Work details</label><textarea class="input" id="wlDescription" maxlength="4000" placeholder="Scope, requirements, materials…"></textarea></div>
        <div class="field wl-span-2"><label>Checklist</label><div id="wlChecklistEditor" class="wl-checklist-editor"></div><button class="btn btn-sm" type="button" style="margin-top:6px" onclick="addWorkChecklistRow()">＋ Add checklist item</button></div>
        <div class="field wl-span-2"><label for="wlReason">Reason <span id="wlReasonRequired" class="text-red"></span></label><textarea class="input" id="wlReason" maxlength="1000" placeholder="Required for On hold, Rejected and Cancelled"></textarea></div>
        <div class="field wl-span-2"><label for="wlNote">Update note</label><textarea class="input" id="wlNote" maxlength="2000" placeholder="Short update recorded in work history"></textarea></div>
      </div>
      <div id="wlEditorError" role="alert" style="font-size:12px;color:var(--red);min-height:18px"></div>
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
let wlPage = 1;
let wlPages = 1;
let wlTotal = 0;
let wlItems = [];
let wlEditing = null;
let wlFilterTimer = null;
let wlRequestSeq = 0;
let wlCreateId;
const wlToday = () => new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10);
const wlUuid = () => crypto.randomUUID();

function wlField(id) { return document.getElementById(id); }
function wlLabelStatus(value) { return WL_STATUS_LABEL[value] || value; }
function wlDate(value) {
  if (!value) return "—";
  const d = new Date(`${value}T00:00:00`);
  return Number.isNaN(d.getTime()) ? value : new Intl.DateTimeFormat("en-IN", { day: "2-digit", month: "short", year: "numeric" }).format(d);
}
function wlDateTime(value) {
  const d = new Date(value);
  return Number.isNaN(d.getTime()) ? value : new Intl.DateTimeFormat("en-IN", { day: "2-digit", month: "short", year: "numeric", hour: "numeric", minute: "2-digit" }).format(d);
}
async function wlJson(url, options = {}) {
  const res = await api(url, options);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const reason = Array.isArray(data.detail) ? data.detail.map(issue => issue.msg).join(". ") : data.detail;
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
  tbody.innerHTML = '<tr><td colspan="7" class="wl-empty"><span class="spinner"></span> Loading worklist…</td></tr>';
  try {
    const data = await wlJson(`/api/worklist?${params}`);
    if (request !== wlRequestSeq) return;
    wlItems = data.items || [];
    wlTotal = data.total || 0;
    wlPages = data.pages || 1;
    wlPage = data.page || 1;
    
    renderWorklistStats(data.stats || {});
    renderWorklistRows();
    renderWorklistPager();
    renderWorklistAssignees(data.assignees || []);
  } catch (err) {
    if (request !== wlRequestSeq) return;
    tbody.innerHTML = `<tr><td colspan="7" class="wl-empty">${escapeHtml(err.message)} <button class="btn btn-sm" onclick="loadWorklist()">Retry</button></td></tr>`;
    wlItems = []; wlTotal = 0; wlPage = wlPages = 1;
    wlField("wlStats").innerHTML = "";
    renderWorklistPager();
  }
}
function renderWorklistStats(stats) {
  stats.pending = (stats.received || 0) + (stats.accepted || 0) + (stats.on_hold || 0);
  const labels = [["total", "Total work"], ["pending", "Pending"], ["in_progress", "In progress"], ["completed", "Completed"], ["rejected", "Rejected"], ["overdue", "Overdue"]];
  wlField("wlStats").innerHTML = labels.map(([key, label]) => `<div class="wl-stat"><span>${label}</span><strong>${Number(stats[key] || 0)}</strong></div>`).join("");
}
function renderWorklistAssignees(names) {
  const filter = wlField("wlAssignee");
  const current = filter.value;
  const options = '<option value="">Assignee</option>' + names.map(name => `<option value="${escapeHtml(name)}">${escapeHtml(name)}</option>`).join("");
  
  
  filter.innerHTML = options;
  if (names.includes(current)) filter.value = current;
  const list = wlField("wlAssigneeOptions");
  list.innerHTML = names.map(name => `<option value="${escapeHtml(name)}"></option>`).join("");
}
function renderWorklistRows() {
  const body = wlField("wlRows");
  if (!wlItems.length) {
    const archived = wlField("wlArchived").checked;
    body.innerHTML = `<tr><td colspan="7" class="wl-empty">${archived ? "No archived work found." : "No work found. Add your first customer request."}</td></tr>`;
    return;
  }
  body.innerHTML = wlItems.map(item => {
    const contact = [item.customer, item.phone].filter(Boolean).join(" · ") || "No customer details";
    const dueLabel = item.overdue ? `<span class="wl-pill wl-status-rejected">${escapeHtml(wlDate(item.due_date))} · overdue</span>` : escapeHtml(wlDate(item.due_date));
    const actions = `<div class="wl-row-actions"><button class="btn btn-sm" onclick="showWorkDetail('${item.id}')">Details</button>${item.archived ? `<button class="btn btn-sm" onclick="setWorkArchived('${item.id}',false)">Restore</button>` : `<button class="btn btn-sm" onclick="openWorkEditor('${item.id}')">Edit</button><button class="btn btn-sm" title="Archive" onclick="setWorkArchived('${item.id}',true)">Archive</button>`}</div>`;
    return `<tr>
      <td><strong class="wl-work-title" title="${escapeHtml(item.title)}">${escapeHtml(item.title)}</strong><span class="wl-subline">${escapeHtml(contact)}${item.location ? ` · ${escapeHtml(item.location)}` : ""}</span><span class="wl-subline">${escapeHtml(item.category)} · received ${escapeHtml(wlDate(item.received_on))}</span></td>
      <td data-label="Status"><span class="wl-pill wl-status-${escapeHtml(item.status)}">${escapeHtml(wlLabelStatus(item.status))}</span></td>
      <td data-label="Priority"><span class="wl-pill wl-priority-${escapeHtml(item.priority)}">${escapeHtml(item.priority[0].toUpperCase()+item.priority.slice(1))}</span></td>
      <td data-label="Progress"><div class="wl-progress"><div class="wl-progress-track"><div class="wl-progress-fill" style="width:${Math.max(0,Math.min(100,item.progress))}%"></div></div><small>${item.progress}% complete</small></div></td>
      <td data-label="Assigned">${escapeHtml(item.assigned_to || "—")}</td><td data-label="Deadline">${dueLabel}</td><td>${actions}</td>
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
    const fmt = v => key === "status" ? wlLabelStatus(v || "—") : key === "progress" ? `${v}%` : key === "checklist" ? `${(v || []).length} items` : String(v || "—");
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
function addWorkChecklistRow() { wlField("wlChecklistEditor").appendChild(newWorkChecklistRow()); wlField("wlChecklistEditor").lastElementChild.querySelector('input[type="text"]').focus(); }
function setWorkForm(data = null) {
  const fields = { wlTitle: "title", wlCustomer: "customer", wlPhone: "phone", wlLocation: "location", wlDescription: "description", wlCategoryEdit: "category", wlPriorityEdit: "priority", wlStatusEdit: "status", wlAssigneeEdit: "assigned_to", wlReceived: "received_on", wlDue: "due_date", wlReason: "reason", wlRejectedBy: "rejected_by" };
  for (const [id, key] of Object.entries(fields)) wlField(id).value = data ? (data[key] || "") : ({ wlReceived: wlToday(), wlCategoryEdit: "Other", wlPriorityEdit: "normal", wlStatusEdit: "received" }[id] || "");
  wlField("wlProgressEdit").value = data ? (data.progress === 100 ? 99 : data.progress) : 0;
  wlField("wlProgressLabel").textContent = `${data ? data.progress : 0}%`;
  wlField("wlNote").value = "";
  wlField("wlEditorError").textContent = "";
  const checklist = wlField("wlChecklistEditor");
  checklist.replaceChildren();
  (data?.checklist || []).forEach(c => checklist.appendChild(newWorkChecklistRow(c.title, c.done, c.id)));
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
  wlEditing = null;
  try {
    const data = workId ? await wlJson(`/api/worklist/${workId}`) : null;
    wlEditing = data;
    if (!data) wlCreateId = wlUuid();
    setWorkForm(data);
    wlField("wlEditorModal").classList.remove("hidden");
    wlField("wlTitle").focus();
  } catch (err) { workNotice(err.message); }
}
function workFormData() {
  const status = wlField("wlStatusEdit").value;
  const progress = status === "completed" ? 100 : Number(wlField("wlProgressEdit").value);
  const checklist = [...wlField("wlChecklistEditor").querySelectorAll(".wl-check-edit")].map(row => ({
    id: row.dataset.id, title: row.querySelector('input[type="text"]').value.trim(), done: row.querySelector('input[type="checkbox"]').checked
  })).filter(row => row.title);
  return {
    title: wlField("wlTitle").value.trim(), customer: wlField("wlCustomer").value.trim(), phone: wlField("wlPhone").value.trim(),
    location: wlField("wlLocation").value.trim(), description: wlField("wlDescription").value.trim(), category: wlField("wlCategoryEdit").value,
    status, priority: wlField("wlPriorityEdit").value, progress, assigned_to: wlField("wlAssigneeEdit").value.trim(),
    received_on: wlField("wlReceived").value, due_date: wlField("wlDue").value, reason: wlField("wlReason").required ? wlField("wlReason").value.trim() : "",
    rejected_by: status === "rejected" ? wlField("wlRejectedBy").value.trim() : "", checklist, note: wlField("wlNote").value.trim()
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
  if (data.status === "completed" && data.checklist.some(c => !c.done)) errors.push("Finish the checklist before marking this work completed.");
  if (errors.length) { wlField("wlEditorError").textContent = errors[0]; return; }
  if (wlEditing) data.version = wlEditing.version; else data.request_id = wlCreateId;
  button.disabled = true;
  try {
    await wlJson(wlEditing ? `/api/worklist/${wlEditing.id}` : "/api/worklist", { method: wlEditing ? "PUT" : "POST", body: JSON.stringify(data) });
    closeModal("wlEditorModal");
    workNotice(wlEditing ? "Work updated" : "Work added");
    wlPage = 1;
    await loadWorklist();
  } catch (err) { wlField("wlEditorError").textContent = err.message; }
  finally { button.disabled = false; }
}
async function setWorkArchived(workId, archived) {
  try {
    const item = wlItems.find(row => row.id === workId);
    if (!item) return;
    await wlJson(`/api/worklist/${workId}/archive`, { method: "POST", body: JSON.stringify({ version: item.version, archived }) });
    workNotice(archived ? "Work archived" : "Work restored");
    await loadWorklist();
  } catch (err) { workNotice(err.message); if (err.message.includes("another device")) await loadWorklist(); }
}
async function showWorkDetail(workId) {
  try {
    const item = await wlJson(`/api/worklist/${workId}`);
    const checked = item.checklist.filter(c => c.done).length;
    const checklist = item.checklist.length ? item.checklist.map(c => `<label class="wl-check-view"><input type="checkbox" disabled ${c.done ? "checked" : ""}> <span>${escapeHtml(c.title)}</span></label>`).join("") : '<span class="wl-subline">No checklist added</span>';
    const history = item.history.length ? item.history.map(e => `<div class="wl-event"><strong>${escapeHtml(e.event.replaceAll("_", " ").replace(/^./, c => c.toUpperCase()))}</strong>${e.note ? `<div>${escapeHtml(e.note)}</div>` : ""}${workHistorySummary(e.changes) ? `<div class="wl-subline">${escapeHtml(workHistorySummary(e.changes))}</div>` : ""}<time>${escapeHtml(wlDateTime(e.created_at))}</time></div>`).join("") : '<span class="wl-subline">No updates yet</span>';
    const attrs = [["Category", item.category], ["Customer", item.customer || "—"], ["Phone", item.phone || "—"], ["Location", item.location || "—"], ["Assigned to", item.assigned_to || "—"], ["Received", wlDate(item.received_on)], ["Deadline", wlDate(item.due_date)], ["Priority", item.priority], ["Completed on", item.completed_at ? wlDateTime(item.completed_at) : "—"]];
    wlField("wlDetailContent").innerHTML = `<div class="wl-detail-head"><div><h3>${escapeHtml(item.title)}</h3><span class="wl-subline">Work details</span></div><div class="wl-row-actions">${item.archived ? "" : `<button class="btn btn-sm" onclick="closeModal('wlDetailModal');openWorkEditor('${item.id}')">Edit</button>`}<button class="btn btn-sm" onclick="closeModal('wlDetailModal')">Close</button></div></div><div style="display:flex;gap:7px;flex-wrap:wrap;margin-top:10px"><span class="wl-pill wl-status-${escapeHtml(item.status)}">${escapeHtml(wlLabelStatus(item.status))}</span><span class="wl-pill wl-priority-${escapeHtml(item.priority)}">${escapeHtml(item.priority[0].toUpperCase()+item.priority.slice(1))} priority</span><span class="wl-pill">${item.progress}%</span></div><div class="wl-detail-columns"><div class="wl-detail-section"><h4>Work details</h4><div class="wl-form-grid">${attrs.map(([k,v]) => `<div class="field"><label>${escapeHtml(k)}</label><div class="wl-detail-text">${escapeHtml(v)}</div></div>`).join("")}</div><h4>Description</h4><div class="wl-detail-text">${escapeHtml(item.description || "No description provided")}</div>${item.reason ? `<h4 style="margin-top:12px">Reason${item.rejected_by ? ` · ${escapeHtml(item.rejected_by)}` : ""}</h4><div class="wl-detail-text">${escapeHtml(item.reason)}</div>` : ""}<h4 style="margin-top:14px">Checklist · ${checked}/${item.checklist.length} complete</h4>${checklist}</div><div class="wl-detail-section"><h4>Progress updates</h4><div class="wl-history">${history}</div></div></div>`;
    wlField("wlDetailModal").classList.remove("hidden");
  } catch (err) { workNotice(err.message); }
}

wlField("wlStatusEdit").addEventListener("change", () => {
  const status = wlField("wlStatusEdit").value;
  wlField("wlReasonRequired").textContent = ["on_hold", "rejected", "cancelled"].includes(status) ? "(required)" : "(optional)";
  wlField("wlReason").required = ["on_hold", "rejected", "cancelled"].includes(status);
  wlField("wlRejectedBy").required = status === "rejected";
  wlField("wlRejectedBy").closest(".field").hidden = status !== "rejected";
  wlField("wlReason").closest(".field").hidden = !["on_hold", "rejected", "cancelled"].includes(status);
  wlField("wlProgressEdit").disabled = status === "completed";
  if (status === "completed") { wlField("wlProgressLabel").textContent = "100%";  }
  else wlField("wlProgressLabel").textContent = `${wlField("wlProgressEdit").value}%`;
});
wlField("wlSearch").addEventListener("input", queueWorklistFilter);
for (const id of ["wlStatus", "wlCategory", "wlPriority", "wlAssignee", "wlOverdue", "wlArchived", "wlFrom", "wlTo"]) wlField(id).addEventListener("change", () => { wlPage = 1; loadWorklist(); });
function workNotice(message) { wlField("wlFeedback").textContent = message; }

for (const id of ["wlFrom", "wlTo"]) {
  const input = wlField(id);
  const label = input.previousElementSibling;
  const caption = label.textContent;
  input.addEventListener("input", () => {
    label.textContent = input.value ? wlDate(input.value) : caption;
  });
}

// The export form takes a copy of the current filters so changing the report
// period doesn't change the work queue underneath.
const wlPdfFields = {
  q: ["Search", "wlSearch"], status: ["Status", "wlStatus"],
  category: ["Category", "wlCategory"], priority: ["Priority", "wlPriority"],
  assigned_to: ["Assigned to", "wlAssignee"], date_from: ["Received from", "wlFrom"],
  date_to: ["Received to", "wlTo"], overdue: ["Overdue only", "wlOverdue"],
  archived: ["Archived work", "wlArchived"]
};
function printWorklist() {
  let modal = wlField("wlPdfModal");
  if (!modal) {
    modal = document.createElement("div");
    modal.id = "wlPdfModal";
    modal.className = "modal-backdrop no-print";
    modal.innerHTML = '<section class="modal wl-export" role="dialog" aria-modal="true" aria-labelledby="wlPdfTitle"><button type="button" class="modal-close" aria-label="Close" onclick="closeModal(\'wlPdfModal\')">✕</button><h2 id="wlPdfTitle">Export Worklist PDF</h2><form><div class="wl-export-fields"></div><p role="status"></p><div class="modal-actions"><button type="button" class="btn" data-reset>Clear filters</button><button class="btn btn-primary">Download PDF</button></div></form></section>';
    wlField("appShell").appendChild(modal);
    modal.querySelector("form").addEventListener("submit", downloadWorklistPdf);
    modal.querySelector("[data-reset]").onclick = () => {
      for (const input of modal.querySelectorAll("[name]")) {
        if (input.type === "checkbox") input.checked = false;
        else input.value = "";
      }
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
  fields.querySelector("input").focus();
}

// Draw names and work descriptions using browser fonts for Hindi and English.
function buildWorklistPdf(rows, subtitle) {
  if (!window.jspdf?.jsPDF) throw Error("PDF is still loading. Please try again.");
  const doc = new window.jspdf.jsPDF({unit:"mm",format:"a4",compress:true});
  const canvas = document.createElement("canvas");
  canvas.width = 1240; canvas.height = 1754;
  const ctx = canvas.getContext("2d");
  const left = 60, right = 1180, bottom = 1630;
  const cols = [60, 455, 665, 925, 1180];
  let y, pages = 0;
  function ink(value, x, baseline, size=22, color="#431407", bold=false) {
    ctx.font = (bold ? "600 " : "") + size + "px sans-serif";
    ctx.fillStyle = color;
    ctx.fillText(value, x, baseline);
  }
  function wrap(value, width) {
    const lines = []; let line = "";
    for (const ch of Array.from(String(value || "—"))) {
      if (ch === "\n" || (line && ctx.measureText(line + ch).width > width)) {
        lines.push(line); line = "";
      }
      if (ch !== "\n") line += ch;
    }
    if (line) lines.push(line);
    return lines;
  }
  function begin() {
    pages++;
    ctx.fillStyle="#fff";ctx.fillRect(0,0,1240,1754);
    ctx.fillStyle="#9a3412";ctx.fillRect(0,0,1240,160);
    ink("SpotNet Services",left,58,27,"#ffedd5");ink("Worklist report",left,121,52,"#fff",true);
    ink(wlDate(wlToday()),960,108,24,"#fff");
    y=208;
    ctx.font="22px sans-serif";
    for (const line of wrap(subtitle,right-left)) { ink(line,left,y); y+=30; }
    y+=14;
    ctx.fillStyle="#fff0db";ctx.fillRect(left,y,right-left,52);
    ["Work / customer","Status / progress","Assignee / priority","Received / deadline"].forEach((h,i)=>ink(h,cols[i]+9,y+33,20,"#9a3412",true));
    y+=52;
  }
  function flush() {
    ink("SpotNet Services",left,1698,18,"#9a3412");ink("Page "+pages,1070,1698,19,"#9a3412");
    if (pages>1) doc.addPage();
    doc.addImage(canvas.toDataURL("image/jpeg",0.91),"JPEG",0,0,210,297);
  }
  begin();
  for (const row of rows) {
    ctx.font="22px sans-serif";
    const values=[[row.title,row.customer],[wlLabelStatus(row.status),row.progress+"%"],[row.assigned_to,row.priority],[wlDate(row.received_on),wlDate(row.due_date)]];
    const cells=values.map((parts,i)=>parts.flatMap(v=>wrap(v,cols[i+1]-cols[i]-22)));
    const height=Math.max(...cells.map(v=>v.length))*30+24;
    if(y+height>bottom) { flush();begin(); }
    cells.forEach((lines,i)=>lines.forEach((v,j)=>ink(v,cols[i]+9,y+32+j*30,22,j===0?"#431407":"#79462e")));
    y+=height; ctx.fillStyle="#f4d8b7";ctx.fillRect(left,y-1,right-left,1);
  }
  flush();return doc;
}

async function downloadWorklistPdf(event) {
  event.preventDefault();
  const form=event.currentTarget, button=form.querySelector(".btn-primary"), message=form.querySelector('[role="status"]');
  if(button.disabled) return;
  button.disabled=true; message.textContent="Preparing PDF…";
  try {
    const params=new URLSearchParams(), summary=[];
    for(const [key,[label]] of Object.entries(wlPdfFields)) {
      const input=form.elements.namedItem(key);
      if(input.type==="checkbox" ? !input.checked : !input.value.trim()) continue;
      params.set(key,input.type==="checkbox"?"true":input.value.trim());
      summary.push(input.type==="checkbox"?label:label+": "+(key==="status"?wlLabelStatus(input.value):input.value.trim()));
    }
    if(params.get("date_from") && params.get("date_to") && params.get("date_from")>params.get("date_to")) throw Error("Received to must be on or after Received from.");
    params.set("page_size","100");
    const rows=[];let page=1;
    while(true) {
      params.set("page",String(page));
      const result=await wlJson("/api/worklist?"+params);
      rows.push(...result.items);
      if(page>=result.pages)break;
      page++;
    }
    if(!rows.length) throw Error("No work matches these filters.");
    if(wlField("appShell").classList.contains("hidden") || wlField("wlPdfModal").classList.contains("hidden")) return;
    const pdf=buildWorklistPdf(rows,[rows.length+" work items",...summary].join("  ·  "));
    const filename="SpotNet-Worklist-"+wlToday()+".pdf";
    if(typeof window.AndroidBridge?.sharePdfAndText==="function") {
      window.AndroidBridge.sharePdfAndText(pdf.output("datauristring").split(",")[1],filename,"SpotNet Worklist","");
    } else { pdf.save(filename); }
    message.textContent="PDF ready · "+rows.length+" items";
  } catch(error) { message.textContent=error.message; }
  finally { button.disabled=false; }
}
