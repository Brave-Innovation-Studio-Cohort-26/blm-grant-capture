/* Grant pipeline tab: the hourglass design. Live API only; appears after sign-in. */
(function () {
  "use strict";
  const STAGES = ["New Suspects", "Prospects", "Qualified", "LOI and/or Application", "Final Presentation",
    "Award Notification — Close Win/Loss", "Grant Setup", "Grant Activation", "Stewardship & Reporting"];
  const GUIDE = [
    "Opportunities not yet evaluated. A grant writer confirms fit before one moves forward.",
    "Fit confirmed. Gather the timeline or cycle, amount, application due date, and decision process.",
    "All four details are verified and confirmed by a grant writer.",
    "Letter of intent or application in progress.",
    "Preparing and giving the final presentation to the funder.",
    "Record the decision. Only won grants move on; lost grants stay here for the record.",
    "Agreement, reporting plan, and internal setup for a won grant.",
    "Funds received and program work underway.",
    "Thank-yous, impact reports, and the renewal conversation."];
  const PROGRAMS = ["Brayden’s Books", "Brave Pets", "Brave Friends", "General/Other"];   // filter order: Books, Pets, Friends, General/Other
  const LABEL = { "Brayden’s Books": "Books", "Brave Pets": "Pets", "Brave Friends": "Friends", "General/Other": "General/Other" };
  const WIDTHS = [100, 88, 76, 64, 52, 40, 52, 64, 76];   // hourglass: narrows to Award Notification, widens after
  const PAGE = 10;
  const base = window.GRANT_API_BASE || "/api";
  const root = document.getElementById("pipeline");
  const S = { me: null, sum: null, tasks: [], list: { items: [], total: 0 }, stage: null, program: "", cycle: "", offset: 0, open: null };
  const money = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 });
  const compact = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", notation: "compact", minimumFractionDigits: 0, maximumFractionDigits: 1 });
  const RANK = { viewer: 0, contributor: 1, grant_writer: 2, admin: 3 };
  const ROLE_LABEL = { viewer: "Viewer (read only)", contributor: "Contributor", grant_writer: "Grant writer", admin: "Admin" };
  const can = min => !!S.me && (RANK[S.me.role] || 0) >= RANK[min];
  const esc = v => String(v == null ? "" : v).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const num = v => Number(v || 0);
  const usd = v => (num(v) >= 1e6 ? compact : money).format(num(v));
  const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
  const today = () => new Intl.DateTimeFormat("en-CA", { timeZone: "America/New_York" }).format(new Date());
  const stageParts = i => STAGES[i].split(" — ");

  function call(path, method, body) {
    return fetch(base + path, { method: method || "GET", credentials: "include",
      headers: body ? { "Content-Type": "application/json" } : {}, body: body ? JSON.stringify(body) : undefined })
      .then(r => {
        if (r.status === 204) return null;
        return r.json().catch(() => ({})).then(data => {
          if (!r.ok) { const d = data.detail; throw { status: r.status, message: (d && d.message) || (typeof d === "string" ? d : "Something went wrong. Try again.") }; }
          return data;
        });
      });
  }
  const show = on => { root.hidden = !on; };
  const body = () => root.querySelector("#pl-body");
  const head = (extra) => `<div class="gp-head"><div><h2 class="gp-title" id="pipeline-title">Grant pipeline</h2><p class="gp-sub">A clear view of every opportunity. A thoughtful path to lasting impact.</p></div>${extra || ""}</div>`;
  function showSignInPrompt() {
    show(true);
    body().innerHTML = head() + '<div class="pl-note" style="display:flex;flex-wrap:wrap;gap:12px;align-items:center"><span>Sign in with your organization account to see the hourglass: every grant from New Suspects to Stewardship.</span><a class="btn btn-primary" href="#opportunities-section">Go to sign in</a></div>';
  }
  const filterQs = () => [S.program && "program=" + encodeURIComponent(S.program), S.cycle && "cycle=" + S.cycle].filter(Boolean).join("&");
  function load() {
    const f = filterQs();
    const jobs = [call("/pipeline/me"), call("/pipeline/summary" + (f ? "?" + f : "")), call("/pipeline/tasks?limit=200")];
    if (S.stage !== null) jobs.push(call(`/pipeline/grants?limit=${PAGE}&offset=${S.offset}&stage=${S.stage}${f ? "&" + f : ""}`));
    return Promise.all(jobs).then(r => { S.me = r[0]; S.sum = r[1]; S.tasks = r[2].items; S.list = r[3] || { items: [], total: 0 }; show(true); draw(); })
      .catch(e => {
        if (e.status === 401) showSignInPrompt();
        else {
          const message = e.message || "The pipeline could not load.";
          show(true);
          body().innerHTML = head() + `<p class="pl-err">${esc(message)}</p>`;
        }
      });
  }

  /* ---------- sections ---------- */
  const metric = (label, value, sub) => `<div class="gp-metric"><span>${label}</span><strong>${value}</strong><small>${sub}</small></div>`;
  function lifecycle(sm, guideId) {
    const rows = sm.stages.map((st, i) => {
      const w = WIDTHS[i], next = WIDTHS[Math.min(i + 1, 8)], [name, sub] = stageParts(i);
      const row = `<li><button type="button" class="gp-stage" data-stage="${i}" aria-pressed="${S.stage === i}" aria-label="${esc(STAGES[i])}: ${usd(st.amount)}, ${plural(st.count, "grant")}">` +
        `<span class="gp-num">${String(i + 1).padStart(2, "0")}</span>` +
        `<span class="gp-band" aria-hidden="true" style="--c:var(--pl-s${i});--a:${(100 - w) / 2}%;--b:${(100 - next) / 2}%"></span>` +
        `<span class="gp-name">${esc(name)}${sub ? `<small>${esc(sub)}</small>` : ""}</span><span class="gp-amt">${usd(st.amount)}</span><span class="gp-cnt">${plural(st.count, "grant")}</span></button></li>`;
      return (i === 6 ? '<li class="gp-group">Awarded grants</li>' : "") + row;
    }).join("");
    return `<section class="gp-card" aria-labelledby="gp-life-title"><div class="gp-cardhead"><div><h3 id="gp-life-title">The grant lifecycle</h3><p>From the first possibility to continued partnership.</p></div>` +
      `<div class="gp-chips"><span class="pl-chip">9 stages</span><span>Select a stage to explore its grants</span></div></div><ol class="gp-life">${rows}</ol>` +
      `<div class="gp-foot"><span>Stage colors match the key · shape shows the lifecycle</span><button class="btn" type="button" id="${guideId || "pl-guide"}">Stage guide</button></div></section>`;
  }
  function stagePanel() {
    if (S.stage === null) return "";
    const pages = Math.max(1, Math.ceil(S.list.total / PAGE)), page = Math.floor(S.offset / PAGE) + 1;
    const rows = S.list.items.map(g => `<tr tabindex="0" data-open="${g.opportunity_id}" aria-label="Open ${esc(g.title)}"><td><strong>${esc(g.title)}</strong><br><small>${esc(g.funder || "Funder not listed")}</small></td><td><span class="pl-chip">${esc(LABEL[g.program] || g.program)}</span></td><td>${g.award_amount != null ? usd(g.award_amount) : "—"}</td><td>${esc(g.deadline || "—")}</td></tr>`).join("");
    return `<section class="gp-card" aria-label="Grants in ${esc(STAGES[S.stage])}"><div class="gp-cardhead"><div><h3>${esc(stageParts(S.stage)[0])}</h3><p>${plural(S.list.total, "grant")} in this stage</p></div><button class="btn" type="button" id="pl-clearstage">Clear selection</button></div>` +
      (rows ? `<div class="pl-scroll"><table class="pl-table"><thead><tr><th>Opportunity</th><th>Program</th><th>Amount</th><th>Deadline</th></tr></thead><tbody>${rows}</tbody></table></div>` +
        `<div class="pl-pages"><button class="btn" type="button" data-page="-1"${page <= 1 ? " disabled" : ""}>Previous</button>Page ${page} of ${pages}<button class="btn" type="button" data-page="1"${page >= pages ? " disabled" : ""}>Next</button></div>`
        : '<p class="gp-empty">No grants in this stage for this view.</p>') + "</section>";
  }
  const taskLi = (t, del) => `<li><input type="checkbox" data-done="${t.id}" aria-label="Complete ${esc(t.title)}"><button type="button" class="pl-link" data-edittask="${t.id}" data-title="${esc(t.title)}" data-due="${esc(t.due)}">${esc(t.title)}</button>` +
    (t.opportunity_title ? `<span class="pl-chip">${esc(t.opportunity_title)}</span>` : "") + `<span class="due${t.due < today() ? " pl-late" : ""}">${esc(t.due)}</span>` +
    (del ? `<button class="icon-btn" type="button" data-deltask="${t.id}" aria-label="Delete task">×</button>` : "") + "</li>";
  function trio(sm) {
    const tasks = S.tasks.slice(0, 5).map(t => taskLi(t, false)).join("");
    const mixTotal = sm.programs.reduce((a, p) => a + num(p.amount), 0);
    const byAmount = sm.programs.filter(p => num(p.amount) > 0).sort((a, b) => num(b.amount) - num(a.amount));
    const mix = byAmount.map(p => { const pc = Math.round(num(p.amount) / mixTotal * 100); return `<button type="button" class="gp-mixrow" data-program="${esc(p.program)}" aria-pressed="${S.program === p.program}"><span><strong>${esc(LABEL[p.program] || p.program)}</strong><em>${usd(p.amount)} · ${pc}%</em></span><span class="gp-bar"><i style="width:${pc}%"></i></span></button>`; }).join("");
    const due = (sm.upcoming || []).map(u => `<li><button type="button" class="gp-due" data-open="${u.opportunity_id}"><span>${esc(u.title)}</span><b>${esc(u.deadline)}</b><small>${esc(u.funder || "Funder not listed")} · ${esc(stageParts(u.stage)[0])}</small></button></li>`).join("");
    return `<div class="gp-trio">` +
      `<section class="gp-card"><div class="gp-cardhead"><div><h3>Your next steps</h3><p>A little progress, every day.</p></div>${can("contributor") ? '<button class="btn" type="button" id="pl-addtask">Add task</button>' : ""}</div>` +
      (tasks ? `<ul class="pl-tasks">${tasks}</ul>` : '<div class="gp-empty"><strong>You’re all caught up.</strong>Add a task to plan what comes next.</div>') +
      `<div class="gp-foot"><span>${plural(sm.tasks_open, "open task")} · by due date</span><button class="pl-link" type="button" id="pl-viewall">View all</button></div></section>` +
      `<section class="gp-card"><div class="gp-cardhead"><div><h3>Open pipeline by program</h3><p>Where the next possibilities are growing.</p></div></div>` +
      (mix ? `<div class="gp-mix">${mix}</div>` : '<div class="gp-empty"><strong>No open funding in this view.</strong>Change your filters to see the program mix.</div>') +
      `<p class="gp-note">Share of open funding · select a program to filter</p></section>` +
      `<section class="gp-card"><div class="gp-cardhead"><div><h3>On the horizon</h3><p>Upcoming deadlines for qualified opportunities.</p></div><a class="gp-link" href="#opportunities-section">All opportunities</a></div>` +
      (due ? `<ul class="pl-tasks">${due}</ul>` : '<p class="gp-empty">No upcoming deadlines in this view.</p>') + `</section></div>`;
  }
  function draw() {
    const sm = S.sum, writer = can("contributor");
    const opts = (list, cur, fmt) => list.map(v => `<option value="${esc(v)}"${cur === v ? " selected" : ""}>${esc(fmt ? fmt(v) : v)}</option>`).join("");
    const actions = `<div class="gp-actions"><span class="gp-role">${esc(ROLE_LABEL[S.me.role] || S.me.role)}</span><button class="btn" type="button" id="pl-export">Export</button>${writer ? '<button class="btn btn-primary" type="button" id="pl-add">Add grant</button>' : ""}</div>`;
    body().innerHTML = head(actions) +
      `<div class="gp-metrics">` +
        metric("Open pipeline", usd(sm.open_total), `${plural(sm.open_count, "grant")} across the pipeline`) +
        metric("Active awards", usd(sm.active_awards), `${plural(sm.active_count, "grant")} making an impact`) +
        metric("Applications in progress", String(sm.applications_in_progress), `${usd(sm.applications_amount)} in potential funding`) +
        metric("Tasks due soon", String(sm.tasks_due_soon), `${sm.tasks_due_today} due today · ${plural(sm.tasks_open, "open task")}`) + `</div>` +
      `<div class="gp-landscape"><h3>Your grant landscape <em>· ${plural(sm.total_grants, "grant")}</em></h3><div class="gp-filters">` +
        `<select id="pl-prog" aria-label="Program"><option value="">All programs</option>${opts(PROGRAMS, S.program, p => LABEL[p])}</select>` +
        `<select id="pl-cycle" aria-label="Cycle"><option value="">All cycles</option>${opts(sm.cycles || [], S.cycle)}</select></div></div>` +
      lifecycle(sm) + stagePanel() + trio(sm);
    if (!writer) root.querySelectorAll("[data-done],[data-deltask],[data-edittask]").forEach(n => { n.disabled = true; });
  }

  /* ---------- dialogs ---------- */
  function dialog(html) { const d = document.getElementById("pl-dialog"); d.innerHTML = html; if (!d.open) d.showModal(); return d; }
  const closeDialog = () => { const d = document.getElementById("pl-dialog"); if (d.open) d.close(); };
  const showErr = msg => { const e = document.getElementById("pl-err"); if (e) { e.hidden = false; e.textContent = msg; } };
  const field = (label, name, val, type, extra) => `<label>${label}<input name="${name}" type="${type || "text"}" value="${esc(val == null ? "" : val)}" ${extra || ""}></label>`;
  const errBox = '<p id="pl-err" class="pl-err" role="alert" hidden></p>';
  const closeRow = '<div class="pl-actions"><button class="btn" type="button" data-close>Close</button></div>';
  function stageGuide() {
    dialog('<h3>Stage guide</h3><p class="pl-note">People confirm fit and qualification. Nothing moves forward on its own.</p><ol class="pl-guide">' +
      STAGES.map((s, i) => `<li><b>${String(i + 1).padStart(2, "0")} · ${esc(s)}</b><span>${esc(GUIDE[i])}</span></li>`).join("") + "</ol>" + closeRow);
  }
  function allTasks() {
    dialog(`<h3>All open tasks</h3><ul class="pl-tasks" id="pl-alltasks">${S.tasks.map(t => taskLi(t, true)).join("") || '<li class="gp-empty">You’re all caught up.</li>'}</ul>` + closeRow);
    if (!can("contributor")) document.getElementById("pl-dialog").querySelectorAll("[data-done],[data-deltask],[data-edittask]").forEach(n => { n.disabled = true; });
  }
  function addDialog() {
    dialog(`<h3>Add grant</h3><p class="pl-note">New grants start in New Suspects until a grant writer confirms fit.</p>${errBox}<form class="pl-form" data-act="new">` +
      field("Grant title", "title", "", "text", "required maxlength=200") + field("Funder", "funder", "", "text", "maxlength=200") +
      `<label>Program<select name="program">${PROGRAMS.map(p => `<option value="${esc(p)}">${esc(LABEL[p])}</option>`).join("")}</select></label>` +
      field("Cycle (year)", "cycle", "", "text", 'pattern="[0-9]{4}" maxlength="4"') + field("Deadline", "deadline", "", "date") + field("Amount (USD)", "award_amount", "", "number", 'min="0" step="1"') +
      '<div class="pl-actions"><button class="btn" type="button" data-close>Cancel</button><button class="btn btn-primary" type="submit">Add to New Suspects</button></div></form>');
  }
  function taskDialog() {
    call("/pipeline/grants?limit=100").then(r => {
      dialog(`<h3>Add task</h3>${errBox}<form class="pl-form" data-act="newtask">` + field("Task", "title", "", "text", "required maxlength=200") + field("Due date", "due", "", "date", "required") +
        `<label>Linked grant (optional)<select name="opportunity_id"><option value="">No linked grant</option>${r.items.map(g => `<option value="${g.opportunity_id}">${esc(g.title)}</option>`).join("")}</select></label>` +
        '<div class="pl-actions"><button class="btn" type="button" data-close>Cancel</button><button class="btn btn-primary" type="submit">Add task</button></div></form>');
    }).catch(e => alert(e.message));
  }
  function editTask(b) {
    dialog(`<h3>Edit task</h3>${errBox}<form class="pl-form" data-act="edittask" data-id="${esc(b.dataset.edittask)}">` + field("Task", "title", b.dataset.title, "text", "required maxlength=200") + field("Due date", "due", b.dataset.due, "date", "required") +
      '<div class="pl-actions"><button class="btn" type="button" data-close>Cancel</button><button class="btn btn-primary" type="submit">Save</button></div></form>');
  }
  function openGrant(id) {
    call("/pipeline/opportunities/" + Number(id)).then(g => {
      S.open = g;
      const next = STAGES[g.stage + 1], writer = can("grant_writer");
      let act;
      if (g.outcome === "lost") act = '<p class="pl-note">This grant was not awarded and stays here for the record.</p>';
      else if (g.stage === 0) act = writer ? '<form class="pl-form" data-act="fit"><label class="check"><input type="checkbox" name="confirm_fit" required> I evaluated this opportunity and confirm it is a fit.</label><div class="pl-actions"><button class="btn btn-primary" type="submit">Move to Prospects</button></div></form>' : '<p class="pl-note">A grant writer must confirm fit before this moves to Prospects.</p>';
      else if (g.stage === 1) act = writer ? '<form class="pl-form" data-act="qualify">' + field("Timeline or cycle", "timeline", g.timeline, "text", "required maxlength=500") + field("Grant amount (USD)", "award_amount", g.award_amount, "number", 'required min="0" step="1"') + field("Application due date", "deadline", g.deadline, "date", "required") + field("Decision process", "decision_process", g.decision_process, "text", "required maxlength=2000") + '<label class="check"><input type="checkbox" name="confirmed" required> I verified these details.</label><div class="pl-actions"><button class="btn btn-primary" type="submit">Move to Qualified</button></div></form>' : '<p class="pl-note">A grant writer must qualify this opportunity.</p>';
      else if (g.stage === 5 && g.outcome === "pending") act = writer ? '<form class="pl-form" data-act="award"><label>Award decision<select name="outcome"><option value="won">Won</option><option value="lost">Lost</option></select></label><div class="pl-actions"><button class="btn btn-primary" type="submit">Record decision</button></div></form>' : '<p class="pl-note">A grant writer records the award decision.</p>';
      else if (g.stage < 8) act = !can("contributor") ? '<p class="pl-note">Your role is read-only. A contributor or grant writer can move this grant forward.</p>' : `<form class="pl-form" data-act="move"><div class="pl-actions"><button class="btn btn-primary" type="submit">Move to ${esc(next)}</button></div></form>`;
      else act = '<p class="pl-note">Stewardship &amp; Reporting is the final stage.</p>';
      dialog(`<h3>${esc(g.title)}</h3><dl class="pl-dl"><dt>Funder</dt><dd>${esc(g.funder || "—")}</dd><dt>Stage</dt><dd>${esc(STAGES[g.stage])}</dd><dt>Amount</dt><dd>${g.award_amount != null ? usd(g.award_amount) : "—"}</dd><dt>Deadline</dt><dd>${esc(g.deadline || "—")}</dd><dt>Program</dt><dd>${esc(LABEL[g.program] || g.program)}</dd></dl>${errBox}${act}` +
        `<details style="margin-top:14px"><summary>Edit details</summary><form class="pl-form" data-act="details" style="margin-top:10px"><label>Program<select name="program">${PROGRAMS.map(p => `<option value="${esc(p)}"${g.program === p ? " selected" : ""}>${esc(LABEL[p])}</option>`).join("")}</select></label>` + field("Cycle (year)", "cycle", g.cycle, "text", 'pattern="[0-9]{4}" maxlength="4"') + `<label>Notes<textarea name="notes" rows="3" maxlength="3000">${esc(g.notes || "")}</textarea></label><div class="pl-actions"><button class="btn" type="submit">Save details</button></div></form></details>` +
        '<h4 style="margin:16px 0 6px">Tasks for this grant</h4><ul class="pl-tasks" id="pl-gtasks"></ul><form class="pl-form" data-act="gtask" style="grid-template-columns:1fr auto auto"><input name="title" placeholder="New task" required maxlength="200" aria-label="Task title"><input name="due" type="date" required aria-label="Due date"><button class="btn" type="submit">Add</button></form>' +
        '<h4 style="margin:16px 0 6px">History</h4><ul class="pl-hist" id="pl-hist"></ul>' + closeRow);
      if (!can("contributor")) document.getElementById("pl-dialog").querySelectorAll("details, form[data-act=gtask]").forEach(n => n.remove());
      fillGrant(g.opportunity_id);
    }).catch(e => alert(e.message || "That grant could not be opened."));
  }
  function fillGrant(id) {
    Promise.all([call("/pipeline/tasks?include_done=true&opportunity_id=" + id), call(`/pipeline/opportunities/${id}/events`)]).then(r => {
      const t = document.getElementById("pl-gtasks"), h = document.getElementById("pl-hist"); if (!t || !h) return;
      t.innerHTML = r[0].items.map(x => `<li><input type="checkbox" data-done="${x.id}"${x.done ? " checked disabled" : ""} aria-label="Complete ${esc(x.title)}"><span>${esc(x.title)}</span><span class="due">${esc(x.due)}</span></li>`).join("") || '<li class="pl-empty">No tasks yet.</li>';
      h.innerHTML = r[1].items.map(e => "<li>" + (e.from_stage == null ? "Added to " + esc(STAGES[e.to_stage]) : esc(STAGES[e.from_stage]) + " → " + esc(STAGES[e.to_stage])) + (e.to_stage === 5 && e.outcome !== "pending" ? ` (${esc(e.outcome)})` : "") + ` · ${esc(e.actor_email || "someone")} · ${esc(String(e.at).slice(0, 10))}</li>`).join("") || '<li class="pl-empty">No history yet.</li>';
    }).catch(() => {});
  }
  function exportCsv() {
    fetch(base + "/pipeline/export.csv", { credentials: "include" }).then(r => { if (!r.ok) throw new Error("Export failed"); return r.text(); })
      .then(txt => { const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([txt], { type: "text/csv" })); a.download = "grant-pipeline.csv"; document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 1000); })
      .catch(() => alert("The export could not be created."));
  }
  function formData(f) { const o = {}; new FormData(f).forEach((v, k) => { if (v !== "") o[k] = v; }); f.querySelectorAll("input[type=checkbox]").forEach(c => { o[c.name] = c.checked; }); return o; }
  function submit(f) {
    const act = f.dataset.act, d = formData(f), g = S.open, P = "/pipeline/opportunities/";
    if (d.award_amount !== undefined) d.award_amount = String(d.award_amount);
    let p;
    if (act === "new") p = call("/pipeline/opportunities", "POST", d);
    else if (act === "newtask") p = call("/pipeline/tasks", "POST", { title: d.title, due: d.due, opportunity_id: d.opportunity_id ? Number(d.opportunity_id) : null });
    else if (act === "fit") p = call(P + g.opportunity_id + "/transition", "POST", { to_stage: 1, version: g.version, confirm_fit: d.confirm_fit === true });
    else if (act === "qualify") p = call(P + g.opportunity_id + "/transition", "POST", Object.assign({ to_stage: 2, version: g.version }, d));
    else if (act === "move") p = call(P + g.opportunity_id + "/transition", "POST", { to_stage: g.stage + 1, version: g.version });
    else if (act === "award") p = call(P + g.opportunity_id + "/award", "POST", { outcome: d.outcome, version: g.version });
    else if (act === "gtask") p = call("/pipeline/tasks", "POST", { title: d.title, due: d.due, opportunity_id: g.opportunity_id });
    else if (act === "edittask") p = call("/pipeline/tasks/" + f.dataset.id + "/update", "POST", { title: d.title, due: d.due });
    else p = call(P + g.opportunity_id + "/details", "POST", { version: g.version, cycle: d.cycle || "", notes: d.notes || "", program: d.program });
    return p.then(() => { closeDialog(); return load(); }).catch(e => { showErr(e.message || "Could not save."); if (e.status === 409) load(); });
  }

  /* ---------- wiring ---------- */
  function mount() {
    root.innerHTML = '<div id="pl-body"></div><dialog class="pl-dialog" id="pl-dialog" aria-label="Grant pipeline details"></dialog>';
    const handleClick = e => {
      const t = e.target.closest("[data-stage],[data-open],[data-page],[data-close],[data-deltask],[data-edittask],[data-program],#pl-add,#pl-addtask,#pl-viewall,#pl-guide,#pl-export,#pl-clearstage");
      if (!t) return;
      if (t.dataset.stage !== undefined) { const s = Number(t.dataset.stage); S.stage = S.stage === s ? null : s; S.offset = 0; load(); }
      else if (t.dataset.open) openGrant(t.dataset.open);
      else if (t.dataset.page) { S.offset = Math.max(0, S.offset + Number(t.dataset.page) * PAGE); load(); }
      else if (t.hasAttribute("data-close")) closeDialog();
      else if (t.dataset.deltask) call("/pipeline/tasks/" + t.dataset.deltask + "/delete", "POST").then(load).then(() => { if (document.getElementById("pl-alltasks")) allTasks(); });
      else if (t.dataset.edittask) editTask(t);
      else if (t.dataset.program) { S.program = S.program === t.dataset.program ? "" : t.dataset.program; S.offset = 0; load(); }
      else if (t.id === "pl-add") addDialog();
      else if (t.id === "pl-addtask") taskDialog();
      else if (t.id === "pl-viewall") allTasks();
      else if (t.id === "pl-guide") stageGuide();
      else if (t.id === "pl-export") exportCsv();
      else if (t.id === "pl-clearstage") { S.stage = null; S.offset = 0; load(); }
    };
    const handleKeydown = e => { if (e.key !== "Enter" && e.key !== " ") return; const t = e.target.closest("tr[data-open]"); if (t) { e.preventDefault(); t.click(); } };
    const handleChange = e => {
      const el = e.target;
      if (el.id === "pl-prog") { S.program = el.value; S.offset = 0; load(); }
      else if (el.id === "pl-cycle") { S.cycle = el.value; S.offset = 0; load(); }
      else if (el.dataset.done) call("/pipeline/tasks/" + el.dataset.done + "/update", "POST", { done: true }).then(load).then(() => { if (document.getElementById("pl-alltasks")) allTasks(); });
    };
    root.addEventListener("click", handleClick);
    root.addEventListener("keydown", handleKeydown);
    root.addEventListener("change", handleChange);
    root.addEventListener("submit", e => { e.preventDefault(); if (e.target.dataset.act) submit(e.target); });
  }
  function init() {
    if (!root) return;
    mount();
    const pipelineLink = document.querySelector('.nav-item[href="#pipeline"]');
    if (pipelineLink) pipelineLink.addEventListener("click", () => { if (root.hidden) showSignInPrompt(); });
    const out = document.getElementById("api-signout");
    const check = () => {
      if (out && !out.hidden) load();
      else {
        show(false);
        S.me = null; S.sum = null; S.tasks = [];
      }
    };
    if (out) new MutationObserver(check).observe(out, { attributes: true, attributeFilter: ["hidden"] });
    check();
  }
  window.openPipelineActions = openGrant;
  init();
})();
