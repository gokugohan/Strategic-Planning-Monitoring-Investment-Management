import { expect, type Browser, type Page } from "@playwright/test";

/** Opens the sign-in page in the given language, without the welcome notice. */
export async function start(browser: Browser, locale = "en"): Promise<Page> {
  const context = await browser.newContext();
  await context.addInitScript((l) => {
    localStorage.setItem("spimis_hide_info", "true");
    if (!localStorage.getItem("spimis_locale")) localStorage.setItem("spimis_locale", l);
  }, locale);
  const page = await context.newPage();
  await page.goto("/login");
  return page;
}

/** Signs a demo account in, in its own browser context. */
export async function signIn(browser: Browser, name: string, locale = "en"): Promise<Page> {
  const page = await start(browser, locale);
  await fillSignIn(page, name);
  await page.waitForURL("**/overview");
  return page;
}

export async function fillSignIn(page: Page, name: string, password = "password") {
  await page.fill("#emailInput", `${name}@spimis.tl`);
  await page.fill("#passwordInput", password);
  await page.click("button[type=submit]");
}

export async function choose(page: Page, select: string, label: string) {
  const option = page.locator(`${select} option`, { hasText: label }).first();
  await expect(option).toBeAttached();
  await page.selectOption(select, (await option.getAttribute("value"))!);
}
