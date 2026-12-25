import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useEffect, useState } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { conversations, receipt } from "../../../e2e/mock/data";
import { api, ApiError } from "../../lib/api";
import type { Choices, Detail, PersonAction, Receipt } from "../../lib/contract";
import { ActPanel } from "./ActPanel";

const CHOICES: Choices = {
  days: [
    { date: "2026-12-26", slots: ["evening"] },
    { date: "2026-12-27", slots: [] },
    { date: "2026-12-28", slots: ["morning", "afternoon", "evening"] },
  ],
  address: { line1: "12 Test Street", landmark: null, pincode: "600001" },
  return_reasons: { asked_by_phone: "Customer does not want the parcel", brand_decided: "The seller asked for it" },
};

const held = (change: Partial<Detail> = {}): Detail => ({
  ...(conversations()[0] as Detail),
  holder: "human",
  held_by: { login: "asha", me: true },
  receipts: [],
  ...change,
});
const mine = (change: Partial<Receipt> = {}) =>
  receipt({
    understood_by: "person",
    staff: { login: "asha", basis: "asked_by_phone", at: "2026-12-25T10:00:00Z" },
    customer_words: null,
    customer_confirmed_at: null,
    wanted: { date: "2026-12-28", slot: "evening" },
    confirmation: { proof: "read", date: "2026-12-28", slot: "evening" },
    ...change,
  });

let latest: (change: Partial<Detail>) => void;
function Page({ start }: { start: Detail }) {
  const [detail, setDetail] = useState(start);
  useEffect(() => {
    latest = (change) => setDetail((old) => ({ ...old, ...change }));
  }, []);
  return <ActPanel detail={detail} put={setDetail} />;
}

const act = vi.fn<(ref: string, action: PersonAction) => Promise<Detail>>();
const open = (name: string) => userEvent.click(screen.getByRole("button", { name: new RegExp(name) }));
const choose = (label: string) => userEvent.selectOptions(screen.getByLabelText("Reason for this change"), label);
const preview = () => screen.getByRole("region", { name: "What the courier will be told" });

async function fillDay() {
  await open("Book a delivery day");
  await userEvent.click(await screen.findByRole("radio", { name: "Mon 28 Dec" }));
  await userEvent.click(screen.getByRole("radio", { name: "Evening" }));
  await choose("Customer asked on the phone");
}

beforeEach(() => {
  act.mockReset();
  vi.spyOn(api, "choices").mockResolvedValue(CHOICES);
  vi.spyOn(api, "act").mockImplementation(act);
});
afterEach(cleanup);

