import type { Page } from "@playwright/test";
import { expect, expectAccessible, expectNoSidewaysScroll, test } from "./screens";

const log = (page: Page) => page.getByRole("log", { name: "Your chat" });
const box = (page: Page) => page.getByLabel("Your message");
const send = (page: Page) => page.getByRole("button", { name: "Send", exact: true });
const courier = (page: Page) => page.getByRole("region", { name: "What the courier sees" });

async function start(page: Page) {
  await page.goto("/try");
  await page.getByRole("button", { name: "Start the conversation" }).click();
  await expect(log(page)).toBeVisible();
}
const say = async (page: Page, text: string) => {
  await box(page).fill(text);
  await box(page).press("Enter");
};

test("a visitor picks a case, agrees a day, and sees the courier's record change", async ({ page, mock }) => {
  await page.goto("/try");
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
  await page.getByRole("radio", { name: /The cash was not ready/ }).check();
  await page.getByRole("radio", { name: "தமிழ்" }).check();
  await page.getByRole("button", { name: "Start the conversation" }).click();
  await expect(log(page)).toBeVisible();
  expect(mock.callsTo("POST", /chat$/)[0]?.body).toMatchObject({ reason: "COD_NOT_READY", language: "ta" });
  await expect(courier(page)).toContainText("Delivery failed");
  await expect(courier(page)).toContainText("Not booked");

  await say(page, "Tomorrow evening");
  await expect(log(page).getByText("Is this correct?")).toBeVisible();
  await expect(courier(page)).toContainText("Not booked");
  await say(page, "Yes");
  await expect(courier(page)).toContainText("New attempt booked");
  await expect(courier(page)).toContainText("evening");
  await expect(courier(page).getByText("Updated")).toHaveCount(2);
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
  expect(page.url()).not.toContain(mock.chat?.id);
  expect(await page.locator("body").innerText()).not.toMatch(/whatsapp|telegram/i);

  await page.getByRole("link", { name: "Watch it on the desk" }).click();
  await expect(page).toHaveURL(`/login?next=${encodeURIComponent("/desk?awb=TEST7001")}`);
  await page.goBack();
  await expect(log(page).getByText("Your delivery is booked")).toBeVisible();
});

test("the whole message field stays above a phone's keyboard", async ({ page }) => {
  for (const width of [320, 360, 390]) {
    await page.setViewportSize({ width, height: 700 });
    await start(page);
    await box(page).click();
    await page.setViewportSize({ width, height: 340 });
    await expect
      .poll(() => page.locator(".composer").evaluate((el) => window.innerHeight - el.getBoundingClientRect().bottom))
      .toBeGreaterThanOrEqual(0);
    await expect(send(page)).toBeInViewport({ ratio: 1 });
    await page.getByRole("button", { name: "Start over" }).click();
  }
});

test("two quick taps start one conversation and send one message", async ({ page, mock }) => {
  const twice = (button: HTMLButtonElement) => {
    button.click();
    button.click();
  };
  await page.goto("/try");
  await page.getByRole("button", { name: "Start the conversation" }).evaluate(twice);
  await expect(log(page)).toBeVisible();
  expect(mock.callsTo("POST", /chat$/)).toHaveLength(1);
  await box(page).fill("Tomorrow evening");
  await send(page).evaluate(twice);
  await expect(log(page).getByText("Is this correct?")).toBeVisible();
  expect(mock.callsTo("POST", /messages/)).toHaveLength(1);
});

