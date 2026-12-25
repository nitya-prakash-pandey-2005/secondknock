"""The desk beside the real engine and the simulated courier: what leaks, and who may speak."""

import asyncio
import json
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from integration.desk_support import DESK, PHONE, Team, add_team, code
from integration.engine_support import ADDRESS_TEXT, BOOK_TOMORROW, Shop, open_shop
from integration.signing_in import Site, open_site
from integration.stream import open_stream
from secondknock.api.access import system_clock
from secondknock.contracts import WriteOp
from secondknock.db.models import Brand, Role
from secondknock.decisions.state import HandoverReason

NAME = "Rosalind Quibble"
OLD_PHONE = "9000000001"


@dataclass
class Real:
    shop: Shop
    team: Team

    async def chat(self) -> tuple[str, str]:
        """A new conversation: its secret ID, and its address on the desk."""
        chat = await self.shop.open_chat(self.team.tenant_id, self.shop.new_shipment())
        return chat, f"{DESK}/conversations/{(await self.shop.row(chat)).ref}"


@pytest.fixture
async def real(engine: AsyncEngine, database_url: str) -> AsyncIterator[Real]:
    options: dict[str, Any] = {"customer_name": NAME, "phone": OLD_PHONE}
    options["reason_code"] = "ADDRESS_ISSUE"
    async with open_shop(engine, database_url, **options) as shop:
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
        yield Real(shop, team)
        for browser in site._browsers:
            await browser.aclose()


# --- what leaks --------------------------------------------------------------------------

PIECES = (
    *("rosalind", "quibble", "zebulon"),
    *("example heights", "mg road", "city mall", "400021"),  # the new address
    *("example street", "560038"),  # the old one
    *("marigold", "bakery"),  # an address that only a person mentioned
)


async def everything(real: Real, role: Role, path: str) -> dict[str, str]:
    """Every answer that this role can get, by its address."""
    browser = await real.team.browser(role)
    pages = ["conversations", "overview", "metrics", "quality", "brands"]
    pages += ["export.csv"] if role is not Role.VIEWER else []
    answers = {}
    for address in (path, *(f"{DESK}/{page}" for page in pages)):
        answer = await browser.get(address)
        assert answer.status_code == 200, (address, answer.text)
        # JSON writes other letters as they are, but let us be sure.
        text = answer.text if address.endswith("csv") else json.dumps(answer.json())
        answers[address] = text.encode().decode("unicode_escape", "ignore").casefold()
    cookies = "; ".join(f"{name}={value}" for name, value in browser.cookies.items())
    async with open_stream(real.shop.api, f"{DESK}/events", {"Cookie": cookies}) as page:
        assert page.events
        answers["events"] = page.text.casefold()
    return answers


async def test_no_answer_holds_a_secret_and_a_guest_sees_no_address(real: Real) -> None:
    shop = real.shop
    chat = await shop.open_chat(real.team.tenant_id)
    for words in (ADDRESS_TEXT, "yes", "tomorrow evening", "yes"):
        await shop.chat(chat, words)
    assert BOOK_TOMORROW in shop.done  # so there are receipts
    await shop.chat(chat, f"I am Zebulon, call me on {PHONE}")
    await shop.chat(chat, "talk to agent")
    row = await shop.row(chat)
    path = f"{DESK}/conversations/{row.ref}"
    agent = await real.team.browser()
    taken = await agent.post(f"{path}/takeover", json={"version": row.version})
    assert taken.status_code == 200
    for text in (f"Dear Rosalind, is it Marigold Lane? {PHONE}", f"https://x.test/chat/{chat}"):
        message = {"text": text, "client_message_id": str(uuid.uuid4())}
        assert (await agent.post(f"{path}/messages", json=message)).status_code == 200
    await shop.chat(chat, "no, the red house behind the bakery")

    for role in Role:
        answers = await everything(real, role, path)
        for address, text in answers.items():
            for secret in (chat.casefold(), PHONE, OLD_PHONE):
                assert secret not in text, (role, address)
            if role is Role.VIEWER:
                for piece in PIECES:
                    assert piece not in text, (piece, address)
        if role is not Role.VIEWER:
            # The search above can find something: staff see the address.
            assert "example heights" in answers[path]
            assert "marigold" in answers[path]
        # Everybody can follow what happened.
        assert "tomorrow evening" in answers[path]

    receipts = (await agent.get(path)).json()["receipts"]
    assert [receipt["op"] for receipt in receipts] == ["address", "reattempt"]
    assert [receipt["customer_words"] for receipt in receipts] == ["yes", "yes"]
    assert all(receipt["courier_confirmed_at"] for receipt in receipts)

    # The overview tells both decisions from the wish to the proof, the newest first.
    guest = await real.team.browser(Role.VIEWER)
    booked, moved = (await guest.get(f"{DESK}/overview")).json()["decisions"]
    assert (booked["asked"], booked["receipts"]) == ("tomorrow evening", receipts[1:])
    # The other wish was an address, so a guest does not read it.
    assert (moved["asked"], moved["receipts"][0]["op"]) == ("•••", "address")
    assert booked["ref"] == moved["ref"] == str(row.ref)


HOSTILE = [
    "<script>alert(1)</script>",
    "'; DROP TABLE conversations; --",
    "{date} {0} %s %(name)s ${x}",
    "\u202e\u200b\ufeff\u0085",
    "😀" * 50,
    "க்ஷ" * 200,
    "a" * 5000,
    '"},"role":"admin","x":{"',
    "../../etc/passwd",
    "=1+1",
]


