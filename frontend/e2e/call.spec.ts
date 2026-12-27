import type { Page } from "@playwright/test";
import { plugIn } from "./microphone";
import type { Call as Request } from "./mock/server";
import { expect, expectAccessible, expectNoSidewaysScroll, openCase, signIn, test } from "./screens";

/**
 * The one automated call, in a real browser: the real worklets, noise remover, filters and turn
 * finder, under the real security policy. Only the two ends are made up: a microphone with a
 * synthetic voice in it, and the browser's voice, which here takes no time.
 */

const log = (page: Page) => page.getByRole("log", { name: "Your chat" });
const box = (page: Page) => page.getByLabel("Your message");
const callMe = (page: Page) => page.getByRole("button", { name: "Do not reply, and let it call me" });
const incoming = (page: Page) => page.getByRole("region", { name: "Incoming call" });
const call = (page: Page) => page.getByRole("region", { name: "Call", exact: true });
const press = (page: Page, name: string) => page.getByRole("button", { name, exact: true }).click();
const yourTurn = (page: Page) => expect(call(page)).toContainText("Your turn. Please speak.", { timeout: 15_000 });

async function start(page: Page) {
  await page.goto("/try");
  await press(page, "Start the conversation");
  await expect(log(page)).toBeVisible();
}

async function answered(page: Page) {
  await start(page);
  await callMe(page).click();
  await press(page, "Answer");
  await yourTurn(page);
}

async function speak(page: Page) {
  await page.evaluate(() => window.speakNow());
}

const turns = (calls: Request[]) => calls.map((one) => new URLSearchParams(one.path.split("?")[1]));

