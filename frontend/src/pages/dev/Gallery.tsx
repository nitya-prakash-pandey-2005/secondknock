import { Moon, Package, Send, Timer, Trash2, Truck, UserRound } from "lucide-react";
import { useState } from "react";
import { AppShell } from "../../app/AppShell";
import {
  type Async,
  Badge,
  BarList,
  Button,
  ButtonLink,
  Card,
  ChatThread,
  type Column,
  DataTable,
  Dialog,
  Disc,
  Facts,
  FilterBar,
  type Hue,
  ItemList,
  ready,
  Segmented,
  SelectField,
  StatTile,
  Switch,
  TextArea,
  TextField,
  Timeline,
  useToast,
} from "../../ui";

const HUES: Hue[] = ["brand", "violet", "teal", "green", "sun", "coral", "pink"];

interface Row {
  id: string;
  city: string;
  reason: string;
  attempts: number;
}

const ROWS: Row[] = [
  { id: "SAMPLE-01", city: "Chennai", reason: "Address unclear", attempts: 1 },
  { id: "SAMPLE-02", city: "Lucknow", reason: "Nobody reached", attempts: 2 },
  { id: "SAMPLE-03", city: "Pune", reason: "Cash not ready", attempts: 1 },
];

const COLUMNS: Column<Row>[] = [
  { key: "id", header: "Shipment", cell: (r) => r.id },
  { key: "city", header: "City", cell: (r) => r.city },
  { key: "reason", header: "Reason", cell: (r) => <Badge tone="watch">{r.reason}</Badge> },
  { key: "attempts", header: "Attempts", cell: (r) => r.attempts, align: "right" },
];

type View = "ready" | "loading" | "empty" | "error";
const VIEWS = [
  { value: "ready", label: "With data" },
  { value: "loading", label: "Loading" },
  { value: "empty", label: "Empty" },
  { value: "error", label: "Error" },
] as const;

