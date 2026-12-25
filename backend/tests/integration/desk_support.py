"""Shared by the desk tests: rows for one tenant, and browsers that are already signed in."""

import uuid
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from integration.signing_in import Site
from integration.support import MONDAY
from secondknock.api.access import COOKIE, CSRF_HEADER, csrf_token, new_session
from secondknock.contracts import Language, WriteOp
from secondknock.db.models import (
    Brand,
    Call,
    ConfirmedDecision,
    Conversation,
    LlmCall,
    Message,
    NdrEvent,
    OutboxWrite,
    Role,
    Shipment,
    SpeechCall,
    Tenant,
    TimelineEvent,
    User,
)

DESK = "/api/console"
NAME = "Rosalind Quibble"
ADDRESS = {
    "line1": "Flat 12, Example Heights, MG Road",
    "landmark": "Test Lake Park",
    "pincode": "400021",
}
PHONE = "9000000012"
NO_FACTS = {
    "on_date": None,
    "slot": None,
    "line1": None,
    "landmark": None,
    "pincode": None,
    "prepaid": False,
    "cancel": False,
    "attempt_disputed": False,
}


async def browser_of(site: Site, user: User, address: str = "203.0.113.1") -> httpx.AsyncClient:
    """Signed in without the slow password check."""
    async with site.sessions.begin() as db:
        token = new_session(db, user, site.clock.now())
    browser = site.browser(address)
    browser.cookies.set(COOKIE, token, domain="api.test")
    browser.headers[CSRF_HEADER] = csrf_token(site.app.state.settings.secret_key, token)
    return browser


def code(answer: httpx.Response) -> tuple[int, str]:
    return answer.status_code, answer.json()["error"]["code"]


@dataclass
class Team:
    """One tenant with a brand. Its methods add the rows that the engine would write."""

    site: Site
    tenant_id: uuid.UUID
    brand_id: uuid.UUID

    @property
    def sessions(self) -> async_sessionmaker[AsyncSession]:
        return self.site.sessions

    async def add(self, *rows: Any) -> None:
        async with self.sessions.begin() as db:
            for row in rows:
                db.add(row)
                await db.flush()

    async def user(self, role: Role = Role.AGENT) -> User:
        return await self.site.add_user(role, tenant_id=self.tenant_id)

    async def browser(self, role: Role = Role.AGENT) -> httpx.AsyncClient:
        return await browser_of(self.site, await self.user(role))

    async def conversation(
        self,
        *,
        shipment: dict[str, Any] | None = None,
        attempted_at: datetime | None = None,
        event_reason: str | None = None,
        source: str = "poll",
        after: Conversation | None = None,
        **values: Any,
    ) -> Conversation:
        """`after`: an earlier conversation about the same shipment."""
        parcel = Shipment(
            id=uuid.uuid4(),
            tenant_id=self.tenant_id,
            **{
                "awb": f"TEST{uuid.uuid4().hex[:10].upper()}",
                "brand_id": self.brand_id,
                "status": "NDR",
                "customer_name": NAME,
                "city": "Mumbai",
                "read_at": MONDAY,
            }
            | ADDRESS
            | (shipment or {}),
        )
        shipment_id = after.shipment_id if after else parcel.id
        event = NdrEvent(
            id=uuid.uuid4(),
            tenant_id=self.tenant_id,
            shipment_id=shipment_id,
            ndr_id=uuid.uuid4().hex,
            reason=event_reason or values.get("reason", "OTHER"),
            attempted_at=attempted_at,
            is_open=True,
            source=source,
        )
        row = Conversation(
            tenant_id=self.tenant_id,
            shipment_id=shipment_id,
            ndr_event_id=event.id,
            **{
                "channel": "web_chat",
                "lifecycle": "awaiting_customer",
                "reason": "OTHER",
                "language": "en",
                "facts": NO_FACTS,
            }
            | values,
        )
        await self.add(*([] if after else [parcel]), event, row)
        return row

    async def message(self, row: Conversation, author: str, text: str, **values: Any) -> Message:
        message = Message(
            id=uuid.uuid4(),
            tenant_id=self.tenant_id,
            conversation_id=row.id,
            author=author,
            text=text,
            **values,
        )
        await self.add(message)
        return message

    async def note(self, row: Conversation, kind: str, **values: Any) -> TimelineEvent:
        event = TimelineEvent(
            id=uuid.uuid4(),
            tenant_id=self.tenant_id,
            shipment_id=row.shipment_id,
            conversation_id=row.id,
            kind=kind,
            **{"actor": "bot"} | values,
        )
        await self.add(event)
        return event

    async def write(
        self,
        row: Conversation,
        op: WriteOp,
        payload: dict[str, Any] | None = None,
        *,
        yes: Message | None = None,
        by: uuid.UUID | None = None,
        understood_by: str = "rule",
        **values: Any,
    ) -> OutboxWrite:
        """A courier action. `yes` is the message that confirmed it, `by` a user who decided it."""
        write = OutboxWrite(
            id=uuid.uuid4(),
            tenant_id=self.tenant_id,
            conversation_id=row.id,
            shipment_id=row.shipment_id,
            op=op.value,
            payload=payload or {},
            **{
                "decision_id": uuid.uuid4(),
                "position": 0,
                "state": "settled",
                "attempts": 1,
            }
            | values,
        )
        if yes or by:
            await self.add(
                ConfirmedDecision(
                    id=write.decision_id,
                    tenant_id=self.tenant_id,
                    conversation_id=row.id,
                    message_id=yes.id if yes else None,
                    understood_by="person" if by else understood_by,
                    user_id=by,
                    basis="asked_by_phone" if by else None,
                    action_id=uuid.uuid4() if by else None,
                    replies={"on_settled": [], "on_unresolved": []},
                )
            )
        await self.add(write)
        return write

    async def llm_call(self, row: Conversation, cost_inr: str) -> None:
        await self.add(
            LlmCall(
                tenant_id=self.tenant_id,
                conversation_id=row.id,
                provider="none",
                model="test",
                masked_text="-",
                outcome="ok",
                cost_inr=Decimal(cost_inr),
                duration_ms=1,
            )
        )

    async def call(self, row: Conversation, *turns_inr: str, **values: Any) -> Call:
        """The voice call of a conversation. `turns_inr`: what each heard turn has cost."""
        call = Call(
            id=uuid.uuid4(),
            tenant_id=self.tenant_id,
            conversation_id=row.id,
            **{"asked_by": "silence", "state": "ended", "outcome": "completed"} | values,
        )
        await self.add(call)
        for cost_inr in turns_inr:
            await self.add(
                SpeechCall(
                    tenant_id=self.tenant_id,
                    call_id=call.id,
                    provider="none",
                    model="test",
                    outcome="ok",
                    audio_ms=1,
                    cost_inr=Decimal(cost_inr),
                    duration_ms=1,
                )
            )
        return call

    async def read(self, row: Conversation) -> Conversation:
        """The row as it is in the database now."""
        async with self.sessions() as db:
            query = select(Conversation).where(Conversation.id == row.id)
            return (await db.scalars(query)).one()


async def add_team(site: Site, kind: str = "pilot", **values: Any) -> Team:
    tenant = Tenant(id=uuid.uuid4(), kind=kind, opt_out_scope="shipment", **values)
    brand = Brand(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        name="Example Brand",
        tone="neutral",
        allowed_ops=sorted(op.value for op in WriteOp),
        languages=sorted(language.value for language in Language),
        max_reschedules=2,
        max_pincode_failures=3,
    )
    team = Team(site, tenant.id, brand.id)
    await team.add(tenant, brand)
    return team
