// Run: node tests/pipeline_view_test.js — the Grant pipeline tab matches the agreed layout and copy.
const fs = require("node:fs"), vm = require("node:vm"), assert = require("node:assert/strict");
const SRC = fs.readFileSync(__dirname + "/../public/pipeline.js", "utf8");
function boot({ signedIn = true, role = "grant_writer", data }) {
  const urls = [], handlers = {}, navigation = { href: "https://grants.example/?cycle=2027#pipeline", assigned: "" };
  class TestURL extends URL { static createObjectURL() {} }
  const el = () => ({ innerHTML: "", hidden: true, dataset: {}, addEventListener(t, f) { handlers[t] = f; }, querySelector() { return body; }, querySelectorAll() { return []; }, showModal() { this.open = true; }, close() { this.open = false; }, hasAttribute: () => false });
  const body = el(), root = el(), out = el(), dlg = el(); out.hidden = !signedIn;
  const D = Object.assign({ me: { id: "u", email: "a@b.c", role }, summary: EMPTY, grants: { items: [], total: 0 }, tasks: { items: [] } }, data);
  const ctx = { window: { GRANT_API_BASE: "/api", location: { get href() { return navigation.href; }, assign(value) { navigation.assigned = value; } } }, Intl, Promise, Date, Number, String, Object, JSON, Math, URL: TestURL, FormData: class { forEach() {} }, setTimeout, clearTimeout, alert() {}, MutationObserver: class { observe() {} },
    document: { getElementById: id => (id === "pipeline" ? root : id === "api-signout" ? out : id === "pl-dialog" ? dlg : null), querySelector: () => null, createElement: () => el(), body: el() },
    fetch: async u => { urls.push(u); const k = u.replace("/api/pipeline", "").split("?")[0].replace(/^\//, "");
      if (!signedIn) return { ok: false, status: 401, json: async () => ({ detail: "Not signed in" }) };
      const r = k === "me" ? D.me : k === "summary" ? D.summary : k === "grants" ? D.grants : k === "tasks" ? D.tasks : {}; return { ok: true, status: 200, json: async () => r }; } };
  vm.createContext(ctx); vm.runInContext(SRC, ctx);
  return { body, root, urls, navigation, click: dataset => handlers.click({ target: { closest: () => ({ dataset, hasAttribute: () => false, id: dataset.id || "" }) } }), change: (id, value) => handlers.change({ target: { id, value, dataset: {} } }), wait: () => new Promise(r => setTimeout(r, 40)) };
}
const EMPTY = { total_grants: 0, upcoming: [], cycles: [], stages: Array.from({ length: 9 }, (_, i) => ({ stage: i, count: 0, amount: 0 })), programs: ["Brave Friends", "Brave Pets", "Brayden’s Books", "General/Other"].map(p => ({ program: p, amount: 0 })),
  open_total: 0, open_count: 0, active_awards: 0, active_count: 0, applications_in_progress: 0, applications_amount: 0, tasks_due_soon: 0, tasks_due_today: 0, tasks_open: 0 };
const text = html => html.replace(/<[^>]+>/g, " ").replace(/&amp;/g, "&").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/\s+/g, " ");
const inOrder = (haystack, needles) => { let at = 0; for (const n of needles) { const i = haystack.indexOf(n, at); assert.ok(i >= 0, `missing or out of order: "${n}"`); at = i + n.length; } };

