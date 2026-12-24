import type { Page } from "@playwright/test";
import { nextDay } from "./mock/data";
import { caseList, expect, expectAccessible, expectNoSidewaysScroll, openCase, signIn, test } from "./screens";

const band = (page: Page) => page.getByRole("region", { name: "Who is answering" });
const log = (page: Page) => page.getByRole("log", { name: "Messages" });
const box = (page: Page) => page.getByLabel("Message to the customer");
const send = (page: Page) => page.getByRole("button", { name: "Send", exact: true });
const showCase = async (page: Page, isMobile: boolean) => {
  if (isMobile) await page.getByRole("radio", { name: /Case and receipts/ }).check({ force: true });
};

async function hold(page: Page, name = "Meera Iyer") {
  await signIn(page, "asha");
  await openCase(page, name);
  await page.getByRole("button", { name: "Take over" }).click();
  await expect(band(page)).toContainText("The assistant is silent");
}

test.describe("signing in", () => {
  test("a stranger is asked to sign in and comes back to the same place", async ({ page, mock }) => {
    const { ref } = mock.find("Sunita Devi");
    await page.goto(`/desk/${ref}?reason=COD_NOT_READY`);
    await expect(page.getByRole("heading", { name: "Open the desk" })).toBeVisible();
    await expectAccessible(page);
    await expectNoSidewaysScroll(page);
    await page.getByLabel("Name").fill("Asha ");
    await page.getByLabel("Password").fill("wrong");
    await page.keyboard.press("Enter");
    await expect(page.getByRole("alert")).toHaveText("The name or the password is wrong.");
    await expect(page.getByLabel("Password")).toHaveValue("");
    await page.getByLabel("Password").fill("desk-password");
    await page.keyboard.press("Enter");
    await expect(page).toHaveURL(`/desk/${ref}?reason=COD_NOT_READY`);
    await expect(page.getByRole("heading", { name: "Sunita Devi" })).toBeVisible();
  });

  test("too many tries are explained with the waiting time", async ({ page, mock }) => {
    mock.break("POST", /login/, { status: 429, code: "too_many", retryAfter: 600 });
    await page.goto("/login");
    await page.getByLabel("Name").fill("asha");
    await page.getByLabel("Password").fill("x");
    await page.getByRole("button", { name: "Sign in", exact: true }).click();
    await expect(page.getByRole("alert")).toHaveText("Too many tries. Wait 10 minutes and try again.");
  });

  test("signing out closes the desk", async ({ page, mock }) => {
    await signIn(page, "asha");
    await page.getByRole("button", { name: "Sign out" }).click();
    await expect(page).toHaveURL("/login");
    expect(mock.callsTo("POST", /logout/)[0]?.csrf).toBeTruthy();
    await page.goto("/metrics");
    await expect(page).toHaveURL("/login?next=%2Fmetrics");
  });

  test("a session that ends keeps the unsent words and leads back", async ({ page, mock }) => {
    await hold(page);
    const address = page.url();
    await box(page).fill("Please send the house number");
    mock.endSessions();
    await send(page).click();
    await expect(page.getByText("Your session has ended.")).toBeVisible();
    await page.getByLabel("Name").fill("asha");
    await page.getByLabel("Password").fill("desk-password");
    await page.keyboard.press("Enter");
    await expect(page).toHaveURL(address);
    await expect(log(page).getByText("Please send the house number")).toHaveCount(1);
    await expect.poll(() => mock.find("Meera Iyer").messages.filter((m) => m.author === "human").length).toBe(1);
    const ids = mock.callsTo("POST", /messages/).map((c) => c.body.client_message_id);
    expect(ids).toHaveLength(2);
    expect(new Set(ids).size).toBe(1);
  });
});

