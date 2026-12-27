import { manyRuns } from "./mock/busy";
import { nextDay, noMetrics } from "./mock/data";
import { caseList, expect, expectAccessible, expectNoSidewaysScroll, signIn, test } from "./screens";

test.describe("metrics", () => {
  test("shows the rate, explains it, and marks simulated customers", async ({ page, mock }) => {
    await signIn(page, "asha", "/metrics");
    const main = page.getByRole("main");
    await expect(main.getByText("41.7%")).toBeVisible();
    await expect(main).toContainText("20 new attempts confirmed by the courier, out of 48 customers contacted.");
    await expect(main).toContainText("The courier confirmed a new delivery date, and no return has replaced it.");
    await expect(main).toContainText("Booked is not the same as delivered:");
    await expect(main).toContainText("From the failed delivery to the courier's confirmation.");
    await expect(main.getByText("Includes simulated customers")).toBeVisible();
    await expect(main.getByText("24 sec")).toBeVisible();
    await expect(main).toContainText("Half of the cases were faster, and 96% took 30 minutes or less.");
    await expect(main.getByText("2 h 15 min")).toBeVisible();
    await expect(main.getByText("₹1.40")).toBeVisible();
    await expect(main.getByRole("list", { name: /Rescues by reason/ })).toContainText("12 of 21 booked");
    await expectAccessible(page);
    await expectNoSidewaysScroll(page);

    await page.getByLabel("Period").selectOption("Own dates");
    await page.getByLabel("From").fill("2026-12-01");
    await page.getByLabel("To", { exact: true }).fill("2026-11-01");
    await expect(page.getByText("The start is after the end.")).toBeVisible();
    await page.getByLabel("To", { exact: true }).fill("2026-12-20");
    await page.getByLabel("Brand").selectOption("Neem & Co");
    await expect
      .poll(() => mock.callsTo("GET", /metrics/).at(-1)?.path)
      .toBe("/api/console/metrics?from=2026-12-01&to=2026-12-20&brand_id=6f1f2a52-0000-4000-8000-000000000001");
    expect(mock.callsTo("GET", /metrics/).some((c) => c.path.includes("to=2026-11-01"))).toBe(false);
  });

  test("shows the way to a booking, each day, each language, and the visits that customers dispute", async ({
    page,
    mock,
  }) => {
    await signIn(page, "asha", "/metrics");
    const main = page.getByRole("main");
    await expect(main.getByRole("definition").filter({ hasText: "39" })).toContainText("81.3%");
    await expect(main.getByRole("list", { name: /Rescues by language/ })).toContainText("9 of 19 booked");
    await main.getByText("Show as a table").click();
    const days = main.getByRole("table", { name: "Contacted and booked by day" });
    // Today and six days before it. Nobody was contacted on one of them.
    await expect(days.getByRole("row")).toHaveCount(8);
    await expect(days.getByRole("row").nth(4)).toContainText(/00$/);
    await expect(main).toContainText("6 of 48 customers say that nobody came or called.");
    await expect(main).toContainText("This is the customer's word and no proof.");
    await expectAccessible(page);
    await expectNoSidewaysScroll(page);
    mock.find("Meera Iyer").facts.attempt_disputed = true;
    await main.getByRole("link", { name: "Read these conversations" }).click();
    await expect(page).toHaveURL(`/desk?disputed=true&from=${nextDay(-6)}`);
    await expect(page.getByText(/^Says that nobody came, since/)).toBeVisible();
    await expect(caseList(page).getByRole("link")).toHaveCount(2);
  });

  test("says that there is no data instead of showing a zero", async ({ page, mock }) => {
    mock.metrics = noMetrics();
    await signIn(page, "asha", "/metrics");
    const main = page.getByRole("main");
    // The rate, the calls, the two times, the cost with its four parts and their sum, and the chart.
    await expect(main.getByText("No data yet")).toHaveCount(11);
    await expect(main).not.toContainText("0%");
    await expect(main).not.toContainText("0 sec");
    await expect(main).not.toContainText("0 min");
    await expectAccessible(page);
  });

  test("a time under three seconds is not a zero", async ({ page, mock }) => {
    mock.metrics = { ...mock.metrics, median_minutes_to_first_message: 0 };
    await signIn(page, "guest", "/metrics");
    const time = page.getByRole("definition").filter({ hasText: "a few seconds" });
    await expect(time).toBeVisible();
    await expect(page.getByRole("main")).not.toContainText("0 sec");
  });

  test("saves the export as a file, or says why not", async ({ page, mock }) => {
    await signIn(page, "asha", "/metrics");
    const file = page.waitForEvent("download");
    await page.getByRole("button", { name: /Export/ }).click();
    expect((await file).suggestedFilename()).toMatch(/^secondknock-.*\.csv$/);
    mock.break("GET", /export/, { status: 500, code: "internal_error", message: "The export failed." });
    await page.getByRole("button", { name: /Export/ }).click();
    await expect(page.getByText("The file was not made. The export failed.")).toBeVisible();
  });
});

