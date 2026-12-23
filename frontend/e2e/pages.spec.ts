import { expect, expectAccessible, expectNoSidewaysScroll, LANGUAGES, test } from "./helpers";

const SCREENS = [
  { path: "/desk", title: "Live desk" },
  { path: "/metrics", title: "Metrics" },
  { path: "/quality", title: "Quality" },
  { path: "/settings", title: "Settings" },
  { path: "/try", title: "Try as customer" },
];

test("the menu reaches every screen, and each one says it is not connected", async ({ page, isMobile }) => {
  await page.goto("/desk");
  const menu = page.getByRole("navigation", { name: "Main" });
  await expect(menu).toHaveCount(1); // the sidebar or the tab bar, never both
  const links = menu.getByRole("link");
  await expect(links).toHaveCount(SCREENS.length);
  for (const [i, { path, title }] of SCREENS.entries()) {
    await links.nth(i).click();
    await expect(page).toHaveURL(path);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(title);
    await expect(links.nth(i)).toHaveAttribute("aria-current", "page");
    await expect(page.getByText("It does not talk to the SecondKnock server yet")).toBeVisible();
    await expectNoSidewaysScroll(page);
    await expectAccessible(page);
  }
  const box = await links.first().boundingBox();
  if (isMobile) expect(box?.y).toBeGreaterThan(700);
  else expect(box?.x).toBeLessThan(248);
});

test("a wrong address says so and leads back", async ({ page }) => {
  await page.goto("/no/such/page");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Page not found");
  await page.getByRole("main").getByRole("link", { name: "Go to the overview" }).click();
  await expect(page).toHaveURL("/");
});

test("the component gallery is not in the built site", async ({ page }) => {
  await page.goto("/dev/components");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Page not found");
});

test("the server sends a policy without inline code", async ({ page }) => {
  const response = await page.goto("/");
  const policy = response?.headers()["content-security-policy"] ?? "";
  expect(policy).toContain("script-src 'self'");
  expect(policy).not.toContain("unsafe");
});

test("no page makes a claim we cannot prove", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Fill in round numbers" }).click();
  const texts: string[] = [];
  for (const { name } of LANGUAGES) {
    await page.getByRole("radio", { name }).check({ force: true });
    texts.push(await page.locator("body").innerText());
  }
  for (const { path } of SCREENS) {
    await page.goto(path);
    texts.push(await page.locator("body").innerText());
  }
  const all = texts.join("\n");
  expect(all).toContain("not a result we measured");
  expect(all).not.toMatch(/\b(first|only|guarantee[ds]?|dellivery|rto|fake|trusted by|customers love)\b/i);
  expect(all).not.toMatch(/[6-9]\d{9}/);
});