test.describe("the automated call", () => {
  test.beforeEach(({ mock }) => {
    mock.hasCalls = true;
  });

  test("without a key for the speech service nothing on the page speaks of calls", async ({ page, mock }) => {
    mock.hasCalls = false;
    await start(page);
    await expect(box(page)).toBeVisible();
    await expect(callMe(page)).toHaveCount(0);
  });

  test("a visitor lets it call, answers, and books a day by voice", async ({ page, context, mock }) => {
    test.slow();
    await plugIn(context);
    const files: string[] = [];
    page.on("request", (request) => files.push(request.url()));
    // Playwright does not see what an audio thread loads, only this file of the noise remover.
    const cleaners = () => files.filter((url) => /rnnoise.*\.wasm$/.test(url));
    await start(page);
    await callMe(page).click();

    await expect(incoming(page)).toContainText("Incoming automated call");
    await expect(incoming(page)).toContainText("no phone line");
    await expectAccessible(page);
    await expectNoSidewaysScroll(page);
    expect(await page.evaluate(() => window.microphones)).toBe(0);
    expect(cleaners()).toEqual([]);

    await press(page, "Answer");
    await yourTurn(page);
    expect(await page.evaluate(() => window.said)).toEqual([
      "Hello! This is an automated call about your parcel.",
      "Which day and time would suit you?",
    ]);
    await expect(call(page).getByRole("heading", { name: "Automated call" })).toBeFocused();
    await expect(box(page)).toHaveCount(0);
    await expectAccessible(page);
    await expectNoSidewaysScroll(page);
    await expect.poll(() => cleaners().length).toBe(1);
    // The noise remover really runs under our security policy: the steady hiss of the room, which
    // the page hears as it is at first, gets quieter. noise.test.ts measures by how much.
    // The middle one of the last 20 moments, so that a gap in the sound does not count.
    // A slow machine needs longer for it than the 8 seconds after which the call asks "Are you
    // still there?". So what was said is checked before this, and the call listens again after it.
    const left = () =>
      page.evaluate(() => {
        const last = window.levels.slice(-20).sort((a, b) => a - b);
        return (last[10] ?? 1) / Math.max(...window.levels);
      });
    await expect.poll(left, { timeout: 14_000 }).toBeLessThan(0.7);
    expect(await page.evaluate(() => Math.max(...window.levels))).toBeGreaterThan(0.002);
    await yourTurn(page);

    mock.hears = ["Tomorrow evening", "Yes"];
    await speak(page);
    await expect(call(page)).toContainText("We heard: Tomorrow evening", { timeout: 15_000 });
    await yourTurn(page);
    await speak(page);
    await expect(call(page)).toContainText("The call is over", { timeout: 15_000 });
    await expectAccessible(page);
    await press(page, "Back to the chat");
    await expect(call(page)).toHaveCount(0);
    await expect(page.getByRole("region", { name: "What the courier sees" })).toContainText("New attempt booked");
    await expect(log(page).getByText("Your delivery is booked for tomorrow")).toBeVisible();
    await expect(
      log(page)
        .getByText(/, in the call/)
        .first(),
    ).toBeVisible();

    const sent = mock.callsTo("POST", /turns/);
    expect(sent).toHaveLength(2);
    // The sentence with a little before and after it, at 32,000 bytes a second. Not the silence.
    for (const { sound } of sent) {
      expect(sound).toBeGreaterThan(1.2 * 32_000);
      expect(sound).toBeLessThan(4 * 32_000);
    }
    expect(files.filter((url) => !/^(data|blob):/.test(url) && !url.startsWith(mock.url))).toEqual([]);
  });

  test("declining it needs no microphone and leaves the chat open", async ({ page, context, mock }) => {
    await plugIn(context);
    await start(page);
    await callMe(page).click();
    await page.getByRole("button", { name: "Decline" }).focus();
    await page.keyboard.press("Enter");
    await expect(incoming(page)).toHaveCount(0);
    await expect(log(page).getByText("Our delivery team will take this over.")).toBeVisible();
    await expect(box(page)).toBeFocused();
    await expect(callMe(page)).toHaveCount(0);
    expect(mock.callsTo("POST", /call\/end$/)[0]?.body.reason).toBe("declined");
    expect(await page.evaluate(() => window.microphones)).toBe(0);
  });

  test("a refused microphone ends the call and says why", async ({ page, context, mock }) => {
    await plugIn(context, "refused");
    await start(page);
    await callMe(page).click();
    await press(page, "Answer");
    await expect(call(page).getByRole("alert")).toContainText("The microphone could not be used");
    expect(mock.callsTo("POST", /call\/answer$/)).toHaveLength(0);
    expect(mock.callsTo("POST", /call\/end$/)[0]?.body.reason).toBe("no_microphone");
    await press(page, "Back to the chat");
    await expect(box(page)).toBeVisible();
  });

  test("who would rather type goes back to the chat at once", async ({ page, context, mock }) => {
    await plugIn(context);
    await answered(page);
    const mute = page.getByRole("button", { name: "Mute" });
    await mute.click();
    await expect(mute).toHaveAttribute("aria-pressed", "true");
    await expect(call(page)).toContainText("Your microphone is off");
    mock.hears = ["Tomorrow evening"];
    await speak(page);
    await page.waitForTimeout(3_000);
    expect(mock.callsTo("POST", /turns/)).toHaveLength(0);

    await press(page, "Type instead");
    await expect(call(page)).toHaveCount(0);
    await expect(box(page)).toBeFocused();
    expect(mock.callsTo("POST", /call\/end$/)[0]?.body.reason).toBe("typed");
    await box(page).fill("Tomorrow evening");
    await box(page).press("Enter");
    await expect(log(page).getByText("Is this correct?")).toBeVisible();
  });

  test("a turn whose answer is lost is sent again as the same turn", async ({ page, context, mock }) => {
    await plugIn(context);
    await answered(page);
    mock.hears = ["Tomorrow evening", "Yes", "No"];
    await speak(page);
    await expect(call(page)).toContainText("We heard: Tomorrow evening", { timeout: 15_000 });
    await yourTurn(page);
    mock.break("POST", /turns/, "answer lost", 2);
    await speak(page);
    await expect(call(page)).toContainText("The connection is weak", { timeout: 15_000 });
    await expect(call(page)).toContainText("The call is over", { timeout: 15_000 });
    const [, ...yes] = turns(mock.callsTo("POST", /turns/));
    expect(yes).toHaveLength(3);
    expect(new Set(yes.map((query) => query.get("client_message_id"))).size).toBe(1);
    expect(mock.hears).toEqual(["No"]);
  });

  test("STOP by voice ends the call and the conversation", async ({ page, context, mock }) => {
    await plugIn(context);
    await answered(page);
    mock.hears = ["Stop"];
    await speak(page);
    await expect(call(page)).toContainText("The call is over", { timeout: 15_000 });
    await press(page, "Back to the chat");
    await expect(page.getByText("This conversation has ended.")).toBeVisible();
    await expect(callMe(page)).toHaveCount(0);
  });

  test("a call that was answered in one window stops ringing in the other", async ({ page, context, mock }) => {
    await plugIn(context);
    await start(page);
    // A copy of the tab, with the same conversation in it.
    const [second] = await Promise.all([context.waitForEvent("page"), page.evaluate(() => window.open("/try"))]);
    await expect(log(second)).toBeVisible();
    mock.ring();
    await expect(incoming(page)).toBeVisible({ timeout: 15_000 });
    await second.bringToFront();
    await expect(incoming(second)).toBeVisible({ timeout: 15_000 });
    await press(second, "Answer");
    await yourTurn(second);
    await page.bringToFront();
    await expect(call(page)).toContainText("The call is in another window", { timeout: 15_000 });
    expect(mock.callsTo("POST", /call\/answer$/)).toHaveLength(1);
  });

  test("closing the page in the middle ends the call, and it does not ring again", async ({ page, context, mock }) => {
    await plugIn(context);
    await answered(page);
    await page.reload();
    await expect(log(page)).toBeVisible();
    await expect.poll(() => mock.callsTo("POST", /call\/end$/).map((one) => one.body.reason)).toEqual(["lost"]);
    await expect(incoming(page)).toHaveCount(0);
    await expect(box(page)).toBeVisible();
  });

  test.describe("when its files are gone", () => {
    test.use({ allowedProblems: /ERR_FAILED/ });
    test("the chat goes on without it", async ({ page }) => {
      await page.route(/CallPanel.*\.js/, (route) => route.abort());
      await start(page);
      await callMe(page).click();
      await expect(log(page).getByText("We have not heard from you.")).toBeVisible();
      await expect(incoming(page)).toHaveCount(0);
      await expect(box(page)).toBeVisible();
    });
  });

  test("the recorded sentences play, and the browser's voice stays quiet", async ({ page, context, mock }) => {
    mock.isRecorded = true;
    await plugIn(context);
    const files: string[] = [];
    page.on("response", (answer) => {
      if (answer.url().endsWith(".mp3")) files.push(`${answer.status()} ${answer.headers()["content-type"]}`);
    });
    await answered(page);
    // Two sentences with the same file: it is loaded once. If the browser could not play it, its
    // own voice would have spoken instead.
    expect(files).toEqual(["200 audio/mpeg"]);
    expect(await page.evaluate(() => window.said)).toEqual([]);
  });

  test("the desk shows that there was a call and what was said in it", async ({ page, mock }) => {
    const found = mock.find("Sunita Devi");
    for (const message of found.messages.slice(2)) message.spoken = true;
    for (const receipt of found.receipts) receipt.spoken = true;
    const at = new Date().toISOString();
    const entry = (seq: number, actor: "bot" | "customer", kind: string, data = {}) => ({ seq, actor, kind, at, data });
    found.timeline.push(
      entry(9_001, "bot", "call_ringing", { asked_by: "visitor" }),
      entry(9_002, "customer", "call_answered"),
      entry(9_003, "bot", "call_ended", { outcome: "completed", seconds: 41, turns: 2 }),
    );
    await signIn(page, "asha");
    await openCase(page, "Sunita Devi");
    await expect(page.getByText(/, in the call/).first()).toBeAttached();
    await expect(page.getByText("Said in the call:")).toBeAttached();
    await expect(page.getByText("Automated call to the customer")).toBeAttached();
    await expect(page.getByText(/Everything was said. After 41 seconds/)).toBeAttached();
  });
});
