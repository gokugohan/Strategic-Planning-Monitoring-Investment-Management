import { expect, test } from "@playwright/test";

import { signIn } from "./helpers";

test("a half-filled form is not lost without asking", async ({ browser }) => {
  const page = await signIn(browser, "planner");
  await page.goto("/appraisal/proposals");
  await page.getByRole("button", { name: "New proposal" }).click();
  await page.fill("#proposal-title", "Half a proposal");

  const menu = page.locator("aside a[href='/budget']");
  await menu.click();
  const dialog = page.getByRole("dialog", { name: "Leave without saving?" });
  await dialog.getByRole("button", { name: "Cancel" }).click();
  await expect(page.locator("#proposal-title")).toHaveValue("Half a proposal");

  await menu.click();
  await dialog.getByRole("button", { name: "Leave without saving" }).click();
  await page.waitForURL("**/budget");
});

test("a list that cannot be loaded says so and can be tried again", async ({ browser }) => {
  const page = await signIn(browser, "planner");
  const broken = "**/api/projects/?*";
  await page.route(broken, (route) => route.fulfill({ status: 500, body: "{}" }));
  await page.goto("/implementation/projects");
  const retry = page.getByRole("button", { name: "Try again" });
  await expect(retry).toBeVisible();
  await page.unroute(broken);
  await retry.click();
  await expect(retry).toHaveCount(0);
});

test("the guide opens in the language of the screen", async ({ browser }) => {
  const page = await signIn(browser, "dataentry");
  await page.locator("a[href='/help']").first().click();
  for (const [locale, title] of [
    ["pt", "Guia do utilizador do SPIMIS"],
    ["tet", "Gia ba uzuáriu SPIMIS nian"],
    ["en", "SPIMIS user guide"],
  ]) {
    await page.locator("button[aria-expanded]", { hasText: /^(en|pt|tet)$/i }).click();
    await page.locator(`button[lang=${locale}]`).click();
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(title);
    await expect(page.locator(".guide")).toHaveAttribute("lang", locale);
  }
});
