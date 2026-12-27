import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { ApiError, api } from "../../lib/api";
import type { Chat } from "../../lib/contract";
import { InWhatsApp } from "./InWhatsApp";

const chat = (whatsapp?: Chat["whatsapp"]) => ({ id: "one", whatsapp }) as Chat;
const TO = "https://wa.me/15550100000?text=";
const DOOR = { join: "join two-words", join_url: `${TO}join%20two-words`, url: `${TO}connect%20abc` };

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

it("shows nothing if the server has no WhatsApp, or does not know it yet", () => {
  const { container, rerender } = render(<InWhatsApp chat={chat("off")} />);
  expect(container.childNodes).toHaveLength(0);
  rerender(<InWhatsApp chat={chat(undefined)} />);
  expect(container.childNodes).toHaveLength(0);
});

it("asks for the code only when somebody presses, and shows both messages in order", async () => {
  const open = vi.spyOn(api, "openWhatsApp").mockResolvedValue(DOOR);
  render(<InWhatsApp chat={chat("offered")} />);
  expect(open).not.toHaveBeenCalled();
  await userEvent.click(screen.getByRole("button", { name: "Continue in WhatsApp" }));
  expect(open).toHaveBeenCalledExactlyOnceWith("one");
  expect((await screen.findAllByRole("link")).map((link) => link.getAttribute("href"))).toEqual([
    DOOR.join_url,
    DOOR.url,
  ]);
  expect(screen.getByText("join two-words")).toBeTruthy();
});

it("says what went wrong and lets them try again", async () => {
  vi.spyOn(api, "openWhatsApp").mockRejectedValue(new ApiError(409, "conversation_ended", "It has ended."));
  render(<InWhatsApp chat={chat("offered")} />);
  await userEvent.click(screen.getByRole("button", { name: "Continue in WhatsApp" }));
  expect((await screen.findByRole("alert")).textContent).toBeTruthy();
  expect(screen.getByRole("button", { name: "Continue in WhatsApp" })).toBeTruthy();
});

it("says that it is connected", () => {
  render(<InWhatsApp chat={chat("connected")} />);
  expect(screen.getByRole("heading", { name: "Connected to WhatsApp" })).toBeTruthy();
  expect(screen.queryByRole("button")).toBeNull();
});
