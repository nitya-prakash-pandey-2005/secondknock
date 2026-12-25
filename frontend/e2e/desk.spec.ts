import type { Page } from "@playwright/test";
import type { Detail } from "../src/lib/contract";
import { busyDesk } from "./mock/busy";
import { nextDay, receipt } from "./mock/data";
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
  await expect(band(page)).toContainText("You have this conversation. The assistant is silent.");
}

/** Somebody else at the desk has it. */
const heldBy = (login: string) => (c: Detail) => {
  c.holder = "human";
  c.held_by = { login, me: false };
};
const backToTheBot = (c: Detail) => {
  c.holder = "bot";
  c.held_by = c.handover_reason = c.suggested_reply = null;
  c.lifecycle = "awaiting_customer";
};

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
    mock.break("POST", /login/, { status: 429, code: "slow_down", retryAfter: 600 });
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
    mock.break("GET", /conversations/, { status: 500, code: "internal_error" }, 99);
    await page.reload();
    await expect(page.getByText("This could not be loaded")).toBeVisible();
    await expectAccessible(page);
    mock.repair();
    await page.getByRole("button", { name: "Try again" }).click();
    await expect(page.getByText("No conversations yet")).toBeVisible();
  });
});

test.describe("the overview", () => {
  const overview = (page: Page) => page.getByRole("region", { name: "Overview", exact: true });
  const picture = (page: Page) => page.getByRole("region", { name: /^What became of/ });

  test("shows who waits, what became of everybody, and the proof of the newest decisions", async ({
    page,
    mock,
    isMobile,
  }) => {
    Object.assign(mock, busyDesk());
    await signIn(page, "asha");
    await expect(page.getByRole("heading", { name: "What became of 212 failed deliveries" })).toBeVisible();
    await expect(picture(page)).toContainText("159");
    await expect(picture(page).getByRole("link")).toHaveText([
      /96 Booked/,
      /11 Going back/,
      /4 Pays online/,
      /27 Needs a person/,
      /7 Said STOP/,
      /41 Still open/,
      /26 Closed/,
    ]);
    const decision = overview(page).getByRole("listitem").filter({ hasText: "Asha (demo)" });
    await expect(decision).toContainText("main ghar pe hi thi, kal shaam ko bhej do");
    await expect(decision).toContainText(/Agreed.*evening.*The courier's record shows.*evening/s);
    await expect(decision).toContainText("3 sec after the yes");
    // The change that somebody took back is no proof.
    await expect(overview(page)).not.toContainText("Farhan");
    await expectAccessible(page);
    await expectNoSidewaysScroll(page);
    await overview(page)
      .getByRole("link", { name: /^27 Longest since/ })
      .click();
    await expect(page.getByRole("radio", { name: "Needs a person (27)" })).toBeChecked();
    await expect(caseList(page).getByRole("link")).toHaveCount(27);
    await expect(overview(page)).toHaveCount(isMobile ? 0 : 1);
  });

  test("each end of the picture opens its conversations, and lets them go again", async ({ page, mock, isMobile }) => {
    Object.assign(mock, busyDesk());
    await signIn(page, "asha");
    const end = picture(page).getByRole("link", { name: /Booked/ });
    await end.focus();
    await expect(picture(page)).toContainText("Booked: 96 said yes to a change.");
    await page.keyboard.press("Enter");
    await expect(page).toHaveURL(`/desk?outcome=booked&from=${nextDay(-6)}`);
    await expect(caseList(page).getByRole("link")).toHaveCount(7);
    // Whoever still has to be looked at stands at the top.
    await expect(caseList(page).getByRole("link").nth(0)).toContainText("The customer took it back too late");
    await expect(caseList(page).getByRole("link").nth(1)).toContainText(/Booked, \w{3} \d+ \w{3}, evening/);
    await expectAccessible(page);
    if (isMobile) await page.getByRole("button", { name: /^Remove this filter: Booked, since/ }).click();
    else {
      await expect(end).toHaveAttribute("aria-current", "true");
      await end.click();
    }
    await expect(page).toHaveURL("/desk");
    await expect(end).not.toHaveAttribute("aria-current", "true");
  });

  test("a guest reads made-up names, and no private words", async ({ page, mock }) => {
    Object.assign(mock, busyDesk());
    await signIn(page, "guest");
    await expect(caseList(page).getByRole("link").nth(0)).toContainText("Farhan (demo)");
    await expect(overview(page)).toContainText("Asha (demo)");
    await expectAccessible(page);
  });

  test("a new desk says what will appear, and a broken overview leaves the list alone", async ({ page, mock }) => {
    mock.conversations = [];
    await signIn(page, "asha");
    await expect(page.getByRole("heading", { name: "No failed delivery in the last 7 days" })).toBeVisible();
    await expect(overview(page)).toContainText("No decision yet.");
    await expectAccessible(page);
    mock.conversations = busyDesk().conversations;
    mock.break("GET", /overview/, { status: 500, code: "internal_error", message: "The numbers are resting." }, 99);
    await page.reload();
    await expect(overview(page)).toContainText("The numbers are resting.");
    await expect(caseList(page).getByRole("link").nth(0)).toBeVisible();
    mock.repair();
    await overview(page).getByRole("button", { name: "Try again" }).click();
    await expect(picture(page).getByRole("link", { name: /Booked/ })).toBeVisible();
  });

  test("follows the live desk, also after a visit to a conversation", async ({ page, mock, isMobile }) => {
    await signIn(page, "asha");
    await expect(picture(page).getByRole("link", { name: /Still open/ })).toContainText("1");
    mock.happen(mock.find("Rahul Nair"), "closed", (c) => {
      c.lifecycle = "closed";
    });
    await expect(picture(page).getByRole("link", { name: /1 Closed/ })).toBeVisible();
    await openCase(page, "Rahul Nair");
    await expect(overview(page)).toHaveCount(0);
    await page.getByRole("link", { name: isMobile ? "All conversations" : "Close this conversation" }).click();
    await expect(picture(page)).toBeVisible();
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

test.describe("limits of the server", () => {
  test("too many open pages are explained, and this one still gets news", async ({ page, mock }) => {
    test.slow();
    mock.crowded = true;
    await signIn(page, "asha");
    await expect(page.getByText("Slow updates: too many pages open")).toBeVisible();
    mock.write(mock.find("Rahul Nair"), "customer", "Without the stream");
    await expect(caseList(page).getByText("Without the stream")).toBeVisible({ timeout: 20_000 });
  });

  test("a place in the list that the server does not know leads back to the start", async ({ page, mock }) => {
    mock.pageSize = 2;
    await signIn(page, "asha");
    await expect(caseList(page).getByRole("link")).toHaveCount(2);
    // The place stays unknown, however often we ask for it.
    mock.break("GET", /cursor=/, { status: 422, code: "bad_cursor", message: "Please load the list again." }, 99);
    await page.getByRole("button", { name: "Show more" }).click();
    await expect(page.getByRole("alert")).toContainText("Please load the list again.");
    await page.getByRole("button", { name: "Load again" }).click();
    await expect(page.getByRole("alert")).toHaveCount(0);
    await expect(caseList(page).getByRole("link")).toHaveCount(2);
    mock.repair();
    await page.getByRole("button", { name: "Show more" }).click();
    await expect(caseList(page).getByRole("link")).toHaveCount(4);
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
    await expect(receipt).toContainText(/With the words हाँ, \d\d:\d\d/);
    await expect(receipt).toContainText(/Confirmed, \d\d:\d\d/);
    await receipt.getByText("Evidence").click();
    await expect(receipt).toContainText("2, all with the same key");
    await expect(receipt).toContainText(mock.find("Sunita Devi").receipts[0]?.idempotency_key ?? "?");
    await expect(page.getByText("New attempt booked")).toBeVisible();
    await expect(page.getByText("₹649.50")).toBeVisible();
    const timeline = page.getByRole("list", { name: "Timeline" });
    await expect(timeline.getByRole("listitem").nth(0)).toContainText("Delivery attempt 1 failed");
    await expect(timeline.getByRole("listitem").nth(1)).toContainText("Conversation started");
    await expect(timeline).toContainText("Understood by: Our fixed rules");
    await expect(page.getByRole("main")).not.toContainText(/delivered/i);
    await expectNoSidewaysScroll(page);
    await expectAccessible(page);
  });

  test("a handover shows the reason, the priority, the unfinished change and a suggestion", async ({
    page,
    isMobile,
  }) => {
    await signIn(page, "asha");
    await openCase(page, "Arjun Verma");
    await expect(band(page)).toContainText("Waiting for a person");
    await expect(band(page)).toContainText("Nobody could confirm the change");
    await expect(band(page)).toContainText("High priority");
    await expect(band(page)).toContainText("Not finished with the courier. New delivery attempt");
    await expect(box(page)).toHaveCount(0);
    await showCase(page, isMobile);
    const receipt = page.getByRole("listitem").filter({ hasText: "Customer agreed to" });
    await expect(receipt).toContainText("Not confirmed");
    await expect(receipt).not.toContainText(/Confirmed, \d\d:\d\d/);
    await page.goto("/desk");
    await openCase(page, "Meera Iyer");
    await expect(page.getByRole("heading", { name: "Suggested reply" })).toBeVisible();
    await expect(page.getByRole("button", { name: "Use it" })).toHaveCount(0);
  });

  test("a very long one says that older messages are missing", async ({ page, mock }) => {
    mock.find("Rahul Nair").has_older_messages = true;
    await signIn(page, "asha");
    await openCase(page, "Rahul Nair");
    await expect(log(page)).toContainText(/^Older messages are not shown\./);
    await expectAccessible(page);
    await page.goto("/desk");
    await openCase(page, "Sunita Devi");
    await expect(log(page)).toBeVisible();
    await expect(log(page)).not.toContainText("Older messages");
  });

  test("a closed one offers nothing to press", async ({ page, mock }) => {
    mock.find("Rahul Nair").lifecycle = "closed";
    await signIn(page, "admin");
    await openCase(page, "Rahul Nair");
    await expect(band(page)).toContainText("This conversation is closed");
    await expect(band(page).getByRole("button")).toHaveCount(0);
    await expect(box(page)).toHaveCount(0);
  });

  test("a customer who said STOP cannot be written to", async ({ page }) => {
    await signIn(page, "asha");
    await openCase(page, "Fatima Sheikh");
    await expect(band(page)).toContainText("Nobody may write any more");
    await expect(page.getByRole("button", { name: "Take over" })).toHaveCount(0);
    await expect(box(page)).toHaveCount(0);
  });

  test("a person is still needed while the assistant answers again", async ({ page, mock }) => {
    mock.happen(mock.find("Rahul Nair"), "person_promised", (c) => {
      c.handover_reason = "asked_for_human";
      c.suggested_reply = "Please tell us what the problem is.";
    });
    mock.find("Sunita Devi").handover_reason = "parcel_is_wet";
    await signIn(page, "asha");
    await expect(page.getByRole("radio", { name: "Needs a person (4)" })).toBeAttached();
    await expect(page.getByText("0 active, 1 settled")).toBeVisible();
    const row = caseList(page).getByRole("link", { name: "Rahul Nair" });
    await expect(row).toContainText(mock.find("Rahul Nair").awb);
    await expect(row).toContainText("The customer asked for a person");
    await expect(row).toContainText("Waiting for a yes");
    await expect(caseList(page).getByRole("link", { name: "Sunita Devi" })).toContainText("Parcel is wet");
    await row.click();
    await expect(band(page)).toContainText("A person is needed, although the assistant is answering again");
    await expect(band(page)).toContainText("The customer asked for a person");
    await expect(page.getByText("Please tell us what the problem is.")).toBeVisible();
    await expect(box(page)).toHaveCount(0);
    await expectAccessible(page);
    await page.getByRole("button", { name: "Take over" }).click();
    await page.getByRole("button", { name: "Use it" }).click();
    await expect(box(page)).toHaveValue("Please tell us what the problem is.");
    await page.goto("/desk");
    await expect(row).toContainText("You have it");
    await expect(row).toContainText("The customer asked for a person");
  });

  test("after STOP an open case can be checked and closed, but nobody can write", async ({ page, mock }) => {
    mock.find("Fatima Sheikh").handover_reason = "withdrawn_too_late";
    await signIn(page, "asha");
    const row = caseList(page).getByRole("link", { name: "Fatima Sheikh" });
    await expect(row).toContainText("The customer took it back too late");
    await expect(row).toContainText("Customer said STOP");
    await row.click();
    await expect(band(page)).toContainText("The customer said STOP, but the case is still open");
    const why = page.getByText("Nobody can write to this customer, because they said STOP.");
    await expect(why).toBeVisible();
    await page.getByRole("button", { name: "Take over" }).click();
    await expect(band(page)).toContainText("You have this conversation.");
    await expect(why).toBeVisible();
    await expect(box(page)).toHaveCount(0);
    await expectAccessible(page);
    await expectNoSidewaysScroll(page);
    await page.getByRole("button", { name: "Return to the assistant" }).click();
    await expect(band(page)).toContainText("Nobody may write any more");
    await expect(page.getByRole("button", { name: "Take over" })).toHaveCount(0);
    await page.goto("/desk");
    await expect(page.getByRole("radio", { name: "Needs a person (2)" })).toBeAttached();
  });

  test("receipts say why a change was not sent, or could not be stopped", async ({ page, mock, isMobile }) => {
    const notDone = { confirmation: null, courier_confirmed_at: null, attempts: 0 };
    mock.find("Sunita Devi").receipts = [
      receipt({ ...notDone, state: "dropped", error_code: "EARLIER_FAILED" }),
      receipt({ ...notDone, state: "dropped", error_code: "WITHDRAWN" }),
      receipt({ state: "settled", error_code: "WITHDRAWN" }),
    ];
    await signIn(page, "asha");
    await openCase(page, "Sunita Devi");
    await showCase(page, isMobile);
    const receipts = page.getByRole("listitem").filter({ hasText: "Customer agreed to" });
    await expect(receipts.nth(0)).toContainText(
      "Not sent, because the new address or online payment before it was not accepted.",
    );
    await expect(receipts.nth(1)).toContainText("The customer took it back.");
    await expect(receipts.nth(1)).toContainText("Not confirmed");
    await expect(receipts.nth(2)).toContainText("Courier confirmed");
    await expect(receipts.nth(2)).toContainText("The customer took it back too late.");
    await receipts.nth(0).getByText("Evidence").click();
    await expect(receipts.nth(0)).toContainText("None");
  });

  test("a STOP closes the box of the person who is writing, and keeps the text", async ({ page, mock }) => {
    await hold(page);
    await box(page).fill("Half a sentence");
    mock.happen(mock.find("Meera Iyer"), "opted_out", (c) => {
      c.lifecycle = "opted_out";
      c.suggested_reply = null;
      c.shipment = { ...c.shipment, opted_out: true };
    });
    await expect(box(page)).toHaveCount(0);
    await expect(page.getByText("Nobody can write to this customer, because they said STOP.")).toBeVisible();
    await expect(page.getByText("Half a sentence")).toBeVisible();
    await expect(page.getByText("Nobody has received it.")).toBeVisible();
    await page.getByRole("button", { name: "Return to the assistant" }).click();
    await expect(band(page)).toContainText("Nobody may write any more");
  });

  test("one that does not exist says so", async ({ page }) => {
    await signIn(page, "asha", "/desk/6f1f2a52-0000-4000-8000-00000000dead");
    await expect(page.getByText("This was not found.")).toBeVisible();
  });
});

test.describe("takeover", () => {
  test("a person takes over, uses the suggestion, writes, and returns the chat", async ({ page, mock }) => {
    await hold(page);
    await expect(box(page)).toBeFocused();
    await expectAccessible(page);
    await page.getByRole("button", { name: "Use it" }).click();
    await expect(box(page)).toHaveValue("டெலிவரியில் என்ன சிக்கல் என்று சொல்லுங்கள்.");
    await page.keyboard.press("Enter");
    await expect(log(page).getByText("Sent", { exact: true })).toBeVisible();
    await expect(box(page)).toHaveValue("");
    expect(mock.callsTo("POST", /./).every((c) => /auth/.test(c.path) || c.csrf)).toBe(true);
    await page.getByRole("button", { name: "Return to the assistant" }).click();
    await expect(band(page)).toContainText("The assistant is answering");
    await expect(box(page)).toHaveCount(0);
  });

  test("the box gets the focus, however late the browser draws it", async ({ page, mock }) => {
    // React asks for its turn to draw with a message to itself. Here every such message is late,
    // so anything that only hopes that the box is there by now comes too early.
    await page.addInitScript(() => {
      const post = MessagePort.prototype.postMessage as (this: MessagePort, message: unknown) => void;
      MessagePort.prototype.postMessage = function (this: MessagePort, message: unknown) {
        setTimeout(() => post.call(this, message), 50);
      };
    });
    // Without the stream, so that nothing else can bring the new state.
    mock.streamsWork = false;
    await hold(page);
    await expect(box(page)).toBeFocused();
    await page.getByRole("button", { name: "Return to the assistant" }).click();
    await expect(box(page)).toHaveCount(0);
    await page.getByRole("button", { name: "Take over" }).click();
    await expect(box(page)).toBeFocused();
  });

  test("a lost race shows who was quicker and the new state", async ({ page, mock }) => {
    mock.streamsWork = false;
    await signIn(page, "asha");
    await openCase(page, "Meera Iyer");
    await expect(band(page)).toContainText("Waiting for a person");
    mock.happen(mock.find("Meera Iyer"), "taken_over", heldBy("ravi"));
    await page.getByRole("button", { name: "Take over" }).click();
    const notice = page.getByRole("alert").filter({ hasText: "Nothing was done" });
    await expect(notice).toContainText("ravi took over the conversation.");
    await expect(band(page)).toContainText("ravi has this conversation. The assistant is silent.");
    await expect(box(page)).toHaveCount(0);
    expect(mock.callsTo("POST", /takeover/)).toHaveLength(1);
    await expectAccessible(page);
    await page.getByRole("button", { name: "Understood" }).click();
    await expect(notice).toHaveCount(0);
  });

  test("a customer who writes meanwhile stops the takeover, and the person decides again", async ({ page, mock }) => {
    mock.streamsWork = false;
    await signIn(page, "asha");
    await openCase(page, "Meera Iyer");
    await expect(band(page)).toContainText("Waiting for a person");
    mock.write(mock.find("Meera Iyer"), "customer", "Are you still there?");
    await page.getByRole("button", { name: "Take over" }).click();
    await expect(page.getByRole("alert")).toContainText("The customer wrote a new message.");
    await expect(log(page).getByText("Are you still there?")).toBeVisible();
    await page.waitForTimeout(1_500);
    expect(mock.callsTo("POST", /takeover/)).toHaveLength(1);
    expect(mock.find("Meera Iyer").holder).toBe("bot");
    await page.getByRole("button", { name: "Take over" }).click();
    await expect(band(page)).toContainText("You have this conversation.");
    await expect(page.getByRole("alert")).toHaveCount(0);
  });

  test("a return that is refused keeps the typed text and is not repeated", async ({ page, mock }) => {
    mock.streamsWork = false;
    await hold(page);
    await box(page).fill("Half a sentence");
    mock.write(mock.find("Meera Iyer"), "customer", "One more thing");
    await page.getByRole("button", { name: "Return to the assistant" }).click();
    await expect(page.getByRole("alert")).toContainText("Nothing was done, because the conversation changed.");
    await expect(page.getByRole("alert")).toContainText("The customer wrote a new message.");
    await expect(log(page).getByText("One more thing")).toBeVisible();
    await expect(box(page)).toHaveValue("Half a sentence");
    await page.waitForTimeout(1_500);
    expect(mock.callsTo("POST", /return/)).toHaveLength(1);
    expect(mock.find("Meera Iyer").holder).toBe("human");
  });

  test("text that was being typed is kept when somebody returns the chat", async ({ page, mock }) => {
    mock.streamsWork = false;
    await hold(page);
    await box(page).fill("Half a sentence");
    mock.happen(mock.find("Meera Iyer"), "given_back", backToTheBot);
    await page.getByRole("button", { name: "Return to the assistant" }).click();
    await expect(page.getByRole("alert")).toContainText("The conversation went back to the assistant.");
    await expect(box(page)).toHaveCount(0);
    await expect(page.getByText("Your unsent text is kept.")).toBeVisible();
    await expect(page.getByText("Half a sentence")).toBeVisible();
    await expectAccessible(page);
    await expectNoSidewaysScroll(page);
    await page.reload();
    await expect(page.getByText("Half a sentence")).toBeVisible();
    await page.getByRole("button", { name: "Take over" }).click();
    await expect(box(page)).toHaveValue("Half a sentence");
    await expect(page.getByText("Your unsent text is kept.")).toHaveCount(0);
  });

  test("when the new state cannot be loaded either, the page says so", async ({ page, mock }) => {
    mock.streamsWork = false;
    await signIn(page, "asha");
    await openCase(page, "Meera Iyer");
    await expect(band(page)).toContainText("Waiting for a person");
    mock.happen(mock.find("Meera Iyer"), "taken_over", heldBy("ravi"));
    const { ref } = mock.find("Meera Iyer");
    mock.break("GET", new RegExp(ref), { status: 500, code: "internal_error", message: "Something went wrong." }, 99);
    await page.getByRole("button", { name: "Take over" }).click();
    await expect(page.getByText("The new state could not be loaded. Something went wrong.")).toBeVisible();
    mock.repair();
    await page.getByRole("button", { name: "Try again" }).click();
    await expect(band(page)).toContainText("ravi has this conversation.");
    expect(mock.callsTo("POST", /takeover/)).toHaveLength(1);
  });

  test("only the holder or an admin can return a conversation", async ({ page, mock }) => {
    heldBy("ravi")(mock.find("Rahul Nair"));
    const giveBack = page.getByRole("button", { name: "Return to the assistant" });
    await signIn(page, "asha");
    await expect(caseList(page).getByRole("link", { name: "Rahul Nair" })).toContainText("ravi has it");
    await openCase(page, "Rahul Nair");
    await expect(band(page)).toContainText("ravi has this conversation.");
    await expect(band(page).getByRole("button")).toHaveCount(0);
    await expect(box(page)).toHaveCount(0);
    await expectAccessible(page);
    await page.getByRole("button", { name: "Sign out" }).click();
    await expect(page).toHaveURL("/login");
    await signIn(page, "admin");
    await openCase(page, "Rahul Nair");
    await expect(band(page)).toContainText("ravi has this conversation.");
    await expect(box(page)).toHaveCount(0);
    await giveBack.click();
    await expect(band(page)).toContainText("The assistant is answering");
    await expect(giveBack).toHaveCount(0);
  });

  test("a message that is too long is not cut and not sent", async ({ page, mock }) => {
    await hold(page);
    await box(page).fill("a".repeat(2_001));
    await expect(page.getByText("This is too long to send: 2001 characters. The most is 2000.")).toBeVisible();
    await expect(send(page)).toBeDisabled();
    await box(page).press("Enter");
    await expect(box(page)).toHaveValue("a".repeat(2_001));
    expect(mock.callsTo("POST", /messages/)).toHaveLength(0);
    await box(page).fill("a".repeat(2_000));
    await expect(send(page)).toBeEnabled();
  });

  test("a takeover whose answer is lost is recognised, not repeated", async ({ page, mock }) => {
    await signIn(page, "asha");
    await openCase(page, "Meera Iyer");
    mock.break("POST", /takeover/, "answer lost");
    await page.getByRole("button", { name: "Take over" }).click();
    await expect(band(page)).toContainText("You have this conversation.");
    await expect(page.getByText("The connection was lost.")).toHaveCount(0);
    await expect(box(page)).toBeFocused();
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
    await expect(log(page).getByText("This message could be read as a promise")).toBeVisible();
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
    mock.happen(mock.find("Meera Iyer"), "given_back", backToTheBot);
    await box(page).fill("Hello, are you there?");
    await page.keyboard.press("Enter");
    await expect(log(page).getByText("Please take over the conversation first.")).toBeVisible();
    await expect(log(page).getByText("Hello, are you there?")).toBeVisible();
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
    heldBy("ravi")(mock.find("Rahul Nair"));
    mine.facts = { ...mine.facts, line1: "12 Garden Street", pincode: "600004", slot: "evening", on_date: nextDay(1) };
    await signIn(page, "guest", `/desk/${mine.ref}`);
    await expect(page.getByRole("heading", { name: "M•••" })).toBeVisible();
    await expect(page.getByRole("button", { name: "Take over" })).toBeDisabled();
    await expect(page.getByText("Your view cannot change anything.")).toBeVisible();
    await showCase(page, isMobile);
    await expect(page.getByText("Full names and addresses are hidden in this view.")).toBeVisible();
    await expect(page.getByText("Garden Street")).toHaveCount(0);
    await expectAccessible(page);
    await page.goto(`/desk/${mock.find("Rahul Nair").ref}`);
    await expect(band(page)).toContainText("r••• has this conversation.");
    await expect(band(page).getByRole("button")).toHaveCount(0);
    await expect(box(page)).toHaveCount(0);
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
