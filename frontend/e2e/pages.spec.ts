import { LANGUAGES } from "./helpers";
import { hostile, SCRIPT } from "./mock/data";
import { caseList, expect, expectAccessible, expectNoSidewaysScroll, signIn, test } from "./screens";

// The bar of a phone has shorter names than the rail, and the desk in its middle.
const SCREENS = [
  { path: "/desk", title: "Live desk", link: /desk$/i },
  { path: "/metrics", title: "Metrics", link: "Metrics" },
  { path: "/quality", title: "Quality", link: "Quality" },
  { path: "/settings", title: "Settings", link: "Settings" },
  { path: "/try", title: "Try as customer", link: /^Try/ },
];

test("the menu reaches every screen", async ({ page, isMobile }) => {
  await signIn(page, "guest");
  const menu = page.getByRole("navigation", { name: "Main" });
  await expect(menu).toHaveCount(1); // the rail or the bar at the bottom, never both
  const links = menu.getByRole("link");
  await expect(links).toHaveCount(SCREENS.length);
  for (const [i, { path, title, link }] of SCREENS.entries()) {
    const place = menu.getByRole("link", { name: link });
    await place.click();
    await expect(page).toHaveURL(path);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(title);
    await expect(place).toHaveAttribute("aria-current", "page");
    if (i > 0) await expect(page.getByRole("main")).toBeFocused();
    await expect(page.getByRole("main").getByText("Loading")).toHaveCount(0);
    await expectNoSidewaysScroll(page);
    await expectAccessible(page);
  }
  const box = await links.first().boundingBox();
  if (isMobile) expect(box?.y).toBeGreaterThan(700);
  else expect(box?.x).toBeLessThan(248);
});

test("a narrow phone has room for every page and its top bar", async ({ page, isMobile }) => {
  test.skip(!isMobile);
  await page.setViewportSize({ width: 360, height: 740 });
  const check = async (path: string) => {
    await page.goto(path);
    const bar = page.locator(".phone-top, .site-head, .login > header");
    await expect(bar.getByRole("button", { name: /^Switch to/ })).toBeVisible();
    await expectNoSidewaysScroll(page);
    // Names and buttons in the bar stand beside each other, and all of them are on the screen.
    // The page may still put its own bar in the place of the first one, so a miss is looked at again.
    await expect(async () => {
      const boxes = await bar.evaluate((top) =>
        [...top.querySelectorAll("a, button, .account > p")]
          .map((e) => e.getBoundingClientRect())
          .filter((box) => box.width > 1)
          .map((box) => ({ left: Math.round(box.left), right: Math.round(box.right) }))
          .sort((a, b) => a.left - b.left),
      );
      expect(boxes.length, path).toBeGreaterThan(1);
      let free = 0;
      for (const { left, right } of boxes) {
        expect(left, `${path}: ${JSON.stringify(boxes)}`).toBeGreaterThanOrEqual(free);
        free = right;
      }
      expect(free, path).toBeLessThanOrEqual(360);
    }).toPass({ timeout: 10_000 });
  };
  for (const path of ["/", "/login", "/try"]) await check(path);
  await signIn(page, "admin");
  for (const { path } of SCREENS) await check(path);
});

test("the landing page leads to the real screens", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/");
  await page.getByRole("link", { name: "Try as customer" }).first().click();
  await expect(page).toHaveURL("/try");
  await expect(page.getByRole("button", { name: "Start the conversation" })).toBeVisible();
  await expect(page.getByRole("main")).toBeFocused();
  // A customer is not shown the menu of the staff.
  await expect(page.getByRole("navigation", { name: "Main" })).toHaveCount(0);
  await page.goBack();
  await page.getByRole("link", { name: "View the console" }).first().click();
  await page.getByRole("button", { name: "Continue as a guest" }).click();
  await expect(page).toHaveURL("/desk");
  await expect(caseList(page).getByRole("link")).toHaveCount(5);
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
  // WebAssembly for the noise remover of a call. It does not allow `eval` or inline scripts.
  expect(policy).toContain("script-src 'self' 'wasm-unsafe-eval';");
  expect(policy.replace("'wasm-unsafe-eval'", "")).not.toContain("unsafe");
});

