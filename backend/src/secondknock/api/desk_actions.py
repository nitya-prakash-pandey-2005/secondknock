"""What a person can do for a customer whose conversation they have taken over: book a day,
correct the address, switch to online payment, send the parcel back, write down a STOP, and see
the phone number.

The engine does the work, on the same way as for a yes in the chat. Here is only what the browser
sends, and what a person reads when something is refused.
"""

import datetime
import uuid

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from secondknock.api import desk_store as store
from secondknock.api.access import RouteClock
from secondknock.api.console import Agent, _detail, _engine, _find_id, _not_found, _sessions
from secondknock.api.desk_models import Detail
from secondknock.api.errors import ApiError
from secondknock.contracts import AddressDraft, Slot, StaffBasis, WriteIntent, WriteOp
from secondknock.conversation.engine import clean
from secondknock.conversation.number import read_number
from secondknock.conversation.staff import CannotAct, StaffAction
from secondknock.decisions.plan import booking_write
from secondknock.decisions.staff import (
    RETURN_REASONS,
    address_write,
    possible_slots,
    return_write,
)
from secondknock.tms.errors import TmsError

# The page shows "waiting for the courier" for at most this long. The worker goes on after it.
ACTION_SECONDS = 25.0

router = APIRouter(prefix="/api/console")


class DayChoice(BaseModel):
    date: datetime.date
    # Empty: the courier does not come on this day, or its last slot has begun.
    slots: list[Slot]


class CourierAddress(BaseModel):
    line1: str | None
    landmark: str | None
    pincode: str | None


class Choices(BaseModel):
    """What the form offers. The rules are the server's, so the browser does not repeat them."""

    days: list[DayChoice]
    # What the courier has now, so that a correction starts from there.
    address: CourierAddress
    # The text that the courier stores with a return.
    return_reasons: dict[StaffBasis, str]


class PersonAction(BaseModel):
    """`action_id` stands for one press of the button: sent twice, it is done once. `version` is
    the one that was on the screen. Of the details, each action needs its own."""

    model_config = ConfigDict(extra="forbid")

    action_id: uuid.UUID
    version: int
    op: WriteOp
    basis: StaffBasis
    date: datetime.date | None = None
    slot: Slot | None = None
    line1: str | None = Field(default=None, max_length=200)
    landmark: str | None = Field(default=None, max_length=120)
    pincode: str | None = Field(default=None, max_length=12)


class PhoneNumber(BaseModel):
    """Null: the courier has no number for this parcel."""

    phone: str | None


@router.get("/conversations/{ref}/choices")
async def choices(ref: uuid.UUID, request: Request, who: Agent, clock: RouteClock) -> Choices:
    async with _sessions(request)() as db:
        case = await store.find_case(db, who.tenant_id, ref)
    if case is None:
        raise _not_found()
    parcel = case.shipment
    return Choices(
        days=[
            DayChoice(date=day, slots=list(slots))
            for day, slots in possible_slots(clock.now()).items()
        ],
        address=CourierAddress(
            line1=parcel.line1, landmark=parcel.landmark, pincode=parcel.pincode
        ),
        return_reasons=RETURN_REASONS,
    )


@router.post("/conversations/{ref}/actions")
async def act(ref: uuid.UUID, body: PersonAction, request: Request, who: Agent) -> Detail:
    """Answers when the courier has confirmed or refused it, or when the time is up. The receipt
    in the answer says which."""
    conversation_id = await _find_id(request, who, ref)
    action = StaffAction(body.action_id, who.user_id, body.basis, _write(body))
    try:
        await _engine(request).act_as_person(
            conversation_id, action, body.version, seconds=ACTION_SECONDS
        )
    except CannotAct as error:
        raise _refusal(error) from None
    except TmsError:
        raise _courier_busy() from None
    return await _detail(request, who, ref)


@router.post("/conversations/{ref}/number")
async def number(ref: uuid.UUID, request: Request, response: Response, who: Agent) -> PhoneNumber:
    conversation_id = await _find_id(request, who, ref)
    couriers = _engine(request).couriers
    try:
        phone = await read_number(_sessions(request), couriers, conversation_id, who.user_id)
    except CannotAct as error:
        raise _refusal(error) from None
    except TmsError:
        raise _courier_busy() from None
    response.headers["Cache-Control"] = "no-store"
    return PhoneNumber(phone=phone)


def _write(body: PersonAction) -> WriteIntent:
    match body.op:
        case WriteOp.REATTEMPT if body.date and body.slot:
            return booking_write(body.date, body.slot)
        case WriteOp.ADDRESS if body.line1 and body.pincode:
            parts = (body.line1, body.landmark, body.pincode)
            return address_write(AddressDraft(*map(_one_line, parts)))
        case WriteOp.PREPAID:
            return WriteIntent(WriteOp.PREPAID, {"mode": "prepaid"})
        case WriteOp.RTO:
            return return_write(body.basis)
        case WriteOp.OPT_OUT:
            return WriteIntent(WriteOp.OPT_OUT)
    raise ApiError(422, "incomplete", "Please fill in every detail of this action.")


def _one_line(text: str | None) -> str | None:
    return " ".join(clean(text).split()) if text else None


def _refusal(error: CannotAct) -> ApiError:
    """What the person reads. Nothing was sent in any of these cases."""
    known = (
        ApiError(
            422, "day_closed", "The courier does not come on Sundays. Please choose another day."
        ),
        ApiError(422, "day_past", "This day is over. Please choose another day."),
        ApiError(
            422, "day_too_far", "The courier takes bookings only for today and the next three days."
        ),
        ApiError(422, "slot_begun", "This time has already begun. Please choose a later one."),
        ApiError(422, "bad_address", "Please write the house and the street in full."),
        ApiError(422, "bad_pincode", "This is not a pincode. A pincode has six digits."),
        ApiError(422, "pincode_not_served", "The courier does not deliver to this pincode."),
        ApiError(409, "returning", "The parcel is already going back to the seller."),
        ApiError(409, "already_done", "The courier has this already, so nothing was sent."),
        ApiError(409, "opted_out", "The customer said STOP. Nothing more can be arranged here."),
        ApiError(
            409, "replaced", "There is a newer conversation about this parcel. Please act there."
        ),
        ApiError(409, "not_yours", "Please take over the conversation first."),
        ApiError(409, "somebody_else", "Somebody else has taken over this conversation."),
        ApiError(409, "changed", "The conversation has changed. Please look at it again."),
        ApiError(
            409,
            "still_writing",
            "The courier has not answered about the last action yet. Please wait for that.",
        ),
    )
    return next(answer for answer in known if answer.code == error.why)


def _courier_busy() -> ApiError:
    return ApiError(
        503, "courier_busy", "The courier does not answer now. Nothing was sent. Please try again."
    )
