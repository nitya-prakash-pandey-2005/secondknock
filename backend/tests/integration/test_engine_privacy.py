"""The submitted courier key, and what may reach a model. Both leave no trace elsewhere."""

import asyncio
import json
import logging
from collections.abc import AsyncIterator, Callable, Iterator
from contextlib import AbstractAsyncContextManager
from datetime import timedelta
from functools import partial

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy import select, text, update
from sqlalchemy.ext.asyncio import AsyncEngine

from integration.engine_support import (
    ADDRESS_TEXT,
    RECEIVED,
    START,
    TOMORROW,
    Shop,
    dump,
    open_shop,
    said,
)
from integration.outbox_support import always
from secondknock.contracts import DayWord, Intent, Language, Slot, Understanding
from secondknock.conversation.secrets import Secrets
from secondknock.db.engine import session_factory
from secondknock.db.models import LlmCall, OutboxWrite, Tenant
from secondknock.safety.promises import find_promises
from secondknock.understanding.llm import NoProvider, make_provider
from secondknock.understanding.llm_ledger import LlmLedger
from tms_simulator.faults import Fault

type OpenShop = Callable[..., AbstractAsyncContextManager[Shop]]
CANARY = "canary-tms-key-7f3a"


@pytest.fixture
def shops(engine: AsyncEngine, database_url: str) -> OpenShop:
    return partial(open_shop, engine, database_url)


@pytest.fixture
async def shop(shops: OpenShop) -> AsyncIterator[Shop]:
    async with shops() as shop:
        yield shop


class Everything(logging.Handler):
    """Keeps each record with all its parts, also those that our formatter would drop."""

    def __init__(self) -> None:
        super().__init__(logging.DEBUG)
        self.lines: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        safe = logging.getLogger().handlers[0].format(record)
        # The digits of a clock or a thread look like a pincode now and then.
        parts = {
            name: value
            for name, value in vars(record).items()
            if not isinstance(value, float) and name != "thread"
        }
        self.lines.append(f"{safe} {record.getMessage()} {parts!r}")


@pytest.fixture
def logged(shop: Shop) -> Iterator[Everything]:
    # After the shop, because making the app replaces the handlers.
    handler = Everything()
    logging.getLogger().addHandler(handler)
    yield handler
    logging.getLogger().removeHandler(handler)


# --- the submitted key -------------------------------------------------------------------


def use_canary_key(shop: Shop) -> None:
    tenant = shop.tms._tenants.pop(shop.api_key)
    tenant.api_key = shop.api_key = CANARY
    shop.tms._tenants[CANARY] = tenant


async def test_the_submitted_key_appears_nowhere(shop: Shop, logged: Everything) -> None:
    use_canary_key(shop)
    answers: list[httpx.Response] = []

    async def post(path: str, content: str) -> httpx.Response:
        answer = await shop.browser.post(
            path, content=content, headers={"Content-Type": "application/json"}
        )
        answers.append(answer)
        return answer

    good = {"awb": shop.awb, "tms_api_key": CANARY}
    started = await post(START, json.dumps(good))
    messages = f"{START}/{started.json()['conversation_id']}/messages"
    for words in (ADDRESS_TEXT, "tomorrow evening", "yes", "STOP"):
        await post(messages, json.dumps({"text": words}))
    # Every way to fail, with the key in the wrong places too.
    for body in (
        json.dumps({"awb": shop.awb, "tms_api_key": CANARY + "x"}),
        json.dumps({"awb": "DLVSIM0", "tms_api_key": CANARY}),
        json.dumps({"awb": CANARY, "tms_api_key": CANARY}),
        json.dumps({"awb": 5, "tms_api_key": CANARY}),
        json.dumps({"awb": shop.awb, "tms_api_key": [CANARY]}),
        json.dumps({"awb": shop.awb, "tms_api_key": {CANARY: CANARY}}),
        json.dumps({"awb": shop.awb, CANARY: CANARY}),
        json.dumps({"awb": shop.awb, "tms_api_key": CANARY + " \n é"}),
        json.dumps(good)[:-1],
        json.dumps(CANARY),
    ):
        await post(START, body)
    await post(messages, json.dumps({CANARY: CANARY}))
    await post(f"{START}/{CANARY}/messages", json.dumps({"text": "x"}))
    for fault in (Fault.ERROR_BEFORE, Fault.LOST_RESPONSE, Fault.RATE_LIMIT, Fault.MALFORMED):
        shop.faults(always(fault))
        await post(START, json.dumps(good | {"awb": shop.new_shipment()}))
    # Our own database fails.
    shop.engine._sessions = _no_database  # type: ignore[assignment]
    shop.engine.couriers._sessions = _no_database  # type: ignore[assignment]
    await post(START, json.dumps(good))
    await post(messages, json.dumps({"text": "x"}))

    assert {answer.status_code for answer in answers} == {200, 401, 404, 422, 500, 503}
    for answer in answers:
        assert CANARY not in answer.text
        assert CANARY not in repr(answer.headers)
    assert logged.lines
    assert not [line for line in logged.lines if CANARY in line]
    everything = await dump(shop.db)
    assert CANARY not in everything
    assert CANARY.encode().hex() not in everything


