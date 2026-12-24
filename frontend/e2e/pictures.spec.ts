import { hostile, noMetrics } from "./mock/data";
import { caseList, openCase, signIn, test } from "./screens";

/**
 * Pictures of every screen, for people to look at. They are made when the variable PICTURES
 * names a folder. See playwright.config.ts.
 */
test.use({ contextOptions: { reducedMotion: "reduce" } });

test("pictures", async ({ page, mock }, info) => {
  test.setTimeout(150_000);
  const size = info.project.name === "phone" ? 390 : 1440;
  const save = async (name: string, fullPage = false) => {
    await page.evaluate(() => document.fonts.ready);
    await page.waitForTimeout(250);
    await page.screenshot({ path: `${process.env.PICTURES}/w3-${name}-${size}.png`, fullPage });
  };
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
  await page.goto("/desk");
  await openCase(page, "Arjun Verma");
  await save("conversation-unclear");
  await showCase();
  await save("conversation-unclear-case", true);
  await page.goto("/desk");
  await openCase(page, "Sunita Devi");
  await showCase();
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

  mock.conversations = [hostile()];
  await page.goto("/desk");
  await caseList(page).getByRole("link").click();
  await save("hostile", true);
});
