const { test, expect } = require("@playwright/test");

const emptyWorkspace = {
  documents: [], budgets: [], submissions: [], correspondence: [],
  portal_url: null, obligations: [],
};
const profile = {
  legal_name: "Brave Like Me Foundation",
  mission: "Creates moments of uninhibited joy for children with complex medical conditions.",
  ein: "", address: {}, contact: {}, programs: [], standard_answers: {},
};

test("application content workspace loads and saves a versioned narrative", async ({ page }) => {
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  let savedNarrative = null;

  await page.route("**/api/applications/42/workspace", route =>
    route.fulfill({ json: { documents: [], budgets: [], submissions: [], correspondence: [], portal_url: null, obligations: [] } })
  );
  await page.route("**/api/applications/42/readiness", route => route.fulfill({json:{application_id:42,ready:false,checks:[{key:"organization_legal_name",label:"Organization legal name",passed:true},{key:"budget",label:"Application budget",passed:false}],blockers:[{key:"budget",label:"Application budget"}]}}));
  await page.route("**/api/applications/organization-profile", route =>
    route.fulfill({ json: profile })
  );
  await page.route("**/api/applications/42/narratives", async route => {
    if (route.request().method() === "PUT") {
      savedNarrative = route.request().postDataJSON();
      return route.fulfill({ status: 200, json: { id: 7, version: 1 } });
    }
    return route.fulfill({ json: { items: [] } });
  });
  await page.route("**/api/applications/42/review", route =>
    route.fulfill({ json: { items: [] } })
  );
  await page.route("**/api/applications/42/readiness", route => route.fulfill({json:{application_id:42,ready:false,checks:[],blockers:[]}}));

  await page.goto("/");
  await page.evaluate(() => window.openApplicationWorkspace(42));

  await expect(page.getByRole("heading", { name: "Reusable organization profile" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Application narrative" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Internal review and approval" })).toBeVisible();

  await page.getByLabel("statement of need").fill("Children with complex medical conditions need joyful experiences.");
  await page.getByRole("button", { name: "Save narrative version" }).click();
  await expect.poll(() => savedNarrative).not.toBeNull();
  expect(savedNarrative.sections.statement_of_need).toContain("joyful experiences");
  expect(errors).toEqual([]);
});

test("review UI sends an explicit review decision and comments", async ({ page }) => {
  let submittedReview = null;
  await page.route("**/api/applications/42/workspace", route =>
    route.fulfill({ json: { documents: [], budgets: [], submissions: [], correspondence: [], portal_url: null, obligations: [] } })
  );
  await page.route("**/api/applications/42/readiness", route => route.fulfill({json:{application_id:42,ready:false,checks:[{key:"organization_legal_name",label:"Organization legal name",passed:true},{key:"budget",label:"Application budget",passed:false}],blockers:[{key:"budget",label:"Application budget"}]}}));
  await page.route("**/api/applications/organization-profile", route =>
    route.fulfill({ json: profile })
  );
  await page.route("**/api/applications/42/narratives", route =>
    route.fulfill({ json: { items: [] } })
  );
  await page.route("**/api/applications/42/review", async route => {
    if (route.request().method() === "POST") {
      submittedReview = route.request().postDataJSON();
      return route.fulfill({ status: 201, json: { id: 8, decision: "changes_requested" } });
    }
    return route.fulfill({ json: { items: [] } });
  });

  await page.goto("/");
  await page.evaluate(() => window.openApplicationWorkspace(42));

  await expect(page.getByRole("heading", { name: "Internal review and approval" })).toBeVisible();
  await page.getByLabel("Decision").selectOption("changes_requested");
  await page.getByLabel("Reviewer comments").fill("Please clarify the outcome measures.");
  await page.getByRole("button", { name: "Record review decision" }).click();
  await expect.poll(() => submittedReview).not.toBeNull();
  expect(submittedReview).toEqual({
    decision: "changes_requested",
    comments: "Please clarify the outcome measures.",
  });
});

test("readiness checklist displays blockers returned by the API", async ({ page }) => {
  await page.route("**/api/applications/42/workspace", route =>
    route.fulfill({ json: emptyWorkspace })
  );
  await page.route("**/api/applications/organization-profile", route =>
    route.fulfill({ json: profile })
  );
  await page.route("**/api/applications/42/narratives", route =>
    route.fulfill({ json: { items: [] } })
  );
  await page.route("**/api/applications/42/review", route =>
    route.fulfill({ json: { items: [] } })
  );
  await page.route("**/api/applications/42/readiness", route =>
    route.fulfill({ json: { application_id: 42, ready: false, checks: [
      { key: "organization_legal_name", label: "Organization legal name", passed: true },
      { key: "budget", label: "Application budget", passed: false }
    ], blockers: [{ key: "budget", label: "Application budget" }] } })
  );
  await page.goto("/");
  await page.evaluate(() => window.openApplicationWorkspace(42));
  await expect(page.getByRole("heading", { name: "Application readiness" })).toBeVisible();
  await expect(page.getByText("Application is not ready: 1 item(s) need attention.")).toBeVisible();
  await expect(page.getByText("Application budget")).toBeVisible();
});

test("automatically found portal link is prefilled and labelled", async ({ page }) => {
  await page.route("**/api/applications/42/workspace", route =>
    route.fulfill({ json: { ...emptyWorkspace, portal_url: "https://funder.example/apply?a=1&b=2", portal_url_source: "automatic" } })
  );
  await page.route("**/api/applications/42/readiness", route => route.fulfill({json:{application_id:42,ready:false,checks:[],blockers:[]}}));
  await page.route("**/api/applications/organization-profile", route => route.fulfill({ json: profile }));
  await page.route("**/api/applications/42/narratives", route => route.fulfill({ json: { items: [] } }));
  await page.route("**/api/applications/42/review", route => route.fulfill({ json: { items: [] } }));

  await page.goto("/");
  await page.evaluate(() => window.openApplicationWorkspace(42));

  await expect(page.getByLabel("Official application portal URL")).toHaveValue("https://funder.example/apply?a=1&b=2");
  await expect(page.getByText("Found automatically.")).toBeVisible();
});