test("a start whose answer is lost leads to the same shipment, also after a reload", async ({ page, mock }) => {
  const press = () => page.getByRole("button", { name: "Start the conversation" }).click();
  await page.goto("/try");
  mock.break("POST", /chat$/, "answer lost", 2);
  await press();
  await expect(page.getByRole("alert")).toContainText("we do not know if the conversation started");
  await press();
  await expect.poll(() => mock.callsTo("POST", /chat$/).length).toBe(2);
  await page.reload();
  await press();
  await expect(log(page)).toBeVisible();
  const ids = mock.callsTo("POST", /chat$/).map((c) => c.body.client_request_id);
  expect(ids).toHaveLength(3);
  expect(new Set(ids).size).toBe(1);
  expect(mock.shipmentsMade).toBe(1);

  await page.getByRole("button", { name: "Start over" }).click();
  await press();
  await expect(log(page)).toBeVisible();
  expect(mock.shipmentsMade).toBe(2);
});

test("a chat that a newer one replaced says so and keeps the words", async ({ page, mock }) => {
  await start(page);
  mock.break("POST", /messages/, {
    status: 409,
    code: "conversation_ended",
    message: "A newer conversation has replaced this one.",
  });
  await say(page, "Tomorrow evening");
  await expect(log(page).getByText("A newer conversation has replaced this one.")).toBeVisible();
  await expect(log(page).getByText("Tomorrow evening", { exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "Send again" })).toHaveCount(0);
  expect(mock.callsTo("POST", /messages/)).toHaveLength(1);
});

test("a lost answer is asked for again with the same ID, and nothing appears twice", async ({ page, mock }) => {
  await start(page);
  mock.break("POST", /messages/, "answer lost");
  await say(page, "Tomorrow evening");
  await expect.poll(() => mock.callsTo("POST", /messages/).length, { timeout: 15_000 }).toBe(2);
  const [a, b] = mock.callsTo("POST", /messages/);
  expect(a?.body.client_message_id).toBe(b?.body.client_message_id);
  await expect(log(page).getByText("Tomorrow evening", { exact: true })).toHaveCount(1);
  await expect(log(page).getByText("Is this correct?")).toHaveCount(1);
  expect(mock.chat?.messages.filter((m) => m.author === "customer")).toHaveLength(1);
});

test("a reload while a message is on its way sends it again with the same ID", async ({ page, mock }) => {
  await start(page);
  mock.hold();
  await say(page, "Tomorrow evening");
  await expect(log(page).getByText("Sending")).toBeVisible();
  await expect.poll(() => mock.callsTo("POST", /messages/).length).toBe(1);
  await page.reload();
  mock.release();
  await expect(log(page).getByText("Is this correct?")).toHaveCount(1);
  await expect.poll(() => mock.callsTo("POST", /messages/).length).toBe(2);
  const [a, b] = mock.callsTo("POST", /messages/);
  expect(a?.body.client_message_id).toBe(b?.body.client_message_id);
  await expect(log(page).getByText("Tomorrow evening", { exact: true })).toHaveCount(1);
  await expect(log(page).getByText("Sending")).toHaveCount(0);
});

test("without a network the message waits, says so, and goes when asked", async ({ page, mock }) => {
  await start(page);
  mock.break("POST", /messages/, "unreachable", 99);
  await say(page, "Tomorrow evening");
  await expect(log(page).getByText("Not sent", { exact: true })).toBeVisible({ timeout: 25_000 });
  await expectAccessible(page);
  mock.repair();
  await page.getByRole("button", { name: "Send again" }).click();
  await expect(log(page).getByText("Is this correct?")).toBeVisible();
  await expect(log(page).getByText("Sent", { exact: true })).toBeVisible();
  const ids = mock.callsTo("POST", /messages/).map((c) => c.body.client_message_id);
  expect(new Set(ids).size).toBe(1);
});

test("a person from the desk appears in the chat by themselves", async ({ page, mock }) => {
  await start(page);
  mock.chat?.messages.push({
    seq: 9001,
    author: "human",
    text: "This is Asha.",
    at: new Date().toISOString(),
    client_message_id: null,
    spoken: false,
  });
  await expect(log(page).getByText("This is Asha.")).toBeVisible({ timeout: 10_000 });
  await expect(log(page).getByText("Person from the delivery team")).toBeVisible();
});

