import { expect, expectAccessible, expectNoSidewaysScroll, test } from "./helpers";

test("every component works in every state", async ({ page }) => {
  await page.goto("/dev/components");
  for (const state of ["With data", "Loading", "Empty", "Error"]) {
    await page.getByRole("radio", { name: state }).check({ force: true });
    await expectNoSidewaysScroll(page);
    await expectAccessible(page);
  }
  await page.getByRole("button", { name: "Try again" }).first().click();
  await expect(page.getByRole("table")).toBeVisible();
});

test("the dialog keeps the keyboard inside, closes on Escape and gives focus back", async ({ page }) => {
  await page.goto("/dev/components");
  const open = page.getByRole("button", { name: "Open dialog" });
  await open.focus();
  await page.keyboard.press("Enter");
  const dialog = page.getByRole("dialog", { name: "Take over this chat?" });
  await expect(dialog).toBeVisible();
  await expectAccessible(page);
  await page.keyboard.press("Tab");
  await expect(dialog.locator(":focus")).toHaveCount(1);
  await page.keyboard.press("Escape");
  await expect(dialog).toBeHidden();
  await expect(open).toBeFocused();
});