test.describe("the list", () => {
  test("shows who needs a person, filters, and keeps the filter after a reload", async ({ page, mock }) => {
    await signIn(page, "asha");
    await expect(caseList(page).getByRole("link")).toHaveCount(5);
    await expect(page).toHaveTitle("(2) Live desk | SecondKnock");
    await expect(caseList(page).getByRole("link", { name: "Rahul Nair" })).toContainText("Simulated");
    await expectAccessible(page);
    await expectNoSidewaysScroll(page);

    await page.getByRole("radio", { name: "Needs a person (2)" }).check({ force: true });
    await expect(caseList(page).getByRole("link")).toHaveCount(2);
    await page.getByRole("button", { name: "Filters" }).click();
    await page.getByLabel("Language").selectOption("Tamil");
    await expect(caseList(page).getByRole("link")).toHaveCount(1);
    await expectAccessible(page);
    await page.reload();
    await expect(caseList(page).getByRole("link")).toHaveCount(1);
    await page.getByRole("button", { name: /Filters/ }).click();
    await page.getByRole("button", { name: "Clear filters" }).click();
    await expect(caseList(page).getByRole("link")).toHaveCount(5);

    await page.getByLabel("Tracking number").fill(mock.find("Arjun Verma").awb);
    await expect(caseList(page).getByRole("link")).toHaveCount(1);
    await page.getByLabel("Tracking number").fill("NOTHING");
    await expect(page.getByText("No conversation matches")).toBeVisible();
    await page.getByRole("button", { name: "Show all" }).click();
    await expect(caseList(page).getByRole("link")).toHaveCount(5);
    await expect(page.getByLabel("Tracking number")).toHaveValue("");
  });

  test("loads more, and a live update keeps the longer list", async ({ page, mock }) => {
    mock.pageSize = 2;
    await signIn(page, "asha");
    await expect(caseList(page).getByRole("link")).toHaveCount(2);
    await page.getByRole("button", { name: "Show more" }).click();
    await expect(caseList(page).getByRole("link")).toHaveCount(4);
    mock.write(mock.find("Fatima Sheikh"), "customer", "Hello again");
    await expect(caseList(page).getByText("Hello again")).toBeVisible();
    await expect(caseList(page).getByRole("link")).toHaveCount(4);
  });

  test("has loading, empty and error states", async ({ page, mock }) => {
    await signIn(page, "asha");
    await expect(caseList(page)).toBeVisible();
    mock.hold();
    await page.reload();
    await expect(page.getByRole("main").getByText("Loading").first()).toBeAttached();
    mock.conversations = [];
    mock.release();
    await expect(page.getByText("No conversations yet")).toBeVisible();
    await expectAccessible(page);
    mock.break("GET", /conversations/, { status: 500, code: "broken" }, 99);
    await page.reload();
    await expect(page.getByText("This could not be loaded")).toBeVisible();
    await expectAccessible(page);
    mock.repair();
    await page.getByRole("button", { name: "Try again" }).click();
    await expect(page.getByText("No conversations yet")).toBeVisible();
  });
});

test.describe("live updates", () => {
  test("a customer's message appears by itself, in the list and in the open chat", async ({ page, mock }) => {
    await signIn(page, "asha");
    await expect(page.getByText("Live", { exact: true })).toBeVisible();
    await openCase(page, "Rahul Nair");
    await expect(log(page)).toBeVisible();
    mock.write(mock.find("Rahul Nair"), "customer", "Yes please");
    await expect(log(page).getByText("Yes please")).toBeVisible();
  });

  test("a broken stream is shown, retried, and caught up", async ({ page, mock }) => {
    await signIn(page, "asha");
    await expect(page.getByText("Live", { exact: true })).toBeVisible();
    mock.streamsWork = false;
    mock.dropStreams();
    await expect(page.getByText("Reconnecting", { exact: true })).toBeVisible();
    mock.write(mock.find("Rahul Nair"), "customer", "While you were away");
    await page.getByRole("button", { name: "Refresh" }).click();
    await expect(caseList(page).getByText("While you were away")).toBeVisible();
    mock.write(mock.find("Rahul Nair"), "customer", "And again");
    mock.streamsWork = true;
    await expect(page.getByText("Live", { exact: true })).toBeVisible({ timeout: 20_000 });
    await expect(caseList(page).getByText("And again")).toBeVisible();
  });
});