test.describe("after an update", () => {
  test.use({ allowedProblems: /ERR_FAILED|dynamically imported|React|PageGuard/ });
  test("a screen whose file is gone offers a reload", async ({ page }) => {
    await signIn(page, "guest");
    await page.route(/assets\/Metrics-.*\.js/, (route) => route.abort());
    await page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "Metrics" }).click();
    await expect(page.getByText("This page could not be opened")).toBeVisible();
    await page.unroute(/assets\/Metrics-.*\.js/);
    await page.getByRole("button", { name: "Reload the page" }).click();
    await expect(page.getByText("41.7%")).toBeVisible();
  });
});

test("a script in every text the server sends stays plain letters", async ({ page, mock, isMobile }) => {
  const bad = hostile();
  mock.conversations = [bad];
  mock.brands = mock.brands.map((b) => ({ ...b, name: SCRIPT }));
  mock.runs = mock.runs.map((r) => ({
    ...r,
    set_name: SCRIPT,
    approach: SCRIPT,
    code_version: SCRIPT,
    results: {
      by_language: [{ name: SCRIPT, total: 1, passed: 1 }],
      by_outcome: [{ name: SCRIPT, total: 1, passed: 1 }],
    },
  }));
  // The hostile conversation names "asha" as its holder, so that the box and the buttons are there too.
  const clean = async () => {
    await page.waitForTimeout(200);
    expect(await page.title()).not.toBe("broken");
    expect(await page.locator("#root script, img[src='x']").count()).toBe(0);
    await expectNoSidewaysScroll(page);
  };
  await signIn(page, "asha");
  await expect(caseList(page)).toContainText("<img src=x");
  await clean();
  await caseList(page).getByRole("link").click();
  await expect(page.getByRole("log")).toContainText("<script>");
  await clean();
  if (isMobile) await page.getByRole("radio", { name: /Case and receipts/ }).check({ force: true });
  await page.getByText("Evidence").click();
  await clean();
  for (const path of ["/metrics", "/quality", "/settings"]) {
    await page.goto(path);
    await expect(page.getByRole("main")).toContainText("<img src=x");
    await clean();
  }
  await page.goto("/try");
  await page.getByRole("button", { name: "Start the conversation" }).click();
  await page.getByLabel("Your message").fill(SCRIPT);
  await page.keyboard.press("Enter");
  await expect(page.getByRole("log").getByText(SCRIPT)).toBeVisible();
  await clean();
});

test("no page makes a claim we cannot prove", async ({ page, mock, isMobile }) => {
  test.slow();
  await page.goto("/");
  const texts: string[] = [];
  for (const { name } of LANGUAGES) {
    await page.getByRole("radio", { name }).check({ force: true });
    texts.push(await page.locator("body").innerText());
  }
  await page.goto("/login");
  await expect(page.getByRole("button", { name: "Continue as a guest" })).toBeVisible();
  texts.push(await page.locator("body").innerText());
  await signIn(page, "guest");
  for (const { path, title } of SCREENS) {
    await page.goto(path);
    // An empty page has no "Loading" either, so wait for its title first.
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(title);
    await expect(page.getByRole("main").getByText("Loading")).toHaveCount(0);
    texts.push(await page.locator("body").innerText());
  }
  // The list, and one conversation in each state, with the names and buttons that an agent sees.
  await page.goto("/desk");
  await caseList(page).getByRole("link", { name: "S•••" }).click();
  await expect(page.getByRole("log")).toBeVisible();
  texts.push(await page.locator("body").innerText());
  await signIn(page, "asha");
  for (const { ref } of mock.conversations) {
    await page.goto(`/desk/${ref}`);
    await expect(page.getByRole("log")).toBeVisible();
    if (isMobile) await page.getByRole("radio", { name: /Case and receipts/ }).check({ force: true });
    texts.push(await page.locator("body").innerText());
  }
  const all = texts.join("\n");
  expect(all).toContain("not a result we measured");
  expect(all).not.toMatch(/\b(first|only|guarantee[ds]?|dellivery|rto|fake|trusted by|customers love)\b/i);
  expect(all).not.toMatch(/[6-9]\d{9}/);
  expect(all).not.toMatch(/[—–]/);
});