describe("acting for the customer", () => {
  it("books a day: choices of the server, the exact words, one press, the courier's record", async () => {
    const start = held();
    act.mockImplementation(async () => ({ ...start, receipts: [mine()] }));
    render(<Page start={start} />);
    await open("Book a delivery day");
    expect(document.activeElement?.textContent).toBe("Book a delivery day");
    const days = await screen.findByRole("group", { name: "Day" });
    expect(within(days).getAllByRole("radio")).toHaveLength(2);
    expect(screen.getByText("No delivery on Sun 27 Dec.")).toBeTruthy();
    const button = screen.getByRole<HTMLButtonElement>("button", { name: "Book this day" });
    expect(button.disabled).toBe(true);

    await userEvent.click(screen.getByRole("radio", { name: "Mon 28 Dec" }));
    await userEvent.click(screen.getByRole("radio", { name: "Evening" }));
    expect(button.disabled).toBe(true);
    await choose("Customer asked on the phone");
    expect(preview().textContent).toContain("Deliver onMon 28 Dec, evening");
    expect(preview().textContent).toContain("one message in Tamil");
    await userEvent.click(screen.getByRole("button", { name: "Book Mon 28 Dec, evening" }));

    expect(act).toHaveBeenCalledTimes(1);
    const [ref, sent] = act.mock.calls[0]!;
    expect(ref).toBe(start.ref);
    expect(sent).toEqual({
      action_id: expect.stringMatching(/^[0-9a-f-]{36}$/) as string,
      version: start.version,
      op: "reattempt",
      basis: "asked_by_phone",
      date: "2026-12-28",
      slot: "evening",
    });
    expect((await screen.findByRole("status")).textContent).toContain(
      "The courier has confirmed itIts record shows: Mon 28 Dec, evening. Confirmed at ",
    );
  });

  it("does not keep a time that the next day does not have", async () => {
    render(<Page start={held()} />);
    await open("Book a delivery day");
    await userEvent.click(await screen.findByRole("radio", { name: "Mon 28 Dec" }));
    await userEvent.click(screen.getByRole("radio", { name: "Morning" }));
    await userEvent.click(screen.getByRole("radio", { name: "Sat 26 Dec" }));
    expect(screen.getAllByRole<HTMLInputElement>("radio").filter((r) => r.checked)).toHaveLength(1);
    expect(screen.queryByRole("radio", { name: "Morning" })).toBeNull();
  });

  it("shows which booking a new day replaces", async () => {
    const shipment = { ...held().shipment, next_attempt_date: "2026-12-26", next_attempt_slot: "evening" };
    render(<Page start={held({ shipment })} />);
    await open("Change the delivery day");
    await userEvent.click(await screen.findByRole("radio", { name: "Mon 28 Dec" }));
    await userEvent.click(screen.getByRole("radio", { name: "Morning" }));
    await choose("We correct our own mistake");
    expect(preview().textContent).toContain("Instead ofSat 26 Dec, evening");
  });

  it("starts a correction from the address that the courier has, and shows an error at its field", async () => {
    act.mockRejectedValue(new ApiError(422, "pincode_not_served", "The courier does not deliver to this pincode."));
    render(<Page start={held()} />);
    await open("Correct the address");
    const pincode = await screen.findByLabelText<HTMLInputElement>("Pincode");
    expect(screen.getByLabelText<HTMLInputElement>("House and street").value).toBe("12 Test Street");
    await userEvent.clear(pincode);
    await userEvent.type(pincode, " 999999 ");
    await choose("Customer asked in this chat");
    expect(preview().textContent).toContain("Address12 Test StreetLandmarkNonePincode999999");
    await userEvent.click(screen.getByRole("button", { name: "Send the new address" }));
    expect((await screen.findByRole("alert")).textContent).toBe("The courier does not deliver to this pincode.");
    expect(screen.getByLabelText("Pincode").getAttribute("aria-invalid")).toBe("true");
    expect(act.mock.calls[0]![1]).toMatchObject({ line1: "12 Test Street", landmark: null, pincode: "999999" });
  });

  it("says before a return which reason the courier stores", async () => {
    render(<Page start={held()} />);
    await open("Send the parcel back");
    await screen.findByLabelText("Reason for this change");
    await choose("The brand decided it");
    expect(preview().textContent).toContain("Reason givenThe seller asked for it");
    expect(preview().textContent).toContain("cannot be undone");
  });

  it("repeats a lost press with the same ID, and never by itself", async () => {
    const start = held();
    vi.spyOn(api, "conversation").mockResolvedValue(start);
    act.mockRejectedValue(new ApiError(0, "no_connection", "No answer."));
    render(<Page start={start} />);
    await fillDay();
    const button = () => screen.getByRole("button", { name: /^Book Mon/ });
    await userEvent.click(button());
    expect((await screen.findByRole("alert")).textContent).toContain("You can press again: it is never done twice.");
    expect(act).toHaveBeenCalledTimes(1);
    await userEvent.click(button());
    await waitFor(() => expect(act).toHaveBeenCalledTimes(2));
    expect(act.mock.calls[1]![1].action_id).toBe(act.mock.calls[0]![1].action_id);
  });

  it("another request gets another ID", async () => {
    act.mockRejectedValue(new ApiError(503, "courier_busy", "The courier does not answer now."));
    render(<Page start={held()} />);
    await fillDay();
    await userEvent.click(screen.getByRole("button", { name: /^Book Mon/ }));
    await screen.findByRole("alert");
    await userEvent.click(screen.getByRole("radio", { name: "Morning" }));
    await userEvent.click(screen.getByRole("button", { name: "Book Mon 28 Dec, morning" }));
    await waitFor(() => expect(act).toHaveBeenCalledTimes(2));
    expect(act.mock.calls[1]![1].action_id).not.toBe(act.mock.calls[0]![1].action_id);
  });

  it("finds out that a lost answer was a yes", async () => {
    const start = held();
    vi.spyOn(api, "conversation").mockResolvedValue({ ...start, receipts: [mine()] });
    act.mockRejectedValue(new ApiError(0, "no_connection", "No answer."));
    render(<Page start={start} />);
    await fillDay();
    await userEvent.click(screen.getByRole("button", { name: /^Book Mon/ }));
    expect(await screen.findByText("The courier has confirmed it")).toBeTruthy();
    expect(act).toHaveBeenCalledTimes(1);
  });

  it("says what changed meanwhile, and sends nothing", async () => {
    const start = held();
    const fresh = held({ ref: start.ref, version: 9, held_by: { login: "ravi", me: false } });
    vi.spyOn(api, "conversation").mockResolvedValue(fresh);
    act.mockRejectedValue(new ApiError(409, "changed", "The conversation has changed."));
    render(<Page start={start} />);
    await fillDay();
    await userEvent.click(screen.getByRole("button", { name: /^Book Mon/ }));
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain("Nothing was sent, because the conversation changed.");
    expect(alert.textContent).toContain("ravi took over the conversation.");
  });

  it("waits for a late answer of the courier in the same place", async () => {
    const start = held();
    const late = mine({ state: "unknown", confirmation: null, courier_confirmed_at: null });
    act.mockResolvedValue({ ...start, receipts: [late] });
    render(<Page start={start} />);
    await fillDay();
    await userEvent.click(screen.getByRole("button", { name: /^Book Mon/ }));
    expect(await screen.findByText("The courier has not answered clearly yet")).toBeTruthy();
    latest({ receipts: [{ ...late, state: "settled", confirmation: mine().confirmation }] });
    expect(await screen.findByText("The courier has confirmed it")).toBeTruthy();
    await open("All actions");
    expect(document.activeElement?.textContent).toContain("Book a delivery day");
  });

  it("a refusal of the courier is not called done", async () => {
    const start = held();
    const refused = mine({ state: "rejected", error_code: "BAD_SLOT", confirmation: null });
    act.mockResolvedValue({ ...start, receipts: [refused] });
    render(<Page start={start} />);
    await fillDay();
    await userEvent.click(screen.getByRole("button", { name: /^Book Mon/ }));
    expect(await screen.findByText("The courier did not accept it")).toBeTruthy();
    expect(screen.getByText("Slot not possible.")).toBeTruthy();
    expect(screen.queryByText(/has been told/)).toBeNull();
  });
});

