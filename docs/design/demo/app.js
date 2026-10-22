(function () {
  var D = window.FIXTURE;
  var $ = function (s) { return document.querySelector(s); };
  var esc = function (s) { return String(s).replace(/[&<>"]/g, function (c) { return ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]; }); };
  var storageKey = "brave-like-me-workspace-v1";
  var stages = ["Planning", "Drafting", "Submitted", "Awarded", "Declined"];
  var topicGroups = [
    ["children", "child", "pediatric", "paediatric"],
    ["medical", "complex medical", "chronic illness", "life-threatening"],
    ["health/human services", "human services", "health services"],
    ["pets", "animal companionship", "family pet"],
    ["pet therapy", "animal therapy"],
    ["book programs/literacy", "books", "literacy", "reading"],
    ["icu", "intensive care"],
    ["children's hospital networks", "children's hospital", "hospital network", "ronald mcdonald"],
    ["children's medical daycare", "medical daycare", "pediatric daycare"]
  ];
  var focusCities = new Set(["Cincinnati/Northern Kentucky", "Lexington, KY", "Dayton, OH", "New Orleans", "Indianapolis", "Hartford, CT", "Baltimore, MD"]);
  var stored;
  try { stored = JSON.parse(localStorage.getItem(storageKey) || "null"); } catch (error) { stored = null; }
  function numberTokens(value) {
    return (value.match(/\d+(?:\.\d+)?/g) || []).map(Number);
  }

  function normalizeDates(record) {
    if (!record.deadlineISO && record.deadline) {
      var parsedDeadline = new Date(record.deadline);
      if (!Number.isNaN(parsedDeadline.getTime())) record.deadlineISO = dateKey(parsedDeadline);
    }
    if (!record.opensOn && record.deadlineISO) {
      var opening = dateFromKey(record.deadlineISO);
      opening.setMonth(opening.getMonth() - 2);
      record.opensOn = dateKey(opening);
    }
    return record;
  }

  function normalizeAwards(record) {
    if ((record.awardMin == null || record.awardMax == null) && record.size) {
      var awards = numberTokens(record.size);
      if (awards.length >= 2 && /k/i.test(record.size)) {
        record.awardMin = awards[0] * 1000;
        record.awardMax = awards[1] * 1000;
      }
    }
    return record;
  }

  function normalizeAssets(record) {
    if (record.assetsMillions == null && record.assets) {
      var assets = numberTokens(record.assets);
      if (assets.length && /m/i.test(record.assets)) record.assetsMillions = assets[0];
    }
    return record;
  }

  function normalizeOpportunity(item, index) {
    var fixture = D.opportunities.find(function (sample) { return sample.grant === item.grant; }) || {};
    var normalized = fixture.grant && !item.topicTags ? { ...item, ...fixture } : { ...fixture, ...item };
    normalized.id = item.id || "grant-" + index;
    normalized.topicTags = normalized.topicTags || [normalized.focus || ""];
    normalized.adultsOnly = Boolean(normalized.adultsOnly);
    normalized.petAdoption = Boolean(normalized.petAdoption);
    normalized.outsideNetwork = Boolean(normalized.outsideNetwork);
    return normalizeAssets(normalizeAwards(normalizeDates(normalized)));
  }
  var opportunities = stored && Array.isArray(stored.opportunities) ? stored.opportunities.map(normalizeOpportunity) : D.opportunities.map(normalizeOpportunity);
  var applications = stored && Array.isArray(stored.applications) ? stored.applications : [];
  var archivedApplications = stored && Array.isArray(stored.archivedApplications) ? stored.archivedApplications : [];
  var sortDescending = true;
  var toastTimer;
  var calendarCursor = new Date();
  calendarCursor.setDate(1);
  var selectedCalendarDate = dateKey(new Date());

  function dateKey(date) {
    return date.getFullYear() + "-" + String(date.getMonth() + 1).padStart(2, "0") + "-" + String(date.getDate()).padStart(2, "0");
  }

  function dateFromKey(value) {
    if (!value) return null;
    var date = new Date(value + "T12:00:00");
    return Number.isNaN(date.getTime()) ? null : date;
  }

  function displayDate(value) {
    var date = dateFromKey(value);
    return date ? date.toLocaleDateString("en-US", { day: "numeric", month: "short", year: "numeric" }) : value || "Not set";
  }

  function criteriaFor(item) {
    var deadline = dateFromKey(item.deadlineISO);
    var today = new Date();
    today.setHours(0, 0, 0, 0);
    var disqualifiers = [];
    if (deadline && deadline < today) disqualifiers.push("Missed submission deadline");
    if (item.adultsOnly) disqualifiers.push("Adults only");
    if (item.petAdoption) disqualifiers.push("Pet adoption");
    if (item.outsideNetwork) disqualifiers.push("Outside eligible network");
    if (Number(item.budget) >= 1000000) disqualifiers.push("Grant budget is $1M or more");
    if (disqualifiers.length) return { score: 0, disqualifiers: disqualifiers, breakdown: [] };

    var content = [item.focus, item.grant, item.pillar, (item.topicTags || []).join(" ")].join(" ").toLowerCase();
    var matchedTopics = topicGroups.filter(function (group) {
      return group.some(function (term) { return content.includes(term); });
    }).length;
    var subject = Math.min(5, matchedTopics * (5 / 4));
    var location = item.region === "National, city non-restrictive" || focusCities.has(item.region) ? 2 : 0;
    var awardMin = Number(item.awardMin) || 0;
    var awardMax = Number(item.awardMax) || 0;
    var award = awardMax >= 10000 && awardMin <= 50000 ? 1 : 0;
    var twoMonths = new Date(today);
    twoMonths.setMonth(twoMonths.getMonth() + 2);
    var fourMonths = new Date(today);
    fourMonths.setMonth(fourMonths.getMonth() + 4);
    var timing = deadline && deadline >= twoMonths && deadline <= fourMonths ? 1 : 0;
    var assets = Number(item.assetsMillions) >= 10 ? 1 : 0;
    return {
      score: Math.round((subject + location + award + timing + assets) * 10) / 10,
      disqualifiers: [],
      breakdown: ["Subject " + subject.toFixed(1) + "/5", "Location " + location + "/2", "Award " + award + "/1", "Timing " + timing + "/1", "Assets " + assets + "/1"]
    };
  }

  function opportunityEvents(item) {
    return [
      { date: item.opensOn, type: "Opens", opportunity: item },
      { date: item.deadlineISO, type: "Deadline", opportunity: item }
    ].filter(function (event) { return dateFromKey(event.date); });
  }

  function save() {
    try { localStorage.setItem(storageKey, JSON.stringify({ opportunities: opportunities, applications: applications, archivedApplications: archivedApplications })); }
    catch (error) { notify("Changes could not be saved in this browser."); }
  }

  function notify(message) {
    var toast = $("#toast");
    toast.textContent = message;
    toast.classList.add("is-visible");
    window.clearTimeout(toastTimer);
    toastTimer = window.setTimeout(function () { toast.classList.remove("is-visible"); }, 2600);
  }

  function applicationFor(id) {
    return applications.find(function (application) { return application.id === id; });
  }

  $("#copy-standard-profile").addEventListener("click", function () {
    var programs = Array.from(document.querySelectorAll(".profile-program")).map(function (program) {
      return program.innerText.trim();
    });
    var profile = [
      "Brave Like Me Foundation",
      "EIN: 92-1218185",
      "Mission statement:",
      $("#mission-statement").textContent.trim(),
      "Programs:",
      programs.join("\n\n")
    ].join("\n\n");
    if (!navigator.clipboard?.writeText) {
      notify("Clipboard access is unavailable in this browser context.");
      return;
    }
    navigator.clipboard.writeText(profile).then(function () {
      notify("Standardized profile copied.");
    }).catch(function () {
      notify("Clipboard access is unavailable in this browser context.");
    });
  });

  $(".icon-btn[aria-label='Notifications']").addEventListener("click", function () { notify("No new notifications."); });

  // Opportunities table
  function renderOpportunities() {
    var query = $("#opportunity-search").value.trim().toLowerCase();
    var visible = opportunities.filter(function (item) {
      return [item.grant, item.funder, item.focus, item.pillar, item.region].join(" ").toLowerCase().includes(query);
    }).sort(function (left, right) {
      return (criteriaFor(right).score - criteriaFor(left).score) * (sortDescending ? 1 : -1);
    });
    $("#opps-rows").innerHTML = visible.length ? visible.map(function (o, i) {
      var tracked = applicationFor(o.id);
      var fit = criteriaFor(o);
      var status = "Review";
      if (tracked) status = tracked.stage;
      if (fit.disqualifiers.length) status = "Disqualified";
      var due = dateFromKey(o.deadlineISO);
      var remaining = due ? Math.ceil((due.getTime() - Date.now()) / 86400000) + " days" : o.remaining;
      var awardRange = o.awardMin != null && o.awardMax != null ? "$" + (o.awardMin / 1000) + "–" + (o.awardMax / 1000) + "k" : o.size;
      var action;
      if (fit.disqualifiers.length) action = '<button class="row-action" type="button" disabled title="' + esc(fit.disqualifiers.join("; ")) + '">Ineligible</button>';
      else if (tracked) action = '<button class="row-action" type="button" data-action="open" data-id="' + esc(o.id) + '">In pipeline</button>';
      else action = '<button class="row-action" type="button" data-action="add" data-id="' + esc(o.id) + '">Add</button>';
    return '<div class="row row--body' + (i === 0 ? " is-top" : "") + '" role="row" data-opportunity-row="' + esc(o.id) + '">' +
      '<div role="cell"><p class="rank">' + String(i + 1).padStart(2, "0") + '</p><p class="score' + (fit.score < 5 || fit.disqualifiers.length ? " is-low" : "") + '" title="' + esc(fit.disqualifiers.length ? fit.disqualifiers.join("; ") : fit.breakdown.join(" · ")) + '">' + fit.score.toFixed(1) + '<small>/10</small></p></div>' +
      '<div role="cell" class="cell"><span>' + esc(o.grant) + '</span><span class="sub">' + esc(o.funder) + '</span></div>' +
      '<div role="cell" class="cell"><span>' + esc(o.focus) + '</span><span class="sub">' + esc(o.pillar) + '</span></div>' +
      '<div role="cell" class="cell"><span>' + esc(o.region) + '</span></div>' +
      '<div role="cell" class="cell mono"><span>' + esc(awardRange) + '</span></div>' +
      '<div role="cell" class="cell"><span>' + esc(displayDate(o.deadlineISO) || o.deadline) + '</span><span class="sub">' + esc(remaining) + '</span></div>' +
      '<div role="cell" class="cell"><span>' + esc(o.funding) + '</span></div>' +
      '<div role="cell" class="cell"><span class="mono">' + esc(o.assets || "Unknown") + '</span><span class="sub">' + esc(o.assetsNote || "Preference not confirmed") + '</span></div>' +
      '<div role="cell"><span class="status' + (fit.disqualifiers.length || fit.score < 5 ? " is-warn" : "") + '" title="' + esc(fit.disqualifiers.join("; ") || fit.breakdown.join(" · ")) + '">' + esc(status) + '</span></div>' +
      '<div role="cell">' + action + '</div>' +
      '</div>';
    }).join("") : '<p class="empty-state">No opportunities match that search.</p>';
  }

  function renderCalendar() {
    var year = calendarCursor.getFullYear();
    var month = calendarCursor.getMonth();
    var firstDay = new Date(year, month, 1);
    var daysInMonth = new Date(year, month + 1, 0).getDate();
    var events = opportunities.flatMap(opportunityEvents);
    $("#calendar-month").textContent = calendarCursor.toLocaleDateString("en-US", { month: "long", year: "numeric" });
    var cells = [];
    for (var index = 0; index < 42; index += 1) {
      var dayNumber = index - firstDay.getDay() + 1;
      var date = new Date(year, month, dayNumber);
      var key = dateKey(date);
      var inMonth = dayNumber > 0 && dayNumber <= daysInMonth;
      var dayEvents = events.filter(function (event) { return event.date === key; });
      var classes = ["calendar-day"];
      if (!inMonth) classes.push("is-outside");
      if (key === selectedCalendarDate) classes.push("is-selected");
      if (dayEvents.length) classes.push("has-event");
      cells.push('<button class="' + classes.join(" ") + '" type="button" data-date="' + key + '" aria-label="' + esc(date.toLocaleDateString("en-US", { weekday: "long", month: "long", day: "numeric", year: "numeric" }) + (dayEvents.length ? ", " + dayEvents.length + " grant dates" : "")) + '"><span>' + date.getDate() + '</span>' + (dayEvents.length ? '<i aria-hidden="true">' + dayEvents.length + '</i>' : "") + '</button>');
    }
    $("#calendar-grid").innerHTML = cells.join("");
    $("#calendar-selected-date").textContent = displayDate(selectedCalendarDate);
    var selectedEvents = events.filter(function (event) { return event.date === selectedCalendarDate; });
    $("#calendar-events").innerHTML = selectedEvents.length ? selectedEvents.map(function (event) {
      return '<button class="calendar-event" type="button" data-calendar-opportunity="' + esc(event.opportunity.id) + '"><span class="event-type">' + event.type + '</span><strong>' + esc(event.opportunity.grant) + '</strong><small>' + esc(event.opportunity.funder) + '</small></button>';
    }).join("") : '<p class="empty-state">No application dates on this day.</p>';
  }

  function renderApplications() {
    var list = $("#application-list");
    if (!applications.length) {
      list.innerHTML = '<p class="empty-state">Your pipeline is empty. Add a matched opportunity to start tracking an application.</p>';
      return;
    }
    list.innerHTML = applications.map(function (application) {
      var opportunity = opportunities.find(function (item) { return item.id === application.id; });
      if (!opportunity) return "";
      return '<article class="application-row"><div class="application-name"><strong>' + esc(opportunity.grant) + '</strong><span>' + esc(opportunity.funder) + ' · Due ' + esc(displayDate(opportunity.deadlineISO) || opportunity.deadline) + '</span></div>' +
        '<label class="stage-control"><span class="sr-only">Application stage for ' + esc(opportunity.grant) + '</span><select data-stage="' + esc(application.id) + '">' + stages.map(function (stage) { return '<option' + (application.stage === stage ? " selected" : "") + '>' + stage + '</option>'; }).join("") + '</select></label>' +
        '<div class="application-actions"><button class="archive-application" type="button" data-archive="' + esc(application.id) + '">Archive</button><button class="remove-application" type="button" data-remove="' + esc(application.id) + '">Remove</button></div></article>';
    }).join("");
  }

  function renderArchive() {
    var list = $("#archive-list");
    if (!archivedApplications.length) {
      list.innerHTML = '<p class="empty-state">No previous applications yet. Archive a current submission to keep its proposal content and notes here.</p>';
      return;
    }
    list.innerHTML = archivedApplications.map(function (entry) {
      var requested = entry.requestedAmount || "Unknown";
      return '<article class="archive-card"><div class="archive-head"><div><strong>' + esc(entry.grant) + '</strong><span>' + esc(entry.funder || "Unknown funder") + ' · ' + esc(entry.submittedOn || "Archived") + '</span></div><span class="archive-status">' + esc(entry.stage || "Archived") + '</span></div>' +
        '<div class="archive-meta"><span>Requested: ' + esc(requested) + '</span><span>Saved: ' + esc(entry.savedOn || "Just now") + '</span></div>' +
        '<label class="archive-field"><span>Application contents</span><textarea data-archive-content="' + esc(entry.id) + '" rows="6" placeholder="Paste the proposal summary, narrative, budget ask, or key application content here...">' + esc(entry.contents || "") + '</textarea></label>' +
        '<label class="archive-field"><span>Internal notes</span><textarea data-archive-notes="' + esc(entry.id) + '" rows="3" placeholder="Tracking notes, key contacts, or what worked well in the submission...">' + esc(entry.notes || "") + '</textarea></label>' +
        '<button class="archive-reopen" type="button" data-reopen="' + esc(entry.id) + '">Restore to pipeline</button></article>';
    }).join("");
  }

  function syncNavState() {
    var hash = window.location.hash || "#overview";
    document.querySelectorAll(".nav-item, .ref-link").forEach(function (link) {
      var isCurrent = (link.getAttribute("href") || "") === hash;
      if (isCurrent) {
        link.setAttribute("aria-current", "page");
        link.classList.add("is-active");
      } else {
        link.removeAttribute("aria-current");
        link.classList.remove("is-active");
      }
    });
  }

  function renderWorkspace() {
    renderOpportunities();
    renderApplications();
    renderArchive();
    renderCalendar();
    $(".nav-item[href='#opportunities-section'] .count").textContent = opportunities.length;
    $(".nav-item[href='#applications-workspace'] .count").textContent = applications.length;
    syncNavState();
  }

  renderWorkspace();
  window.addEventListener("hashchange", syncNavState);
  document.querySelectorAll(".nav-item, .ref-link").forEach(function (link) {
    link.addEventListener("click", function () {
      const target = (link.getAttribute("href") || "#overview");
      document.querySelectorAll(".nav-item, .ref-link").forEach(function (item) {
        item.classList.toggle("is-active", (item.getAttribute("href") || "") === target);
        if ((item.getAttribute("href") || "") === target) item.setAttribute("aria-current", "page");
        else item.removeAttribute("aria-current");
      });
      window.location.hash = target;
    });
  });

  $(".calendar-prev").addEventListener("click", function () {
    calendarCursor.setMonth(calendarCursor.getMonth() - 1);
    renderCalendar();
  });
  $(".calendar-next").addEventListener("click", function () {
    calendarCursor.setMonth(calendarCursor.getMonth() + 1);
    renderCalendar();
  });
  $("#calendar-grid").addEventListener("click", function (event) {
    var day = event.target.closest("[data-date]");
    if (!day) return;
    selectedCalendarDate = day.dataset.date;
    var selected = dateFromKey(selectedCalendarDate);
    if (selected.getMonth() !== calendarCursor.getMonth() || selected.getFullYear() !== calendarCursor.getFullYear()) {
      calendarCursor = new Date(selected.getFullYear(), selected.getMonth(), 1);
    }
    renderCalendar();
  });
  $("#calendar-events").addEventListener("click", function (event) {
    var link = event.target.closest("[data-calendar-opportunity]");
    if (!link) return;
    var row = Array.from(document.querySelectorAll("[data-opportunity-row]")).find(function (item) {
      return item.dataset.opportunityRow === link.dataset.calendarOpportunity;
    });
    if (row) row.scrollIntoView({ behavior: "smooth", block: "center" });
  });

  $("#opportunity-search").addEventListener("input", renderOpportunities);
  $("#sort-opportunities").addEventListener("click", function () {
    sortDescending = !sortDescending;
    $("#sort-opportunities span").textContent = "Match score " + (sortDescending ? "↓" : "↑");
    $("#sort-opportunities").setAttribute("aria-label", "Sort by match score, " + (sortDescending ? "descending" : "ascending"));
    renderOpportunities();
  });

  $("#opps-rows").addEventListener("click", function (event) {
    var button = event.target.closest("[data-action]");
    if (!button) return;
    if (button.dataset.action === "add" && !applicationFor(button.dataset.id)) {
      applications.push({ id: button.dataset.id, stage: "Planning" });
      save();
      renderWorkspace();
      notify("Added to your application pipeline.");
      return;
    }
    $("#applications-workspace").scrollIntoView({ behavior: "smooth", block: "start" });
  });

  $("#application-list").addEventListener("change", function (event) {
    var select = event.target.closest("[data-stage]");
    if (!select) return;
    var application = applicationFor(select.dataset.stage);
    if (application) {
      application.stage = select.value;
      save();
      renderOpportunities();
      notify("Application stage updated.");
    }
  });

  $("#application-list").addEventListener("click", function (event) {
    var archiveButton = event.target.closest("[data-archive]");
    if (archiveButton) {
      var application = applicationFor(archiveButton.dataset.archive);
      var opportunity = opportunities.find(function (item) { return item.id === archiveButton.dataset.archive; });
      if (!application || !opportunity) return;
      var archiveEntry = archivedApplications.find(function (entry) { return entry.id === archiveButton.dataset.archive; }) || {
        id: application.id,
        grant: opportunity.grant,
        funder: opportunity.funder,
        stage: application.stage,
        submittedOn: new Date().toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" }),
        savedOn: new Date().toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" }),
        requestedAmount: opportunity.awardMin && opportunity.awardMax ? "$" + (opportunity.awardMin / 1000) + "k–$" + (opportunity.awardMax / 1000) + "k" : (opportunity.size || "Unknown"),
        contents: "",
        notes: ""
      };
      archiveEntry.grant = opportunity.grant;
      archiveEntry.funder = opportunity.funder;
      archiveEntry.stage = application.stage;
      archiveEntry.submittedOn = archiveEntry.submittedOn || new Date().toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
      archiveEntry.savedOn = new Date().toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
      archiveEntry.requestedAmount = opportunity.awardMin && opportunity.awardMax ? "$" + (opportunity.awardMin / 1000) + "k–$" + (opportunity.awardMax / 1000) + "k" : (opportunity.size || "Unknown");
      archiveEntry.contents = archiveEntry.contents || [
        "Project: " + opportunity.grant,
        "Funder: " + opportunity.funder,
        "Program: " + (opportunity.program || opportunity.pillar || "N/A"),
        "Need: " + (opportunity.focus || "Not specified"),
        "Request: " + archiveEntry.requestedAmount,
        "Deadline: " + displayDate(opportunity.deadlineISO) || opportunity.deadline,
        ""
      ].join("\n");
      archivedApplications = [archiveEntry].concat(archivedApplications.filter(function (entry) { return entry.id !== archiveButton.dataset.archive; }));
      applications = applications.filter(function (entry) { return entry.id !== archiveButton.dataset.archive; });
      save();
      renderWorkspace();
      notify("Saved to previous applications.");
      return;
    }
    var removeButton = event.target.closest("[data-remove]");
    if (!removeButton) return;
    applications = applications.filter(function (application) { return application.id !== removeButton.dataset.remove; });
    save();
    renderWorkspace();
    notify("Removed from your pipeline.");
  });

  $("#archive-list").addEventListener("input", function (event) {
    var contentField = event.target.closest("[data-archive-content]");
    if (contentField) {
      var archiveEntry = archivedApplications.find(function (entry) { return entry.id === contentField.dataset.archiveContent; });
      if (archiveEntry) {
        archiveEntry.contents = contentField.value;
        archiveEntry.savedOn = new Date().toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
        save();
      }
      return;
    }
    var notesField = event.target.closest("[data-archive-notes]");
    if (notesField) {
      var notesEntry = archivedApplications.find(function (entry) { return entry.id === notesField.dataset.archiveNotes; });
      if (notesEntry) {
        notesEntry.notes = notesField.value;
        notesEntry.savedOn = new Date().toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
        save();
      }
    }
  });

  $("#archive-list").addEventListener("click", function (event) {
    var reopenButton = event.target.closest("[data-reopen]");
    if (!reopenButton) return;
    var archiveEntry = archivedApplications.find(function (entry) { return entry.id === reopenButton.dataset.reopen; });
    if (!archiveEntry) return;
    var existing = applicationFor(archiveEntry.id);
    if (!existing) {
      applications.push({ id: archiveEntry.id, stage: archiveEntry.stage || "Planning" });
    }
    archivedApplications = archivedApplications.filter(function (entry) { return entry.id !== archiveEntry.id; });
    save();
    renderWorkspace();
    notify("Restored to the active pipeline.");
  });

  var dialog = $("#opportunity-dialog");
  $("#add-opportunity").addEventListener("click", function () { dialog.showModal(); });
  $(".dialog-close").addEventListener("click", function () { dialog.close(); });
  $(".dialog-cancel").addEventListener("click", function () { dialog.close(); });
  $("#opportunity-form").addEventListener("submit", function (event) {
    event.preventDefault();
    var data = new FormData(event.currentTarget);
    var field = function (name) {
      var value = data.get(name);
      return typeof value === "string" ? value.trim() : "";
    };
    var grant = field("grant");
    var id = "grant-" + grant.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") + "-" + Date.now();
    var opensOn = field("opensOn");
    var deadlineValue = field("deadline");
    var awardMin = Number(field("awardMin"));
    var awardMax = Number(field("awardMax"));
    if (awardMax < awardMin) {
      $("[name='awardMax']").setCustomValidity("Maximum award must be at least the minimum award.");
      $("[name='awardMax']").reportValidity();
      return;
    }
    $("[name='awardMax']").setCustomValidity("");
    if (deadlineValue < opensOn) {
      $("[name='deadline']").setCustomValidity("Submission deadline must be on or after the opening date.");
      $("[name='deadline']").reportValidity();
      return;
    }
    $("[name='deadline']").setCustomValidity("");
    var deadline = dateFromKey(deadlineValue);
    var assetsValue = field("assetsMillions");
    var budgetValue = field("budget");
    opportunities.push({
      id: id,
      rank: String(opportunities.length + 1).padStart(2, "0"),
      grant: grant,
      funder: field("funder"),
      focus: field("focus"),
      topicTags: field("focus").split(/[,;]/).map(function (tag) { return tag.trim(); }).filter(Boolean),
      program: field("program"),
      pillar: field("program"),
      region: field("region"),
      awardMin: awardMin,
      awardMax: awardMax,
      size: "$" + (awardMin / 1000) + "–" + (awardMax / 1000) + "k",
      assetsMillions: assetsValue ? Number(assetsValue) : null,
      budget: budgetValue ? Number(budgetValue) : null,
      opensOn: opensOn,
      deadlineISO: deadlineValue,
      deadline: deadline.toLocaleDateString("en-US", { day: "2-digit", month: "short", year: "numeric" }),
      remaining: Math.ceil((deadline.getTime() - Date.now()) / 86400000) + " days",
      funding: "Private",
      assets: assetsValue ? "$" + assetsValue + "M" : "Unknown",
      assetsNote: Number(assetsValue) >= 10 ? "Preference met" : "Preference not confirmed",
      adultsOnly: $("[name='adultsOnly']").checked,
      petAdoption: $("[name='petAdoption']").checked,
      outsideNetwork: $("[name='outsideNetwork']").checked,
      status: "Review"
    });
    save();
    renderWorkspace();
    event.currentTarget.reset();
    dialog.close();
    notify("Opportunity saved.");
  });

  $("#export-report").addEventListener("click", function () {
    var rows = [["Grant", "Funder", "Match score / 10", "Score breakdown", "Disqualifiers", "Program", "Focus", "City / reach", "Award minimum", "Award maximum", "Managed assets ($M)", "Application opens", "Deadline", "Application stage"]];
    opportunities.forEach(function (opportunity) {
      var application = applicationFor(opportunity.id);
      var fit = criteriaFor(opportunity);
      rows.push([opportunity.grant, opportunity.funder, fit.score.toFixed(1), fit.breakdown.join("; "), fit.disqualifiers.join("; "), opportunity.program, opportunity.focus, opportunity.region, opportunity.awardMin, opportunity.awardMax, opportunity.assetsMillions, opportunity.opensOn, opportunity.deadlineISO, application ? application.stage : "Not started"]);
    });
    var csv = rows.map(function (row) { return row.map(function (value) { return '"' + String(value == null ? "" : value).replaceAll('"', '""') + '"'; }).join(","); }).join("\r\n");
    var link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
    link.download = "brave-like-me-grant-pipeline.csv";
    link.click();
    URL.revokeObjectURL(link.href);
    notify("Report downloaded.");
  });

  var resetDialog = $("#reset-dialog");
  $("#reset-workspace").addEventListener("click", function () { resetDialog.showModal(); });
  $(".reset-close").addEventListener("click", function () { resetDialog.close(); });
  $(".reset-cancel").addEventListener("click", function () { resetDialog.close(); });
  $("#confirm-reset").addEventListener("click", function () {
    localStorage.removeItem(storageKey);
    window.location.reload();
  });

  // Score distribution
  $("#bands").innerHTML = D.scoreBands.map(function (b) {
    return '<div class="band"><span class="range">' + b.range + '</span>' +
      '<div class="track" role="img" aria-label="' + b.range + ': ' + b.applied + ' applied, ' + b.useful + ' useful not applied, ' + b.below + ' below threshold">' +
      '<i class="c-applied" style="--w:' + b.applied + '"></i><i class="c-useful" style="--w:' + b.useful + '"></i><i class="c-below" style="--w:' + b.below + '"></i></div>' +
      '<span class="total">' + b.total + '</span></div>';
  }).join("");

  // Submission rhythm
  $("#chart").innerHTML = D.submissions.map(function (s) {
    return '<div class="col"><span class="val">' + s.n + '</span><div class="bar' + (s.current ? " is-current" : "") + '" style="--n:' + s.n + '"></div><span class="lbl">' + s.end + '</span></div>';
  }).join("");

  // Regional comparison
  $("#regions").innerHTML = D.regions.map(function (r) {
    return '<div class="region"><span class="name">' + r.name + '</span>' +
      '<div class="bars"><i class="c-useful" style="--n:' + r.available + '"></i><i class="c-applied" style="--n:' + r.applied + '"></i></div>' +
      '<span class="counts">' + r.available + ' / ' + r.applied + '</span><span class="pct">' + r.pct + '</span></div>';
  }).join("");

  // Funding matrix
  var cls = function (v) {
    if (v == null) return "";
    return v >= 40 ? " hi" : " mid";
  };
  $("#matrix-body").innerHTML = D.pillars.map(function (p) {
    return '<div class="matrix-row"><span class="pillar">' + esc(p.name) + '</span><span class="n">' + p.applied + '</span><span class="n">' + p.awards + '</span>' +
      p.amounts.map(function (a) { return '<div class="amt' + cls(a) + '">' + (a == null ? "—" : "$" + a + "k") + '</div>'; }).join("") +
      '<div class="amt total">$' + p.total + 'k</div></div>';
  }).join("");

  // Audience tables
  function origins(el, rows) {
    $(el).innerHTML = rows.map(function (r) {
      return '<div class="origin"><span class="name">' + r.name + '</span>' +
        '<div class="traffic"><div class="traffic-top"><span>' + r.sessions + '</span><small>' + r.share + '</small></div>' +
        '<div class="share"><i style="--w:' + r.bar + '"></i></div></div>' +
        '<span class="donors">' + r.donors + '</span><span class="vols">' + r.vols + '</span></div>';
    }).join("");
  }
  origins("#sources", D.sources);
  origins("#geography", D.geography);
})();
