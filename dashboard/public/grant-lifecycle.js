(function () {
  "use strict";

  var $ = function (selector) { return document.querySelector(selector); };
  var base = window.GRANT_API_BASE || "/api";
  var DRAFTS = [
    ["not_started", "Not started"], ["drafting", "Drafting"], ["internal_review", "Internal review"],
    ["ready_to_submit", "Ready to submit"], ["blocked", "Blocked"],
    ["withdrawn", "Withdrawn"]
  ];
  var state = { profileId: null, profile: null, role: "viewer", cycle: null, start: null, end: null };
  var currency = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
  var esc = function (value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, function (character) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[character];
    });
  };
  var money = function (value) { return value == null ? "—" : currency.format(Number(value)); };
  var label = function (value) {
    return String(value || "pending").replaceAll("_", " ").replace(/\b\w/g, function (letter) {
      return letter.toUpperCase();
    });
  };

  async function request(path, options) {
    var response = await fetch(base + path, Object.assign({
      credentials: "include",
      headers: { Accept: "application/json" }
    }, options || {}));
    var data = await response.json().catch(function () { return {}; });
    if (!response.ok) {
      var detail = data.detail;
      throw new Error(typeof detail === "string" ? detail : (detail && detail.message) || ("Request failed (HTTP " + response.status + ")."));
    }
    return data;
  }

  function reportQuery() {
    var params = new URLSearchParams();
    if (state.cycle) params.set("cycle", state.cycle);
    if (state.start) params.set("start_date", state.start);
    if (state.end) params.set("end_date", state.end);
    return params.toString();
  }

  function renderApplications(items) {
    var rows = $("#applications-rows");
    var status = $("#applications-state");
    if (!items.length) {
      rows.replaceChildren();
      status.textContent = "No applications yet. Open a grant profile to start an application cycle.";
      return;
    }
    status.textContent = "";
    rows.innerHTML = items.map(function (item) {
      return '<tr data-profile="' + item.opportunity_id + '" tabindex="0">'
        + '<td><strong>' + esc(item.title) + '</strong><span class="sub">' + esc(item.funder || "Funder not provided") + "</span></td>"
        + "<td>" + item.application_cycle + "</td><td>" + esc(label(item.draft_status)) + "</td>"
        + "<td>" + esc(label(item.outcome)) + "</td><td>" + money(item.awarded_amount) + "</td>"
        + "<td>" + money(item.received_total) + "</td></tr>";
    }).join("");
  }

  async function loadApplications() {
    var status = $("#applications-state");
    try {
      var payload = await request("/applications");
      renderApplications(payload.items || []);
    } catch (error) {
      status.textContent = error.message;
    }
  }

  function metric(title, amount) {
    return '<div class="report-metric"><span>' + esc(title) + '</span><strong>' + esc(amount) + "</strong></div>";
  }

  function renderReport(report) {
    var summary = report.summary;
    var results = $("#report-results");
    results.hidden = false;
    results.innerHTML = '<div class="report-metrics">'
      + metric("Applications", summary.application_count)
      + metric("Submitted", summary.submitted_count)
      + metric("Denied", summary.denied_count)
      + metric("Approved / awarded", summary.approved_count)
      + metric("Awarded", money(summary.awarded_total))
      + metric("Received", money(summary.received_total))
      + metric("Outstanding", money(summary.outstanding_total))
      + metric("Potential requested (pending)", money(summary.potential_requested_total))
      + '</div><div class="report-breakdown"><h3 class="ts-title">Year-over-year by application cycle</h3>'
      + '<div class="table-scroll"><table class="lifecycle-table"><thead><tr><th>Cycle</th><th>Applications</th><th>Denied</th><th>Approved</th><th>Awarded</th><th>Received</th><th>Outstanding</th><th>Pending request</th></tr></thead><tbody>'
      + (summary.by_cycle || []).map(function (row) {
        return "<tr><td>" + esc(row.value) + "</td><td>" + row.applications + "</td><td>" + row.denied
          + "</td><td>" + row.approved + "</td><td>" + money(row.awarded) + "</td><td>"
          + money(row.received) + "</td><td>" + money(row.outstanding) + "</td><td>"
          + money(row.requested_pending) + "</td></tr>";
      }).join("") + "</tbody></table></div></div>"
      + breakdown("By program", summary.by_program)
      + breakdown("By draft status", summary.by_draft_status)
      + breakdown("By outcome", summary.by_outcome);
  }

  function breakdown(title, groups) {
    return '<div class="report-breakdown"><h3 class="ts-title">' + esc(title) + '</h3><div class="table-scroll"><table class="lifecycle-table"><thead><tr><th>Category</th><th>Applications</th><th>Denied</th><th>Approved</th><th>Awarded</th><th>Received</th><th>Outstanding</th><th>Pending request</th></tr></thead><tbody>'
      + (groups || []).map(function (row) {
        return "<tr><td>" + esc(label(row.value)) + "</td><td>" + row.applications + "</td><td>" + row.denied
          + "</td><td>" + row.approved + "</td><td>" + money(row.awarded) + "</td><td>"
          + money(row.received) + "</td><td>" + money(row.outstanding) + "</td><td>"
          + money(row.requested_pending) + "</td></tr>";
      }).join("") + '</tbody></table></div></div>';
  }

  async function loadReport() {
    var status = $("#report-state");
    status.textContent = "Loading report…";
    try {
      var query = reportQuery();
      var report = await request("/reports/portfolio" + (query ? "?" + query : ""));
      status.textContent = report.items.length ? "" : "No application records match these filters.";
      renderReport(report);
    } catch (error) {
      status.textContent = error.message;
      $("#report-results").hidden = true;
    }
  }

  function downloadReport() {
    var query = reportQuery();
    fetch(base + "/reports/portfolio.csv" + (query ? "?" + query : ""), {
      credentials: "include", headers: { Accept: "text/csv" }
    }).then(function (response) {
      if (!response.ok) throw new Error("Report export failed (HTTP " + response.status + ").");
      return response.blob();
    }).then(function (blob) {
      var link = document.createElement("a");
      link.href = URL.createObjectURL(blob);
      link.download = "grant-portfolio-report.csv";
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.setTimeout(function () { URL.revokeObjectURL(link.href); }, 1000);
    }).catch(function (error) {
      $("#report-state").textContent = error.message;
    });
  }

  function renderApplication(application) {
    var controls = state.role === "contributor" || state.role === "grant_writer" || state.role === "admin";
    var decisions = state.role === "grant_writer" || state.role === "admin";
    var options = DRAFTS.map(function (status) {
      return '<option value="' + status[0] + '"' + (application.draft_status === status[0] ? " selected" : "") + '>' + status[1] + "</option>";
    }).join("");
    var receipts = (application.receipts || []).map(function (receipt) {
      return "<tr><td>" + esc(receipt.received_on) + "</td><td>" + money(receipt.amount) + "</td><td>" + esc(receipt.note || "—") + "</td></tr>";
    }).join("") || '<tr><td colspan="3">No payments received yet.</td></tr>';
    var history = (application.history || []).map(function (event) {
      return "<li>" + esc(label(event.field)) + ": " + esc(label(event.from_value || "Created"))
        + " → " + esc(label(event.to_value)) + " · " + esc(event.actor_email || "team member")
        + " · " + esc(String(event.at || "").slice(0, 10)) + "</li>";
    }).join("") || "<li>No status changes recorded.</li>";
    return '<article class="card card-pad lifecycle-profile-section"><h3 class="ts-title">Application cycle ' + application.application_cycle + "</h3>"
      + '<p class="ts-small">Draft status: <strong>' + esc(label(application.draft_status)) + "</strong> · Outcome: <strong>" + esc(label(application.outcome)) + "</strong></p>"
      + "<dl class=\"pl-dl\"><dt>Submitted</dt><dd>" + esc(application.submitted_at || "—") + "</dd><dt>Decision</dt><dd>" + esc(application.decision_at || "—")
      + "</dd><dt>Requested</dt><dd>" + money(application.requested_amount) + "</dd><dt>Awarded</dt><dd>" + money(application.awarded_amount)
      + "</dd><dt>Received</dt><dd>" + money(application.received_total) + "</dd><dt>Outstanding</dt><dd>" + money(application.outstanding_amount) + "</dd></dl>"
      + (controls ? '<form class="lifecycle-form" data-action="draft" data-id="' + application.id + '"><label>Draft status<select name="draft_status">' + options
        + '</select></label><button class="btn btn-outline" type="submit">Save status</button></form>' : "")
      + (decisions && application.submitted_at && application.outcome === "pending"
        ? '<form class="lifecycle-form" data-action="decision" data-id="' + application.id + '"><label>Decision<select name="outcome"><option value="approved">Approved / awarded</option><option value="denied">Denied</option></select></label><label>Award amount<input name="awarded_amount" type="number" min="0" step="0.01"></label><button class="btn btn-outline" type="submit">Record decision</button></form>' : "")
      + '<div class="table-scroll"><table class="lifecycle-table"><thead><tr><th>Received on</th><th>Installment</th><th>Note</th></tr></thead><tbody>' + receipts + "</tbody></table></div>"
      + (decisions && application.outcome === "approved" && Number(application.outstanding_amount) > 0
        ? '<form class="lifecycle-form" data-action="receipt" data-id="' + application.id + '"><label>Payment amount<input name="amount" type="number" min="0.01" step="0.01" max="' + esc(application.outstanding_amount) + '" required></label><label>Received on<input name="received_on" type="date" required></label><label>Note<input name="note" maxlength="1000"></label><button class="btn btn-primary" type="submit">Record payment</button></form>' : "")
      + '<button class="btn btn-primary" type="button" data-workspace="' + application.id + '">Open application workspace</button>'
      + '<details><summary>Status history</summary><ul class="lifecycle-history">' + history + "</ul></details></article>";
  }

  function applicationLink(profile) {
    if (/^https:\/\//.test(profile.application_url || "")) {
      return '<a href="' + esc(profile.application_url) + '" target="_blank" rel="noopener noreferrer">'
        + (profile.application_url_kind === "application_form" ? "Application page" : "Funder’s grant page") + " ↗</a> (found automatically)";
    }
    return profile.application_url_status === "not_found" ? "No reliable link found. Add one in the application." : "Not searched yet";
  }

  function renderProfile(profile, applications) {
    var dialog = $("#opportunity-detail-dialog");
    var canCreate = ["contributor", "grant_writer", "admin"].includes(state.role);
    var appMarkup = applications.map(renderApplication).join("");
    var appYears = applications.map(function (application) { return application.application_cycle; });
    var nextYear = Math.max(new Date().getFullYear(), ...appYears) + (appYears.includes(new Date().getFullYear()) ? 1 : 0);
    dialog.innerHTML = '<div class="dialog-head"><div><p class="ts-overline">GRANT PROFILE</p><h2 class="ts-title-lg">' + esc(profile.title)
      + '</h2><p class="ts-small">' + esc(profile.funder || "Funder not provided") + '</p></div><button class="icon-btn detail-close" type="button" aria-label="Close">×</button></div>'
      + '<dl class="detail-facts"><div><dt>Opportunity status</dt><dd>' + esc(label(profile.status)) + '</dd></div><div><dt>Deadline</dt><dd>' + esc(profile.deadline || "Not provided")
      + '</dd></div><div><dt>Potential award</dt><dd>' + money(profile.award_amount) + '</dd></div><div><dt>Program</dt><dd>' + esc(profile.program || "General/Other")
      + '</dd></div><div><dt>Where to apply</dt><dd>' + applicationLink(profile) + '</dd></div></dl><section><h3 class="ts-title">Requirements</h3><ul class="detail-list">'
      + ((profile.requirements || []).map(function (item) { return "<li>" + esc(item.description) + "</li>"; }).join("") || "<li>No requirements recorded.</li>")
      + '</ul></section><section><h3 class="ts-title">Source documents</h3><ul class="detail-list">'
      + ((profile.documents || []).map(function (item) { return "<li>" + esc(item.filename) + "</li>"; }).join("") || "<li>No documents recorded.</li>")
      + '</ul></section><section class="lifecycle-profile-section"><h3 class="ts-title">Applications by year</h3>'
      + (canCreate ? '<form class="lifecycle-form" data-action="create" data-opportunity="' + profile.opportunity_id + '"><label>Application year<input name="application_cycle" type="number" min="2000" max="2200" value="' + nextYear + '" required></label><label>Requested amount<input name="requested_amount" type="number" min="0" step="0.01"></label><button class="btn btn-primary" type="submit">Start application</button></form>' : "")
      + (appMarkup || '<p class="ts-small">No annual applications yet.</p>')
      + '</section><p id="lifecycle-profile-error" class="lifecycle-alert" role="alert" hidden></p><div class="dialog-actions">'
      + '<button class="btn btn-outline" type="button" data-pipeline-actions="' + profile.opportunity_id + '">Open pipeline actions</button>'
      + '<button class="btn btn-outline detail-close" type="button">Close</button></div>';
    if (!dialog.open) dialog.showModal();
  }

  async function openProfile(opportunityId) {
    state.profileId = Number(opportunityId);
    var dialog = $("#opportunity-detail-dialog");
    dialog.innerHTML = '<div class="dialog-head"><h2 class="ts-title-lg">Loading grant profile…</h2><button class="icon-btn detail-close" type="button" aria-label="Close">×</button></div>';
    if (!dialog.open) dialog.showModal();
    try {
      var results = await Promise.all([
        request("/opportunities/" + encodeURIComponent(opportunityId)),
        request("/applications?opportunity_id=" + encodeURIComponent(opportunityId)),
        request("/pipeline/me")
      ]);
      if (state.profileId !== Number(opportunityId)) return;
      state.profile = results[0];
      state.role = results[2].role || "viewer";
      renderProfile(results[0], results[1].items || []);
    } catch (error) {
      dialog.innerHTML = '<div class="dialog-head"><h2 class="ts-title-lg">Could not load grant profile</h2><button class="icon-btn detail-close" type="button" aria-label="Close">×</button></div><p role="alert">' + esc(error.message) + "</p>";
    }
  }

  function formValues(form) {
    var values = {};
    new FormData(form).forEach(function (value, key) {
      if (value !== "") values[key] = value;
    });
    return values;
  }

  async function saveForm(form) {
    var values = formValues(form);
    var action = form.dataset.action;
    if (action === "create") {
      values.application_cycle = Number(values.application_cycle);
      if (values.requested_amount !== undefined) values.requested_amount = Number(values.requested_amount);
      await request("/applications/opportunities/" + form.dataset.opportunity, {
        method: "POST", headers: { Accept: "application/json", "Content-Type": "application/json" },
        body: JSON.stringify(values)
      });
    } else if (action === "draft") {
      await request("/applications/" + form.dataset.id, {
        method: "PATCH", headers: { Accept: "application/json", "Content-Type": "application/json" },
        body: JSON.stringify(values)
      });
    } else if (action === "decision") {
      if (values.awarded_amount !== undefined) values.awarded_amount = Number(values.awarded_amount);
      await request("/applications/" + form.dataset.id + "/decision", {
        method: "POST", headers: { Accept: "application/json", "Content-Type": "application/json" },
        body: JSON.stringify(values)
      });
    } else if (action === "receipt") {
      values.amount = Number(values.amount);
      await request("/applications/" + form.dataset.id + "/receipts", {
        method: "POST", headers: { Accept: "application/json", "Content-Type": "application/json" },
        body: JSON.stringify(values)
      });
    }
    await Promise.all([openProfile(state.profileId), loadApplications(), loadReport()]);
  }

  function init() {
    $("#applications-rows").addEventListener("click", function (event) {
      var row = event.target.closest("[data-profile]");
      if (row) void openProfile(row.dataset.profile);
    });
    $("#applications-rows").addEventListener("keydown", function (event) {
      if (event.key === "Enter" || event.key === " ") {
        var row = event.target.closest("[data-profile]");
        if (row) { event.preventDefault(); void openProfile(row.dataset.profile); }
      }
    });
    $("#report-filters").addEventListener("submit", function (event) {
      event.preventDefault();
      var values = formValues(event.currentTarget);
      state.cycle = values.cycle || null;
      state.start = values.start_date || null;
      state.end = values.end_date || null;
      void loadReport();
    });
    $("#report-export").addEventListener("click", downloadReport);
    window.addEventListener("grant-authenticated", function () {
      void loadApplications();
      void loadReport();
    });
    window.addEventListener("grant-signed-out", function () {
      $("#applications-rows").replaceChildren();
      $("#applications-state").textContent = "Sign in to view applications.";
      $("#report-results").hidden = true;
      $("#report-state").textContent = "Sign in to view portfolio reports.";
    });
    $("#opportunity-detail-dialog").addEventListener("click", function (event) {
      var workspaceButton=event.target.closest("[data-workspace]"); if(workspaceButton){void openWorkspace(workspaceButton.dataset.workspace).catch(function(err){var out=$("#lifecycle-profile-error");if(out){out.textContent=err.message;out.hidden=false;}});return;}
      var actions = event.target.closest("[data-pipeline-actions]");
      if (actions) {
        var id = Number(actions.dataset.pipelineActions);
        $("#opportunity-detail-dialog").close();
        if (window.openPipelineActions) window.openPipelineActions(id);
      }
      if (event.target.closest(".detail-close")) $("#opportunity-detail-dialog").close();
    });
    $("#opportunity-detail-dialog").addEventListener("submit", function (event) {
      var form = event.target.closest("[data-action]");
      if (!form) return;
      event.preventDefault();
      var error = $("#lifecycle-profile-error");
      error.hidden = true;
      void saveForm(form).catch(function (failure) {
        if (error) { error.textContent = failure.message; error.hidden = false; }
      });
    });
    window.openGrantProfile = openProfile;
    void loadApplications();
    void loadReport();
  }


  var workspaceId = null;
  function workspaceDialog() {
    var dialog = document.getElementById("application-workspace-dialog");
    if (!dialog) {
      dialog = document.createElement("dialog"); dialog.id = "application-workspace-dialog"; dialog.className = "form-dialog detail-dialog"; document.body.appendChild(dialog);
      dialog.addEventListener("click", function (e) { if (e.target.closest("[data-workspace-close]")) dialog.close(); });
      dialog.addEventListener("submit", function (e) { var form=e.target.closest("[data-ws-action]"); if(!form)return; e.preventDefault(); void submitWorkspaceForm(form).catch(function(err){var out=dialog.querySelector("[data-ws-error]");if(out)out.textContent=err.message;}); });
      dialog.addEventListener("change", function(e){if(e.target.matches("[data-ws-file]"))void uploadWorkspaceFile(e.target).catch(function(err){var out=dialog.querySelector("[data-ws-error]");if(out)out.textContent=err.message;});});
    } return dialog;
  }
  async function openWorkspace(id) {
    workspaceId=Number(id); var d=workspaceDialog(); d.innerHTML='<div class="dialog-head"><h2 class="ts-title-lg">Loading application workspace…</h2><button class="icon-btn" type="button" data-workspace-close aria-label="Close">×</button></div>'; if(!d.open)d.showModal();
    var data=await request("/applications/"+workspaceId+"/workspace");
    var contentResults=await Promise.all([request("/applications/organization-profile"),request("/applications/"+workspaceId+"/narratives"),request("/applications/"+workspaceId+"/review"),request("/applications/"+workspaceId+"/readiness")]);
    var organization=contentResults[0], narratives=contentResults[1].items||[], reviews=contentResults[2].items||[], readiness=contentResults[3];
    var latestNarrative=narratives[0]||{sections:{}};
    function rows(items,fn){return (items||[]).map(fn).join("")||'<li class="ts-small">Nothing recorded yet.</li>';}
    d.innerHTML='<div class="dialog-head"><div><p class="ts-overline">APPLICATION #'+workspaceId+'</p><h2 class="ts-title-lg">Prepare, submit and manage</h2><p class="ts-small">Manage evidence, budget, submission proof, funder contact and award obligations.</p></div><button class="icon-btn" type="button" data-workspace-close aria-label="Close">×</button></div>'
    +'<p class="lifecycle-alert" role="alert" data-ws-error></p>'
    +'<section><h3 class="ts-title">Funder portal</h3><form data-ws-action="portal"><label>Official application portal URL<input name="portal_url" type="url" required placeholder="https://…" value="'+esc(data.portal_url||"")+'"></label><button class="btn btn-outline" type="submit">Save portal link</button></form><p class="ts-small">Open the funder portal, sign in, complete its application and submit there. The dashboard will record your confirmation afterward.</p>'+(data.portal_url?'<p><a href="'+esc(data.portal_url)+'" target="_blank" rel="noopener noreferrer">Open saved funder portal ↗</a>'+(data.portal_url_source==="automatic"?' <span class="ts-small">Found automatically. Check that it is the right page before applying.</span>':'')+'</p>':'<p class="ts-small">No portal link saved yet.</p>')+'</section>'
    +'<section aria-labelledby="readiness-title"><h3 class="ts-title" id="readiness-title">Application readiness</h3><p role="status" class="ts-small">'+(readiness.ready?"All current readiness checks passed.":"Application is not ready: "+readiness.blockers.length+" item(s) need attention.")+'</p><ul class="detail-list">'+readiness.checks.map(function(check){return '<li><span aria-label="'+(check.passed?"Complete":"Incomplete")+'">'+(check.passed?"✓ ":"○ ")+esc(check.label)+'</span></li>';}).join("")+'</ul></section>'
    +'<section><h3 class="ts-title">Reusable organization profile</h3><dl class="pl-dl"><dt>Legal name</dt><dd>'+esc(organization.legal_name||'Not set')+'</dd><dt>Mission</dt><dd>'+esc(organization.mission||'Not set')+'</dd><dt>EIN</dt><dd>'+esc(organization.ein||'Not set')+'</dd></dl></section>'
    +'<section><h3 class="ts-title">Application narrative</h3><form data-ws-action="narrative"><label>Statement of need<textarea name="statement_of_need" rows="4">'+esc(latestNarrative.sections.statement_of_need||'')+'</textarea></label><label>Organization background<textarea name="organization_background" rows="3">'+esc(latestNarrative.sections.organization_background||'')+'</textarea></label><label>Program description<textarea name="program_description" rows="4">'+esc(latestNarrative.sections.program_description||'')+'</textarea></label><label>Goals and outcomes<textarea name="goals_and_outcomes" rows="3">'+esc(latestNarrative.sections.goals_and_outcomes||'')+'</textarea></label><label>Evaluation plan<textarea name="evaluation_plan" rows="3">'+esc(latestNarrative.sections.evaluation_plan||'')+'</textarea></label><label>Sustainability<textarea name="sustainability" rows="3">'+esc(latestNarrative.sections.sustainability||'')+'</textarea></label><button class="btn btn-primary" type="submit">Save narrative version</button></form><p class="ts-small">'+narratives.length+' saved version(s). Latest: '+(latestNarrative.version||'not saved')+'</p></section>'
    +'<section><h3 class="ts-title">Internal review and approval</h3><form data-ws-action="review"><label>Decision<select name="decision"><option value="changes_requested">Changes requested</option><option value="approved">Approved</option></select></label><label>Reviewer comments<textarea name="comments" rows="3"></textarea></label><button class="btn btn-outline" type="submit">Record review decision</button></form><ul class="detail-list">'+rows(reviews,function(x){return '<li>'+esc(x.decision)+' · '+esc(x.comments||'No comments')+'</li>';})+'</ul></section>'
    +'<section><h3 class="ts-title">Supporting documents</h3><form><label>Choose file<input type="file" name="file" data-ws-file required accept=".pdf,.docx,.doc,.xlsx,.xls,.csv,.txt,.png,.jpg,.jpeg"></label><label>Category<select name="category"><option>supporting</option><option>budget</option><option>letter</option><option>evidence</option><option>submission_receipt</option></select></label></form><ul class="detail-list">'+rows(data.documents,function(x){return '<li>'+esc(x.filename)+' · '+esc(x.category)+' · '+Math.ceil(x.size_bytes/1024)+' KB <a href="'+base+'/applications/'+workspaceId+'/documents/'+x.id+'/download" target="_blank" rel="noopener">Download</a></li>';})+'</ul></section>'
    +'<section><h3 class="ts-title">Budget builder</h3><form data-ws-action="budget"><label>Line items (JSON array: category, description, amount)<textarea name="line_items" rows="5" required>[{"category":"Personnel","description":"Program staff","amount":0}]</textarea></label><label>Budget justification<textarea name="narrative" rows="3"></textarea></label><button class="btn btn-primary" type="submit">Save budget version</button></form><ul class="detail-list">'+rows(data.budgets,function(x){return '<li>Version '+x.version+' · '+money(x.requested_total)+'</li>';})+'</ul></section>'
    +'<section><h3 class="ts-title">Final package</h3><p class="ts-small">Create a ZIP containing the current budget and selected application documents.</p><button class="btn btn-outline" type="button" data-ws-package>Generate package</button></section>'
    +'<section><h3 class="ts-title">Submission confirmation</h3><form data-ws-action="submission"><label>Channel<select name="channel"><option value="portal">Funder portal</option><option value="email">Email</option><option value="other">Other</option></select></label><label>Portal URL or email destination<input name="destination" required maxlength="1000"></label><label>Actual submission date/time<input name="submitted_at" type="datetime-local" required></label><label>Confirmation reference<input name="confirmation_reference" maxlength="500"></label><label><input name="attests_submitted" type="checkbox" value="true" required> I confirm this application has actually been sent to the funder.</label><label>Receipt/evidence document ID<input name="evidence_document_id" type="number" min="1"></label><label>Submitted package document ID<input name="package_document_id" type="number" min="1"></label><label>Notes<textarea name="notes" rows="2"></textarea></label><button class="btn btn-primary" type="submit">Record actual submission</button></form><ul class="detail-list">'+rows(data.submissions,function(x){return '<li>'+esc(x.channel)+' · '+esc(x.submitted_at)+' · '+esc(x.confirmation_reference||x.destination)+'</li>';})+'</ul></section>'
    +'<section><h3 class="ts-title">Funder correspondence</h3><form data-ws-action="correspondence"><label>Direction<select name="direction"><option value="incoming">Incoming</option><option value="outgoing">Outgoing</option></select></label><label>Channel<input name="channel" value="email" required></label><label>Contact<input name="contact"></label><label>Subject<input name="subject"></label><label>Summary<textarea name="summary" required rows="3"></textarea></label><label>Follow-up due<input name="follow_up_due" type="date"></label><button class="btn btn-outline" type="submit">Log correspondence</button></form><ul class="detail-list">'+rows(data.correspondence,function(x){return '<li>'+esc(x.direction)+' · '+esc(x.subject||x.summary)+' · follow-up '+esc(x.follow_up_due||"not set")+'</li>';})+'</ul></section>'
    +'<section><h3 class="ts-title">Award obligations and reporting</h3><form data-ws-action="obligation"><label>Obligation/report title<input name="title" required maxlength="300"></label><label>Type<input name="obligation_type" value="report"></label><label>Due date<input name="due_date" type="date"></label><label>Description<textarea name="description" rows="2"></textarea></label><button class="btn btn-outline" type="submit">Add obligation</button></form><ul class="detail-list">'+rows(data.obligations,function(x){return '<li>'+esc(x.title)+' · '+esc(x.status)+' · due '+esc(x.due_date||"not set")+'</li>';})+'</ul></section>'
    +'<div class="dialog-actions"><button class="btn btn-outline" type="button" data-workspace-close>Close workspace</button></div>';
    d.querySelector("[data-ws-package]").addEventListener("click",async function(){try{var result=await request("/applications/"+workspaceId+"/package",{method:"POST"});d.querySelector("[data-ws-error]").textContent="Package created. Document ID: "+result.document_id+"; use this ID in the submission form.";}catch(err){d.querySelector("[data-ws-error]").textContent=err.message;}});
  }
  async function uploadWorkspaceFile(input){if(!input.files||!input.files[0])return;var data=new FormData();data.append("file",input.files[0]);data.append("category",input.closest("section").querySelector('[name="category"]').value);var response=await fetch(base+"/applications/"+workspaceId+"/documents",{method:"POST",credentials:"include",body:data});var payload=await response.json().catch(function(){return {};});if(!response.ok)throw new Error(payload.detail||"Upload failed.");await openWorkspace(workspaceId);}
  async function submitWorkspaceForm(form){var action=form.dataset.wsAction;var values={};new FormData(form).forEach(function(v,k){if(v!=="")values[k]=v;});
    if(action==="portal"){await request("/applications/"+workspaceId+"/portal",{method:"PATCH",headers:{"Content-Type":"application/json"},body:JSON.stringify(values)});}
    if(action==="narrative"){await request("/applications/"+workspaceId+"/narratives",{method:"PUT",headers:{"Content-Type":"application/json"},body:JSON.stringify({sections:values})});}
    if(action==="review"){await request("/applications/"+workspaceId+"/review",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(values)});}
    if(action==="budget"){values.line_items=JSON.parse(values.line_items);await request("/applications/"+workspaceId+"/budget",{method:"PUT",headers:{"Content-Type":"application/json"},body:JSON.stringify(values)});}
    if(action==="submission"){values.submitted_at=new Date(values.submitted_at).toISOString();if(values.evidence_document_id)values.evidence_document_id=Number(values.evidence_document_id);if(values.package_document_id)values.package_document_id=Number(values.package_document_id);values.attests_submitted=values.attests_submitted==="true";await request("/applications/"+workspaceId+"/submissions",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(values)});}
    if(action==="correspondence")await request("/applications/"+workspaceId+"/correspondence",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(values)});
    if(action==="obligation")await request("/applications/"+workspaceId+"/obligations",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(values)});
    await openWorkspace(workspaceId);await loadApplications();
  }

  window.openApplicationWorkspace = openWorkspace;
  init();
})();
