import type { Page, TestInfo } from "@playwright/test";
import { plugIn } from "./microphone";
import { busyDesk, manyRuns } from "./mock/busy";
import { hostile, noMetrics } from "./mock/data";
import { caseList, openCase, signIn, test } from "./screens";

/**
 * Pictures of every screen, for people to look at. They are made when the variable PICTURES
 * names a folder, and in the dark look when THEME is "dark". See playwright.config.ts.
 */
const isDark = process.env.THEME === "dark";
test.use({ contextOptions: { reducedMotion: "reduce" } });
test.beforeEach(({ page }) =>
  page.addInitScript((look) => localStorage.setItem("secondknock:theme", look), isDark ? "dark" : "light"),
);

const sizeOf = (info: TestInfo) => (info.project.name === "phone" ? 390 : 1440);
const fileOf = (name: string, info: TestInfo) =>
  `${process.env.PICTURES}/w3-${name}-${sizeOf(info)}${isDark ? "-dark" : ""}.png`;
const camera =
  (page: Page, info: TestInfo) =>
  async (name: string, fullPage = false) => {
    await page.evaluate(() => document.fonts.ready);
    await page.waitForTimeout(250);
    await page.screenshot({ path: fileOf(name, info), fullPage });
  };

test("pictures of a call", async ({ page, context, mock }, info) => {
  const save = camera(page, info);
  mock.hasCalls = true;
  mock.hears = ["Tomorrow evening"];
  await plugIn(context);
  await page.goto("/try");
  await page.getByRole("button", { name: "Start the conversation" }).click();
  const button = page.getByRole("button", { name: "Do not reply, and let it call me" });
  await button.waitFor();
  await save("call-offer");
  await button.click();
  await page.getByRole("button", { name: "Answer" }).waitFor();
  await save("call-ringing");
  await page.getByRole("button", { name: "Answer" }).click();
  await page.getByText("Your turn. Please speak.").waitFor();
  await page.evaluate(() => window.speakNow());
  await page.getByText("We heard:").waitFor();
  await page.getByText("Your turn. Please speak.").waitFor();
  await save("call-turn");
});

test("pictures of a busy desk", async ({ page, mock }, info) => {
  const save = camera(page, info);
  const { conversations, overview } = busyDesk();
  Object.assign(mock, { conversations, overview });
  await signIn(page, "asha");
  await page.getByRole("heading", { name: "What became of 212 failed deliveries" }).waitFor();
  await caseList(page).waitFor();
  await save("busy-desk", true);
  await page.getByRole("link", { name: "96 Booked", exact: true }).hover();
  await save("busy-desk-end");
  await page.getByRole("link", { name: "96 Booked", exact: true }).click();
  await page.getByText(/^Booked, since/).waitFor();
  await save("busy-desk-booked");
  await page.goto("/desk");
  await page.getByRole("link", { name: /^27/ }).first().waitFor();
  await page.setViewportSize({ width: sizeOf(info), height: 1500 });
  await save("busy-desk-tall");
  await page.setViewportSize({ width: 1100, height: 900 });
  await save("busy-desk-tablet");
  await page.setViewportSize({ width: 1920, height: 1080 });
  await save("busy-desk-large");
  await page.setViewportSize({ width: sizeOf(info), height: info.project.name === "phone" ? 844 : 900 });
  await page.goto("/desk");
  await openCase(page, "Suresh");
  await save("busy-waiting");
  await page.goto("/desk");
  await caseList(page).getByRole("link", { name: "Farhan" }).first().click();
  await save("busy-now");
  await page.goto("/desk");
  await caseList(page).getByRole("link", { name: "Divya" }).last().click();
  await save("busy-done");
  // One case with all of its receipt, for the README. A phone shows it on a tab of its own.
  if (info.project.name !== "phone") {
    await page.setViewportSize({ width: 1240, height: 960 });
    await page.goto("/desk?outcome=booked");
    await openCase(page, "Asha");
    await page.getByText("Evidence", { exact: true }).first().click();
    await save("receipt-whole");
    await page.setViewportSize({ width: sizeOf(info), height: 900 });
  }
  mock.runs = manyRuns();
  await page.goto("/quality");
  await page.getByRole("heading", { name: "Set C" }).first().waitFor();
  await save("busy-quality", true);
  await page.getByText("Show as tables").first().click();
  await save("busy-quality-tables", true);
});

