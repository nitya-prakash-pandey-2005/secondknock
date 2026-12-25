"""Shared by the tests of what people do on the desk: signed-in browsers on one side, the real
engine and the simulated courier on the other."""

import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any

import httpx
from sqlalchemy.ext.asyncio import AsyncEngine

from integration.desk_support import DESK, Team
from integration.engine_support import Shop, open_shop
from integration.signing_in import Site
from secondknock.api.access import system_clock
from secondknock.db.models import Brand, Role


@dataclass
class Case:
    """One conversation and the person who works on it."""

    shop: Shop
    awb: str
    chat: str
    path: str
    browser: httpx.AsyncClient

    @property
    def done(self) -> list[tuple[str, Any]]:
        """The courier's own record of what really happened to this parcel."""
        return self.shop.done_for(self.awb)

    async def detail(self) -> dict[str, Any]:
        answer = await self.browser.get(self.path)
        assert answer.status_code == 200, answer.text
        found: dict[str, Any] = answer.json()
        return found

    async def press(self, button: str, **body: Any) -> httpx.Response:
        body.setdefault("version", (await self.detail())["version"])
        return await self.browser.post(f"{self.path}/{button}", json=body)

    async def take_over(self) -> None:
        answer = await self.press("takeover")
        assert answer.status_code == 200, answer.text

    async def give_back(self) -> None:
        answer = await self.press("return")
        assert answer.status_code == 200, answer.text

    async def act(self, op: str, **details: Any) -> httpx.Response:
        body = {"action_id": str(uuid.uuid4()), "op": op, "basis": "asked_by_phone"} | details
        return await self.press("actions", **body)

    async def bot_texts(self) -> list[str]:
        return await self.shop.bot_texts(self.chat)

    async def kinds(self) -> list[str]:
        return [event.kind for event in await self.shop.events(self.chat)]


@dataclass
class RealDesk:
    shop: Shop
    team: Team

    async def case(self, *, held: bool = True, **shipment: Any) -> Case:
        """A new conversation, taken over by a new agent."""
        awb = self.shop.new_shipment(**shipment)
        chat = await self.shop.open_chat(self.team.tenant_id, awb)
        path = f"{DESK}/conversations/{(await self.shop.row(chat)).ref}"
        case = Case(self.shop, awb, chat, path, await self.team.browser(Role.AGENT))
        if held:
            await case.take_over()
        return case


@asynccontextmanager
async def open_real_desk(
    engine: AsyncEngine, database_url: str, **shipment: Any
) -> AsyncIterator[RealDesk]:
    async with open_shop(engine, database_url, **shipment) as shop:
        assert shop.time
        clock = shop.time.clock
        shop.api.dependency_overrides[system_clock] = lambda: clock
        site = Site(shop.api, clock)
        tenant_id = await shop.our_tenant()
        brand = Brand(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            name="Test Brand",
            tone="neutral",
            allowed_ops=["address", "opt-out", "payment-mode", "reattempt", "rto"],
            languages=["en", "hi", "hinglish", "ta"],
            max_reschedules=2,
            max_pincode_failures=3,
        )
        team = Team(site, tenant_id, brand.id)
        await team.add(brand)
        yield RealDesk(shop, team)
        for browser in site._browsers:
            await browser.aclose()
