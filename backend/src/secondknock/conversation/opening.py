"""How a conversation begins: which language we guess, and what is already true. No database."""

from dataclasses import replace
from datetime import date

from secondknock.contracts import (
    BrandPolicy,
    ConversationState,
    Decision,
    Facts,
    Language,
    Lifecycle,
    Reason,
    Slot,
    TemplateRef,
)
from secondknock.decisions.decide import open_conversation, rupees
from secondknock.tms.brand_name import shown_brand
from secondknock.tms.models import NdrEvent, ShipmentState
from secondknock.tms.remarks import Remark, name_of_remark, wrong_part

# Used only if the brand gave us no language. From the kick-off call: Tamil Nadu writes Tamil,
# older customers in Uttar Pradesh and Bihar write Hindi, half of the north writes Hinglish.
_CITY_LANGUAGES = {
    Language.TA: ("chennai", "coimbatore", "madurai", "salem", "tiruchirappalli"),
    Language.HI: ("lucknow", "kanpur", "varanasi", "patna", "gaya", "jaipur"),
    Language.HINGLISH: ("delhi", "new delhi", "noida", "gurugram", "ghaziabad", "mumbai"),
}
_BY_CITY = {city: language for language, cities in _CITY_LANGUAGES.items() for city in cities}


def opening_language(preferred: str | None, city: str | None) -> Language:
    """Only for the first message. After that the customer's own language counts."""
    try:
        return Language((preferred or "").strip().lower())
    except ValueError:
        return _BY_CITY.get((city or "").strip().lower(), Language.EN)


def open_for(
    event: NdrEvent, shipment: ShipmentState | None, policy: BrandPolicy, today: date
) -> Decision:
    """The first message. `shipment` is None if nobody asked the courier for the state of today.

    A failed attempt that is still open gets the question for its reason. Otherwise we say how
    the delivery stands, and the customer can still change it. Above it stands whose parcel it is.
    """
    opening = _open_for(event, shipment, policy, today)
    is_open = opening.state.lifecycle is not Lifecycle.DONE
    mode = (shipment.payment_mode if shipment else event.payment_mode) or ""
    brand = shown_brand(event.brand)
    if brand is None:
        return opening
    title = TemplateRef("title_brand", {"brand": brand})
    if is_open and mode.upper() == "COD" and event.cod_amount:
        amount = rupees(event.cod_amount)
        title = TemplateRef("title_brand_cash", {"brand": brand, "amount": amount})
    return replace(opening, replies=(title, *opening.replies))


def _open_for(
    event: NdrEvent, shipment: ShipmentState | None, policy: BrandPolicy, today: date
) -> Decision:
    reason, remark = Reason.parse(event.reason_code), name_of_remark(event.courier_remark)
    normal = open_conversation(
        reason,
        opening_language(event.customer.preferred_language, event.address.city),
        policy,
        wrong_part(reason, remark),
        not_ordered=remark is Remark.NOT_ORDERED,
    )
    if shipment is None or shipment.status == "NDR":
        return normal
    if shipment.status == "RTO_CONFIRMED":
        return _report(normal.state, Facts(cancel=True), TemplateRef("return_already_sent"))
    booking = shipment.next_attempt if shipment.status == "REATTEMPT_SCHEDULED" else None
    if booking and booking.date >= today and booking.slot in list(Slot):
        facts = Facts(on_date=booking.date, slot=Slot(booking.slot))
        booked = {"date": booking.date.isoformat(), "slot": booking.slot}
        return _report(normal.state, facts, TemplateRef("already_booked", booked))
    if event.status == "open":
        return normal
    return _report(normal.state, Facts(), TemplateRef("no_open_problem"))


def _report(state: ConversationState, facts: Facts, line: TemplateRef) -> Decision:
    done = ConversationState(Lifecycle.DONE, state.reason, state.language, facts)
    return Decision(done, replies=(TemplateRef("open_greeting"), line))