test.describe("quality", () => {
  test("names each test set with its size", async ({ page, mock }) => {
    await signIn(page, "guest", "/quality");
    await expect(page.getByRole("heading", { name: "Hard new conversations" })).toBeVisible();
    await expect(page.getByText("282 of 300 conversations")).toBeVisible();
    // The whole version is wider than its column.
    await expect(page.getByText("abc1234", { exact: true })).toBeVisible();
    await expect(page.getByRole("list", { name: /^By language: right outcomes/ })).toContainText("59 of 65");
    await page.getByText("Show as tables").click();
    await expect(page.getByRole("table", { name: "By language" })).toContainText("Tamil");
    await expect(page.getByText("These are tests, not real customers.")).toBeVisible();
    await expectAccessible(page);
    await expectNoSidewaysScroll(page);
    mock.runs = [];
    await page.reload();
    await expect(page.getByText("No test results yet")).toBeVisible();
  });

  test("keeps the sets in one order, whichever was measured last", async ({ page, mock }) => {
    mock.runs = manyRuns().reverse();
    await signIn(page, "guest", "/quality");
    const summary = page.getByRole("region", { name: "Conversations that ended with the right outcome" });
    await expect(summary.getByRole("listitem")).toHaveCount(4);
    const names = await summary.getByRole("list").evaluateAll((all) => all.map((e) => e.getAttribute("aria-label")));
    expect(names).toEqual(["Known conversations", "Hard new conversations", "Set C"]);
  });

  test("shows any number of sets, and no column of a table is cut off", async ({ page, mock }) => {
    mock.runs = manyRuns();
    await signIn(page, "guest", "/quality");
    const summary = page.getByRole("region", { name: "Conversations that ended with the right outcome" });
    await expect(summary.getByRole("listitem")).toHaveCount(4);
    await expect(summary).toContainText("4,565 of 5,000");
    // The better approach is open. The other one is one press away.
    await expect(page.getByText("270 of 300 conversations")).toBeVisible();
    await page.getByRole("radio", { name: "Rules", exact: true }).check({ force: true });
    await expect(page.getByText("213 of 300 conversations")).toBeVisible();
    for (const tables of await page.getByText("Show as tables").all()) await tables.click();
    for (const box of await page.getByRole("region", { name: /^By / }).all())
      expect(await box.evaluate((e) => e.scrollWidth - e.clientWidth)).toBeLessThanOrEqual(0);
    await expectAccessible(page);
    await expectNoSidewaysScroll(page);
  });
});

test.describe("settings", () => {
  test("an admin changes a brand", async ({ page, mock }) => {
    await signIn(page, "admin", "/settings");
    const save = page.getByRole("button", { name: "Save changes" });
    await expect(save).toBeDisabled();
    await page.getByRole("switch", { name: "Return to the seller" }).uncheck();
    await page.getByRole("radio", { name: "Neutral" }).check({ force: true });
    await page.getByLabel("Changes of a booked slot").selectOption("1");
    await expectAccessible(page);
    await expectNoSidewaysScroll(page);
    mock.break("PUT", /brands/, { status: 500, code: "internal_error", message: "Try later." });
    await save.click();
    await expect(page.getByText("Not saved. Try later.")).toBeVisible();
    await expect(page.getByRole("switch", { name: "Return to the seller" })).not.toBeChecked();
    await save.click();
    await expect(page.getByText("Neem & Co: saved.")).toBeVisible();
    await expect(save).toBeDisabled();
    expect(mock.brands[0]).toMatchObject({ tone: "neutral", max_reschedules: 1 });
    expect(mock.brands[0]?.allowed_ops).not.toContain("rto");
    expect(mock.callsTo("PUT", /brands/).at(-1)?.csrf).toBeTruthy();
  });

  test("the last language cannot be switched off", async ({ page, mock }) => {
    mock.brands = mock.brands.map((b) => ({ ...b, languages: ["en"] }));
    await signIn(page, "admin", "/settings");
    await page.getByRole("switch", { name: "English" }).uncheck();
    await page.getByRole("button", { name: "Save changes" }).click();
    await expect(page.getByText("Choose at least one language.")).toBeVisible();
    expect(mock.callsTo("PUT", /brands/)).toHaveLength(0);
  });
});

for (const { path, api, empty } of [
  { path: "/metrics", api: /metrics/, empty: null },
  { path: "/quality", api: /quality/, empty: "No test results yet" },
  { path: "/settings", api: /brands/, empty: "No brands yet" },
])
  test(`${path} has loading, error, empty and signed-out states`, async ({ page, mock }) => {
    await page.goto(path);
    await expect(page).toHaveURL(`/login?next=${encodeURIComponent(path)}`);
    await signIn(page, "asha", path);
    mock.hold();
    await page.reload();
    await expect(page.getByRole("main").getByText("Loading").first()).toBeAttached();
    mock.break("GET", api, { status: 500, code: "internal_error", message: "The database is resting." }, 99);
    mock.release();
    await expect(page.getByRole("alert")).toContainText("The database is resting.");
    await expectAccessible(page);
    await expectNoSidewaysScroll(page);
    mock.repair();
    mock.runs = [];
    mock.brands = [];
    await page.getByRole("button", { name: "Try again" }).click();
    await expect(page.getByRole("alert")).toHaveCount(0);
    if (empty) await expect(page.getByText(empty)).toBeVisible();
    mock.break("GET", /auth\/me/, "unreachable", 99);
    await page.reload();
    await expect(page.getByText("Check your connection.")).toBeVisible();
  });
