"""SecondKnock with a courier that is not our client's and has no HTTP API at all.

`NotebookCourier` keeps its parcels in its own words. Nothing in SecondKnock is changed or
patched for it: it only fulfils `tms/port.py`. So this file is also the example to copy.
"""

import uuid
from collections.abc import AsyncIterator, Mapping
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from integration.engine_support import BOOKED, NEW_ADDRESS, STOPPED, TOMORROW, Shop, open_shop
from secondknock.channels.visitor import NoDemo, Visitors
from secondknock.clock import Clock
from secondknock.contracts import Language, PincodeStatus, Reason, WriteOp
from secondknock.conversation.couriers import Couriers, Times
from secondknock.conversation.engine import Engine
from secondknock.tms.errors import TmsNotFound, TmsUnavailable, TmsUnknownResult
from secondknock.tms.models import (
    Address,
    NdrEvent,
    NdrPage,
    NextAttempt,
    ShipmentState,
    TimelineEntry,
)
from secondknock.tms.port import Courier, PracticeCourier

PARCEL = "NB-1"
SERVED = {"400021", "110001"}


@dataclass
class Parcel:
    where: dict[str, str]
    failed_at: datetime
    visit: tuple[str, str] | None = None
    paid_online: bool = False
    goes_back: bool = False
    leave_alone: bool = False
    log: list[tuple[datetime, str]] = field(default_factory=list)


@dataclass
class NotebookCourier:
    clock: Clock
    parcels: dict[str, Parcel]
    notes: dict[uuid.UUID, ShipmentState] = field(default_factory=dict)
    # The next note is written, but the answer gets lost.
    loses_answer: bool = False
    closed: bool = False

    def _parcel(self, awb: str) -> Parcel:
        if self.closed:
            raise TmsUnavailable
        if awb not in self.parcels:
            raise TmsNotFound
        return self.parcels[awb]

    async def get_ndr(self, awb: str, *, deadline: float | None = None) -> NdrEvent:
        parcel = self._parcel(awb)
        return NdrEvent(
            ndr_id=f"{awb}-failed",
            awb=awb,
            reason_code=Reason.NOT_REACHABLE.value,
            status="open",
            attempted_at=parcel.failed_at,
            address=Address(**parcel.where),
        )

    async def list_ndrs(self, page: int, *, deadline: float | None = None) -> NdrPage:
        events = tuple([await self.get_ndr(awb) for awb in self.parcels] if page == 1 else ())
        return NdrPage(events=events, unreadable=0, page=page, total=len(self.parcels))

    async def get_shipment(self, awb: str, *, deadline: float | None = None) -> ShipmentState:
        parcel = self._parcel(awb)
        visit = parcel.visit
        status = "RTO_CONFIRMED" if parcel.goes_back else "REATTEMPT_SCHEDULED" if visit else "NDR"
        return ShipmentState(
            awb=awb,
            status=status,
            next_attempt=(
                NextAttempt(date=date.fromisoformat(visit[0]), slot=visit[1]) if visit else None
            ),
            address=Address(**parcel.where),
            payment_mode="PREPAID" if parcel.paid_online else "COD",
            opted_out=parcel.leave_alone,
            timeline=tuple(TimelineEntry(at=at, event=event) for at, event in parcel.log),
        )

    async def check_pincode(self, pin: str, *, deadline: float | None = None) -> PincodeStatus:
        return PincodeStatus.OK if pin in SERVED else PincodeStatus.NOT_SERVED

    async def write(
        self,
        awb: str,
        op: WriteOp,
        payload: Mapping[str, str],
        idempotency_key: uuid.UUID,
        *,
        deadline: float | None = None,
    ) -> ShipmentState:
        parcel = self._parcel(awb)
        if idempotency_key in self.notes:
            return self.notes[idempotency_key]
        match op:
            case WriteOp.ADDRESS:
                parcel.where = dict(payload)
                event = "ADDRESS_UPDATED"
            case WriteOp.PREPAID:
                parcel.paid_online, event = True, "PAYMENT_LINK_SENT"
            case WriteOp.REATTEMPT:
                parcel.visit = payload["date"], payload["slot"]
                event = "REATTEMPT_SCHEDULED"
            case WriteOp.RTO:
                parcel.goes_back, event = True, "RTO_CONFIRMED"
            case WriteOp.OPT_OUT:
                parcel.leave_alone, event = True, "CUSTOMER_OPTED_OUT"
        parcel.log.append((self.clock.now(), event))
        self.notes[idempotency_key] = await self.get_shipment(awb)
        if self.loses_answer:
            self.loses_answer = False
            raise TmsUnknownResult
        return self.notes[idempotency_key]


