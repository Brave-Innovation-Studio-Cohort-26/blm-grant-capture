(function () {
  "use strict";

  var $ = function (selector) { return document.querySelector(selector); };
  var esc = function (value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, function (character) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[character];
    });
  };
  var configuredBase = window.GRANT_API_BASE || (window.location.origin ? window.location.origin + "/api" : "http://127.0.0.1:8001/api");
  var apiBase = "";
  var apiLimit = 10;
  var apiOffset = 0;
  var apiTotal = 0;
  var apiLoading = false;
  var apiError = "";
  var wasAuthenticated = false;
  var mfaStatus = null;
  var mfaEnrollmentFactorId = "";
  var ingestionRuns = [];
  var ingestionSummary = null;
  var ingestionRunsError = "Sign in to view recent ingestion activity.";
  var requestNumber = 0;
  var searchTimer;
  var toastTimer;
  var stageFilter = $("#api-stage-filter");
  var initialStage = new URLSearchParams(window.location.search).get("stage");
  if (initialStage !== null && /^(?:[0-8])$/.test(initialStage)) {
    stageFilter.value = initialStage;
  }

  function resolveApiBase() {
    var url = new URL(configuredBase, window.location.origin);
    var localHosts = new Set(["localhost", "127.0.0.1", "::1"]);
    var localDevelopment = window.location.protocol === "http:"
      && localHosts.has(window.location.hostname)
      && localHosts.has(url.hostname);
    if (url.username || url.password || url.search || url.hash
      || (url.protocol !== "https:" && !localDevelopment)) return "";
    return url.href.replace(/\/+$/, "");
  }

  apiBase = resolveApiBase();

  function displayDate(value) {
    if (!value) return "Not provided";
    var date = new Date(value.length === 10 ? value + "T12:00:00" : value);
    return Number.isNaN(date.getTime())
      ? String(value)
      : date.toLocaleDateString("en-US", { day: "numeric", month: "short", year: "numeric" });
  }

  function statusLabel(value) {
    return String(value || "unknown").replaceAll("_", " ").replace(/\b\w/g, function (letter) {
      return letter.toUpperCase();
    });
  }

  function money(value) {
    if (value == null) return "Not provided";
    return new Intl.NumberFormat("en-US", {
      style: "currency",
      currency: "USD",
      maximumFractionDigits: 0
    }).format(Number(value));
  }

  function notify(message) {
    var toast = $("#toast");
    toast.textContent = message;
    toast.classList.add("is-visible");
    window.clearTimeout(toastTimer);
    toastTimer = window.setTimeout(function () { toast.classList.remove("is-visible"); }, 2600);
  }

  var sidebarLinks = Array.from(document.querySelectorAll(".sidebar a[href^='#']"));
  var navFrame = 0;

  function setActiveSidebarLink(link) {
    sidebarLinks.forEach(function (item) {
      var isActive = item === link;
      item.classList.toggle("is-active", isActive);
      if (isActive) item.setAttribute("aria-current", "page");
      else item.removeAttribute("aria-current");
    });
  }

  function updateActiveSidebarLink(preferHash) {
    if (preferHash && window.location.hash) {
      var hashLink = sidebarLinks.find(function (link) {
        return link.getAttribute("href") === window.location.hash;
      });
      if (hashLink) {
        var hashTarget = document.getElementById(window.location.hash.slice(1));
        if (hashTarget && !hashTarget.hidden) {
          setActiveSidebarLink(hashLink);
          return;
        }
      }
    }

    var activeLink = null;
    var nearestTop = -Infinity;
    sidebarLinks.forEach(function (link) {
      var target = document.getElementById(link.getAttribute("href").slice(1));
      if (!target || target.hidden) return;
      var top = target.getBoundingClientRect().top;
      if (top <= 120 && top > nearestTop) {
        nearestTop = top;
        activeLink = link;
      }
    });
    setActiveSidebarLink(activeLink || sidebarLinks[0]);
  }

  function scheduleSidebarUpdate() {
    if (navFrame) return;
    navFrame = window.requestAnimationFrame(function () {
      navFrame = 0;
      updateActiveSidebarLink(false);
    });
  }

  sidebarLinks.forEach(function (link) {
    link.addEventListener("click", function () {
      setActiveSidebarLink(link);
    });
  });
  window.addEventListener("hashchange", function () { updateActiveSidebarLink(true); });
  window.addEventListener("scroll", scheduleSidebarUpdate, { passive: true });
  updateActiveSidebarLink(true);

  function renderIngestionRuns() {
    var state = $("#ingestion-runs-state");
    var rows = $("#ingestion-runs-rows");
    if (ingestionSummary) {
      var counts = ingestionSummary.counts || {};
      $("#ingestion-pending").textContent = String(counts.pending || 0);
      $("#ingestion-processing").textContent = String(counts.processing || 0);
      $("#ingestion-failed").textContent = String(counts.failed || 0);
      $("#ingestion-dead-letter").textContent = String(counts.dead_letter || 0);
      $("#ingestion-last-success").textContent = ingestionSummary.last_success_at
        ? new Date(ingestionSummary.last_success_at).toLocaleString()
        : "Not recorded";
    }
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
      var started = run.started_at ? new Date(run.started_at).toLocaleString() : "Not started";
      var count = run.opportunity_count == null ? "—" : String(run.opportunity_count);
      return "<tr><td><span class=\"status" + (run.status === "failed" ? " is-error" : "") + "\">"
        + esc(statusLabel(run.status)) + "</span></td><td>" + esc(started) + "</td><td>"
        + esc(run.attempts) + "</td><td>" + esc(count) + "</td><td class=\"run-error\">"
        + esc(run.last_error || "—") + "</td></tr>";
    }).join("");
  }

  function setLoginRequired(message) {
    wasAuthenticated = false;
    mfaStatus = null;
    mfaEnrollmentFactorId = "";
    $("#api-mfa-panel").hidden = true;
    $("#api-mfa-qr").removeAttribute("src");
    $("#api-mfa-secret").textContent = "";
    $("#api-mfa-code").value = "";
    apiError = message || "Sign in with your organization account to view live grant data.";
    apiTotal = 0;
    ingestionRuns = [];
    ingestionSummary = null;
    ingestionRunsError = "Sign in to view ingestion history.";
    $("#ingestion-run-now-wrap").hidden = true;
    $("#api-signout").hidden = true;
    renderIngestionRuns();
  }

  function renderMfaPanel() {
    var panel = $("#api-mfa-panel");
    var enrollment = $("#api-mfa-enrollment");
    var form = $("#api-mfa-verify");
    var factorWrap = $("#api-mfa-factor-wrap");
    var enrollButton = $("#api-mfa-enroll");
    var feedback = $("#api-mfa-feedback");
    var factors = mfaStatus ? mfaStatus.factors || [] : [];
    var verifiedFactors = factors.filter(function (factor) { return factor.status === "verified"; });

    if (!mfaStatus || mfaStatus.aal === "aal2") {
      panel.hidden = true;
      return;
    }

    panel.hidden = false;
    $("#api-signout").hidden = false;
    feedback.textContent = "";
    enrollment.hidden = !mfaEnrollmentFactorId;
    form.hidden = !mfaEnrollmentFactorId && !verifiedFactors.length;
    factorWrap.hidden = Boolean(mfaEnrollmentFactorId);
    enrollButton.hidden = Boolean(mfaEnrollmentFactorId || verifiedFactors.length);

    if (mfaEnrollmentFactorId) {
      $("#api-mfa-message").textContent = "Scan the QR code, then verify a code to finish setting up your authenticator.";
    } else if (verifiedFactors.length) {
      $("#api-mfa-message").textContent = "Enter a code from your authenticator to continue.";
      var select = $("#api-mfa-factor");
      select.replaceChildren();
      verifiedFactors.forEach(function (factor) {
        var option = document.createElement("option");
        option.value = factor.id;
        option.textContent = factor.friendly_name;
        select.append(option);
      });
    } else {
      $("#api-mfa-message").textContent = "Set up an authenticator to protect account and role administration.";
    }
  }

  async function ensureMfaStatus() {
    if (!mfaStatus) {
      var response = await fetch(apiBase + "/auth/mfa", {
        credentials: "include",
        headers: { Accept: "application/json" }
      });
      if (response.status === 401) {
        setLoginRequired();
        return false;
      }
      if (!response.ok) throw new Error("Could not check authenticator status (HTTP " + response.status + ").");
      mfaStatus = await response.json();
      if (!Array.isArray(mfaStatus.factors)
        || (mfaStatus.aal !== "aal1" && mfaStatus.aal !== "aal2")) {
        mfaStatus = null;
        throw new Error("The authenticator status response was invalid.");
      }
    }
    renderMfaPanel();
    return !(mfaStatus.aal === "aal1"
      && mfaStatus.factors.some(function (factor) { return factor.status === "verified"; }));
  }

  async function responseError(response, fallback) {
    try {
      var payload = await response.json();
      if (payload && typeof payload.detail === "string") return payload.detail;
      if (payload && payload.detail && typeof payload.detail.message === "string") {
        return payload.detail.message;
      }
    } catch (error) {
      if (!(error instanceof SyntaxError)) throw error;
    }
    return fallback + " (HTTP " + response.status + ").";
  }

  function renderOpportunities() {
    var state = $("#api-list-state");
    var rows = $("#opps-rows");
    var pagination = $("#api-pagination");
    $("#opps-title .count").textContent = apiLoading ? "…" : String(apiTotal);
    $("#api-prev").disabled = apiOffset === 0;
    $("#api-next").disabled = apiOffset + apiLimit >= apiTotal;
    $("#api-page-label").textContent = apiTotal
      ? (apiOffset + 1) + "–" + Math.min(apiOffset + apiLimit, apiTotal) + " of " + apiTotal
      : "0 opportunities";

    rows.replaceChildren();
    state.hidden = false;
    pagination.hidden = apiLoading || Boolean(apiError) || apiTotal === 0;
    if (apiLoading) {
      state.textContent = "Loading live opportunities…";
      return;
    }
    if (apiError) {
      state.innerHTML = "<p>" + esc(apiError) + (apiBase ? '</p><form id="api-signin" class="api-signin">'
        + '<label for="api-email">Email</label><input id="api-email" name="email" type="email" autocomplete="username" required>'
        + '<label for="api-password">Password</label><input id="api-password" name="password" type="password" autocomplete="current-password" required>'
        + '<button class="btn btn-primary" type="submit">Sign in</button>'
        + '<button class="btn btn-outline" id="api-forgot-password" type="button">Forgot password?</button></form>' : "</p>")
        + ' <button class="btn btn-outline" id="api-retry" type="button">Retry</button>';
      var signInForm = $("#api-signin");
      if (signInForm) signInForm.addEventListener("submit", function (event) {
        event.preventDefault();
        var form = new FormData(event.currentTarget);
        void signIn(form.get("email"), form.get("password"));
      });
      var forgotButton = $("#api-forgot-password");
      if (forgotButton) forgotButton.addEventListener("click", function () {
        void requestPasswordReset($("#api-email").value, forgotButton);
      });
      $("#api-retry").addEventListener("click", function () { void loadOpportunities(); });
      return;
    }
    if (mfaStatus && mfaStatus.aal === "aal1"
      && mfaStatus.factors.some(function (factor) { return factor.status === "verified"; })) {
      state.textContent = "Verify your authenticator code to continue.";
      return;
    }
    if (!opportunities.length) {
      state.textContent = $("#opportunity-search").value || $("#api-status-filter").value
        ? "No live opportunities match these filters."
        : "No live opportunities have been added yet.";
      return;
    }

    state.hidden = true;
    pagination.hidden = apiTotal <= apiLimit;
    rows.innerHTML = opportunities.map(function (item) {
      return '<tr class="row row--body" role="row">'
        + '<td class="cell" role="cell"><span>' + esc(item.title) + '</span><span class="sub">'
        + esc(item.funder || "Funder not provided") + "</span></td>"
        + '<td class="cell" role="cell">' + esc(displayDate(item.deadline)) + "</td>"
        + '<td class="cell mono" role="cell">' + esc(money(item.award_amount)) + "</td>"
        + '<td role="cell"><span class="status">' + esc(statusLabel(item.status)) + "</span></td>"
        + '<td role="cell"><button class="row-action" type="button" data-api-detail="'
        + esc(item.opportunity_id) + '">View details</button></td></tr>';
    }).join("");
    $(".nav-item[href='#opportunities-section'] .count").textContent = apiTotal;
  }

  var opportunities = [];

  async function loadIngestionRuns() {
    ingestionRunsError = "";
    try {
      var response = await fetch(apiBase + "/ingestion-runs?limit=20", {
        credentials: "include",
        headers: { Accept: "application/json" }
      });
      if (response.status === 401) {
        setLoginRequired("Sign in with your organization account to view live grant data.");
        renderOpportunities();
        return;
      }
      if (!response.ok) throw new Error("Could not load ingestion runs (HTTP " + response.status + ").");
      var payload = await response.json();
      if (!Array.isArray(payload.items)) throw new Error("The ingestion-run response was invalid.");
      ingestionRuns = payload.items;
      try {
        var summaryResponse = await fetch(apiBase + "/ingestion-runs/summary", {
          credentials: "include",
          headers: { Accept: "application/json" }
        });
        if (summaryResponse.ok) ingestionSummary = await summaryResponse.json();
        else ingestionSummary = null;
      } catch (_) {
        ingestionSummary = null;
      }
    } catch (error) {
      ingestionRunsError = error instanceof TypeError
        ? "Could not reach the ingestion status API."
        : error.message;
    }
    renderIngestionRuns();
  }

  // Admins get a button that runs the same bounded batch as the weekly cron.
  async function loadRunNowAccess() {
    var wrap = $("#ingestion-run-now-wrap");
    try {
      var response = await fetch(apiBase + "/pipeline/me", {
        credentials: "include",
        headers: { Accept: "application/json" }
      });
      var me = response.ok ? await response.json() : null;
      wrap.hidden = !(me && me.permissions && me.permissions.admin);
    } catch (_) {
      wrap.hidden = true;
    }
  }

  function runSummary(payload) {
    var gmail = payload.gmail_ingestion || {};
    var start = payload.grant_finder_start || {};
    var collect = payload.grant_finder_collect || {};
    var emails = gmail.status === "error" ? "Gmail ingestion failed."
      : gmail.attempted ? "Emails: " + gmail.processed + " processed, " + gmail.failed + " failed."
      : "Emails: none new.";
    var finder = start.status === "started" ? "Grant Finder started; results arrive as import previews when it finishes."
      : start.status === "skipped" ? "Grant Finder is already running."
      : start.status === "not_configured" ? "Grant Finder is not configured."
      : "Grant Finder could not start.";
    var collected = collect.checked ? " Checked " + collect.checked + " earlier Grant Finder run(s)." : "";
    return "Done. " + emails + " " + finder + collected;
  }

  async function runIngestionNow() {
    var button = $("#ingestion-run-now");
    var state = $("#ingestion-run-now-state");
    button.disabled = true;
    state.textContent = "Starting Grant Finder and checking Gmail. This can take a few minutes.";
    try {
      var response = await fetch(apiBase + "/ingestion-runs/run", {
        method: "POST",
        credentials: "include",
        headers: { Accept: "application/json" }
      });
      var payload = await response.json().catch(function () { return {}; });
      if (!response.ok) {
        throw new Error(payload.detail && typeof payload.detail === "string"
          ? payload.detail
          : "The run could not start (HTTP " + response.status + ").");
      }
      state.textContent = runSummary(payload);
    } catch (error) {
      state.textContent = error instanceof TypeError
        ? "Could not reach the ingestion API."
        : error.message;
    } finally {
      button.disabled = false;
      void loadIngestionRuns();
    }
  }

  $("#ingestion-run-now").addEventListener("click", function () { void runIngestionNow(); });

  async function loadOpportunities() {
    if (!apiBase) {
      apiError = "The API endpoint is not configured securely. Ask the administrator to configure it.";
      renderOpportunities();
      return;
    }
    var currentRequest = ++requestNumber;
    apiLoading = true;
    apiError = "";
    renderOpportunities();
    var params = new URLSearchParams({
      limit: String(apiLimit),
      offset: String(apiOffset),
      search: $("#opportunity-search").value.trim()
    });
    var status = $("#api-status-filter").value;
    if (status) params.set("status", status);
    var stage = stageFilter.value;
    if (stage !== "") params.set("stage", stage);
    try {
      if (!await ensureMfaStatus()) {
        opportunities = [];
        apiTotal = 0;
        $("#api-list-state").hidden = false;
        $("#api-list-state").textContent = "Verify your authenticator code to continue.";
        return;
      }
      var response = await fetch(apiBase + "/opportunities?" + params, {
        credentials: "include",
        headers: { Accept: "application/json" }
      });
      if (currentRequest !== requestNumber) return;
      if (response.status === 401) {
        setLoginRequired();
        return;
      }
      if (response.status === 503) throw new Error("Authentication or database access is not configured. Contact the administrator.");
      if (!response.ok) throw new Error("The API returned HTTP " + response.status + ".");
      var payload = await response.json();
      if (!Array.isArray(payload.items) || typeof payload.total !== "number") {
        throw new Error("The API response did not match the expected opportunity list.");
      }
      opportunities = payload.items;
      apiTotal = payload.total;
      $("#api-signout").hidden = false;
      if (!wasAuthenticated) {
        wasAuthenticated = true;
        window.dispatchEvent(new CustomEvent("grant-authenticated"));
      }
      void loadIngestionRuns();
      void loadRunNowAccess();
    } catch (error) {
      if (currentRequest !== requestNumber) return;
      apiError = error instanceof TypeError
        ? "Could not reach the API. Start the backend and confirm local CORS settings."
        : error.message;
    } finally {
      if (currentRequest === requestNumber) {
        apiLoading = false;
        renderOpportunities();
      }
    }
  }

  async function signIn(email, password) {
    apiLoading = true;
    apiError = "";
    renderOpportunities();
    try {
      var response = await fetch(apiBase + "/auth/login", {
        method: "POST",
        credentials: "include",
        headers: { Accept: "application/json", "Content-Type": "application/json" },
        body: JSON.stringify({ email: email, password: password })
      });
      if (response.status === 401) throw new Error("Email or password is incorrect.");
      if (!response.ok) throw new Error("Sign-in failed (HTTP " + response.status + ").");
      await response.json();
      mfaStatus = null;
      mfaEnrollmentFactorId = "";
      apiOffset = 0;
      apiError = "";
      await loadOpportunities();
    } catch (error) {
      apiError = error instanceof TypeError ? "Could not reach the sign-in service." : error.message;
    } finally {
      apiLoading = false;
      renderOpportunities();
    }
  }

  async function showOpportunity(opportunityId) {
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
        setLoginRequired();
        dialog.close();
        renderOpportunities();
        return;
      }
      if (!response.ok) throw new Error(response.status === 404
        ? "This opportunity was not found."
        : "Could not load details (HTTP " + response.status + ").");
      var item = await response.json();
      $("#detail-title").textContent = item.title;
      $("#detail-funder").textContent = item.funder || "Funder not provided";
      $("#detail-status").textContent = statusLabel(item.status);
      $("#detail-deadline").textContent = displayDate(item.deadline);
      $("#detail-award").textContent = money(item.award_amount);
      (item.requirements || []).forEach(function (requirement) {
        var entry = document.createElement("li");
        entry.textContent = requirement.description
          + (requirement.application_type ? " · " + statusLabel(requirement.application_type) : "");
        $("#detail-requirements").append(entry);
      });
      (item.documents || []).forEach(function (documentRecord) {
        var entry = document.createElement("li");
        entry.textContent = documentRecord.filename;
        $("#detail-documents").append(entry);
      });
      if (!item.requirements || !item.requirements.length) $("#detail-requirements").innerHTML = "<li>No requirements recorded.</li>";
      if (!item.documents || !item.documents.length) $("#detail-documents").innerHTML = "<li>No documents recorded.</li>";
    } catch (error) {
      $("#detail-title").textContent = "Could not load opportunity";
      $("#detail-funder").textContent = error instanceof TypeError
        ? "Could not reach the API. Check that the backend is running."
        : error.message;
    }
  }

  $("#opportunity-search").addEventListener("input", function () {
    window.clearTimeout(searchTimer);
    searchTimer = window.setTimeout(function () {
      apiOffset = 0;
      void loadOpportunities();
    }, 250);
  });
  $("#api-status-filter").addEventListener("change", function () {
    apiOffset = 0;
    void loadOpportunities();
  });
  stageFilter.addEventListener("change", function () {
    var url = new URL(window.location.href);
    if (stageFilter.value === "") url.searchParams.delete("stage");
    else url.searchParams.set("stage", stageFilter.value);
    window.history.replaceState(null, "", url);
    apiOffset = 0;
    void loadOpportunities();
  });
  $("#api-prev").addEventListener("click", function () {
    apiOffset = Math.max(0, apiOffset - apiLimit);
    void loadOpportunities();
  });
  $("#api-next").addEventListener("click", function () {
    if (apiOffset + apiLimit < apiTotal) {
      apiOffset += apiLimit;
      void loadOpportunities();
    }
  });
  $("#opps-rows").addEventListener("click", function (event) {
    var button = event.target.closest("[data-api-detail]");
    if (button) {
      if (window.openGrantProfile) void window.openGrantProfile(button.dataset.apiDetail);
      else void showOpportunity(button.dataset.apiDetail);
    }
  });
  $("#api-signout").addEventListener("click", async function () {
    var logoutError = "";
    try {
      var response = await fetch(apiBase + "/auth/logout", {
        method: "POST",
        credentials: "include",
        headers: { Accept: "application/json" }
      });
      if (!response.ok) logoutError = "The server could not revoke the session (HTTP " + response.status + ").";
    } catch (error) {
      logoutError = error instanceof TypeError ? "Could not reach the sign-out service." : error.message;
    }
    opportunities = [];
    apiTotal = 0;
    wasAuthenticated = false;
    window.dispatchEvent(new CustomEvent("grant-signed-out"));
    setLoginRequired(logoutError || "You have signed out.");
    renderOpportunities();
  });

  $("#api-mfa-enroll").addEventListener("click", async function () {
    var button = this;
    var feedback = $("#api-mfa-feedback");
    // Ignore repeat clicks while a request is in flight: a second enrollment
    // started in parallel collides with the first one's name in Supabase.
    if (button.disabled) return;
    button.disabled = true;
    feedback.textContent = "";
    try {
      var response = await fetch(apiBase + "/auth/mfa/enroll", {
        method: "POST",
        credentials: "include",
        headers: { Accept: "application/json", "Content-Type": "application/json" },
        body: JSON.stringify({ friendly_name: "Grant Capture authenticator" })
      });
      if (!response.ok) throw new Error(await responseError(response, "Could not start authenticator setup"));
      var enrollment = await response.json();
      if (typeof enrollment.factor_id !== "string"
        || typeof enrollment.qr_code !== "string"
        || !enrollment.qr_code.startsWith("data:image/svg+xml")
        || typeof enrollment.secret !== "string") {
        throw new Error("The authenticator setup response was invalid.");
      }
      mfaEnrollmentFactorId = enrollment.factor_id;
      $("#api-mfa-qr").src = enrollment.qr_code;
      $("#api-mfa-secret").textContent = enrollment.secret;
      $("#api-mfa-code").value = "";
      renderMfaPanel();
      $("#api-mfa-code").focus();
    } catch (error) {
      feedback.textContent = error instanceof TypeError
        ? "Could not reach the authenticator service."
        : error.message;
    } finally {
      button.disabled = false;
    }
  });

  $("#api-mfa-verify").addEventListener("submit", async function (event) {
    event.preventDefault();
    var feedback = $("#api-mfa-feedback");
    var factorId = mfaEnrollmentFactorId || $("#api-mfa-factor").value;
    var code = $("#api-mfa-code").value.trim();
    feedback.textContent = "";
    if (!factorId || !/^[0-9]{6}$/.test(code)) {
      feedback.textContent = "Choose an authenticator and enter its 6-digit code.";
      return;
    }
    try {
      var response = await fetch(apiBase + "/auth/mfa/verify", {
        method: "POST",
        credentials: "include",
        headers: { Accept: "application/json", "Content-Type": "application/json" },
        body: JSON.stringify({ factor_id: factorId, code: code })
      });
      if (!response.ok) throw new Error(await responseError(response, "The authenticator code could not be verified"));
      mfaStatus = null;
      mfaEnrollmentFactorId = "";
      $("#api-mfa-code").value = "";
      apiOffset = 0;
      await loadOpportunities();
    } catch (error) {
      feedback.textContent = error instanceof TypeError
        ? "Could not reach the authenticator service."
        : error.message;
    }
  });

  document.querySelectorAll(".detail-close").forEach(function (button) {
    button.addEventListener("click", function () { $("#opportunity-detail-dialog").close(); });
  });
  $("#copy-standard-profile").addEventListener("click", function () {
    var profile = [
      $("#mission-statement").textContent.trim(),
      ...Array.from(document.querySelectorAll(".profile-program")).map(function (program) {
        return program.innerText.trim();
      })
    ].join("\n\n");
    if (!navigator.clipboard || !navigator.clipboard.writeText) {
      notify("Clipboard access is unavailable in this browser context.");
      return;
    }
    navigator.clipboard.writeText(profile).then(function () {
      notify("Standardized profile copied.");
    }).catch(function () {
      notify("Clipboard access is unavailable in this browser context.");
    });
  });
  $(".icon-btn[aria-label='Notifications']").addEventListener("click", function () {
    notify("No new notifications.");
  });

  window.addEventListener("grant-authenticated", function () {
    $("#grant-import-state").textContent = "Choose a file to prepare a reviewable import preview.";
    loadPendingImports();
  });
  window.addEventListener("grant-signed-out", function () {
    $("#grant-import-state").textContent = "Sign in with a contributor account to import grant records.";
    $("#grant-import-preview-results").hidden = true;
    $("#grant-import-pending").hidden = true;
    $("#grant-import-pending-list").replaceChildren();
    grantImportBatchId = null;
  });

  async function loadPendingImports() {
    if (!apiBase) return;
    try {
      var response = await fetch(apiBase + "/grant-imports", {
        credentials: "include", headers: { Accept: "application/json" }
      });
      if (!response.ok) return;
      var payload = await response.json();
      var pending = (payload.items || []).filter(function (item) { return item.status === "preview"; });
      var list = $("#grant-import-pending-list");
      list.replaceChildren();
      pending.forEach(function (item) {
        var li = document.createElement("li");
        var label = document.createElement("span");
        var when = item.created_at ? new Date(item.created_at).toLocaleDateString() : "";
        label.textContent = (item.source === "grant_finder_agent" ? "Grant Finder agent" : "Upload")
          + " · " + item.record_count + " records · " + when + " · " + item.filename;
        var button = document.createElement("button");
        button.type = "button";
        button.className = "btn";
        button.textContent = "Review";
        button.addEventListener("click", function () { openPendingImport(item.id, button); });
        li.append(label, button);
        list.appendChild(li);
      });
      $("#grant-import-pending").hidden = pending.length === 0;
    } catch (error) {
      $("#grant-import-pending").hidden = true;
    }
  }

  async function openPendingImport(batchId, button) {
    var state = $("#grant-import-state");
    button.disabled = true;
    state.textContent = "Loading the saved preview…";
    try {
      var response = await fetch(apiBase + "/grant-imports/" + encodeURIComponent(batchId), {
        credentials: "include", headers: { Accept: "application/json" }
      });
      var payload = await response.json();
      if (!response.ok) throw new Error(payload.detail || "Could not load the preview (HTTP " + response.status + ").");
      grantImportBatchId = payload.batch_id;
      renderGrantImportPreview(payload);
      state.textContent = "Review these records, then confirm to save them. Nothing has been written to the opportunities table yet.";
      $("#grant-import-preview-results").scrollIntoView({ behavior: "smooth", block: "nearest" });
    } catch (error) {
      state.textContent = error.message || "Could not load the saved preview.";
      grantImportBatchId = null;
    } finally {
      button.disabled = false;
    }
  }

  var grantImportBatchId = null;
  var grantImportPreviewButton = $("#grant-import-preview");
  var grantImportCommitButton = $("#grant-import-commit");

  function renderGrantImportPreview(payload) {
    var rows = $("#grant-import-preview-rows");
    rows.replaceChildren();
    (payload.records || []).forEach(function (item) {
      var record = item.record || {};
      var tr = document.createElement("tr");
      [record.title, record.funder || "Unknown", statusLabel(record.support_type), record.disposition,
        (item.warnings || []).join(" ") || "—"].forEach(function (value) {
        var td = document.createElement("td");
        td.textContent = value || "Unknown";
        tr.appendChild(td);
      });
      rows.appendChild(tr);
    });
    (payload.rejected_rows || []).forEach(function (item) {
      var tr = document.createElement("tr");
      ["Rejected row " + item.row, "—", "—", "Not imported", (item.warnings || []).join(" ")].forEach(function (value) {
        var td = document.createElement("td");
        td.textContent = value || "Unknown";
        tr.appendChild(td);
      });
      rows.appendChild(tr);
    });
    $("#grant-import-summary").textContent = payload.accepted + " ready to import · "
      + payload.rejected + " rejected rows · " + payload.filename;
    $("#grant-import-preview-results").hidden = false;
    grantImportCommitButton.disabled = !payload.accepted || !grantImportBatchId;
  }

  $("#grant-import-form").addEventListener("submit", async function (event) {
    event.preventDefault();
    var file = $("#grant-import-file").files[0];
    var state = $("#grant-import-state");
    if (!file) {
      state.textContent = "Choose a file first.";
      return;
    }
    if (!apiBase) {
      state.textContent = "The API endpoint is not configured securely.";
      return;
    }
    grantImportPreviewButton.disabled = true;
    grantImportCommitButton.disabled = true;
    $("#grant-import-preview-results").hidden = true;
    state.textContent = "Uploading file and preparing a validated preview…";
    try {
      var form = new FormData();
      form.append("upload", file);
      var response = await fetch(apiBase + "/grant-imports/preview", {
        method: "POST", credentials: "include", body: form,
        headers: { Accept: "application/json" }
      });
      var payload = await response.json();
      if (!response.ok) throw new Error(payload.detail || "Import preview failed (HTTP " + response.status + ").");
      grantImportBatchId = payload.batch_id;
      renderGrantImportPreview(payload);
      state.textContent = "Preview saved. Nothing has been written to the opportunities table yet.";
    } catch (error) {
      state.textContent = error.message || "Could not prepare the import preview.";
      grantImportBatchId = null;
    } finally {
      grantImportPreviewButton.disabled = false;
    }
  });

  grantImportCommitButton.addEventListener("click", async function () {
    if (!grantImportBatchId || !apiBase) return;
    grantImportCommitButton.disabled = true;
    $("#grant-import-state").textContent = "Saving reviewed records to Supabase…";
    try {
      var response = await fetch(apiBase + "/grant-imports/" + encodeURIComponent(grantImportBatchId) + "/commit", {
        method: "POST", credentials: "include",
        headers: { Accept: "application/json", "Content-Type": "application/json" },
        body: JSON.stringify({ confirm: true })
      });
      var payload = await response.json();
      if (!response.ok) throw new Error(payload.detail || "Could not commit the import (HTTP " + response.status + ").");
      $("#grant-import-state").textContent = "Import saved. " + payload.created + " new opportunities created; "
        + payload.merged + " existing opportunities matched.";
      $("#grant-import-preview-results").hidden = true;
      $("#grant-import-file").value = "";
      grantImportBatchId = null;
      apiOffset = 0;
      loadPendingImports();
      await loadOpportunities();
    } catch (error) {
      $("#grant-import-state").textContent = error.message || "Could not save this import.";
      grantImportCommitButton.disabled = false;
    }
  });

  // Invite and password-reset emails from Supabase Auth land here with one-time
  // tokens (or an error) in the URL fragment. Read them once, then remove them
  // from the address bar and history so they are not bookmarked or shared.
  var pendingAuthLink = null;

  function readAuthLink() {
    var hash = window.location.hash.replace(/^#/, "");
    if (!hash || hash.indexOf("=") === -1) return null;
    var params = new URLSearchParams(hash);
    var linkType = params.get("type");
    var error = params.get("error_description") || params.get("error");
    if (!error && !(params.get("access_token") && (linkType === "invite" || linkType === "recovery"))) {
      return null;
    }
    window.history.replaceState(null, "", window.location.pathname + window.location.search);
    if (error) return { error: error.replace(/\+/g, " ") };
    return {
      type: linkType,
      accessToken: params.get("access_token"),
      refreshToken: params.get("refresh_token") || ""
    };
  }

  function openSetPassword(link) {
    pendingAuthLink = link;
    $("#set-password-intro").textContent = link.type === "recovery"
      ? "Choose a new password for your account."
      : "Welcome. Choose a password to finish setting up your account.";
    $("#set-password-feedback").textContent = "";
    $("#set-password-form").reset();
    $("#set-password-dialog").showModal();
    $("#set-password-new").focus();
  }

  async function requestPasswordReset(email, button) {
    email = String(email || "").trim();
    if (!email) {
      notify("Enter your email address first, then choose Forgot password.");
      $("#api-email").focus();
      return;
    }
    button.disabled = true;
    try {
      var response = await fetch(apiBase + "/auth/password/recover", {
        method: "POST",
        credentials: "include",
        headers: { Accept: "application/json", "Content-Type": "application/json" },
        body: JSON.stringify({ email: email })
      });
      notify(response.ok
        ? "If that address has an account, a reset link is on its way."
        : "Could not send a reset link right now (HTTP " + response.status + "). Try again shortly.");
    } catch (error) {
      notify("Could not reach the sign-in service.");
    } finally {
      button.disabled = false;
    }
  }

  $("#set-password-form").addEventListener("submit", async function (event) {
    event.preventDefault();
    var feedback = $("#set-password-feedback");
    var submit = $("#set-password-submit");
    var password = $("#set-password-new").value;
    feedback.textContent = "";
    if (password.length < 8) {
      feedback.textContent = "Use at least 8 characters.";
      return;
    }
    if (password !== $("#set-password-confirm").value) {
      feedback.textContent = "The two passwords do not match.";
      return;
    }
    if (!pendingAuthLink || submit.disabled) return;
    submit.disabled = true;
    try {
      var response = await fetch(apiBase + "/auth/password/accept", {
        method: "POST",
        credentials: "include",
        headers: { Accept: "application/json", "Content-Type": "application/json" },
        body: JSON.stringify({
          access_token: pendingAuthLink.accessToken,
          refresh_token: pendingAuthLink.refreshToken,
          password: password
        })
      });
      if (!response.ok) throw new Error(await responseError(response, "Could not save your password"));
      pendingAuthLink = null;
      $("#set-password-form").reset();
      $("#set-password-dialog").close();
      notify("Password saved. You are signed in.");
      mfaStatus = null;
      apiOffset = 0;
      apiError = "";
      await loadOpportunities();
    } catch (error) {
      feedback.textContent = error instanceof TypeError
        ? "Could not reach the sign-in service."
        : error.message;
    } finally {
      submit.disabled = false;
    }
  });

  var authLink = readAuthLink();
  if (authLink && authLink.error) {
    apiError = "That email link did not work: " + authLink.error
      + ". Ask an admin for a new invite, or use Forgot password to get a new link.";
    renderOpportunities();
  } else {
    if (authLink) openSetPassword(authLink);
    void loadOpportunities();
  }
})();
