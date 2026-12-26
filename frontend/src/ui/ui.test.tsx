import { act, cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Timer } from "lucide-react";
import { afterEach, describe, expect, it, vi } from "vitest";
import {
  type Async,
  BarList,
  Button,
  ChatBubble,
  ChatThread,
  DataTable,
  Facts,
  FilterBar,
  ItemList,
  ready,
  StatTile,
  TextField,
  Timeline,
  ToastProvider,
  useToast,
} from ".";

afterEach(cleanup);

const HOSTILE = [
  `<img src=x onerror="alert(1)">`,
  `<script>alert(1)</script>`,
  `<a href="javascript:alert(1)">tap</a>`,
  `"><svg onload=alert(1)>`,
];

describe("customer text", () => {
  it.each(HOSTILE)("shows %j as plain letters everywhere", (text) => {
    const { container } = render(
      <>
        <ChatBubble from="customer" text={text} />
        <Timeline label="t" events={ready([{ id: "1", time: "14:02", title: text, detail: text }])} />
        <ItemList
          label="l"
          items={ready([text])}
          itemKey={(x) => x}
          title={(x) => x}
          detail={(x) => x}
          empty={{ title: "none" }}
        />
        <DataTable
          caption="c"
          columns={[{ key: "a", header: "A", cell: (x: string) => x }]}
          rows={ready([text])}
          rowKey={(x) => x}
          empty={{ title: "none" }}
        />
      </>,
    );
    expect(screen.getAllByText(text)).toHaveLength(6);
    expect(container.querySelector("img, script, a, svg")).toBeNull();
  });

  it("marks Hindi and Tamil letters with their language, for the right font and reading voice", () => {
    render(
      <>
        <ChatBubble from="customer" text="कल शाम" />
        <ChatBubble from="customer" text="நாளை மாலை" />
      </>,
    );
    expect(screen.getByText("कल शाम").getAttribute("lang")).toBe("hi");
    expect(screen.getByText("நாளை மாலை").getAttribute("lang")).toBe("ta");
  });
});

describe("loading, empty and error", () => {
  const thread = (messages: Async<[]>) => render(<ChatThread label="Chat" messages={messages} />);

  it("says it is loading", () => {
    thread({ status: "loading" });
    expect(screen.getByRole("status").textContent).toContain("Loading");
  });

  it("says when there is nothing", () => {
    thread(ready([]));
    expect(screen.getByText("No messages yet")).toBeTruthy();
  });

  it("shows the problem and tries again when asked", async () => {
    const retry = vi.fn();
    thread({ status: "error", message: "The server did not answer.", retry });
    expect(screen.getByRole("alert").textContent).toContain("The server did not answer.");
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(retry).toHaveBeenCalledOnce();
  });

  it("does not turn a missing number into a zero", () => {
    render(
      <>
        <StatTile label="Rescued" value={ready(null)} />
        <Facts facts={[{ label: "Time to answer", icon: Timer, hue: "brand", value: null, note: "" }]} />
      </>,
    );
    expect(screen.getAllByText("No data yet")).toHaveLength(2);
    expect(screen.queryByText("0")).toBeNull();
  });
});

describe("bars", () => {
  it("are as long as their numbers, which are there as text too", () => {
    const row = (key: string, length: number, part: number) => ({
      key,
      name: key,
      value: `about ${key}`,
      length,
      part,
    });
    const { container } = render(
      <BarList
        label="By reason"
        look="booked"
        parts={["Booked", "Not booked"]}
        rows={[row("some", 1, 0.25), row("none", 0.5, 0), row("all", 0.5, 1)]}
      />,
    );
    const list = screen.getByRole("list", { name: "By reason" });
    expect(
      within(list)
        .getAllByRole("listitem")
        .map((li) => li.textContent),
    ).toEqual(["someabout some", "noneabout none", "allabout all"]);
    const bars = [...container.querySelectorAll<HTMLElement>(".bars-bar")];
    expect(bars.map((bar) => bar.style.width)).toEqual(["100%", "50%", "50%"]);
    const parts = bars.map((bar) => bar.querySelector<HTMLElement>(".bars-part")?.style.width);
    expect(parts).toEqual(["25%", undefined, "100%"]);
    expect(bars.map((bar) => bar.querySelectorAll(".bars-rest").length)).toEqual([1, 1, 0]);
  });
});

describe("controls", () => {
  it("ignores a second click while the first is running", async () => {
    const onClick = vi.fn();
    render(
      <Button loading onClick={onClick}>
        Send
      </Button>,
    );
    await userEvent.click(screen.getByRole("button", { name: "Send" }));
    expect(onClick).not.toHaveBeenCalled();
  });

  it("joins the error to its field for screen readers", () => {
    render(<TextField label="Cost" value="abc" onChange={() => {}} error="Enter a number." />);
    const input = screen.getByLabelText("Cost");
    expect(input.getAttribute("aria-invalid")).toBe("true");
    const describedBy = input.getAttribute("aria-describedby") ?? "";
    expect(document.getElementById(describedBy)?.textContent).toBe("Enter a number.");
  });

  it("changes one filter and keeps the others", async () => {
    const onChange = vi.fn();
    const options = [{ value: "x", label: "X" }];
    render(
      <FilterBar
        label="Filters"
        filters={[
          { id: "a", label: "A", options },
          { id: "b", label: "B", options },
        ]}
        values={{ a: "x" }}
        onChange={onChange}
      />,
    );
    await userEvent.selectOptions(screen.getByLabelText("B"), "X");
    expect(onChange).toHaveBeenLastCalledWith({ a: "x", b: "x" });
    await userEvent.click(screen.getByRole("button", { name: "Clear filters" }));
    expect(onChange).toHaveBeenLastCalledWith({});
  });

  it("tells which list row is open", async () => {
    const onSelect = vi.fn();
    render(
      <ItemList
        label="Chats"
        items={ready(["one", "two"])}
        itemKey={(x) => x}
        title={(x) => x}
        selectedKey="two"
        onSelect={onSelect}
        empty={{ title: "none" }}
      />,
    );
    const list = within(screen.getByRole("list", { name: "Chats" }));
    expect(list.getByRole("button", { name: "two" }).getAttribute("aria-current")).toBe("true");
    await userEvent.click(list.getByRole("button", { name: "one" }));
    expect(onSelect).toHaveBeenCalledWith("one");
  });
});

describe("toasts", () => {
  function Buttons() {
    const toast = useToast();
    return (
      <>
        <button onClick={() => toast("Saved", "good")}>good</button>
        <button onClick={() => toast("Not saved", "alert")}>bad</button>
      </>
    );
  }

  it("removes good news by itself and keeps an error until it is closed", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
    render(
      <ToastProvider>
        <Buttons />
      </ToastProvider>,
    );
    await user.click(screen.getByText("good"));
    await user.click(screen.getByText("bad"));
    await act(() => vi.advanceTimersByTimeAsync(20_000));
    expect(screen.queryByText("Saved")).toBeNull();
    expect(screen.getByText("Not saved")).toBeTruthy();
    await user.click(screen.getByRole("button", { name: "Close message" }));
    expect(screen.queryByText("Not saved")).toBeNull();
    vi.useRealTimers();
  });
});