test.describe("a conversation", () => {
  test("shows the chat, the facts, the courier's record, the receipt and the timeline", async ({
    page,
    mock,
    isMobile,
  }) => {
    await signIn(page, "asha");
    await openCase(page, "Sunita Devi");
    await expect(log(page).getByText("कल शाम को नकद तैयार रहेगा")).toBeVisible();
    await expect(log(page).getByText("कल शाम को नकद तैयार रहेगा")).toHaveAttribute("lang", "hi");
    await expectAccessible(page);
    await showCase(page, isMobile);
    const receipt = page.getByRole("listitem").filter({ hasText: "Customer agreed to" });
    await expect(receipt).toContainText("Courier confirmed");
    await expect(receipt).toContainText("nothing was booked twice");
    await receipt.getByText("Evidence").click();
    await expect(receipt).toContainText("2, all with the same key");
    await expect(receipt).toContainText(mock.find("Sunita Devi").receipts[0]?.idempotency_key ?? "?");
    await expect(page.getByText("New attempt booked")).toBeVisible();
    await expect(page.getByText("₹649.50")).toBeVisible();
    await expect(page.getByRole("list", { name: "Timeline" })).toContainText("Delivery failed");
    await expect(page.getByRole("main")).not.toContainText(/delivered/i);
    await expectNoSidewaysScroll(page);
    await expectAccessible(page);
  });

  test("a handover shows the reason, the priority, the unfinished change and a suggestion", async ({ page }) => {
    await signIn(page, "asha");
    await openCase(page, "Arjun Verma");
    await expect(band(page)).toContainText("Waiting for a person");
    await expect(band(page)).toContainText("Nobody could confirm the change");
    await expect(band(page)).toContainText("High priority");
    await expect(band(page)).toContainText("Not finished with the courier. New delivery attempt");
    await expect(page.getByRole("heading", { name: "Suggested reply" })).toBeVisible();
    await expect(box(page)).toHaveCount(0);
  });

  test("a customer who said STOP cannot be written to", async ({ page }) => {
    await signIn(page, "asha");
    await openCase(page, "Fatima Sheikh");
    await expect(band(page)).toContainText("Nobody may write any more");
    await expect(page.getByRole("button", { name: "Take over" })).toHaveCount(0);
    await expect(box(page)).toHaveCount(0);
  });

  test("one that does not exist says so", async ({ page }) => {
    await signIn(page, "asha", "/desk/6f1f2a52-0000-4000-8000-00000000dead");
    await expect(page.getByText("There is no such conversation.")).toBeVisible();
  });
});

test.describe("takeover", () => {
  test("a person takes over, uses the suggestion, writes, and returns the chat", async ({ page, mock }) => {
    await hold(page);
    await expect(box(page)).toBeFocused();
    await expectAccessible(page);
    await page.getByRole("button", { name: "Use it" }).click();
    await expect(box(page)).toHaveValue(/வணக்கம்/);
    await page.keyboard.press("Enter");
    await expect(log(page).getByText("Sent", { exact: true })).toBeVisible();
    await expect(box(page)).toHaveValue("");
    expect(mock.callsTo("POST", /./).every((c) => /auth/.test(c.path) || c.csrf)).toBe(true);
    await page.getByRole("button", { name: "Return to the assistant" }).click();
    await expect(band(page)).toContainText("The assistant is answering");
    await expect(box(page)).toHaveCount(0);
  });

  test("a lost race shows who was quicker and the new state", async ({ page, mock }) => {
    mock.streamsWork = false;
    await signIn(page, "asha");
    await openCase(page, "Meera Iyer");
    await expect(band(page)).toContainText("Waiting for a person");
    mock.happen(mock.find("Meera Iyer"), "taken_over", (c) => (c.holder = "human"));
    await page.getByRole("button", { name: "Take over" }).click();
    const notice = page.getByRole("alert").filter({ hasText: "Nothing was done" });
    await expect(notice).toContainText("A colleague took over the conversation.");
    await expect(band(page)).toContainText("The assistant is silent");
    await expectAccessible(page);
    await page.getByRole("button", { name: "Understood" }).click();
    await expect(notice).toHaveCount(0);
  });

  test("a takeover whose answer is lost is recognised, not repeated", async ({ page, mock }) => {
    await signIn(page, "asha");
    await openCase(page, "Meera Iyer");
    mock.break("POST", /takeover/, "answer lost");
    await page.getByRole("button", { name: "Take over" }).click();
    await expect(band(page)).toContainText("The assistant is silent");
    await expect(page.getByText("Nothing was done")).toHaveCount(0);
    expect(mock.callsTo("POST", /takeover/)).toHaveLength(1);
  });

  test("two quick taps on Send send one message", async ({ page, mock }) => {
    await hold(page);
    await box(page).fill("On our way to check this");
    await send(page).evaluate((button: HTMLButtonElement) => {
      button.click();
      button.click();
    });
    await expect(log(page).getByText("Sent", { exact: true })).toBeVisible();
    expect(mock.callsTo("POST", /messages/)).toHaveLength(1);
    await expect(log(page).getByText("On our way to check this")).toHaveCount(1);
  });

  test("a message whose answer is lost goes again with the same ID and is shown once", async ({ page, mock }) => {
    await hold(page);
    mock.break("POST", /messages/, "answer lost");
    await box(page).fill("We are checking the address");
    await send(page).click();
    await expect.poll(() => mock.callsTo("POST", /messages/).length, { timeout: 15_000 }).toBe(2);
    const ids = mock.callsTo("POST", /messages/).map((c) => c.body.client_message_id);
    expect(new Set(ids).size).toBe(1);
    await expect(log(page).getByText("We are checking the address")).toHaveCount(1);
    expect(mock.find("Meera Iyer").messages.filter((m) => m.author === "human")).toHaveLength(1);
  });

  test("a promise is refused, explained, and can be edited", async ({ page, mock }) => {
    await hold(page);
    await box(page).fill("You get a refund today");
    await page.keyboard.press("Enter");
    await expect(log(page).getByText("This promises money.")).toBeVisible();
    await expectAccessible(page);
    await page.getByRole("button", { name: "Edit" }).click();
    await expect(box(page)).toHaveValue("You get a refund today");
    await box(page).fill("We will call you today");
    await page.keyboard.press("Enter");
    await expect(log(page).getByText("We will call you today")).toBeVisible();
    await expect(log(page).getByText("You get a refund today")).toHaveCount(0);
    const ids = mock.callsTo("POST", /messages/).map((c) => c.body.client_message_id);
    expect(new Set(ids).size).toBe(2);
  });

  test("a reply after the case went back is refused and the new state is shown", async ({ page, mock }) => {
    mock.streamsWork = false;
    await hold(page);
    mock.happen(mock.find("Meera Iyer"), "returned", (c) => (c.holder = "bot"));
    await box(page).fill("Hello, are you there?");
    await page.keyboard.press("Enter");
    await expect(log(page).getByText("This conversation is not held by you any more.")).toBeVisible();
    await expect(band(page)).toContainText("The assistant is answering");
    await expect(box(page)).toHaveCount(0);
  });

  test("everything works from the keyboard", async ({ page, isMobile }) => {
    await signIn(page, "asha");
    await caseList(page).getByRole("link", { name: "Meera Iyer" }).focus();
    await page.keyboard.press("Enter");
    if (isMobile) await expect(page.getByRole("region", { name: "Conversation", exact: true })).toBeFocused();
    await page.getByRole("button", { name: "Take over" }).focus();
    await page.keyboard.press("Enter");
    await expect(box(page)).toBeFocused();
    await page.keyboard.type("line one");
    await page.keyboard.press("Shift+Enter");
    await page.keyboard.type("line two");
    await expect(box(page)).toHaveValue("line one\nline two");
    await page.keyboard.press("Enter");
    await expect(log(page).getByText("line one line two")).toBeVisible();
    if (isMobile) {
      await page.getByRole("link", { name: "All conversations" }).click();
      await expect(caseList(page).getByRole("link", { name: "Meera Iyer" })).toBeFocused();
    }
  });
});