test("STOP ends the conversation and closes the box", async ({ page }) => {
  await start(page);
  await say(page, "STOP");
  await expect(page.getByText("This conversation has ended.")).toBeVisible();
  await expect(courier(page)).toContainText("Stopped by the customer");
  await expect(box(page)).toHaveCount(0);
  await expectAccessible(page);
  await page.getByRole("button", { name: "Start another one" }).click();
  await expect(page.getByRole("button", { name: "Start the conversation" })).toBeVisible();
});

test("an idea goes into the box and is not sent by itself", async ({ page, mock }) => {
  await start(page);
  await page.getByRole("button", { name: "Nobody came to my door" }).click();
  await expect(box(page)).toHaveValue("Nobody came to my door");
  expect(mock.callsTo("POST", /messages/)).toHaveLength(0);
});

test("limits, errors and an old conversation are explained", async ({ page, mock }) => {
  mock.break("POST", /chat$/, { status: 429, code: "slow_down", retryAfter: 1200 });
  await page.goto("/try");
  await page.getByRole("button", { name: "Start the conversation" }).click();
  await expect(page.getByRole("alert")).toContainText("Try again in 20 minutes.");
  await page.getByRole("button", { name: "Start the conversation" }).click();
  await expect(log(page)).toBeVisible();
  mock.chat = null;
  await page.reload();
  await expect(page.getByText("This conversation could not be opened")).toBeVisible();
  await expectAccessible(page);
  await page.getByRole("button", { name: "Start a new one" }).click();
  await expect(page.getByRole("button", { name: "Start the conversation" })).toBeVisible();
});

test("a visitor takes the conversation to Telegram", async ({ page, mock }) => {
  mock.hasTelegram = true;
  await start(page);
  mock.break("POST", /telegram$/, {
    status: 503,
    code: "telegram_unavailable",
    message: "Telegram does not answer. Please try again.",
  });
  const button = page.getByRole("button", { name: "Continue in Telegram" });
  await button.click();
  await expect(page.getByRole("alert")).toContainText("Telegram does not answer.");
  await button.click();
  await expect(page.getByRole("img", { name: /QR code/ })).toBeVisible();
  const link = page.getByRole("link", { name: "Open Telegram here" });
  await expect(link).toHaveAttribute("href", /^https:\/\/t\.me\/test_bot\?start=[\w-]{32}$/);
  // The address of the bot does not hold the key to the chat on this page.
  expect(await link.getAttribute("href")).not.toContain(mock.chat?.id);
  await expect(page.getByRole("alert")).toHaveCount(0);
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);

  if (mock.chat) mock.chat.telegram = "connected";
  await expect(page.getByRole("heading", { name: "Connected to Telegram" })).toBeVisible({ timeout: 10_000 });
  await expect(link).toHaveCount(0);
  await expectAccessible(page);
});

test("a visitor takes the conversation to WhatsApp", async ({ page, mock }) => {
  mock.hasWhatsApp = true;
  await start(page);
  await page.getByRole("button", { name: "Continue in WhatsApp" }).click();
  await expect(page.getByRole("img", { name: /QR code/ })).toHaveCount(2);
  await expect(page.getByRole("link", { name: "Write the join message" })).toHaveAttribute(
    "href",
    "https://wa.me/15550100000?text=join%20two-words",
  );
  const link = page.getByRole("link", { name: "Write the code" });
  await expect(link).toHaveAttribute("href", /^https:\/\/wa\.me\/15550100000\?text=connect%20[\w-]{32}$/);
  // The address does not hold the key to the chat on this page.
  expect(await link.getAttribute("href")).not.toContain(mock.chat?.id);
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);

  if (mock.chat) mock.chat.whatsapp = "connected";
  await expect(page.getByRole("heading", { name: "Connected to WhatsApp" })).toBeVisible({ timeout: 10_000 });
  await expect(link).toHaveCount(0);
  await expectAccessible(page);
});
