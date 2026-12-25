import type { Page } from "@playwright/test";
import { FAR_AWAY } from "./mock/acting";
import { expect, expectAccessible, expectNoSidewaysScroll, openCase, signIn, test } from "./screens";

/** A person acts for the customer: from taking over to the courier's confirmation. */

const panel = (page: Page) => page.locator("#act-for-the-customer");
const why = (page: Page) => page.getByLabel("Reason for this change");
const receipts = (page: Page) => page.getByRole("listitem").filter({ hasText: "Decided by your team" });

async function hold(page: Page, isMobile: boolean, name = "Meera Iyer") {
  await signIn(page, "asha");
  await openCase(page, name);
  await expect(page.getByRole("region", { name: "Who is answering" })).toBeVisible();
  await expect(panel(page)).toHaveCount(0);
  await page.getByRole("button", { name: "Take over" }).click();
  // On a phone the chat has a button that leads to the panel.
  if (isMobile) await page.getByRole("button", { name: "Act for the customer" }).click();
  await expect(panel(page)).toBeVisible();
}

test("books a day with the keyboard alone, and shows what the courier confirmed", async ({ page, mock, isMobile }) => {
  await hold(page, isMobile);
  await expectAccessible(page);
  await page.getByRole("button", { name: "Book a delivery day" }).focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("heading", { name: "Book a delivery day" })).toBeFocused();
  await expect(page.getByRole("group", { name: "Day" })).toBeVisible();
  // The way back, then the days. Space chooses the first one, and an arrow goes to the next time.
  await page.keyboard.press("Tab");
  await page.keyboard.press("Tab");
  await page.keyboard.press("Space");
  await page.keyboard.press("Tab");
  await page.keyboard.press("Space");
  await page.keyboard.press("ArrowRight");
  await page.keyboard.press("Tab");
  await page.keyboard.press("C");
  await expect(why(page)).toHaveValue("asked_by_phone");
  await expect(panel(page)).toContainText(/Deliver on\w{3} \d+ \w{3}, afternoon/);
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
  mock.hold();
  await page.keyboard.press("Tab");
  await page.keyboard.press("Enter");
  const waiting = page.getByRole("button", { name: "Waiting for the courier" });
  await expect(waiting).toBeDisabled();
  await expectAccessible(page);
  mock.release();
  await expect(panel(page)).toContainText("The courier has confirmed it");
  await expect(panel(page)).toContainText(/Its record shows: \w{3} \d+ \w{3}, afternoon/);
  await expect(receipts(page)).toContainText("asha");
  await expect(receipts(page)).toContainText("The customer did not confirm it in the chat");
  await expect(page.getByRole("list", { name: "Timeline" })).toContainText("Your team decided for the customer");
  expect(mock.callsTo("POST", /actions$/)).toHaveLength(1);
  await expectAccessible(page);
  await page.getByRole("button", { name: "All actions" }).click();
  await expect(page.getByRole("button", { name: "Change the delivery day" })).toBeFocused();
});

test("an address that the courier does not serve is refused at its field, then corrected", async ({
  page,
  mock,
  isMobile,
}) => {
  await hold(page, isMobile);
  await page.getByRole("button", { name: "Correct the address" }).click();
  await expect(page.getByLabel("House and street")).toHaveValue("12 Test Street");
  await page.getByLabel("Pincode").fill(FAR_AWAY);
  await why(page).selectOption("Customer asked in this chat");
  await page.getByRole("button", { name: "Send the new address" }).click();
  await expect(page.getByRole("alert")).toHaveText("The courier does not deliver to this pincode.");
  await expectAccessible(page);
  await page.getByLabel("Pincode").fill("600002");
  await page.getByRole("button", { name: "Send the new address" }).click();
  await expect(panel(page)).toContainText("Its record shows: Same street, pincode");
  expect(mock.find("Meera Iyer").receipts).toHaveLength(1);
});

test("a return says its reason first, and then nothing more can be booked", async ({ page, isMobile }) => {
  await hold(page, isMobile);
  await page.getByRole("button", { name: "Send the parcel back" }).click();
  await why(page).selectOption("The brand decided it");
  await expect(panel(page)).toContainText("The seller asked for the parcel back");
  await expect(panel(page)).toContainText("A return cannot be undone here.");
  await page.getByRole("button", { name: "Send the parcel back", exact: true }).click();
  await expect(panel(page)).toContainText("Its record shows: Going back to the seller");
  await page.getByRole("button", { name: "All actions" }).click();
  await expect(page.getByRole("button", { name: /Book a delivery day/ })).toBeDisabled();
  await expect(page.getByRole("button", { name: /Record a STOP/ })).toBeEnabled();
});