describe("what makes no sense now", () => {
  const button = (name: RegExp) => screen.getByRole<HTMLButtonElement>("button", { name });

  it("offers only a STOP while the courier has not answered", () => {
    render(<Page start={held({ receipts: [mine({ state: "in_flight" })] })} />);
    expect(button(/Book a delivery day/).disabled).toBe(true);
    expect(button(/Send the parcel back/).disabled).toBe(true);
    expect(button(/Record a STOP/).disabled).toBe(false);
  });

  it("knows a parcel that goes back, and one that is paid online", () => {
    const { shipment } = held();
    render(<Page start={held({ shipment: { ...shipment, status: "RTO_CONFIRMED" } })} />);
    expect(button(/Book a delivery day/).textContent).toContain("The parcel is going back");
    cleanup();
    render(<Page start={held({ shipment: { ...shipment, payment_mode: "PREPAID" } })} />);
    expect(button(/Switch to online payment/).textContent).toContain("Already online");
    expect(button(/Book a delivery day/).disabled).toBe(false);
  });

  it("is gone after a STOP, but still tells what came of recording it", async () => {
    const start = held();
    const stopped = { ...start.shipment, opted_out: true };
    render(<Page start={{ ...start, shipment: stopped }} />);
    expect(screen.queryByText("Act for the customer")).toBeNull();
    cleanup();
    const stop = mine({ op: "opt-out", wanted: {}, confirmation: { opted_out: true } });
    act.mockResolvedValue({ ...start, lifecycle: "opted_out", shipment: stopped, receipts: [stop] });
    render(<Page start={start} />);
    await open("Record a STOP");
    await screen.findByLabelText("Reason for this change");
    await choose("Customer asked on the phone");
    expect(preview().textContent).toContain("The customer gets no message about it.");
    await userEvent.click(screen.getByRole("button", { name: "Stop all messages" }));
    expect(await screen.findByText("Nobody can write to this customer any more.")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "All actions" })).toBeNull();
  });
});

describe("the phone number", () => {
  it("shows after a press, can be hidden, and stays nowhere", async () => {
    const read = vi.spyOn(api, "phoneNumber").mockResolvedValue({ phone: "+91 90000 00042" });
    render(<Page start={held()} />);
    expect(read).not.toHaveBeenCalled();
    await open("Show number");
    const link = await screen.findByRole("link", { name: "+91 90000 00042" });
    expect(link.getAttribute("href")).toBe("tel:+919000000042");
    expect(JSON.stringify({ ...localStorage, ...sessionStorage })).not.toContain("00042");
    await open("Hide");
    expect(screen.queryByText("+91 90000 00042")).toBeNull();
  });

  it("says when the courier has none, and when it does not answer", async () => {
    const read = vi.spyOn(api, "phoneNumber").mockRejectedValueOnce(new ApiError(503, "courier_busy", "Try later."));
    render(<Page start={held()} />);
    await open("Show number");
    expect(await screen.findByText("Try later.")).toBeTruthy();
    read.mockResolvedValue({ phone: null });
    await open("Show number");
    expect(await screen.findByText("The courier has no number for this parcel.")).toBeTruthy();
  });
});