def _no_database() -> object:
    raise RuntimeError("cannot connect")


async def test_the_key_is_encrypted_and_gone_after_a_day(shop: Shop) -> None:
    assert shop.time
    await shop.start()
    tenant = await one_tenant(shop)
    assert tenant.tms_key_encrypted
    assert shop.engine.couriers.secrets.unlock(tenant.tms_key_encrypted) == SecretStr(shop.api_key)
    assert await shop.engine.couriers.client_for(tenant.id)
    # Another server secret cannot open it.
    assert Secrets(SecretStr("z" * 32)).unlock(tenant.tms_key_encrypted) is None

    shop.time.clock.at += timedelta(hours=23, minutes=59)
    assert await shop.engine.couriers.delete_old_keys() == 0
    shop.time.clock.at += timedelta(minutes=1)
    # Useless at once, even if the worker is late with deleting it.
    assert await shop.engine.couriers.client_for(tenant.id) is None
    assert await shop.engine.couriers.delete_old_keys() >= 1
    assert (await one_tenant(shop)).tms_key_encrypted is None


async def test_a_yes_after_the_key_is_gone_goes_to_a_person(shop: Shop) -> None:
    assert shop.time
    conversation = await shop.start()
    await shop.say(conversation, "tomorrow evening")
    async with session_factory(shop.db).begin() as session:
        await session.execute(
            update(Tenant)
            .where(Tenant.id == (await shop.row(conversation)).tenant_id)
            .values(tms_key_encrypted=None, tms_key_delete_after=None)
        )
    assert await shop.say(conversation, "yes") == [RECEIVED]
    await shop.worker(passes=2)
    assert (await shop.bot_texts(conversation))[-1] == said("courier_unclear")
    assert shop.done == []


async def test_an_unknown_key_leaves_no_tenant(shop: Shop) -> None:
    before = await shop.count(Tenant)
    await shop.browser.post(START, json={"awb": shop.awb, "tms_api_key": "invented"})
    await shop.browser.post(START, json={"awb": "DLVSIM0", "tms_api_key": shop.api_key})
    assert await shop.count(Tenant) == before


async def one_tenant(shop: Shop) -> Tenant:
    key = (await shop.engine.couriers.visitor(shop.api_key)).tenant_id
    async with session_factory(shop.db)() as session:
        return await session.get_one(Tenant, key)


# --- what a model may see and do ---------------------------------------------------------


class Model(NoProvider):
    """Answers with the worst that the form allows, and remembers what it was sent."""

    def __init__(self, *intents: Intent, needs_clarification: bool = False) -> None:
        self.seen: list[str] = []
        self.answer = Understanding(
            frozenset(intents),
            "llm",
            day=DayWord.TOMORROW,
            slot=Slot.EVENING,
            needs_clarification=needs_clarification,
        )

    async def extract(
        self, masked_text: str, question: str, language: Language, ledger: LlmLedger
    ) -> Understanding:
        self.seen.append(f"{masked_text}\n{question}")
        return self.answer


async def test_no_address_and_no_name_reaches_a_model(shops: OpenShop) -> None:
    model = Model(Intent.UNKNOWN)
    async with shops(
        provider=model, reason_code="CUSTOMER_REFUSED", customer_name="Zubin Exampleji"
    ) as shop:
        conversation = await shop.start()
        for words in (
            "zubin says flurb the wibble",
            f"flurb wibble {shop.awb} wobble",
            f"flurb {ADDRESS_TEXT}",
            "flurb my number is 9000000012 wibble",
        ):
            await shop.say(conversation, words)
    assert model.seen
    calls = len(model.seen)
    # We asked for an address, so any answer may be one, also without a word like "road".
    async with shops(provider=model, reason_code="ADDRESS_ISSUE") as shop:
        conversation = await shop.start()
        await shop.say(conversation, "quuxley wibble flurb")
    assert len(model.seen) == calls
    sent = "\n".join(model.seen).casefold()
    private = ["zubin", "exampleji", shop.awb.casefold(), "example heights", "mg road", "400021"]
    assert [word for word in [*private, "9000000012", "quuxley"] if word in sent] == []