test("pictures of acting for a customer", async ({ page, mock }, info) => {
  const save = camera(page, info);
  await signIn(page, "asha");
  await openCase(page, "Arjun Verma");
  await page.getByRole("button", { name: "Take over" }).click();
  await save("act-chat");
  if (sizeOf(info) === 390) await page.getByRole("button", { name: "Act for the customer" }).click();
  await save("act-choose", true);
  await page.getByRole("button", { name: "Show number" }).click();
  await page.getByRole("link", { name: /90000/ }).waitFor();
  await save("act-number");
  await page.getByRole("button", { name: "Book a delivery day" }).click();
  await page.getByRole("group", { name: "Day" }).waitFor();
  await save("act-day-empty");
  await page.getByRole("group", { name: "Day" }).locator("label").last().click();
  await page.getByRole("group", { name: "Time" }).locator("label").last().click();
  await page.getByLabel("Reason for this change").selectOption("asked_by_phone");
  await save("act-day", true);
  mock.hold();
  await page.getByRole("button", { name: /^Book / }).click();
  await save("act-waiting");
  mock.release();
  await page.getByText("The courier has confirmed it").waitFor();
  await save("act-done", true);
  await page.getByText("What happened in it").click();
  await save("act-story", true);
  await page.getByRole("button", { name: "All actions" }).click();
  await page.getByRole("button", { name: "Correct the address" }).click();
  await page.getByLabel("Pincode").fill("999999");
  await page.getByLabel("Reason for this change").selectOption("asked_in_chat");
  await page.getByRole("button", { name: "Send the new address" }).click();
  await page.getByRole("alert").waitFor();
  await save("act-address", true);
  await page.getByRole("button", { name: "All actions" }).click();
  await page.getByRole("button", { name: "Send the parcel back" }).click();
  await page.getByLabel("Reason for this change").selectOption("brand_decided");
  await save("act-return", true);
});