test.describe("a guest", () => {
  test("sees masked fields and disabled buttons with the reason", async ({ page, mock, isMobile }) => {
    const mine = mock.find("Meera Iyer");
    mine.facts = { ...mine.facts, line1: "12 Garden Street", pincode: "600004", slot: "evening", on_date: nextDay(1) };
    await signIn(page, "guest", `/desk/${mine.ref}`);
    await expect(page.getByRole("heading", { name: "M•••" })).toBeVisible();
    await expect(page.getByRole("button", { name: "Take over" })).toBeDisabled();
    await expect(page.getByText("Your view cannot change anything.")).toBeVisible();
    await showCase(page, isMobile);
    await expect(page.getByText("Full names and addresses are hidden in this view.")).toBeVisible();
    await expectAccessible(page);
    await page.goto("/metrics");
    await expect(page.getByRole("button", { name: /Export/ })).toBeDisabled();
    await expect(page.getByText("The export needs a team account.")).toBeVisible();
    await page.goto("/settings");
    await expect(page.getByText("Changing them needs an admin account.")).toBeVisible();
    await expect(page.getByRole("switch", { name: "English" })).toBeDisabled();
    await expect(page.getByRole("button", { name: "Save changes" })).toHaveCount(0);
  });

  test("can switch to a team account and stays on the page", async ({ page }) => {
    await signIn(page, "guest", "/metrics");
    await page.getByRole("link", { name: "Sign in", exact: true }).filter({ visible: true }).click();
    await page.getByLabel("Name").fill("asha");
    await page.getByLabel("Password").fill("desk-password");
    await page.keyboard.press("Enter");
    await expect(page).toHaveURL("/metrics");
    await expect(page.getByRole("button", { name: /Export/ })).toBeEnabled();
  });
});