@dataclass
class Notebook:
    shop: Shop
    courier: NotebookCourier

    @property
    def events(self) -> list[str]:
        return [event for _, event in self.courier.parcels[PARCEL].log]


@pytest.fixture
async def notebook(engine: AsyncEngine, database_url: str) -> AsyncIterator[Notebook]:
    async with open_shop(engine, database_url) as shop:
        assert shop.time
        time = shop.time
        old = {"line1": "Flat 1, Old Heights", "city": "Mumbai", "pincode": "400021"}
        parcel = Parcel(old, time.clock.now() - timedelta(hours=2))
        courier = NotebookCourier(time.clock, {PARCEL: parcel})
        couriers = Couriers(
            shop.settings,
            shop.api.state.engine,
            shop.api.state.http,
            Times(time.clock, time.read_time, time.timer, time.sleep),
            connect=lambda _: courier,
        )
        shop.api.state.conversations = Engine(shop.api.state.engine, couriers, shop.provider)
        yield Notebook(shop, courier)
        # Nobody asked our usual courier for anything.
        assert shop.done == []


async def test_the_notebook_has_no_sandbox(notebook: Notebook) -> None:
    courier: Courier = notebook.courier
    assert not isinstance(courier, PracticeCourier)


async def test_a_rescue_with_a_new_address(notebook: Notebook) -> None:
    shop, parcel = notebook.shop, notebook.courier.parcels[PARCEL]
    chat = await shop.open_chat(await shop.our_tenant(), PARCEL)
    await shop.chat(chat, "tomorrow evening")
    assert notebook.events == []
    assert await shop.chat(chat, "yes") == [BOOKED]
    assert parcel.visit == (TOMORROW["date"], TOMORROW["slot"])
    await shop.chat(chat, "my address is wrong")
    await shop.chat(chat, "Flat 12, Example Heights, MG Road, near City Mall, pincode 400021")
    await shop.chat(chat, "yes")
    assert parcel.where == NEW_ADDRESS
    assert await shop.chat(chat, "STOP") == [STOPPED]
    assert notebook.events == ["REATTEMPT_SCHEDULED", "ADDRESS_UPDATED", "CUSTOMER_OPTED_OUT"]


async def test_a_lost_answer_still_means_one_booking(notebook: Notebook) -> None:
    shop = notebook.shop
    chat = await shop.open_chat(await shop.our_tenant(), PARCEL)
    await shop.chat(chat, "tomorrow evening")
    notebook.courier.loses_answer = True
    await shop.chat(chat, "yes")
    await shop.worker(passes=2)
    assert notebook.events == ["REATTEMPT_SCHEDULED"]
    assert (await shop.bot_texts(chat))[-1] == BOOKED


async def test_nothing_is_called_booked_while_the_courier_is_closed(notebook: Notebook) -> None:
    shop = notebook.shop
    chat = await shop.open_chat(await shop.our_tenant(), PARCEL)
    await shop.chat(chat, "tomorrow evening")
    notebook.courier.closed = True
    assert BOOKED not in await shop.chat(chat, "yes")
    assert notebook.events == []
    notebook.courier.closed = False
    await shop.worker()
    assert notebook.events == ["REATTEMPT_SCHEDULED"]


async def test_without_a_sandbox_there_is_no_public_demo(notebook: Notebook) -> None:
    shop = notebook.shop
    tenant = await shop.our_tenant()
    with pytest.raises(NoDemo):
        await Visitors(shop.db).open(
            shop.engine, tenant, uuid.uuid4(), Reason.NOT_REACHABLE, Language.EN, 10
        )