(async () => {
  // 1. the empty tab reads exactly as designed, in order
  let t = boot({}); await t.wait(); let h = t.body.innerHTML, plain = text(h);
  assert.equal(t.root.hidden, false);
  inOrder(plain, ["Grant pipeline", "A clear view of every opportunity. A thoughtful path to lasting impact.", "Export", "Add grant",
    "Open pipeline", "$0", "0 grants across the pipeline", "Active awards", "$0", "0 grants making an impact", "Applications in progress", "0", "$0 in potential funding",
    "Tasks due soon", "0", "0 due today · 0 open tasks", "Your grant landscape", "· 0 grants", "All programs", "Books", "Pets", "Friends", "General/Other", "All cycles",
    "The grant lifecycle", "From the first possibility to continued partnership.", "9 stages", "Select a stage to explore its grants",
    "01", "New Suspects", "$0", "0 grants", "02", "Prospects", "03", "Qualified", "04", "LOI and/or Application", "05", "Final Presentation", "06", "Award Notification", "Close Win/Loss", "$0", "0 grants",
    "Awarded grants", "07", "Grant Setup", "08", "Grant Activation", "09", "Stewardship & Reporting", "$0", "0 grants",
    "Stage colors match the key · shape shows the lifecycle", "Stage guide", "Your next steps", "A little progress, every day.", "Add task", "You’re all caught up.", "Add a task to plan what comes next.",
    "0 open tasks · by due date", "View all", "Open pipeline by program", "Where the next possibilities are growing.", "No open funding in this view.", "Change your filters to see the program mix.",
    "Share of open funding · select a program to filter", "On the horizon", "Upcoming deadlines for qualified opportunities.", "All opportunities", "No upcoming deadlines in this view."]);
  assert.ok(!/NaN|undefined|\[object/.test(h), "no NaN/undefined");
  assert.equal((h.match(/class="gp-stage"/g) || []).length, 9, "nine stages");
  assert.ok(!/sample|demo|illustrat/i.test(plain), "no mock-data wording");
  // the hourglass narrows to Award Notification then widens
  const inset = [...h.matchAll(/--a:([\d.]+)%/g)].map(m => Number(m[1]));
  assert.equal(inset.length, 9); assert.equal(inset.indexOf(Math.max(...inset)), 5, "narrowest at Award Notification"); assert.ok(inset[8] < inset[5] && inset[0] === 0);

  // 2. real numbers flow through
  const stages = [[2, 55000], [2, 85000], [1, 75000], [1, 120000], [1, 250000], [2, 110000], [1, 50000], [1, 90000], [1, 20000]].map(([count, amount], i) => ({ stage: i, count, amount }));
  const data = { summary: { ...EMPTY, total_grants: 12, stages, open_total: "665000", open_count: 9, active_awards: "160000", active_count: 3, applications_in_progress: 1, applications_amount: "120000", tasks_due_soon: 3, tasks_due_today: 1, tasks_open: 4, cycles: ["2026", "2027"],
      programs: [{ program: "Brave Friends", amount: 145000 }, { program: "Brave Pets", amount: 115000 }, { program: "Brayden’s Books", amount: 325000 }, { program: "General/Other", amount: 80000 }],
      upcoming: [{ opportunity_id: 7, title: "Pet <Fund>", funder: "Demo Trust", deadline: "2026-12-01", stage: 2 }] },
    tasks: { items: [{ id: 1, title: "Call funder", due: "2020-01-01", done: false, opportunity_id: 7, opportunity_title: "Pet <Fund>" }] },
    grants: { items: [{ opportunity_id: 7, title: "Pet <Fund>", funder: "Demo Trust", program: "Brave Pets", stage: 5, outcome: "pending", award_amount: "110000", deadline: "2026-12-01", version: 2 }], total: 1 } };
  t = boot({ data }); await t.wait(); h = t.body.innerHTML; plain = text(h);
  inOrder(plain, ["Open pipeline", "$665,000", "9 grants across the pipeline", "Active awards", "$160,000", "3 grants making an impact", "Applications in progress", "1", "$120,000 in potential funding", "Tasks due soon", "3", "1 due today · 4 open tasks", "· 12 grants"]);
  inOrder(plain, ["Open pipeline by program", "Books", "$325,000 · 49%", "Friends", "Pets", "General/Other", "Share of open funding"]);
  inOrder(plain, ["On the horizon", "Pet <Fund>", "2026-12-01", "Demo Trust · Qualified"]);
  assert.ok(h.includes("Pet &lt;Fund&gt;") && !h.includes("Pet <Fund>"), "escaped"); assert.ok(h.includes("pl-late"), "overdue task flagged"); assert.ok(h.includes("4 open tasks · by due date"));
  assert.ok(h.includes('<option value="2027">2027</option>') && h.includes("<option value=\"Brayden’s Books\">Books</option>"), "filters list real cycles and short program names");
  // 3. selecting a stage opens Opportunities with the matching filter selected
  t.click({ stage: "5" }); await t.wait();
  assert.equal(t.navigation.assigned, "https://grants.example/?cycle=2027&stage=5#opportunities-section");
  assert.ok(!t.urls.some(u => u.includes("/pipeline/grants?")), "stage navigation does not fetch the old inline stage panel");
  // Filter changes in the pipeline still work independently.
  t.navigation.assigned = "";
  t.change("pl-cycle", "2027"); await t.wait(); assert.ok(t.urls.some(u => u.includes("/pipeline/summary?") && u.includes("cycle=2027")), "cycle filter reaches the summary");
  t.click({ program: "Brave Pets" }); await t.wait(); assert.ok(t.urls.some(u => u.includes("program=Brave%20Pets") && u.includes("cycle=2027")), "program share filters the view");
  // 4. roles and sign-in
  t = boot({ role: "viewer", data }); await t.wait(); plain = text(t.body.innerHTML);
  assert.ok(plain.includes("Export") && !plain.includes("Add grant") && !plain.includes("Add task"), "viewers can read and export, not add");
  t = boot({ role: "contributor", data }); await t.wait(); plain = text(t.body.innerHTML); assert.ok(plain.includes("Add grant") && plain.includes("Add task"));
  t = boot({ signedIn: false }); await t.wait(); assert.ok(t.root.hidden === true || /Sign in with your organization account/.test(t.body.innerHTML), "signed out never shows data");
  console.log("Grant pipeline tab: layout, copy, order, hourglass shape, numbers, filters, stage selection, and roles all check out");
})().catch(e => { console.error(e); process.exit(1); });
