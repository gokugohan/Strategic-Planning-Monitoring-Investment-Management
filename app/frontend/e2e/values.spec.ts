import { expect, test } from "@playwright/test";

import { choose, signIn } from "./helpers";

// A period without a value yet, also when a failed test is run again.
const year = () => String(2000 + Math.floor(Math.random() * 20));

test("a value is entered and counts once another person approved it", async ({ browser }) => {
  const value = `6${Math.floor(Math.random() * 10)}.${11 + Math.floor(Math.random() * 80)}`;
  const provider = await signIn(browser, "dataentry");
  await provider.goto("/monitoring/progress");
  await provider.locator("tr", { hasText: "Primary healthcare" }).getByRole("button").first().click();
  await provider.fill("#src-year", year());
  await provider.fill("#src-value", value);
  await provider.getByRole("button", { name: "Save", exact: true }).click();
  await expect(provider.getByText("Recorded and sent for review.")).toBeVisible();

  await provider.goto("/monitoring/review");
  await expect(provider.getByText("Your role does not review indicator values.")).toBeVisible();

  const reviewer = await signIn(browser, "mpie");
  await reviewer.goto("/monitoring/review");
  const row = reviewer.locator("tr", { hasText: String(Number(value)) });
  await row.getByRole("checkbox").check();
  await expect(reviewer.getByRole("button", { name: "Return for correction" })).toBeDisabled();
  await reviewer.getByRole("button", { name: "Approve", exact: true }).click();
  await expect(reviewer.getByRole("status").filter({ hasText: "Approved: 1" })).toBeVisible();
  await expect(row).toHaveCount(0);
});

test("a record made offline is kept and sent when the connection returns", async ({ browser }) => {
  const page = await signIn(browser, "dataentry");
  await page.goto("/monitoring/collect");
  await expect(page.locator("#src-indicator option", { hasText: "IND-MMR" })).toBeAttached();
  await page.waitForFunction(async () => {
    const shell = (await caches.keys()).find((k) => k.startsWith("spimis-shell"));
    if (!shell || !navigator.serviceWorker.controller) return false;
    return (await (await caches.open(shell)).keys()).some((r) => r.url.endsWith("/monitoring/collect"));
  });
  await page.waitForTimeout(2000); // the program files follow the page
  await page.context().setOffline(true);
  await page.reload();
  await choose(page, "#src-indicator", "IND-MMR");
  await page.fill("#src-year", year());
  await page.fill("#src-value", "181.18");
  await page.locator("form button[type=submit]").click();
  await expect(page.locator("td", { hasText: "181.18" })).toBeVisible();
  await page.reload();
  await expect(page.locator("td", { hasText: "181.18" })).toBeVisible();
  await page.context().setOffline(false);
  await expect(page.getByText("Records sent: 1")).toBeVisible({ timeout: 40_000 });
});
