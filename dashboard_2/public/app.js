(function () {
  var D = window.FIXTURE;
  var $ = function (s) { return document.querySelector(s); };
  var esc = function (s) {
    return String(s).replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;").replaceAll('"', "&quot;");
  };
  var storageKey = "brave-like-me-workspace-v1";
  var queryParams = new URLSearchParams(window.location.search);
  var apiMode = queryParams.get("api") !== "0";
  function resolveApiBase() {
    var configuredBase = window.GRANT_API_BASE || "http://127.0.0.1:8000/api";
    var url = new URL(configuredBase, window.location.origin);
    var localHosts = new Set(["localhost", "127.0.0.1", "::1"]);
    var localDevelopment = window.location.protocol === "http:"
      && localHosts.has(window.location.hostname)
      && localHosts.has(url.hostname);
    if (url.username || url.password || url.search || url.hash
      || (url.protocol !== "https:" && !localDevelopment)) {
      return "";
    }
    var href = url.href;
    while (href.endsWith("/")) href = href.slice(0, -1);
    return href;
  }
  var apiBase = resolveApiBase();
  var apiLimit = 10;
  var apiOffset = 0;
  var apiTotal = 0;
  var apiLoading = false;
  var apiError = "";
  var apiNeedsLogin = false;
  var ingestionRuns = [];
  var ingestionRunsError = "";
  var apiRequestNumber = 0;
  var searchTimer;
  class ApiResponseError extends TypeError {}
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
  function storedArray(name, fallback) {
    if (apiMode) return [];
    return stored && Array.isArray(stored[name]) ? stored[name] : fallback;
  }
  function isApiConnectionError(error) {
    return error instanceof TypeError && !(error instanceof ApiResponseError);
  }
  var opportunities = storedArray("opportunities", D.opportunities).map(normalizeOpportunity);
  var applications = storedArray("applications", []);
  var archivedApplications = storedArray("archivedApplications", []);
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
    if (apiMode) return;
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
    if (apiMode) {
      renderApiOpportunities();
      return;
    }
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

  function apiStatusLabel(status) {
    return String(status || "unknown").replaceAll("_", " ").replace(/\b\w/g, function (letter) { return letter.toUpperCase(); });
  }

  function apiMoney(value) {
    return value == null ? "Not provided" : new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 }).format(Number(value));
  }

  function renderApiOpportunities() {
    $("#opps-rows").innerHTML = "";
    var state = $("#api-list-state");
    var table = $(".table");
    var count = $("#opps-title .count");
    count.textContent = apiLoading ? "…" : String(apiTotal);
    $("#api-pagination").hidden = apiLoading || Boolean(apiError) || apiTotal === 0;
    $("#api-prev").disabled = apiOffset === 0;
    $("#api-next").disabled = apiOffset + apiLimit >= apiTotal;
    var first = apiTotal === 0 ? 0 : apiOffset + 1;
    var last = Math.min(apiOffset + apiLimit, apiTotal);
    $("#api-page-label").textContent = first + "–" + last + " of " + apiTotal;
    state.hidden = false;
    if (apiLoading) {
      state.textContent = "Loading live opportunities…";
      return;
    }
    if (apiError) {
      if (apiNeedsLogin) {
        state.innerHTML = '<p>' + esc(apiError) + '</p><form id="api-signin" class="api-signin"><label for="api-email">Email</label><input id="api-email" name="email" type="email" autocomplete="username" required><label for="api-password">Password</label><input id="api-password" name="password" type="password" autocomplete="current-password" required><button class="btn btn-primary" type="submit">Sign in</button></form>';
        $("#api-signin").addEventListener("submit", function (event) {
          event.preventDefault();
          var credentials = new FormData(event.currentTarget);
          void signIn(credentials.get("email"), credentials.get("password"));
        });
        return;
      }
      state.innerHTML = '<span>' + esc(apiError) + '</span> <button class="btn btn-outline" id="api-retry" type="button">Retry</button>';
      $("#api-retry").addEventListener("click", loadApiOpportunities);
      return;
    }
    if (!opportunities.length) {
      state.textContent = $("#opportunity-search").value || $("#api-status-filter").value
        ? "No live opportunities match these filters."
        : "No live opportunities have been added yet.";
      return;
    }
    state.hidden = true;
    table.classList.add("is-api");
    $("#opps-rows").innerHTML = opportunities.map(function (item) {
      return '<tr class="row row--body" role="row">' +
        '<td class="cell" role="cell"><span>' + esc(item.grant) + '</span><span class="sub">' + esc(item.funder || "Funder not provided") + '</span></td>' +
        '<td class="cell" role="cell">' + esc(displayDate(item.deadlineISO)) + '</td>' +
        '<td class="cell mono" role="cell">' + esc(apiMoney(item.awardAmount)) + '</td>' +
        '<td role="cell"><span class="status">' + esc(apiStatusLabel(item.status)) + '</span></td>' +
        '<td role="cell"><button class="row-action" type="button" data-api-detail="' + esc(item.id) + '">View details</button></td>' +
        '</tr>';
    }).join("");
  }

  function handleUnauthorizedList(response) {
    if (response.status !== 401) return false;
    apiNeedsLogin = true;
    apiError = "Sign in with your organization account to view live grant data.";
    opportunities = [];
    apiTotal = 0;
    ingestionRuns = [];
    ingestionRunsError = "Sign in to view ingestion history.";
    $("#api-signout").hidden = true;
    return true;
  }

  async function signIn(email, password) {
    apiLoading = true;
    apiError = "";
    renderApiOpportunities();
    try {
      var response = await fetch(apiBase + "/auth/login", {
        method: "POST",
        credentials: "include",
        headers: { Accept: "application/json", "Content-Type": "application/json" },
        body: JSON.stringify({ email: email, password: password })
      });
      if (response.status === 401) throw new Error("Email or password is incorrect.");
      if (!response.ok) throw new Error("Sign-in failed (HTTP " + response.status + ").");
      var user = await response.json();
      if (typeof user.id !== "string") throw new ApiResponseError("The sign-in response was incomplete.");
      apiNeedsLogin = false;
      apiOffset = 0;
      apiError = "";
      await loadApiOpportunities();
    } catch (error) {
      apiNeedsLogin = true;
      apiError = isApiConnectionError(error) ? "Could not reach the sign-in service." : error.message;
    } finally {
      apiLoading = false;
      renderApiOpportunities();
    }
  }

  async function loadApiOpportunities() {
    if (!apiMode) return;
    if (!apiBase) {
      apiError = "The API endpoint is not configured securely. Ask the administrator to configure it.";
      apiLoading = false;
      renderApiOpportunities();
      return;
    }
    var requestNumber = ++apiRequestNumber;
    apiLoading = true;
    apiError = "";
    renderApiOpportunities();
    var params = new URLSearchParams({
      limit: String(apiLimit),
      offset: String(apiOffset),
      search: $("#opportunity-search").value.trim()
    });
    var status = $("#api-status-filter").value;
    if (status) params.set("status", status);
    try {
      var response = await fetch(apiBase + "/opportunities?" + params.toString(), {
        credentials: "include",
        headers: { Accept: "application/json" }
      });
      if (handleUnauthorizedList(response)) return;
      if (response.status === 503) throw new Error("Authentication or database access is not configured. Contact the administrator.");
      if (!response.ok) throw new Error("The API returned HTTP " + response.status + ".");
      var payload = await response.json();
      if (!Array.isArray(payload.items) || typeof payload.total !== "number") {
        throw new ApiResponseError("The API response did not match the expected opportunity list.");
      }
      if (requestNumber !== apiRequestNumber) return;
      opportunities = payload.items.map(function (item) {
        return {
          id: String(item.opportunity_id),
          grant: item.title,
          funder: item.funder,
          deadlineISO: item.deadline,
          awardAmount: item.award_amount,
          status: item.status
        };
      });
      apiTotal = payload.total;
      apiNeedsLogin = false;
      $("#api-signout").hidden = false;
      void loadApiIngestionRuns();
    } catch (error) {
      if (requestNumber !== apiRequestNumber) return;
      apiError = isApiConnectionError(error)
        ? "Could not reach the API. Start the backend and confirm local CORS settings."
        : error.message;
    } finally {
      if (requestNumber === apiRequestNumber) {
        apiLoading = false;
        renderApiOpportunities();
        $(".nav-item[href='#opportunities-section'] .count").textContent = apiTotal;
      }
    }
  }

  function renderApiIngestionRuns() {
    var state = $("#ingestion-runs-state");
    var rows = $("#ingestion-runs-rows");
    if (ingestionRunsError) {
      state.textContent = ingestionRunsError;
      rows.replaceChildren();
      return;
    }
    if (!ingestionRuns.length) {
      state.textContent = "No ingestion runs have been recorded yet.";
      rows.replaceChildren();
      return;
    }
    state.textContent = "";
    rows.innerHTML = ingestionRuns.map(function (run) {
      var status = apiStatusLabel(run.status);
      var started = run.started_at ? new Date(run.started_at).toLocaleString() : "Not started";
      var count = run.opportunity_count == null ? "—" : String(run.opportunity_count);
      return "<tr><td><span class=\"status" + (run.status === "failed" ? " is-error" : "") + "\">" + esc(status) +
        "</span></td><td>" + esc(started) + "</td><td>" + esc(run.attempts) + "</td><td>" + esc(count) +
        "</td><td class=\"run-error\">" + esc(run.last_error || "—") + "</td></tr>";
    }).join("");
  }

  async function loadApiIngestionRuns() {
    if (!apiMode || apiNeedsLogin) return;
    ingestionRunsError = "";
    try {
      var response = await fetch(apiBase + "/ingestion-runs?limit=20", {
        credentials: "include",
        headers: { Accept: "application/json" }
      });
      if (response.status === 401) {
        handleUnauthorizedList(response);
        renderApiIngestionRuns();
        renderApiOpportunities();
        return;
      }
      if (!response.ok) throw new Error("Could not load ingestion runs (HTTP " + response.status + ").");
      var payload = await response.json();
      if (!Array.isArray(payload.items)) throw new ApiResponseError("The ingestion-run response was invalid.");
      ingestionRuns = payload.items;
    } catch (error) {
      ingestionRunsError = isApiConnectionError(error)
        ? "Could not reach the ingestion status API."
        : error.message;
    }
    renderApiIngestionRuns();
  }

  async function showApiOpportunity(opportunityId) {
    var dialog = $("#opportunity-detail-dialog");
    $("#detail-title").textContent = "Loading opportunity…";
    $("#detail-funder").textContent = "";
    $("#detail-status").textContent = "Loading";
    $("#detail-deadline").textContent = "Loading";
    $("#detail-award").textContent = "Loading";
    $("#detail-requirements").replaceChildren();
    $("#detail-documents").replaceChildren();
    dialog.showModal();
    try {
      var response = await fetch(apiBase + "/opportunities/" + encodeURIComponent(opportunityId), {
        credentials: "include",
        headers: { Accept: "application/json" }
      });
      if (response.status === 401) {
        handleUnauthorizedList(response);
        dialog.close();
        renderApiIngestionRuns();
        void loadApiOpportunities();
        return;
      }
      if (!response.ok) throw new Error(response.status === 404 ? "This opportunity was not found." : "Could not load details (HTTP " + response.status + ").");
      var item = await response.json();
      $("#detail-title").textContent = item.title;
      $("#detail-funder").textContent = item.funder || "Funder not provided";
      $("#detail-status").textContent = apiStatusLabel(item.status);
      $("#detail-deadline").textContent = displayDate(item.deadline);
      $("#detail-award").textContent = apiMoney(item.award_amount);
      item.requirements.forEach(function (requirement) {
        var entry = document.createElement("li");
        entry.textContent = requirement.description + (requirement.application_type ? " · " + apiStatusLabel(requirement.application_type) : "");
        $("#detail-requirements").append(entry);
      });
      item.documents.forEach(function (documentRecord) {
        var entry = document.createElement("li");
        entry.textContent = documentRecord.filename;
        $("#detail-documents").append(entry);
      });
      if (!item.requirements.length) $("#detail-requirements").innerHTML = "<li>No requirements recorded.</li>";
      if (!item.documents.length) $("#detail-documents").innerHTML = "<li>No documents recorded.</li>";
    } catch (error) {
      $("#detail-title").textContent = "Could not load opportunity";
      $("#detail-funder").textContent = error instanceof TypeError
        ? "Could not reach the API. Check that the backend is running."
        : error.message;
    }
  }

  function configureApiMode() {
    if (!apiMode) return;
    ingestionRunsError = "Sign in to view recent ingestion activity.";
    renderApiIngestionRuns();
    $(".demo-badge").textContent = "LIVE OPPORTUNITIES";
    $(".snapshot").textContent = "Supabase · live";
    $(".disclosure span").textContent = "Opportunity records and ingestion status are live. Demo-only metrics and workflows are hidden in live mode.";
    $("#data-sources").textContent = "Grant opportunities and ingestion runs are read from Supabase through authenticated API routes. Application tracking and analytics are not connected to live data.";
    $("#opps-title > span:first-child").textContent = "Grant opportunities";
    $("#opportunities-subtitle").textContent = "Live records · Search and filter opportunities, then open a record for details.";
    $("#api-status-filter-wrap").hidden = false;
    $("#api-signout").hidden = true;
    $("#ingestion-status").hidden = false;
    $(".top-numbers").hidden = true;
    $("#applications-workspace").hidden = true;
    $("#archive-workspace").hidden = true;
    $("#deadline-calendar").hidden = true;
    $("#analytics").hidden = true;
    $(".nav-item[href='#applications-workspace']").parentElement.hidden = true;
    $(".nav-item[href='#analytics']").parentElement.hidden = true;
    $("#sort-opportunities").hidden = true;
    $("#add-opportunity").hidden = true;
    $("#opportunities-reasoning").hidden = true;
    $("#opportunities-section .footnote").hidden = true;
    $("#api-list-state").hidden = false;
    $("#api-pagination").hidden = false;
    $(".table").classList.add("is-api");
    $(".data-note > p").textContent = "Opportunity records and ingestion activity are live; demo-only analytics and application workflows are hidden.";
    $(".data-note .mono").textContent = "LIVE OPPORTUNITIES / LIVE INGESTION";
    $("#opps-head-row").innerHTML = "<th scope=\"col\">Grant / funder</th><th scope=\"col\">Apply by</th><th scope=\"col\">Award</th><th scope=\"col\">Review status</th><th scope=\"col\">Details</th>";
    $(".table").setAttribute("aria-label", "Live grant opportunities");
    $("#opps-rows").classList.add("is-api");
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

  configureApiMode();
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

  $("#opportunity-search").addEventListener("input", function () {
    if (!apiMode) {
      renderOpportunities();
      return;
    }
    window.clearTimeout(searchTimer);
    searchTimer = window.setTimeout(function () {
      apiOffset = 0;
      void loadApiOpportunities();
    }, 250);
  });
  $("#api-status-filter").addEventListener("change", function () {
    apiOffset = 0;
    void loadApiOpportunities();
  });
  $("#api-signout").addEventListener("click", function () {
    void (async function () {
      var logoutError = "";
      try {
        var response = await fetch(apiBase + "/auth/logout", {
          method: "POST",
          credentials: "include",
          headers: { Accept: "application/json" }
        });
        if (!response.ok) logoutError = "The server could not revoke the session (HTTP " + response.status + ").";
      } catch (error) {
        logoutError = isApiConnectionError(error) ? "Could not reach the sign-out service." : error.message;
      }
      opportunities = [];
      apiTotal = 0;
      ingestionRuns = [];
      apiNeedsLogin = true;
      apiError = logoutError || "You have signed out.";
      ingestionRunsError = "Sign in to view ingestion history.";
      renderApiOpportunities();
      renderApiIngestionRuns();
      $("#api-signout").hidden = true;
    })();
  });
  $("#api-prev").addEventListener("click", function () {
    apiOffset = Math.max(0, apiOffset - apiLimit);
    void loadApiOpportunities();
  });
  $("#api-next").addEventListener("click", function () {
    if (apiOffset + apiLimit < apiTotal) {
      apiOffset += apiLimit;
      void loadApiOpportunities();
    }
  });
  $("#sort-opportunities").addEventListener("click", function () {
    sortDescending = !sortDescending;
    $("#sort-opportunities span").textContent = "Match score " + (sortDescending ? "↓" : "↑");
    $("#sort-opportunities").setAttribute("aria-label", "Sort by match score, " + (sortDescending ? "descending" : "ascending"));
    renderOpportunities();
  });

  $("#opps-rows").addEventListener("click", function (event) {
    var detailButton = event.target.closest("[data-api-detail]");
    if (detailButton && apiMode) {
      void showApiOpportunity(detailButton.dataset.apiDetail);
      return;
    }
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
  document.querySelectorAll(".detail-close").forEach(function (button) {
    button.addEventListener("click", function () {
      $("#opportunity-detail-dialog").close();
    });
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
  if (apiMode) void loadApiOpportunities();
})();