@pytest.mark.parametrize("text", HOSTILE)
async def test_strange_text_in_every_field_breaks_nothing(database_url: str, text: str) -> None:
    async with open_site(database_url) as site:
        team = await add_team(site)
        parts = {"line1": text, "landmark": text, "pincode": text}
        row = await team.conversation(
            shipment=parts | {"customer_name": text, "city": text, "status": text, "awb": text},
            facts=parts,
            pending={"kind": "x", "writes": [{"op": "address", "payload": parts}]},
            handover_reason=text,
            lifecycle="handed_over",
        )
        for author in ("customer", "bot", "human"):
            await team.message(row, author, text, template_key=text)
        yes = await team.message(row, "customer", text)
        await team.write(
            row,
            WriteOp.ADDRESS,
            parts | {text: text},
            yes=yes,
            error_code=text,
            confirmation={text: text},
        )
        await team.note(row, "message_read", data={text: text, "code": text})
        for role in Role:
            browser = await team.browser(role)
            answer = await browser.get(f"{DESK}/conversations/{row.ref}")
            assert answer.status_code == 200
            listed = await browser.get(f"{DESK}/conversations", params={"awb": text[:40]})
            assert [item["ref"] for item in listed.json()["items"]] == [str(row.ref)]
            assert (await browser.get(f"{DESK}/overview")).status_code == 200
            if role is not Role.VIEWER and len(text) < 500:
                # Staff read exactly what was written. The screen shows it as plain text.
                assert {message["text"] for message in answer.json()["messages"]} == {text}
                assert answer.json()["facts"]["line1"] == text
                assert (await browser.get(f"{DESK}/export.csv")).status_code == 200


# --- who may speak -----------------------------------------------------------------------


async def spoken_after_takeover(real: Real, chat: str) -> list[str]:
    """Who said something after a person took over."""
    events = await real.shop.events(chat)
    kinds = [event.kind for event in events]
    later = events[kinds.index("taken_over") + 1 :]
    return [event.actor for event in later if event.kind == "message_sent"]


async def test_the_bot_and_an_agent_at_the_same_moment(real: Real) -> None:
    """Either the agent was first and the bot says nothing more, or the bot was first and the
    agent hears that the conversation has changed."""
    browser = await real.team.browser()
    outcomes = set()
    for pause in (0, 0, 0.002, 0.005, 0.01, 0.02, 0.05, 0.2):
        chat, path = await real.chat()
        version = (await browser.get(path)).json()["version"]

        async def take(path: str = path, version: int = version, pause: float = pause) -> Any:
            await asyncio.sleep(pause)
            return await browser.post(f"{path}/takeover", json={"version": version})

        _, answer = await asyncio.gather(real.shop.chat(chat, "tomorrow evening"), take())
        row = await real.shop.row(chat)
        outcomes.add(answer.status_code)
        if answer.status_code == 200:
            assert row.holder == "human"
            assert await spoken_after_takeover(real, chat) == []
        else:
            assert code(answer) == (409, "changed")
            assert row.holder == "bot"
            assert len(await real.shop.bot_texts(chat)) == 1
    # The last pause is long enough for the bot, so that side is always covered.
    assert 409 in outcomes


async def test_the_bot_stays_silent_after_a_takeover(real: Real) -> None:
    browser = await real.team.browser()
    chat, path = await real.chat()
    answer = await browser.post(
        f"{path}/takeover", json={"version": (await real.shop.row(chat)).version}
    )
    assert answer.status_code == 200
    message = {"text": "Which day suits you?", "client_message_id": str(uuid.uuid4())}
    await browser.post(f"{path}/messages", json=message)
    assert await real.shop.chat(chat, "tomorrow evening") == []
    assert await spoken_after_takeover(real, chat) == ["human"]
    detail = (await browser.get(path)).json()
    assert [m["author"] for m in detail["messages"]] == ["bot", "human", "customer"]
    version = detail["version"]
    assert (await browser.post(f"{path}/return", json={"version": version})).status_code == 200
    assert await real.shop.chat(chat, "tomorrow evening") != []


@pytest.mark.parametrize("allowed", [True, False])
async def test_brand_settings_count_from_the_next_decision(real: Real, allowed: bool) -> None:
    chat = await real.shop.open_chat(real.team.tenant_id)
    row = await real.shop.row(chat)
    ops = ["address", "reattempt"] if allowed else ["address"]
    settings = {
        "tone": "neutral",
        "allowed_ops": ops,
        "languages": ["en"],
        "max_reschedules": 2,
        "max_pincode_failures": 3,
    }
    admin = await real.team.browser(Role.ADMIN)
    # The conversation is already open. Its next decision follows the new settings.
    changed = await admin.put(f"{DESK}/brands/{real.team.brand_id}", json=settings)
    assert changed.status_code == 200
    await real.shop.chat(chat, "tomorrow evening")
    await real.shop.chat(chat, "yes")
    assert (BOOK_TOMORROW in real.shop.done) is allowed
    if not allowed:
        after = await admin.get(f"{DESK}/conversations/{row.ref}")
        assert after.json()["handover_reason"] == HandoverReason.ACTION_NOT_ALLOWED
