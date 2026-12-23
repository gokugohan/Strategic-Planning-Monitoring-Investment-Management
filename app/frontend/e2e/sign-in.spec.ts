import { expect, test } from "@playwright/test";

import { fillSignIn, signIn, start } from "./helpers";

test("a wrong password is refused, the right one opens the overview", async ({ browser }) => {
  const page = await start(browser);
  await fillSignIn(page, "me", "not-the-password");
  await expect(page.getByRole("alert").filter({ hasText: /\w/ }).first()).toBeVisible();
  await expect(page).toHaveURL(/\/login$/);
  await fillSignIn(page, "me");
  await page.waitForURL("**/overview");
  await expect(page.getByRole("link", { name: "Budget" }).first()).toBeVisible();
});

test("pages need a sign-in", async ({ browser }) => {
  const page = await start(browser);
  await page.goto("/budget");
  await expect(page).toHaveURL(/\/login/);
});

test("the pages follow the language chosen, also after the next sign-in", async ({ browser }) => {
  const page = await signIn(browser, "auditor");
  await page.goto("/appraisal/proposals");
  const heading = page.getByRole("heading", { level: 1 });
  for (const [locale, title] of [
    ["pt", "Propostas de Projeto"],
    ["en", "Project Proposals"],
    ["tet", "Proposta Projetu"],
  ]) {
    await page.locator("button[aria-expanded]", { hasText: /^(en|pt|tet)$/i }).click();
    await page.locator(`button[lang=${locale}]`).click();
    await expect(heading).toHaveText(title);
    await expect(page.locator("html")).toHaveAttribute("lang", locale);
  }
  const again = await signIn(browser, "auditor");
  await again.goto("/appraisal/proposals");
  await expect(again.getByRole("heading", { level: 1 })).toHaveText("Proposta Projetu");
});