test("a STOP from the phone closes the chat for everybody", async ({ page, mock, isMobile }) => {
  await hold(page, isMobile);
  const before = mock.find("Meera Iyer").messages.length;
  await page.getByRole("button", { name: "Record a STOP" }).click();
  await why(page).selectOption("Customer asked on the phone");
  await page.getByRole("button", { name: "Stop all messages" }).click();
  await expect(panel(page)).toContainText("Nobody can write to this customer any more.");
  await expect(page.getByLabel("Message to the customer")).toHaveCount(0);
  expect(mock.find("Meera Iyer").messages).toHaveLength(before);
});

test("a lost press is repeated by the person, with the same ID", async ({ page, mock, isMobile }) => {
  await hold(page, isMobile);
  await page.getByRole("button", { name: "Switch to online payment" }).click();
  await why(page).selectOption("Customer asked on the phone");
  mock.break("POST", /actions$/, "unreachable");
  const press = page.getByRole("button", { name: "Switch to online payment", exact: true });
  await press.click();
  await expect(page.getByRole("alert")).toContainText("You can press again: it is never done twice.");
  // Now the server does it, and only its answer is lost.
  mock.break("POST", /actions$/, "answer lost");
  await press.click();
  await expect(panel(page)).toContainText("Its record shows: Paid online");
  const ids = mock.callsTo("POST", /actions$/).map((call) => call.body.action_id);
  expect(ids).toHaveLength(2);
  expect(new Set(ids).size).toBe(1);
  expect(mock.find("Meera Iyer").receipts).toHaveLength(1);
});

test("an unclear answer blocks the next action, and ends by itself", async ({ page, mock, isMobile }) => {
  mock.courier = "is silent";
  await hold(page, isMobile);
  await page.getByRole("button", { name: "Switch to online payment" }).click();
  await why(page).selectOption("We correct our own mistake");
  await page.getByRole("button", { name: "Switch to online payment", exact: true }).click();
  await expect(panel(page)).toContainText("The courier has not answered clearly yet");
  await page.getByRole("button", { name: "All actions" }).click();
  await expect(page.getByRole("button", { name: /Book a delivery day/ })).toBeDisabled();
  mock.happen(mock.find("Meera Iyer"), "write_settled", (c) => {
    Object.assign(c.receipts[0] ?? {}, { state: "settled" });
  });
  await expect(page.getByRole("button", { name: /Book a delivery day/ })).toBeEnabled();
});

test("what the customer wrote meanwhile stops the press", async ({ page, mock, isMobile }) => {
  await hold(page, isMobile);
  await page.getByRole("button", { name: "Send the parcel back" }).click();
  await why(page).selectOption("Customer asked on the phone");
  mock.streamsWork = false;
  mock.dropStreams();
  mock.write(mock.find("Meera Iyer"), "customer", "Please do not send it back");
  await page.getByRole("button", { name: "Send the parcel back", exact: true }).click();
  await expect(page.getByRole("alert")).toContainText("Nothing was sent, because the conversation changed.");
  await expect(page.getByRole("alert")).toContainText("The customer wrote a new message.");
  expect(mock.find("Meera Iyer").receipts).toHaveLength(0);
});

test("the phone number shows after a press and is gone with the page", async ({ page, mock, isMobile }) => {
  await hold(page, isMobile);
  await page.getByRole("button", { name: "Show number" }).click();
  await expect(page.getByRole("link", { name: mock.phone ?? "" })).toBeVisible();
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
  await expect(page.getByRole("list", { name: "Timeline" })).toContainText("Phone number looked up");
  const kept = await page.evaluate(() => JSON.stringify({ ...localStorage, ...sessionStorage }));
  expect(kept).not.toContain("00042");
  await page.reload();
  if (isMobile) await page.getByRole("button", { name: "Act for the customer" }).click();
  await expect(page.getByRole("button", { name: "Show number" })).toBeVisible();
  mock.phone = null;
  await page.getByRole("button", { name: "Show number" }).click();
  await expect(panel(page)).toContainText("The courier has no number for this parcel.");
});

test("a guest sees the parcel's story, and nothing to press", async ({ page, isMobile }) => {
  await signIn(page, "guest");
  await openCase(page, "A•••");
  if (isMobile) await page.getByRole("radio", { name: /Case and receipts/ }).check({ force: true });
  const story = page.getByRole("list", { name: "Timeline" });
  await expect(story.getByRole("listitem").first()).toContainText("Delivery attempt 1 failed");
  await expect(story).toContainText("The driver noted: the place was not found");
  await story.getByText("What happened in it").click();
  await expect(page.getByRole("list", { name: /An earlier conversation/ })).toContainText("Courier confirmed");
  await expect(panel(page)).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Show number" })).toHaveCount(0);
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
});
