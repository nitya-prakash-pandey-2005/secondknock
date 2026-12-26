import { Lock, MessageCircle, Truck } from "lucide-react";
import type { ReactNode } from "react";
import type { Detail } from "../../lib/contract";
import { deliveryDay, exactRupees } from "../../lib/format";
import { paymentLabel, shipmentStatus } from "../../lib/labels";
import { langOf } from "../../lib/script";
import { Badge, Card } from "../../ui";
import { saidByCustomer } from "./caseState";

type Row = [label: string, value: ReactNode];

export function Pairs({ rows }: { rows: Row[] }) {
  return (
    <dl className="pairs">
      {rows.map(([label, value]) => (
        <div key={label}>
          <dt>{label}</dt>
          <dd>{value}</dd>
        </div>
      ))}
    </dl>
  );
}

const Words = ({ children }: { children: string }) => <span lang={langOf(children)}>{children}</span>;

/** What the customer has told us. It becomes true for the courier after a yes and a write. */
export function CustomerFacts({ detail, masked }: { detail: Detail; masked: boolean }) {
  const facts = saidByCustomer(detail);
  const rows: Row[] = [];
  const day = deliveryDay(facts.on_date, facts.slot) ?? facts.slot;
  if (day) rows.push(["Wants it on", day]);
  if (facts.line1) rows.push(["Address", <Words>{facts.line1}</Words>]);
  if (facts.landmark) rows.push(["Landmark", <Words>{facts.landmark}</Words>]);
  if (facts.pincode) rows.push(["Pincode", facts.pincode]);
  if (facts.prepaid) rows.push(["Payment", "Wants to pay online"]);
  if (facts.cancel) rows.push(["Parcel", "Does not want it"]);
  if (facts.attempt_disputed) rows.push(["Last attempt", "Says that nobody came or called"]);
  return (
    <Card title="What the customer told us" icon={MessageCircle}>
      {rows.length ? <Pairs rows={rows} /> : <p className="quiet">Nothing yet.</p>}
      {masked && (
        <p className="masked">
          <Lock aria-hidden="true" />
          Full names and addresses are hidden in this view.
        </p>
      )}
    </Card>
  );
}

export function CourierRecord({ shipment }: { shipment: Detail["shipment"] }) {
  const status = shipmentStatus(shipment.status);
  const amount = shipment.cod_amount === null ? Number.NaN : Number(shipment.cod_amount);
  const rows: Row[] = [
    ["Status", <Badge tone={status.tone}>{status.label}</Badge>],
    ["Next attempt", deliveryDay(shipment.next_attempt_date, shipment.next_attempt_slot) ?? "Not booked"],
  ];
  if (shipment.payment_mode) rows.push(["Payment", paymentLabel(shipment.payment_mode)]);
  if (Number.isFinite(amount) && amount > 0) rows.push(["Cash to collect", exactRupees(amount)]);
  if (shipment.opted_out) rows.push(["Messages", "Customer opted out"]);
  return (
    <Card title="The courier's record" icon={Truck} hue="green">
      <Pairs rows={rows} />
    </Card>
  );
}
