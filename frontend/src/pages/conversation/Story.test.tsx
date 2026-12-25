import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { conversations, receipt } from "../../../e2e/mock/data";
import { api, ApiError } from "../../lib/api";
import type { Detail, Story as StoryData, TimelineItem } from "../../lib/contract";
import { Receipts } from "./Receipts";
import { Story } from "./Story";

afterEach(cleanup);

const event = (seq: number, at: string, kind: string, change: Partial<TimelineItem> = {}): TimelineItem => ({
  seq,
  actor: "system",
  kind,
  at,
  data: {},
  ...change,
});
const DETAIL: Detail = {
  ...(conversations()[0] as Detail),
  started_at: "2026-12-22T10:00:00Z",
  timeline: [
    event(11, "2026-12-22T10:00:00Z", "conversation_started"),
    event(12, "2026-12-22T11:00:00Z", "taken_over", { actor: "human" }),
    event(13, "2026-12-22T11:05:00Z", "person_acted", {
      actor: "human",
      data: { op: "reattempt", basis: "asked_by_phone" },
    }),
    event(14, "2026-12-22T11:06:00Z", "number_viewed", { actor: "human", data: { outcome: "shown" } }),
  ],
};
const STORY: StoryData = {
  attempts: [
    { at: "2026-12-20T09:00:00Z", number: 1, reason: "ADDRESS_ISSUE", remark: "place_not_found", noticed_at: "" },
    { at: null, number: null, reason: "OTHER", remark: null, noticed_at: "2026-12-22T09:00:00Z" },
  ],
  others: [
    {
      ref: "7d1f0a52-0000-4000-8000-000000000001",
      started_at: "2026-12-20T09:30:00Z",
      ended_at: "2026-12-22T10:00:00Z",
      lifecycle: "done",
      timeline: [
        event(3, "2026-12-20T09:30:00Z", "conversation_started"),
        event(4, "2026-12-20T09:40:00Z", "opted_out"),
      ],
    },
  ],
  people: [12, 13, 14].map((seq) => ({ seq, login: "asha" })),
};
const rows = () => [...screen.getByRole("list", { name: "Timeline" }).children].map((li) => li.textContent ?? "");

describe("the parcel's story", () => {
  it("tells everything in the order in which it happened", async () => {
    vi.spyOn(api, "story").mockResolvedValue(STORY);
    render(<Story detail={DETAIL} />);
    await screen.findByText("Delivery attempt 1 failed");
    const [first, earlier, second, started, taken, acted, looked] = rows();
    expect(rows()).toHaveLength(7);
    expect(first).toContain("Address problem. The driver noted: the place was not found");
    expect(earlier).toContain("An earlier conversation");
    expect(second).toContain("Delivery failed");
    expect(second).toContain("Another problem. The courier gave no time. We heard of it on");
    expect(started).toContain("Conversation started");
    expect(taken).toContain("By asha");
    expect(acted).toContain("New delivery attempt. Because: Customer asked on the phone");
    expect(looked).toContain("Phone number looked up");
    expect(looked).toContain("Read from the courier and shown once");

    await userEvent.click(screen.getByText("What happened in it"));
    const inner = screen.getByRole("list", { name: /An earlier conversation/ });
    expect(within(inner).getAllByRole("listitem")).toHaveLength(2);
    const link = screen.getByRole("link", { name: "Open this conversation" });
    expect(link.getAttribute("href")).toBe("/desk/7d1f0a52-0000-4000-8000-000000000001");
  });

  it("shows this conversation also when the rest cannot be loaded, and says so", async () => {
    const read = vi.spyOn(api, "story").mockRejectedValueOnce(new ApiError(0, "no_connection", "No answer."));
    render(<Story detail={DETAIL} />);
    expect(rows()).toHaveLength(4);
    await screen.findByText("What happened before this conversation could not be loaded.");
    read.mockResolvedValue(STORY);
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    await screen.findByText("Delivery attempt 1 failed");
    expect(screen.queryByText(/could not be loaded/)).toBeNull();
  });
});

describe("whose decision a receipt shows", () => {
  it("a person's, with the reason, and never as a yes of the customer", () => {
    const staff = { login: "asha", basis: "our_mistake", at: "2026-12-22T11:05:00Z" } as const;
    render(
      <Receipts
        receipts={[receipt({ staff, understood_by: "person", customer_words: null, customer_confirmed_at: null })]}
      />,
    );
    const text = screen.getByRole("listitem").textContent;
    expect(text).toContain("Decided by your team");
    expect(text).toContain("asha, ");
    expect(text).toContain("We correct our own mistake. The customer did not confirm it in the chat.");
    expect(text).not.toContain("Customer agreed to");
    expect(text).not.toContain("With the words");
  });

  it("the customer's, with their words", () => {
    render(<Receipts receipts={[receipt()]} />);
    const text = screen.getByRole("listitem").textContent;
    expect(text).toContain("Customer agreed to");
    expect(text).toContain("With the words haan");
    expect(text).not.toContain("Decided by your team");
  });
});