export default function Gallery() {
  const toast = useToast();
  const [view, setView] = useState<View>("ready");
  const [dialogOpen, setDialogOpen] = useState(false);
  const [selected, setSelected] = useState("SAMPLE-02");
  const [filters, setFilters] = useState<Record<string, string>>({ reason: "address" });
  const [name, setName] = useState("Evening team");
  const [note, setNote] = useState("");
  const [tone, setTone] = useState("friendly");
  const [on, setOn] = useState(true);

  /** The same data in whichever state is picked at the top. */
  function show<T>(data: T, empty: T): Async<T> {
    if (view === "loading") return { status: "loading" };
    if (view === "error")
      return { status: "error", message: "The server did not answer.", retry: () => setView("ready") };
    return ready(view === "empty" ? empty : data);
  }

  return (
    <AppShell
      title="Components"
      subtitle="Every base component in every state. This page exists in development builds only. All data is made up."
      actions={<Segmented label="State" value={view} onChange={setView} options={VIEWS} />}
    >
      <div className="stack">
        <Card title="Buttons">
          <div className="page-actions">
            <Button variant="primary" icon={Send}>
              Send
            </Button>
            <Button>Secondary</Button>
            <Button variant="ghost">Ghost</Button>
            <Button variant="danger" icon={Trash2}>
              Remove
            </Button>
            <Button loading>Saving</Button>
            <Button disabled>Disabled</Button>
            <Button size="sm">Small</Button>
            <ButtonLink to="/" size="lg">
              Large link
            </ButtonLink>
          </div>
        </Card>

        <Card title="Badges">
          <div className="page-actions">
            <Badge>Neutral</Badge>
            <Badge tone="good" dot>
              Confirmed
            </Badge>
            <Badge tone="watch">Waiting</Badge>
            <Badge tone="alert" dot>
              Needs a person
            </Badge>
            <Badge tone="info">New</Badge>
            <Badge tone="special">Private</Badge>
          </div>
        </Card>

        <Card title="Card with an icon and an action" icon={Moon} actions={<Button size="sm">Edit</Button>} tone="good">
          <p>Cards also come in the tones good, watch and alert.</p>
        </Card>

        <Card title="Stat tiles">
          <div className="live-numbers">
            <StatTile label="Contacted" value={show<string | null>("128", null)} hint="A message was sent" />
            <StatTile label="Booked again" value={show<string | null>("41%", null)} simulated />
          </div>
        </Card>

        <Card title="Round icons">
          <div className="page-actions">
            {HUES.map((hue) => (
              <Disc key={hue} icon={Package} hue={hue} />
            ))}
            <Disc icon={Truck} small />
          </div>
        </Card>

        <Card title="Key numbers">
          <Facts
            facts={[
              {
                label: "Need a person",
                icon: UserRound,
                hue: "sun",
                value: "3",
                note: "This one is a link",
                href: "/dev/components",
              },
              { label: "Contacted", icon: Send, hue: "brand", value: "128", note: "Since yesterday" },
              { label: "Time to answer", icon: Timer, hue: "violet", value: null, note: "Not the same as zero" },
            ]}
          />
        </Card>

        <Card title="Bars with their numbers">
          <BarList
            label="Attempts by reason"
            look="booked"
            parts={["Booked", "Not booked"]}
            rows={ROWS.map((r) => ({
              key: r.id,
              name: r.reason,
              value: `1 of ${r.attempts} booked`,
              length: r.attempts / 2,
              part: 1 / r.attempts,
            }))}
          />
        </Card>

        <Card title="Filter bar">
          <FilterBar
            label="Filter conversations"
            filters={[
              {
                id: "reason",
                label: "Reason",
                options: [
                  { value: "address", label: "Address unclear" },
                  { value: "nobody", label: "Nobody reached" },
                ],
              },
              {
                id: "language",
                label: "Language",
                options: [
                  { value: "hi", label: "Hindi" },
                  { value: "ta", label: "Tamil" },
                ],
              },
            ]}
            values={filters}
            onChange={setFilters}
            summary={`${ROWS.length} conversations`}
          />
        </Card>

        <Card title="Table" flush>
          <DataTable
            caption="Failed deliveries"
            columns={COLUMNS}
            rows={show(ROWS, [])}
            rowKey={(r) => r.id}
            empty={{ title: "No failed deliveries", text: "New ones appear here by themselves." }}
          />
        </Card>

        <Card title="List" flush>
          <ItemList
            label="Conversations"
            items={show(ROWS, [])}
            itemKey={(r) => r.id}
            title={(r) => r.id}
            detail={(r) => `${r.city}, ${r.reason.toLowerCase()}`}
            side={(r) => `${r.attempts} tried`}
            selectedKey={selected}
            onSelect={(r) => setSelected(r.id)}
            empty={{ title: "Nobody is waiting" }}
          />
        </Card>

        <Card title="Chat">
          <ChatThread
            label="Sample chat"
            messages={show(
              [
                { id: "1", from: "bot" as const, text: "Which day suits you?", time: "14:02" },
                { id: "2", from: "customer" as const, text: "कल शाम को भेज दीजिए", time: "14:03" },
                { id: "3", from: "customer" as const, text: "நாளை மாலை அனுப்புங்கள்", time: "14:03" },
                {
                  id: "4",
                  from: "customer" as const,
                  text: "<b>not bold</b> <img src=x onerror=alert(1)>",
                  time: "14:04",
                },
                { id: "5", from: "agent" as const, text: "Hello, I am from the delivery desk.", time: "14:05" },
                { id: "6", from: "agent" as const, text: "One moment please.", status: "sending" as const },
                { id: "7", from: "agent" as const, text: "This one did not go out.", status: "failed" as const },
              ],
              [],
            )}
          />
        </Card>

        <Card title="Timeline">
          <Timeline
            label="Sample timeline"
            events={show(
              [
                {
                  id: "1",
                  time: "14:02",
                  title: "Delivery failed",
                  detail: "Nobody was reached",
                  tone: "alert" as const,
                },
                { id: "2", time: "14:03", title: "Customer contacted" },
                {
                  id: "3",
                  time: "14:06",
                  title: "Courier confirmed",
                  detail: "Saturday, evening",
                  tone: "good" as const,
                },
              ],
              [],
            )}
          />
        </Card>

        <Card title="Form fields">
          <div className="stack">
            <TextField label="Team name" value={name} onChange={setName} hint="Shown to other teams." />
            <TextField
              label="Cost"
              prefix="₹"
              value="abc"
              onChange={() => {}}
              error="Enter a number, like 12 or 12.5."
            />
            <SelectField
              label="Tone"
              value={tone}
              onChange={setTone}
              options={[
                { value: "friendly", label: "Friendly" },
                { value: "formal", label: "Formal" },
              ]}
            />
            <TextArea label="Note" value={note} onChange={setNote} placeholder="Write a note for the next person" />
            <Switch
              label="Offer online payment"
              hint="Turn off if the brand takes cash alone."
              checked={on}
              onChange={setOn}
            />
          </div>
        </Card>

        <Card title="Dialog and toast">
          <div className="page-actions">
            <Button onClick={() => setDialogOpen(true)}>Open dialog</Button>
            <Button onClick={() => toast("Saved", "good")}>Show a good toast</Button>
            <Button onClick={() => toast("The change was not saved. Try again.", "alert")}>Show an error toast</Button>
          </div>
        </Card>
      </div>

      <Dialog
        open={dialogOpen}
        title="Take over this chat?"
        onClose={() => setDialogOpen(false)}
        footer={
          <>
            <Button onClick={() => setDialogOpen(false)}>Keep the assistant</Button>
            <Button variant="primary" onClick={() => setDialogOpen(false)}>
              Take over
            </Button>
          </>
        }
      >
        <p>The assistant stops writing until you hand the chat back.</p>
      </Dialog>
    </AppShell>
  );
}
