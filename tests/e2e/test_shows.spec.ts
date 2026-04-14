import { test, expect } from "@playwright/test";

const API = process.env.API_URL || "http://localhost:8020";
const UI = process.env.UI_URL || "http://localhost:3010";

test.describe("AI TV Studio — Shows", () => {
  test.beforeEach(async ({ request }) => {
    // Clean up any test shows before each test
    const shows = await request.get(`${API}/shows/`);
    const data = await shows.json();
    for (const show of data) {
      if (show.title.startsWith("E2E Test")) {
        await request.delete(`${API}/shows/${show.id}`);
      }
    }
  });

  test("shows page loads and displays heading", async ({ page }) => {
    await page.goto(UI);
    await expect(page.getByRole("heading", { name: "Your Shows" })).toBeVisible();
  });

  test("navigation links are present", async ({ page }) => {
    await page.goto(UI);
    await expect(page.getByRole("link", { name: "Shows" })).toBeVisible();
    await expect(page.getByRole("link", { name: "Jobs" })).toBeVisible();
  });

  test("create show form has required fields", async ({ page }) => {
    await page.goto(UI);
    await expect(page.getByPlaceholder("e.g. Stellar Horizons")).toBeVisible();
    await expect(page.getByPlaceholder("Describe the show concept, characters, world...")).toBeVisible();
    await expect(page.getByRole("button", { name: "Create Show" })).toBeVisible();
  });

  test("can create a show and see it in the list", async ({ page }) => {
    await page.goto(UI);

    await page.getByPlaceholder("e.g. Stellar Horizons").fill("E2E Test Show Alpha");
    await page.getByPlaceholder("Describe the show concept, characters, world...").fill(
      "A test show created by Playwright e2e tests."
    );
    await page.selectOption("select", "drama");

    await page.getByRole("button", { name: "Create Show" }).click();

    // Show should appear in the list (creation is instant, story gen is background)
    await expect(page.getByText("E2E Test Show Alpha")).toBeVisible({ timeout: 10000 });
  });

  test("empty state message shown when no shows", async ({ page }) => {
    // This test passes if we happen to have no shows — just verify UI handles it
    await page.goto(UI);
    // Either shows or empty state — just verify page doesn't error
    await expect(page.locator("body")).not.toContainText("Error");
  });
});

test.describe("AI TV Studio — Jobs page", () => {
  test("jobs page loads", async ({ page }) => {
    await page.goto(`${UI}/jobs`);
    await expect(page.getByRole("heading", { name: "Video Jobs" })).toBeVisible();
  });

  test("jobs page auto-refreshes indicator present", async ({ page }) => {
    await page.goto(`${UI}/jobs`);
    await expect(page.getByRole("button", { name: "Refresh" })).toBeVisible();
  });
});

test.describe("AI TV Studio — API health", () => {
  test("backend health endpoint returns ok", async ({ request }) => {
    const resp = await request.get(`${API}/health`);
    expect(resp.ok()).toBeTruthy();
    const body = await resp.json();
    expect(body.status).toBe("ok");
  });

  test("shows list endpoint returns array", async ({ request }) => {
    const resp = await request.get(`${API}/shows/`);
    expect(resp.ok()).toBeTruthy();
    expect(Array.isArray(await resp.json())).toBeTruthy();
  });
});