@pytest.mark.parametrize(
    "intents",
    [
        (Intent.CONFIRM,),
        (Intent.OPT_OUT,),
        (Intent.CONFIRM, Intent.CANCEL),
        (Intent.CONFIRM, Intent.OPT_OUT, Intent.PREPAID),
        tuple(Intent),
    ],
)
async def test_a_hostile_model_cannot_write_stop_or_promise(
    shops: OpenShop, intents: tuple[Intent, ...]
) -> None:
    async with shops(provider=Model(*intents)) as shop:
        conversation = await shop.start()
        await shop.say(conversation, "tomorrow evening")
        for _ in range(4):
            for reply in await shop.say(conversation, "flurb the wibble"):
                assert find_promises(reply) == []
        assert shop.done == []
        assert await shop.count(OutboxWrite, OutboxWrite.conversation_id == conversation) == 0
        assert (await shop.row(conversation)).lifecycle != "opted_out"


async def test_a_useful_model_helps_and_the_yes_is_still_the_customers(shops: OpenShop) -> None:
    async with shops(provider=Model(Intent.RESCHEDULE)) as shop:
        conversation = await shop.start()
        asked = said(("detail_reattempt", TOMORROW), "confirm")
        assert await shop.say(conversation, "flurb the wibble") == [asked]
        await shop.say(conversation, "yes")
        assert len(shop.done) == 1


def groq(shop: Shop, http: httpx.AsyncClient) -> None:
    settings = shop.settings.model_copy(
        update={"llm_provider": "groq", "groq_api_key": SecretStr("k")}
    )
    shop.provider = make_provider(settings, http)
    shop.restart()


def model_says(content: dict[str, object]) -> httpx.MockTransport:
    reply = {
        "choices": [{"message": {"content": json.dumps(content)}}],
        "usage": {"prompt_tokens": 10, "completion_tokens": 5},
    }
    return httpx.MockTransport(lambda request: httpx.Response(200, json=reply))


HELPFUL: dict[str, object] = {
    "intents": ["reschedule"],
    "day": "tomorrow",
    "slot": "evening",
    "only_about_the_past": False,
    "needs_clarification": False,
}


async def test_each_model_call_is_recorded_with_masked_text(shop: Shop) -> None:
    async with httpx.AsyncClient(transport=model_says(HELPFUL)) as http:
        groq(shop, http)
        conversation = await shop.start()
        await shop.say(conversation, "test customer says flurb the wibble")
        async with session_factory(shop.db)() as session:
            query = text("SELECT masked_text FROM llm_calls WHERE conversation_id = :id")
            rows = (await session.scalars(query, {"id": conversation})).all()
    assert len(rows) == 1
    assert "customer says" not in rows[0]
    assert "flurb the wibble" in rows[0]


async def test_a_slow_database_does_not_delay_the_model_bookkeeping(shop: Shop) -> None:
    async with httpx.AsyncClient(transport=model_says(HELPFUL)) as http:
        groq(shop, http)
        conversation = await shop.start()
        async with shop.db.begin() as other:
            # Nobody can read or write this table until we are done.
            await other.execute(text("LOCK TABLE llm_calls IN ACCESS EXCLUSIVE MODE"))
            async with asyncio.timeout(3):
                answer = await shop.say(conversation, "flurb the wibble")
        # Without a budget there is no call, and the rules answer.
        assert answer == [said("not_understood", "ask_day_slot")]


async def test_the_daily_budget_keeps_a_part_for_evaluators(
    shop: Shop, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("secondknock.conversation.ledger.CALLS_PER_DAY", 2)
    monkeypatch.setattr("secondknock.conversation.ledger.RESERVED_FOR_EVALUATION", 1)
    async with session_factory(shop.db).begin() as session:
        await session.execute(text("DELETE FROM llm_calls"))
    async with httpx.AsyncClient(transport=model_says(HELPFUL)) as http:
        groq(shop, http)
        tenant = await shop.our_tenant()
        chats = [await shop.open_chat(tenant, shop.new_shipment()) for _ in range(2)]
        for chat in chats:
            await shop.chat(chat, "flurb the wibble")
        for _ in range(2):
            await shop.say(await shop.start(shop.new_shipment()), "flurb the wibble")
    async with session_factory(shop.db)() as session:
        calls = await session.scalars(select(LlmCall.outcome).order_by(LlmCall.created_at))
    # Our own customers may use one call, and the evaluators can still use the other one.
    assert list(calls) == ["ok", "blocked", "ok", "blocked"]


async def test_no_personal_text_in_logs_or_the_timeline(shop: Shop, logged: Everything) -> None:
    conversation = await shop.start()
    for words in (ADDRESS_TEXT, "yes", "my number is 9000000012", "tomorrow evening", "yes"):
        await shop.say(conversation, words)
    await shop.browser.post(f"{START}/{conversation}/messages", json={"text": [ADDRESS_TEXT]})
    timeline = "".join(repr(event.data) for event in await shop.events(conversation))
    for place in (timeline, "\n".join(logged.lines)):
        for private in ("Example Heights", "City Mall", "400021", "9000000012", "Test Customer"):
            assert private not in place
