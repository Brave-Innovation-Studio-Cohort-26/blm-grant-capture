const { test, expect } = require("@playwright/test");

const FACTOR_ID = "22222222-2222-4222-8222-222222222222";

async function mockAuthApi(page, { factorEnrolled }) {
  const state = {
    authenticated: false,
    aal2: false,
    factorEnrolled,
    opportunityRequests: 0,
  };

  await page.route("**/api/**", async route => {
    const request = route.request();
    const url = new URL(request.url());
    const path = url.pathname;
    const method = request.method();

    if (path === "/api/auth/login" && method === "POST") {
      state.authenticated = true;
      return route.fulfill({ json: { id: "user-id", aal: "aal1" } });
    }
    if (path === "/api/auth/mfa" && method === "GET") {
      if (!state.authenticated) return route.fulfill({ status: 401, json: { detail: "Sign in." } });
      return route.fulfill({
        json: {
          aal: state.aal2 ? "aal2" : "aal1",
          factors: state.factorEnrolled
            ? [{
                id: FACTOR_ID,
                friendly_name: "Test authenticator",
                status: state.aal2 || factorEnrolled ? "verified" : "unverified",
              }]
            : [],
        },
      });
    }
    if (path === "/api/auth/mfa/enroll" && method === "POST") {
      state.factorEnrolled = true;
      return route.fulfill({
        json: {
          factor_id: FACTOR_ID,
          qr_code: "data:image/svg+xml;base64,PHN2Zy8+",
          secret: "test-enrollment-secret",
        },
      });
    }
    if (path === "/api/auth/mfa/verify" && method === "POST") {
      state.aal2 = true;
      state.factorEnrolled = true;
      return route.fulfill({ json: { aal: "aal2" } });
    }
    if (path === "/api/opportunities") {
      state.opportunityRequests += 1;
      return route.fulfill({ json: { items: [], total: 0, limit: 10, offset: 0 } });
    }
    if (path === "/api/ingestion-runs/summary") {
      return route.fulfill({ json: { counts: {} } });
    }
    return route.fulfill({ json: { items: [], total: 0, counts: {} } });
  });

  return state;
}

async function signIn(page) {
  await page.goto("/");
  await page.locator("#api-email").fill("admin@example.org");
  await page.locator("#api-password").fill("placeholder-password");
  await page.getByRole("button", { name: "Sign in" }).click();
}

test("AAL1 sessions with an enrolled factor must verify before grant data loads", async ({ page }) => {
  const state = await mockAuthApi(page, { factorEnrolled: true });

  await signIn(page);
  await expect(page.locator("#api-mfa-panel")).toBeVisible();
  await expect(page.locator("#api-mfa-message")).toContainText("Enter a code");
  expect(state.opportunityRequests).toBe(0);

  await page.getByLabel("6-digit authenticator code").fill("123456");
  await page.getByRole("button", { name: "Verify code" }).click();
  await expect.poll(() => state.opportunityRequests).toBe(1);
  await expect(page.locator("#api-mfa-panel")).toBeHidden();
});

test("a user can enroll a TOTP factor and verify it to reach AAL2", async ({ page }) => {
  const state = await mockAuthApi(page, { factorEnrolled: false });

  await signIn(page);
  await page.getByRole("button", { name: "Set up an authenticator" }).click();
  await expect(page.locator("#api-mfa-enrollment")).toBeVisible();
  await expect(page.locator("#api-mfa-secret")).toHaveText("test-enrollment-secret");

  await page.getByLabel("6-digit authenticator code").fill("123456");
  await page.getByRole("button", { name: "Verify code" }).click();
  await expect.poll(() => state.opportunityRequests).toBe(1);
  await expect(page.locator("#api-mfa-panel")).toBeHidden();
});