test("pictures", async ({ page, mock }, info) => {
  test.setTimeout(240_000);
  const size = sizeOf(info);
  const save = camera(page, info);
  const showCase = async () => {
    if (size === 390) await page.getByRole("radio", { name: /Case and receipts/ }).check({ force: true });
  };

  await page.goto("/login");
  await save("login");
  await signIn(page, "guest");
  await caseList(page).waitFor();
  await save("desk-guest");
  await caseList(page).getByRole("link").nth(1).click();
  await save("conversation-guest");

  await page.goto("/");
  await save("landing", true);
  await page.locator(".calculator").scrollIntoViewIfNeeded();
  await page.locator(".calculator").screenshot({ path: fileOf("calculator", info) });
  await signIn(page, "asha");
  await caseList(page).waitFor();
  await page.getByRole("button", { name: "Filters" }).click();
  await save("desk-filters");
  await page.goto("/desk");
  await openCase(page, "Meera Iyer");
  await save("conversation-waiting");
  await page.getByRole("button", { name: "Take over" }).click();
  await page.getByLabel("Message to the customer").fill("வணக்கம், நான் டெலிவரி குழுவிலிருந்து பேசுகிறேன்.");
  await save("conversation-held");
  await page.getByLabel("Message to the customer").fill("அ".repeat(2_050));
  await save("conversation-too-long");
  await page.getByLabel("Message to the customer").fill("வணக்கம், நான் டெலிவரி குழுவிலிருந்து பேசுகிறேன்.");
  // Somebody returns it at the same moment.
  mock.streamsWork = false;
  mock.dropStreams();
  mock.happen(mock.find("Meera Iyer"), "given_back", (c) => {
    c.holder = "bot";
    c.held_by = c.handover_reason = c.suggested_reply = null;
    c.lifecycle = "awaiting_customer";
  });
  await page.getByRole("button", { name: "Return to the assistant" }).click();
  await page.getByText("Nothing was done").waitFor();
  await save("conversation-changed", true);
  mock.streamsWork = true;
  mock.find("Rahul Nair").holder = "human";
  mock.find("Rahul Nair").held_by = { login: "ravi", me: false };
  mock.find("Rahul Nair").has_older_messages = true;
  await page.goto("/desk");
  await openCase(page, "Rahul Nair");
  await save("conversation-colleague");
  await page.goto("/desk");
  await openCase(page, "Fatima Sheikh");
  await save("conversation-stopped");
  Object.assign(mock.find("Fatima Sheikh"), { handover_reason: "withdrawn_too_late" });
  Object.assign(mock.find("Sunita Devi"), { handover_reason: "asked_for_human" });
  await page.goto("/desk");
  await openCase(page, "Sunita Devi");
  await save("conversation-flagged");
  await page.goto("/desk");
  await openCase(page, "Fatima Sheikh");
  await save("conversation-stop-open");
  await page.getByRole("button", { name: "Take over" }).click();
  await page.getByRole("button", { name: "Return to the assistant" }).waitFor();
  await save("conversation-stop-held");
  await page.goto("/desk");
  await caseList(page).waitFor();
  await save("desk-reasons");
  mock.find("Sunita Devi").handover_reason = null;
  await page.goto("/desk");
  await openCase(page, "Arjun Verma");
  await save("conversation-unclear");
  await showCase();
  await save("conversation-unclear-case", true);
  await page.goto("/desk");
  await openCase(page, "Sunita Devi");
  await save("conversation-hindi");
  await showCase();
  await page.getByText("Evidence").click();
  await save("receipt", true);
  mock.streamsWork = false;
  mock.dropStreams();
  await page.goto("/desk");
  await page.getByText("Reconnecting").waitFor();
  await save("desk-reconnecting");
  mock.streamsWork = true;

  await page.goto("/metrics");
  await page.getByText("41.7%").waitFor();
  await save("metrics", true);
  mock.metrics = noMetrics();
  await page.reload();
  await page.getByText("No data yet").first().waitFor();
  await save("metrics-empty", true);
  await page.goto("/quality");
  await page.getByText("94%").first().waitFor();
  await save("quality", true);
  await page.goto("/settings");
  await page.getByRole("heading", { name: "Neem & Co" }).waitFor();
  await save("settings-agent", true);
  await page.context().clearCookies();
  await signIn(page, "admin", "/settings");
  await page.getByRole("heading", { name: "Neem & Co" }).waitFor();
  await page.getByRole("switch", { name: "Tamil" }).uncheck();
  await save("settings-admin", true);

  await page.goto("/try");
  await save("try-start", true);
  await page.getByRole("button", { name: "Start the conversation" }).click();
  const box = page.getByLabel("Your message");
  await box.fill("Tomorrow evening");
  await page.getByRole("button", { name: "Send" }).click();
  await page.getByText("Is this correct?").waitFor();
  await box.fill("Yes");
  await page.getByRole("button", { name: "Send" }).click();
  await page.getByText("Your delivery is booked").waitFor();
  await save("try-booked");
  mock.break("POST", /messages/, "unreachable", 99);
  await box.fill("Can they call before they come? I may be in the garden behind the house.");
  await page.getByRole("button", { name: "Send" }).click();
  await page.getByText("Not sent", { exact: true }).waitFor({ timeout: 30_000 });
  await save("try-not-sent");
  mock.repair();
  await page.getByRole("button", { name: "Start over" }).click();
  mock.break("POST", /chat$/, "unreachable");
  await page.getByRole("button", { name: "Start the conversation" }).click();
  await page.getByRole("alert").waitFor();
  await save("try-no-answer", true);
  await page.getByRole("radio", { name: "தமிழ்" }).check();
  await page.getByRole("button", { name: "Start the conversation" }).click();
  await box.fill("STOP");
  await page.getByRole("button", { name: "Send" }).click();
  await page.getByText("This conversation has ended.").waitFor();
  await save("try-ended", true);

  mock.conversations = [hostile()];
  await page.goto("/desk");
  await caseList(page).getByRole("link").click();
  await save("hostile", true);
});
