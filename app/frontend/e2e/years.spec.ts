import { expect, test } from "@playwright/test";

import { signIn } from "./helpers";

test("the chosen year stays between pages, in the address and after a refresh", async ({ browser }) => {
  const page = await signIn(browser, "mpie");
  const year = page.getByLabel("Year", { exact: true });
  await page.goto("/budget");
  await expect(year).toHaveValue("");
  await year.selectOption("2026");
  await expect(page).toHaveURL(/\/budget\?year=2026$/);
  await expect(page.locator("tbody tr").first()).toContainText("2026");

  await page.locator('a.side-link[href="/monitoring/progress"]').click();
  await expect(page).toHaveURL(/\/monitoring\/progress\?year=2026$/);
  await expect(year).toHaveValue("2026");
  await page.reload();
  await expect(year).toHaveValue("2026");

  await page.goto("/monitoring/progress?year=2024");
  await expect(page.locator("tr", { hasText: "IND-MMR" })).toContainText("115 (2024)");
  await page.goto("/budget?year=2010");
  await expect(page.getByText("No budget lines for 2010.")).toBeVisible();

  await year.selectOption({ label: "Latest data" });
  await expect(page).toHaveURL(/\/budget$/);
  await page.locator('a.side-link[href="/overview/sectors"]').click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Sectors");
  await expect(year).toHaveValue("");
});

test("two years are compared, and lower can be better", async ({ browser }) => {
  const page = await signIn(browser, "mpie");
  await page.locator('a.side-link[href="/overview/compare"]').click();
  await page.getByLabel("First year").selectOption("2023");
  await expect(page).toHaveURL(/a=2023/);
  await page.getByLabel("Second year").selectOption("2024");
  await expect(page).toHaveURL(/b=2024/);
  const row = page.locator("tr", { hasText: "Maternal mortality" });
  await expect(row).toContainText("lower is better");
  await expect(row).toContainText("-13");
  await expect(row).toContainText("Better");
  await expect(page.locator("tr", { hasText: "Allocated" })).toContainText("+18.5%");
  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "XLSX" }).click();
  expect((await download).suggestedFilename()).toBe("2023-2024.xlsx");
});
