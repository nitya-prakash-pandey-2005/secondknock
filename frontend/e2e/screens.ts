import type { Page } from "@playwright/test";
import { expect, test as base } from "./helpers";
import { MockServer } from "./mock/server";

/** Every test gets its own server, so it may break it. The site is served from there too. */
export const test = base.extend<{ mock: MockServer }>({
  mock: async ({}, provide) => {
    const mock = new MockServer();
    await mock.start();
    await provide(mock);
    await mock.stop();
    expect([...new Set(mock.misfits)], "what the real server would not send or accept").toEqual([]);
  },
  baseURL: async ({ mock }, provide) => provide(mock.url),
});

export { expect, expectAccessible, expectNoSidewaysScroll } from "./helpers";

export async function signIn(page: Page, who: "guest" | "asha" | "admin", next = "/desk") {
  await page.goto(`/login?next=${encodeURIComponent(next)}`);
  if (who === "guest") await page.getByRole("button", { name: "Continue as a guest" }).click();
  else {
    await page.getByLabel("Name").fill(who);
    await page.getByLabel("Password").fill(who === "asha" ? "desk-password" : "admin-password");
    await page.getByRole("button", { name: "Sign in", exact: true }).click();
  }
  await page.waitForURL(`**${next}`);
}

export const caseList = (page: Page) => page.getByRole("list", { name: "Conversations" });

export const openCase = (page: Page, name: string) => caseList(page).getByRole("link", { name }).click();
