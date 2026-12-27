import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { conversations } from "../../../e2e/mock/data";
import { api, ApiError } from "../../lib/api";
import type { Detail } from "../../lib/contract";
import TestChat from "./TestChat";

const ID = "Zk3".repeat(14) + "Q";
const DETAIL = conversations().find((c) => c.receipts.length > 0) as Detail;

beforeEach(() => {
  history.replaceState(null, "", "/test-chat");
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe("the page for a test chat", () => {
  it("asks for the ID, and opens the address with it", async () => {
    const read = vi.spyOn(api, "testChat");
    render(<TestChat />);
    const field = screen.getByRole("textbox", { name: "Conversation ID" });
    await userEvent.type(field, "{Enter}");
    expect(screen.getByRole("alert").textContent).toBe("Enter the ID first.");
    expect(field.getAttribute("aria-invalid")).toBe("true");
    // As it looks in the answer of the hook.
    await userEvent.type(field, ` "${ID}", {Enter}`);
    expect(location.pathname).toBe(`/test-chat/${ID}`);
    expect(screen.queryByRole("alert")).toBeNull();
    expect(read).not.toHaveBeenCalled();
  });

  it("says that it is loading, and then shows the whole conversation and no way to act", async () => {
    let answer: (detail: Detail) => void = () => {};
    const read = vi.spyOn(api, "testChat").mockReturnValue(new Promise((resolve) => (answer = resolve)));
    render(<TestChat id={ID} />);
    expect(screen.getByRole("status").textContent).toContain("Loading");
    expect(read.mock.calls[0]?.[0]).toBe(ID);
    answer(DETAIL);

    const messages = await screen.findByRole("list", { name: "Messages" });
    expect(within(messages).getAllByRole("listitem")).toHaveLength(DETAIL.messages.length);
    expect(messages.textContent).toContain(DETAIL.messages[0]?.text);
    for (const name of ["The courier's record", "What the customer told us", "Decision receipts", "Timeline"])
      expect(screen.getByRole("heading", { name })).toBeTruthy();
    const timeline = screen.getByRole("list", { name: "Timeline" });
    expect(within(timeline).getAllByRole("listitem")).toHaveLength(DETAIL.timeline.length);
    expect(screen.getByText(DETAIL.receipts[0]?.idempotency_key ?? "")).toBeTruthy();
    expect(screen.queryByRole("button", { name: /take over|return|send/i })).toBeNull();
    expect(screen.getAllByRole("textbox")).toHaveLength(1);
  });

  it("reads again when asked, and keeps what it has if that fails", async () => {
    const read = vi.spyOn(api, "testChat").mockResolvedValue({ ...DETAIL, messages: DETAIL.messages.slice(0, 1) });
    render(<TestChat id={ID} />);
    const messages = await screen.findByRole("list", { name: "Messages" });
    expect(within(messages).getAllByRole("listitem")).toHaveLength(1);
    read.mockResolvedValue(DETAIL);
    await userEvent.click(screen.getByRole("button", { name: "Refresh" }));
    await waitFor(() => expect(within(messages).getAllByRole("listitem")).toHaveLength(DETAIL.messages.length));
    read.mockRejectedValue(new ApiError(429, "slow_down", "Too many tries. Please wait."));
    await userEvent.click(screen.getByRole("button", { name: "Refresh" }));
    expect((await screen.findByRole("alert")).textContent).toContain("Too many tries. Please wait.");
    expect(within(messages).getAllByRole("listitem")).toHaveLength(DETAIL.messages.length);
  });

  it("says the same for every ID that opens nothing, and lets the reader try another", async () => {
    vi.spyOn(api, "testChat").mockRejectedValue(new ApiError(404, "not_found", "This was not found."));
    render(<TestChat id="unknown" />);
    expect((await screen.findByRole("alert")).textContent).toContain("There is no test chat with this ID");
    expect(screen.queryByRole("button", { name: "Try again" })).toBeNull();
    expect((screen.getByRole("textbox") as HTMLInputElement).value).toBe("unknown");
  });

  it("offers to try again when the server cannot be reached", async () => {
    const read = vi.spyOn(api, "testChat").mockRejectedValueOnce(new ApiError(0, "no_connection", "No answer."));
    render(<TestChat id={ID} />);
    expect((await screen.findByRole("alert")).textContent).toContain("No answer.");
    read.mockResolvedValue(DETAIL);
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    await screen.findByRole("list", { name: "Messages" });
  });
});
