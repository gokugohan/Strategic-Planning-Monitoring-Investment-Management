import { expect, test } from "@playwright/test";

import { choose, signIn } from "./helpers";

test("a proposal is submitted, sent back, corrected and finally approved", async ({ browser }) => {
  test.setTimeout(180_000);
  const code = `E2E-${Date.now()}`;

  const author = await signIn(browser, "planner");
  await author.goto("/appraisal/proposals");
  await author.getByRole("button", { name: "New proposal" }).click();
  await author.fill("#proposal-code", code);
  await author.fill("#proposal-title", `Road ${code}`);
  await choose(author, "#proposal-ministry", "Plan");
  await author.fill("#proposal-cost", "250000");
  await author.fill("#proposal-latitude", "-8.556");
  await author.fill("#proposal-longitude", "125.56");
  await author.getByRole("button", { name: "Create", exact: true }).click();
  const row = author.locator("tr", { hasText: code });
  await row.getByRole("button", { name: "Submit for review" }).click();
  await expect(row).toContainText("Submitted");
  // All of it can be read from the list, with its place on a map.
  await row.getByRole("link", { name: `Road ${code}` }).click();
  await expect(author.getByRole("heading", { level: 1 })).toContainText(`Road ${code}`);
  await expect(author.getByRole("region", { name: "Map of the location" })).toBeVisible();
  await author.goBack();
  // Submitted: the author can neither change nor decide it.
  await expect(row.getByRole("button")).toHaveCount(0);

  /** Opens the proposal in the Reviewer Hub and returns the button of a step. */
  const hub = async (account: string, step: string) => {
    const page = await signIn(browser, account);
    await page.goto("/appraisal/reviews");
    await page.locator("button.list-group-item", { hasText: code }).click();
    return { page, button: page.locator("button.btn", { hasText: step }) };
  };
  const status = async (text: string) => {
    await expect(async () => {
      await author.reload();
      await expect(row).toContainText(text, { timeout: 4000 });
    }).toPass({ timeout: 20_000 });
  };

  const technical = await hub("reviewer", "Begin technical review");
  await technical.button.click();
  await status("Technical Review");

  const back = await hub("reviewer", "Request revision (technical)");
  await expect(back.button).toBeDisabled(); // needs a comment
  await back.page.fill("#review-comment", "State the length of the road.");
  await back.button.click();
  await status("Revision Requested");
  await row.getByRole("button", { name: "Edit" }).click();
  await expect(author.getByText("State the length of the road.").first()).toBeVisible();
  await author.fill("#proposal-description", "The road is 12 km long.");
  await author.getByRole("button", { name: "Save", exact: true }).click();
  await expect(author.getByText("Changes saved.")).toBeVisible();
  await row.getByRole("button", { name: "Resubmit" }).click();
  await expect(row).toContainText("Submitted");

  for (const [account, step, next] of [
    ["reviewer", "Begin technical review", "Technical Review"],
    ["reviewer", "Pass technical review", "Financial Review"],
    ["approver", "Pass financial review", "Final Approval"],
  ]) {
    await (await hub(account, step)).button.click();
    await status(next);
  }

  // The reviewer cannot give the final approval; the Approver can.
  const reviewer = await signIn(browser, "reviewer");
  await reviewer.goto("/appraisal/proposals");
  await expect(reviewer.locator("tr", { hasText: code })).toBeVisible();
  await expect(reviewer.locator("tr", { hasText: code }).getByRole("button")).toHaveCount(0);
  await (await hub("approver", "Approve")).button.click();
  await status("Approved");
});
