import { readFileSync } from "node:fs";
import { expect, test } from "@playwright/test";
import { newMember, signIn } from "./helpers";

test("Account: download my data, then delete the account", async ({ page }) => {
  await signIn(page, newMember().links[0]);
  await page.getByRole("button", { name: "Account" }).click();
  const panel = page.getByRole("dialog", { name: "Account" });
  await expect(panel.locator("h2")).toHaveText("Your data");

  const [file] = await Promise.all([page.waitForEvent("download"), panel.getByRole("button", { name: /Download/ }).click()]);
  expect(file.suggestedFilename()).toBe("my-stash.json");
  const data = JSON.parse(readFileSync((await file.path())!, "utf8"));
  expect(data.saves).toHaveLength(17);

  const del = panel.getByRole("button", { name: "Delete" });
  await expect(del).toBeDisabled();
  await page.fill("#delete-confirm", "delete my stash");          // any case
  await expect(del).toBeEnabled();
  await del.click();
  await expect(page).toHaveURL(/\/data-deletion\?done=1$/);
  await expect(page.locator(".done")).toContainText("Your account is deleted");

  await page.goto("/app/");                                        // signed out: the stored session is gone
  await expect(page.locator(".shelf .reel")).toHaveCount(0);
});

test("the legal pages are reachable from the app", async ({ page }) => {
  await signIn(page, newMember().links[0]);
  await page.fill("#q", "/account");
  await page.keyboard.press("Enter");
  const panel = page.getByRole("dialog", { name: "Account" });
  await expect(panel.getByRole("link", { name: "Privacy policy" })).toHaveAttribute("href", "/privacy");
  await page.goto("/privacy");
  await expect(page.locator("h1")).toHaveText("Privacy policy");
});
