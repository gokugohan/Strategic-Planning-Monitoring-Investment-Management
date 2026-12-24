import { expect, test } from "@playwright/test";

import { signIn } from "./helpers";

test("anyone finds an indicator and learns what the figures mean", async ({ browser }) => {
  // A national planner decides what is public.
  const planner = await signIn(browser, "mpie");
  for (const n of [0, 1]) {
    await planner.goto("/planning/indicators");
    await planner.locator("main a[href^='/planning/indicators/']").nth(n).click();
    const isPublic = planner.locator("#is-public");
    await isPublic.click();
    await expect(isPublic).toBeChecked();
    await planner.reload();
    await expect(isPublic).toBeChecked();
  }

  const context = await browser.newContext({ viewport: { width: 390, height: 800 } });
  const page = await context.newPage();
  await page.goto("/public");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Development results of Timor-Leste");

  // The search leaves one indicator, and its page opens.
  const rows = page.locator("section li");
  await expect(rows.first()).toBeVisible();
  const all = await rows.count();
  const name = (await rows.last().getByRole("link").innerText()).trim();
  await page.getByLabel("Search indicators").fill(name);
  await expect(rows).toHaveCount(1);
  expect(all).toBeGreaterThan(1);
  await rows.getByRole("link").click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(name);

  // On a phone the menu opens, and closes after a choice.
  const menu = page.getByRole("button", { name: "Menu" });
  await menu.click();
  await page.locator("#public-menu").getByRole("link", { name: "About the figures" }).click();
  await expect(page).toHaveURL(/\/public\/about$/);
  await expect(page.getByRole("heading", { name: "Privacy" })).toBeVisible();
  await expect(menu).toHaveAttribute("aria-expanded", "false");

  await page.getByLabel("Language").selectOption("pt");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Sobre os números");
});
