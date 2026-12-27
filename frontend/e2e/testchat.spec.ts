import { TEST_CHAT } from "./mock/server";
import { expect, expectAccessible, expectNoSidewaysScroll, test } from "./screens";

for (const theme of ["light", "dark"]) {
  test(`a tester opens their own chat with its ID, in the ${theme}`, async ({ page, isMobile }) => {
    await page.addInitScript((name) => localStorage.setItem("secondknock:theme", name), theme);
    const check = async () => {
      await expectNoSidewaysScroll(page);
      await expectAccessible(page);
    };
    await page.goto("/test-chat");
    await expect(page.getByRole("heading", { level: 1 })).toHaveText("Test chat");
    await check();

    // With the keyboard alone.
    await page.getByLabel("Conversation ID").fill("not-an-id");
    await page.keyboard.press("Enter");
    await expect(page.getByText("There is no test chat with this ID")).toBeVisible();
    await check();
    await page.getByLabel("Conversation ID").fill(TEST_CHAT);
    await page.keyboard.press("Enter");
    await expect(page).toHaveURL(`/test-chat/${TEST_CHAT}`);
    await expect(page.getByRole("list", { name: "Messages" })).toBeVisible();
    for (const name of ["Decision receipts", "Timeline"])
      await expect(page.getByRole("heading", { name })).toBeVisible();
    await expect(page.getByRole("button", { name: "Take over" })).toHaveCount(0);
    await check();
    if (process.env.LOOK)
      await page.screenshot({
        path: `${process.env.LOOK}-${isMobile ? "phone" : "wide"}-${theme}.png`,
        fullPage: true,
      });

    // A link with the ID opens the same.
    await page.reload();
    await expect(page.getByRole("list", { name: "Messages" })).toBeVisible();
  });
}
