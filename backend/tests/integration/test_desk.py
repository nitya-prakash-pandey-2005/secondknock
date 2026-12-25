"""The desk over HTTP: the list, one conversation, taking over, writing, brands and quality."""

import asyncio
import uuid
from collections.abc import AsyncIterator
from datetime import timedelta
from typing import Any

import pytest

from integration.desk_support import (
    ADDRESS,
    DESK,
    NAME,
    NO_FACTS,
    PHONE,
    Team,
    add_team,
    browser_of,
    code,
)
from integration.signing_in import Site, open_site
from integration.support import MONDAY
from secondknock.api.access import CSRF_HEADER, route_roles
from secondknock.api.console import PAGE_SIZE
from secondknock.contracts import Language, WriteOp
from secondknock.conversation import store as engine_store
from secondknock.db.models import EvalRun, Role
from secondknock.decisions.state import HandoverReason
from secondknock.ingest.intake import OLD_VISITOR_NAME, VISITOR_NAMES
from secondknock.safety.promises import find_promises


@pytest.fixture
async def site(database_url: str) -> AsyncIterator[Site]:
    async with open_site(database_url) as site:
        yield site


@pytest.fixture
async def team(site: Site) -> Team:
    return await add_team(site)


def refs(answer: Any) -> list[str]:
    return [item["ref"] for item in answer.json()["items"]]


# --- every route, every role, both tenants -----------------------------------------------

LOWEST_FIRST = [Role.VIEWER, Role.AGENT, Role.ADMIN]
BRAND_BODY = {
    "tone": "warm",
    "allowed_ops": ["address"],
    "languages": ["en"],
    "max_reschedules": 1,
    "max_pincode_failures": 1,
}
# What each route needs to succeed. A new route without a line here fails the test.
BODIES: dict[tuple[str, str], Any] = {
    ("GET", "/conversations"): None,
    ("GET", "/conversations/{ref}"): None,
    ("POST", "/conversations/{ref}/takeover"): {"version": 1},
    ("POST", "/conversations/{ref}/return"): {"version": 1},
    ("POST", "/conversations/{ref}/messages"): {
        "text": "Hello, I am from the delivery team.",
        "client_message_id": "7d1f9f0e-34a5-4c4e-9b3f-2f0a5c7c1a11",
    },
    ("GET", "/overview"): None,
    ("GET", "/conversations/{ref}/choices"): None,
    ("GET", "/conversations/{ref}/story"): None,
    ("POST", "/conversations/{ref}/actions"): {
        "action_id": "1b0b5a0c-6f6e-4f0e-8f43-8c1c5f0a7a11",
        "version": 1,
        "op": "opt-out",
        "basis": "asked_by_phone",
    },
    ("POST", "/conversations/{ref}/number"): None,
    ("GET", "/metrics"): None,
    ("GET", "/export.csv"): None,
    ("GET", "/quality"): None,
    ("GET", "/brands"): None,
    ("PUT", "/brands/{brand_id}"): BRAND_BODY,
}
# The stream never ends by itself, so test_live_updates.py looks at it.
STREAM = ("GET", "/events")
NEEDS = {
    "takeover": Role.AGENT,
    "return": Role.AGENT,
    "messages": Role.AGENT,
    "choices": Role.AGENT,
    "actions": Role.AGENT,
    "number": Role.AGENT,
    "export.csv": Role.AGENT,
}


def desk_routes(site: Site) -> dict[tuple[str, str], Role | None]:
    found = route_roles(site.app)
    return {
        (method, path.removeprefix(DESK)): role
        for (method, path), role in found.items()
        if path.startswith(f"{DESK}/")
    }


def test_the_roles_are_the_ones_of_the_contract(site: Site) -> None:
    expected = {
        (method, path): NEEDS.get(path.rsplit("/", 1)[-1], Role.VIEWER) for method, path in BODIES
    }
    expected["PUT", "/brands/{brand_id}"] = Role.ADMIN
    assert desk_routes(site) == expected | {STREAM: Role.VIEWER}


@pytest.mark.parametrize("role", [None, *LOWEST_FIRST])
@pytest.mark.parametrize("ours", [True, False], ids=["our tenant", "another tenant"])
async def test_every_route_by_role_and_tenant(
    site: Site, team: Team, role: Role | None, ours: bool
) -> None:
    owner = team if ours else await add_team(site)
    browser = site.browser()
    user = None
    if role:
        user = await team.user(role)
        browser = await browser_of(site, user)
    for (method, path), needed in desk_routes(site).items():
        if (method, path) == STREAM:
            continue
        body = BODIES[method, path]
        # Held by the caller where that is possible, so that only the role or tenant can refuse.
        held = path.endswith(("/return", "/messages", "/actions", "/number"))
        holder = user if held and ours else None
        row = await owner.conversation(
            holder="human" if holder else "bot", held_by=holder.id if holder else None
        )
        before = await owner.read(row)
        address = DESK + path.format(ref=row.ref, brand_id=owner.brand_id)
        answer = await browser.request(method, address, json=body)
        assert needed
        if role is None:
            assert code(answer) == (401, "not_signed_in"), path
        elif LOWEST_FIRST.index(role) < LOWEST_FIRST.index(needed):
            assert code(answer) == (403, "not_allowed"), path
        elif not ours and "{" in path:
            assert code(answer) == (404, "not_found"), path
        else:
            # There is no courier in this test, and only the number is read from there.
            expected = 503 if path.endswith("/number") else 200
            assert answer.status_code == expected, (path, answer.text)
            if not ours:
                # A list of ours has nothing of theirs in it.
                assert str(row.ref) not in answer.text
                assert str(owner.brand_id) not in answer.text
            continue
        after = await owner.read(row)
        assert (after.version, after.holder) == (before.version, before.holder), path
        assert await _messages(owner, row) == [], path
    settings = await owner_brand(owner)
    changed = ours and role is Role.ADMIN
    assert settings["max_reschedules"] == (1 if changed else 2)


async def _messages(team: Team, row: Any) -> list[str]:
    reader = await team.browser(Role.ADMIN)
    answer = await reader.get(f"{DESK}/conversations/{row.ref}")
    return [message["text"] for message in answer.json()["messages"]]


async def owner_brand(team: Team) -> dict[str, Any]:
    reader = await team.browser(Role.VIEWER)
    brand: dict[str, Any] = (await reader.get(f"{DESK}/brands")).json()["items"][0]
    return brand


async def test_every_change_needs_the_csrf_token(team: Team) -> None:
    browser = await team.browser(Role.ADMIN)
    del browser.headers[CSRF_HEADER]
    row = await team.conversation()
    for (method, path), body in BODIES.items():
        if method != "GET":
            address = DESK + path.format(ref=row.ref, brand_id=team.brand_id)
            assert code(await browser.request(method, address, json=body)) == (403, "csrf")


# --- the list ----------------------------------------------------------------------------


async def test_the_list_shows_one_line_for_each_conversation(team: Team) -> None:
    agent = await team.user()
    row = await team.conversation(
        shipment={"awb": "DLVTEST1042"},
        lifecycle="handed_over",
        holder="human",
        held_by=agent.id,
        handover_reason="asked_for_human",
        reason="ADDRESS_ISSUE",
        language="hinglish",
        simulated=True,
    )
    await team.message(row, "bot", "First")
    asked = await team.message(row, "customer", "talk to agent")
    last = await team.message(row, "bot", "A person will answer you here.")
    # The assistant said something in between, but nobody has settled the case.
    for minutes in (0, 7):
        await team.note(row, "handed_over", at=MONDAY + timedelta(minutes=minutes))
    answer = await (await browser_of(team.site, agent)).get(f"{DESK}/conversations")
    assert answer.json()["counts"] == {"needs_human": 1, "active": 0, "done": 0}
    assert answer.json()["next_cursor"] is None
    [item] = answer.json()["items"]
    assert item.pop("started_at")
    assert item.pop("updated_at")
    for name, message in (("last_message", last), ("last_customer_message", asked)):
        assert item.pop(name) == {
            "author": message.author,
            "text": message.text,
            "at": message.created_at.isoformat().replace("+00:00", "Z"),
        }
    assert item == {
        "ref": str(row.ref),
        "awb": "DLVTEST1042",
        "brand": "Example Brand",
        "customer_name": NAME,
        "city": "Mumbai",
        "reason": "ADDRESS_ISSUE",
        "language": "hinglish",
        "lifecycle": "handed_over",
        "holder": "human",
        "held_by": {"login": agent.login, "me": True},
        "handover_reason": "asked_for_human",
        "simulated": True,
        "outcome": "needs_person",
        "booking": None,
        "waiting_since": "2026-12-21T04:30:00Z",
    }


async def test_who_waits_counts_from_the_last_time_it_was_settled(team: Team) -> None:
    waits = await team.conversation(lifecycle="handed_over")
    solved = await team.conversation()
    for minutes, kind in ((0, "handed_over"), (5, "given_back"), (9, "handed_over")):
        await team.note(waits, kind, at=MONDAY + timedelta(minutes=minutes))
    await team.note(solved, "handed_over", at=MONDAY)
    answer = await (await team.browser()).get(f"{DESK}/conversations")
    since = {item["ref"]: item["waiting_since"] for item in answer.json()["items"]}
    assert since == {str(waits.ref): "2026-12-21T04:39:00Z", str(solved.ref): None}


async def test_a_booked_line_says_the_day_that_the_courier_confirmed(team: Team) -> None:
    slot = {"on_date": "2026-12-22", "slot": "evening"}
    booked = await team.conversation(facts=NO_FACTS | slot, lifecycle="done")
    await team.write(booked, WriteOp.REATTEMPT, finished_at=MONDAY)
    # The same facts without the courier's yes are only a wish.
    wished = await team.conversation(facts=NO_FACTS | slot, lifecycle="writing")
    await team.write(wished, WriteOp.REATTEMPT, state="unknown")
    browser = await team.browser(Role.VIEWER)
    listed = (await browser.get(f"{DESK}/conversations")).json()["items"]
    found = {item["ref"]: (item["outcome"], item["booking"]) for item in listed}
    assert found == {
        str(booked.ref): ("booked", {"day": "2026-12-22", "slot": "evening"}),
        str(wished.ref): ("open", None),
    }
    detail = (await browser.get(f"{DESK}/conversations/{booked.ref}")).json()
    assert detail["booking"] == {"day": "2026-12-22", "slot": "evening"}


async def test_the_old_demo_customers_get_different_names(team: Team) -> None:
    for number in range(30):
        shipment = {"customer_name": OLD_VISITOR_NAME, "awb": f"DLVTEST{number}"}
        await team.conversation(shipment=shipment)
    answer = await (await team.browser(Role.VIEWER)).get(f"{DESK}/conversations")
    names = {item["customer_name"] for item in answer.json()["items"]}
    assert len(names) > 5
    assert names <= set(VISITOR_NAMES)


async def test_who_needs_a_person_comes_before_all_others(team: Team) -> None:
    """Also over the pages, and also when the others are newer."""
    waiting = [
        await team.conversation(
            updated_at=MONDAY + timedelta(minutes=n // 3), handover_reason="asked_for_human"
        )
        for n in range(PAGE_SIZE + 5)
    ]
    others = [
        await team.conversation(updated_at=MONDAY + timedelta(days=1, minutes=n // 3))
        for n in range(PAGE_SIZE + 5)
    ]
    browser = await team.browser(Role.VIEWER)
    seen: list[str] = []
    cursor: str | None = None
    for _ in range(3):
        params = {"cursor": cursor} if cursor else {}
        page = await browser.get(f"{DESK}/conversations", params=params)
        seen += refs(page)
        cursor = page.json()["next_cursor"]
    assert cursor is None

    def newest(rows: list[Any]) -> list[str]:
        return [
            str(row.ref) for row in sorted(rows, key=lambda r: (r.updated_at, r.ref), reverse=True)
        ]

    assert seen == newest(waiting) + newest(others)


async def test_newest_first_and_no_row_twice_over_the_pages(team: Team) -> None:
    # Three at each moment, so that a page ends between rows with the same time.
    rows = [
        await team.conversation(updated_at=MONDAY + timedelta(minutes=n // 3))
        for n in range(PAGE_SIZE + 5)
    ]
    browser = await team.browser(Role.VIEWER)
    first = await browser.get(f"{DESK}/conversations")
    assert len(refs(first)) == PAGE_SIZE
    second = await browser.get(
        f"{DESK}/conversations", params={"cursor": first.json()["next_cursor"]}
    )
    assert second.json()["next_cursor"] is None
    expected = sorted(rows, key=lambda row: (row.updated_at, row.ref), reverse=True)
    assert refs(first) + refs(second) == [str(row.ref) for row in expected]


async def test_a_full_last_page_has_no_next_page(team: Team) -> None:
    for _ in range(PAGE_SIZE):
        await team.conversation()
    answer = await (await team.browser()).get(f"{DESK}/conversations")
    assert len(refs(answer)) == PAGE_SIZE
    assert answer.json()["next_cursor"] is None


@pytest.mark.parametrize(
    "cursor",
    ["x", "%00", "bm8gdGltZQ==", "MjAyNi0xMi0yMSAx", "MDAwMS0wMS0wMVQwMDowMDowMCsxNDowMCAx", "é"],
)
async def test_a_cursor_we_did_not_make_is_refused(team: Team, cursor: str) -> None:
    browser = await team.browser()
    answer = await browser.get(f"{DESK}/conversations", params={"cursor": cursor})
    assert code(answer) == (422, "bad_cursor")


async def test_filters_and_counts(team: Team) -> None:
    other_brand = await add_team(team.site)
    agent = await team.user()
    rows = {
        "waiting": await team.conversation(
            reason="ADDRESS_ISSUE", language="ta", shipment={"awb": "DLVTEST17"}
        ),
        "handed over": await team.conversation(lifecycle="handed_over", reason="ADDRESS_ISSUE"),
        "held": await team.conversation(holder="human", held_by=agent.id),
        # The bot is talking again, but nobody has settled the case yet.
        "reopened": await team.conversation(handover_reason="asked_for_human"),
        "stop refused": await team.conversation(
            lifecycle="opted_out", handover_reason="courier_refused"
        ),
        "done": await team.conversation(lifecycle="done", shipment={"awb": "DLVTEST%77"}),
        "stopped": await team.conversation(lifecycle="opted_out"),
        "closed": await team.conversation(lifecycle="closed"),
    }
    browser = await team.browser(Role.VIEWER)

    async def ask(**params: Any) -> tuple[set[str], list[int]]:
        answer = await browser.get(f"{DESK}/conversations", params=params)
        assert answer.status_code == 200, answer.text
        names = {name for name, row in rows.items() if str(row.ref) in refs(answer)}
        assert len(names) == len(refs(answer))
        return names, [answer.json()["counts"][name] for name in ("needs_human", "active", "done")]

    everything = [4, 1, 3]
    waiting = {"handed over", "held", "reopened", "stop refused"}
    assert await ask() == (set(rows), everything)
    # The counts stay when only the state is chosen: they are the numbers on the tabs.
    assert await ask(status="done") == ({"done"}, everything)
    assert await ask(needs_human="true") == (waiting, everything)
    assert await ask(needs_human="false") == (
        {"waiting", "done", "stopped", "closed"},
        everything,
    )
    assert await ask(reason="ADDRESS_ISSUE") == ({"waiting", "handed over"}, [1, 1, 0])
    assert await ask(language="ta") == ({"waiting"}, [0, 1, 0])
    assert await ask(brand_id=team.brand_id) == (set(rows), everything)
    assert await ask(brand_id=other_brand.brand_id) == (set(), [0, 0, 0])
    # A percent sign is a letter here, not "anything". Small letters find it too.
    assert await ask(awb="test%7") == ({"done"}, [0, 0, 1])
    assert await ask(awb="\0") == (set(rows), everything)


@pytest.mark.parametrize(
    "name",
    [
        "status",
        "reason",
        "language",
        "brand_id",
        "needs_human",
        "awb",
        "outcome",
        "from",
        "disputed",
    ],
)
async def test_a_wrong_filter_is_refused_without_repeating_it(team: Team, name: str) -> None:
    params = {name: "canary" * 7}
    answer = await (await team.browser()).get(f"{DESK}/conversations", params=params)
    assert code(answer) == (422, "invalid_request")
    assert "canary" not in answer.text


# --- one conversation --------------------------------------------------------------------


async def test_a_conversation_with_facts_timeline_and_receipt(team: Team) -> None:
    row = await team.conversation(
        facts=NO_FACTS | ADDRESS | {"on_date": "2026-12-22", "slot": "evening"},
        shipment={"status": "REATTEMPT_SCHEDULED", "payment_mode": "COD", "cod_amount": "499.00"},
    )
    await team.message(row, "bot", "Is this correct? Please reply Yes.", template_key="confirm")
    yes = await team.message(row, "customer", "Yes", client_message_id="from-the-browser")
    write = await team.write(
        row,
        WriteOp.REATTEMPT,
        {"date": "2026-12-22", "slot": "evening"},
        yes=yes,
        attempts=2,
        replayed=True,
        confirmation={"proof": "answer", "date": "2026-12-22", "slot": "evening"},
        finished_at=MONDAY,
    )
    waiting = await team.write(row, WriteOp.ADDRESS, ADDRESS, yes=yes, state="queued", attempts=0)
    event = await team.note(row, "write_settled", data={"op": "reattempt", "secret": "x"})
    answer = await (await team.browser()).get(f"{DESK}/conversations/{row.ref}")
    detail = answer.json()
    assert detail["version"] == 1
    assert detail["facts"] == NO_FACTS | ADDRESS | {"on_date": "2026-12-22", "slot": "evening"}
    assert detail["shipment"] == {
        "status": "REATTEMPT_SCHEDULED",
        "payment_mode": "COD",
        "cod_amount": "499.00",
        "next_attempt_date": None,
        "next_attempt_slot": None,
        "opted_out": False,
    }
    assert [(m["author"], m["text"]) for m in detail["messages"]] == [
        ("bot", "Is this correct? Please reply Yes."),
        ("customer", "Yes"),
    ]
    assert [m["client_message_id"] for m in detail["messages"]] == [None, None]
    assert detail["has_older_messages"] is False
    [entry] = detail["timeline"]
    assert (entry["seq"], entry["kind"], entry["actor"]) == (event.seq, "write_settled", "bot")
    # Only what we know to be harmless is passed on.
    assert entry["data"] == {"op": "reattempt"}
    said_at = yes.created_at.isoformat().replace("+00:00", "Z")
    assert detail["receipts"][0] == {
        "decision_id": str(write.decision_id),
        "op": "reattempt",
        "wanted": {"date": "2026-12-22", "slot": "evening"},
        "state": "settled",
        "attempts": 2,
        "idempotency_key": str(write.idempotency_key),
        "replayed": True,
        "error_code": None,
        "confirmation": {"proof": "answer", "date": "2026-12-22", "slot": "evening"},
        "understood_by": "rule",
        "staff": None,
        "customer_words": "Yes",
        "spoken": False,
        "customer_confirmed_at": said_at,
        "courier_confirmed_at": "2026-12-21T04:30:00Z",
    }
    second = detail["receipts"][1]
    assert second["idempotency_key"] == str(waiting.idempotency_key)
    assert (second["wanted"], second["courier_confirmed_at"]) == (ADDRESS, None)


@pytest.mark.parametrize(
    ("lengths", "shown"),
    [
        ([1_000] * 12, 12),
        ([1_000] * 13, 12),
        ([1] + [2_000] * 6, 6),
        # The last message is always there, or the reader would not see what happened.
        ([5, 12_001], 1),
        ([2] * 500, 500),
        ([2] * 501, 500),
    ],
)
async def test_an_extremely_long_conversation_shows_its_newest_part(
    team: Team, lengths: list[int], shown: int
) -> None:
    row = await team.conversation()
    sent = [(f"{number} " + "ok " * length)[:length] for number, length in enumerate(lengths)]
    for text in sent:
        await team.message(row, "customer", text)
    answer = await (await team.browser()).get(f"{DESK}/conversations/{row.ref}")
    detail = answer.json()
    assert [m["text"] for m in detail["messages"]] == sent[-shown:]
    assert detail["has_older_messages"] is (shown < len(lengths))


async def test_a_refused_write_has_no_courier_confirmation(team: Team) -> None:
    row = await team.conversation()
    yes = await team.message(row, "customer", "Yes")
    await team.write(
        row, WriteOp.RTO, yes=yes, state="rejected", error_code="OPTED_OUT", finished_at=MONDAY
    )
    answer = await (await team.browser()).get(f"{DESK}/conversations/{row.ref}")
    [receipt] = answer.json()["receipts"]
    assert (receipt["error_code"], receipt["courier_confirmed_at"]) == ("OPTED_OUT", None)


@pytest.mark.parametrize("role", list(Role))
async def test_the_words_on_a_receipt_are_masked_for_everybody(team: Team, role: Role) -> None:
    """A receipt is made to be shown to others."""
    row = await team.conversation()
    text = f"Yes, I am {NAME}, {PHONE}, {ADDRESS['line1']}"
    yes = await team.message(row, "customer", text)
    await team.write(row, WriteOp.RTO, yes=yes)
    answer = await (await team.browser(role)).get(f"{DESK}/conversations/{row.ref}")
    [receipt] = answer.json()["receipts"]
    assert receipt["customer_words"] == "•••"


@pytest.mark.parametrize("role", list(Role))
async def test_what_was_said_in_a_call_is_marked_and_masked_like_a_message(
    team: Team, role: Role
) -> None:
    row = await team.conversation()
    call = await team.call(row, answered_at=MONDAY)
    await team.message(row, "bot", "Is this correct?", call_id=call.id)
    yes = await team.message(row, "customer", f"yes my number is {PHONE}", call_id=call.id)
    await team.message(row, "bot", "Your delivery is booked.")
    await team.write(row, WriteOp.REATTEMPT, yes=yes)
    data = {"outcome": "completed", "seconds": 21, "turns": 1, "device": "private"}
    await team.note(row, "call_ended", data=data)
    answer = await (await team.browser(role)).get(f"{DESK}/conversations/{row.ref}")
    detail = answer.json()
    assert [m["spoken"] for m in detail["messages"]] == [True, True, False]
    [receipt] = detail["receipts"]
    assert receipt["spoken"] is True
    assert PHONE not in answer.text
    [event] = detail["timeline"]
    assert event["data"] == {"outcome": "completed", "seconds": 21, "turns": 1}


async def test_the_conversation_id_opens_nothing(team: Team) -> None:
    row = await team.conversation()
    browser = await team.browser()
    assert code(await browser.get(f"{DESK}/conversations/{row.id}"))[0] == 422
    assert code(await browser.get(f"{DESK}/conversations/{uuid.uuid4()}")) == (404, "not_found")


@pytest.mark.parametrize("language", list(Language))
@pytest.mark.parametrize("reason", list(HandoverReason))
async def test_a_suggested_reply_makes_no_promise(
    team: Team, reason: HandoverReason, language: Language
) -> None:
    waiting: dict[str, Any] = {
        "lifecycle": "handed_over",
        "handover_reason": reason.value,
        "language": language.value,
    }
    row = await team.conversation(**waiting)
    stopped = await team.conversation(**waiting, shipment={"opted_out": True})
    waiting["lifecycle"] = "awaiting_customer"
    reopened = await team.conversation(**waiting)
    working = await team.conversation(language=language.value)
    browser = await team.browser()

    async def suggestion(ref: uuid.UUID) -> str | None:
        answer = await browser.get(f"{DESK}/conversations/{ref}")
        text: str | None = answer.json()["suggested_reply"]
        return text

    text = await suggestion(row.ref)
    assert text is None or (text.strip() and find_promises(text) == [])
    if reason is HandoverReason.ASKED_FOR_HUMAN:
        assert text
    assert await suggestion(reopened.ref) == text
    assert await suggestion(stopped.ref) is None
    assert await suggestion(working.ref) is None


# --- taking over -------------------------------------------------------------------------


async def test_take_over_write_and_give_back(team: Team) -> None:
    row = await team.conversation(lifecycle="handed_over", handover_reason="asked_for_human")
    agent = await team.user()
    browser = await browser_of(team.site, agent)
    address = f"{DESK}/conversations/{row.ref}"
    taken = await browser.post(f"{address}/takeover", json={"version": 1})
    assert (taken.status_code, taken.json()["holder"]) == (200, "human")
    assert taken.json()["held_by"] == {"login": agent.login, "me": True}

    message = {"text": " I will check it. ", "client_message_id": str(uuid.uuid4())}
    for _ in range(2):  # the answer got lost, and the browser sends it again
        said = await browser.post(f"{address}/messages", json=message)
        assert said.status_code == 200, said.text
        [stored] = said.json()["messages"]
        assert (stored["author"], stored["text"]) == ("human", "I will check it.")
        assert stored["client_message_id"] == message["client_message_id"]

    version = said.json()["version"]
    returned = await browser.post(f"{address}/return", json={"version": version})
    assert returned.status_code == 200
    assert (returned.json()["holder"], returned.json()["held_by"]) == ("bot", None)
    more = {"text": "One more", "client_message_id": str(uuid.uuid4())}
    assert code(await browser.post(f"{address}/messages", json=more)) == (409, "not_yours")
    # The first one was sent, so sending it again is no error, whoever holds the chat now.
    again = await browser.post(f"{address}/messages", json=message)
    assert (again.status_code, len(again.json()["messages"])) == (200, 1)
    kinds = [entry["kind"] for entry in returned.json()["timeline"]]
    assert kinds == ["taken_over", "message_sent", "given_back"]


async def test_an_old_version_changes_nothing(team: Team) -> None:
    row = await team.conversation(version=3)
    browser = await team.browser()
    for action in ("takeover", "return"):
        answer = await browser.post(f"{DESK}/conversations/{row.ref}/{action}", json={"version": 2})
        assert code(answer) == (409, "changed")
    assert (await team.read(row)).version == 3


@pytest.mark.parametrize("role", [Role.AGENT, Role.ADMIN])
async def test_only_the_holder_may_write(team: Team, role: Role) -> None:
    holder = await team.user()
    row = await team.conversation(holder="human", held_by=holder.id)
    colleague = await team.browser(role)
    address = f"{DESK}/conversations/{row.ref}"
    message = {"text": "Hello", "client_message_id": str(uuid.uuid4())}
    assert code(await colleague.post(f"{address}/messages", json=message)) == (409, "not_yours")
    assert (await colleague.get(address)).json()["held_by"] == {"login": holder.login, "me": False}


async def test_only_the_holder_or_an_admin_may_give_back(team: Team) -> None:
    """The holder may have left the company, so somebody must be able to free the chat."""
    holder = await team.user()
    row = await team.conversation(holder="human", held_by=holder.id)
    address = f"{DESK}/conversations/{row.ref}"
    agent, admin = await team.browser(Role.AGENT), await team.browser(Role.ADMIN)
    assert code(await agent.post(f"{address}/return", json={"version": 1})) == (409, "changed")
    assert (await team.read(row)).held_by == holder.id
    # An admin must have seen the newest state too.
    assert code(await admin.post(f"{address}/return", json={"version": 0})) == (409, "changed")
    assert (await team.read(row)).held_by == holder.id
    answer = await admin.post(f"{address}/return", json={"version": 1})
    assert answer.status_code == 200
    assert (answer.json()["holder"], answer.json()["held_by"]) == ("bot", None)
    assert (await team.read(row)).held_by is None


async def test_two_agents_take_over_at_the_same_moment(team: Team) -> None:
    agents = [await team.user() for _ in range(2)]
    browsers = [await browser_of(team.site, agent) for agent in agents]
    for _ in range(10):
        row = await team.conversation()
        answers = await asyncio.gather(
            *(
                browser.post(f"{DESK}/conversations/{row.ref}/takeover", json={"version": 1})
                for browser in browsers
            )
        )
        assert sorted(answer.status_code for answer in answers) == [200, 409]
        winner = agents[[answer.status_code for answer in answers].index(200)]
        after = await team.read(row)
        assert (after.held_by, after.version) == (winner.id, 2)


async def test_nobody_writes_after_stop(team: Team) -> None:
    agent = await team.user()
    row = await team.conversation(holder="human", held_by=agent.id)
    async with team.sessions.begin() as db:
        await engine_store.block(db, await engine_store.lock(db, row.id))
    browser = await browser_of(team.site, agent)
    answer = await browser.post(
        f"{DESK}/conversations/{row.ref}/messages",
        json={"text": "Hello", "client_message_id": str(uuid.uuid4())},
    )
    assert code(answer) == (409, "opted_out")


@pytest.mark.parametrize(
    "text",
    [
        "You will get a full refund.",
        "We give you 10% off",
        "re\u200bfund milega",
        "ＦＲＥＥ delivery for you",
        "आपको रिफंड मिलेगा",
        "தள்ளுபடி தருகிறோம்",
    ],
)
async def test_a_promise_is_stopped_and_not_repeated(team: Team, text: str) -> None:
    agent = await team.user()
    row = await team.conversation(holder="human", held_by=agent.id)
    browser = await browser_of(team.site, agent)
    address = f"{DESK}/conversations/{row.ref}"
    body = {"text": text, "client_message_id": str(uuid.uuid4())}
    answer = await browser.post(f"{address}/messages", json=body)
    assert code(answer) == (422, "promise")
    assert text not in answer.text
    assert (await browser.get(address)).json()["messages"] == []


async def test_a_message_must_have_a_proper_text_and_id(team: Team) -> None:
    agent = await team.user()
    row = await team.conversation(holder="human", held_by=agent.id)
    browser = await browser_of(team.site, agent)
    good = {"text": "Hello", "client_message_id": str(uuid.uuid4())}
    address = f"{DESK}/conversations/{row.ref}/messages"
    for blank in ("", "  \n ", "\0"):
        answer = await browser.post(address, json=good | {"text": blank})
        assert code(answer) == (422, "empty_message")
    for wrong in ({"text": "x" * 2001}, {"client_message_id": "9000000012"}, {"author": "bot"}):
        assert code(await browser.post(address, json=good | wrong)) == (422, "invalid_request")
    # Postgres cannot store a NUL or half an emoji. Without a check this would be a 500.
    half = f'{{"text": "a\\u0000b", "client_message_id": "{uuid.uuid4()}"}}'
    headers = {"Content-Type": "application/json"}
    said = await browser.post(address, content=half, headers=headers)
    assert [message["text"] for message in said.json()["messages"]] == ["ab"]
    broken = half.replace("0000", "d83d")
    assert (await browser.post(address, content=broken, headers=headers)).status_code == 422


# --- brands and quality ------------------------------------------------------------------


async def test_an_admin_changes_a_brand_and_the_engine_follows(team: Team) -> None:
    browser = await team.browser(Role.ADMIN)
    before = await owner_brand(team)
    assert set(before) == {
        *("id", "name", "tone", "allowed_ops", "languages"),
        *("max_reschedules", "max_pincode_failures"),
    }
    wanted = {
        "tone": "warm",
        "allowed_ops": ["rto", "reattempt", "rto"],
        "languages": ["ta", "en"],
        "max_reschedules": 0,
        "max_pincode_failures": 5,
    }
    # The screen sends the name back, unchanged.
    answer = await browser.put(
        f"{DESK}/brands/{team.brand_id}", json=wanted | {"name": before["name"]}
    )
    expected = {
        "id": str(team.brand_id),
        "name": "Example Brand",
        "tone": "warm",
        # A customer can always stop the messages, whatever the form says.
        "allowed_ops": ["opt-out", "reattempt", "rto"],
        "languages": ["en", "ta"],
        "max_reschedules": 0,
        "max_pincode_failures": 5,
    }
    assert (answer.status_code, answer.json()) == (200, expected)
    assert await owner_brand(team) == expected
    async with team.sessions() as db:
        policy = await engine_store.policy_of(db, team.brand_id)
    assert policy.allowed_ops == {WriteOp.OPT_OUT, WriteOp.REATTEMPT, WriteOp.RTO}
    assert policy.languages == {Language.EN, Language.TA}
    assert (policy.tone, policy.max_reschedules, policy.max_pincode_failures) == ("warm", 0, 5)


@pytest.mark.parametrize(
    "wrong",
    [
        {"tone": "rude"},
        {"allowed_ops": ["refund"]},
        {"languages": []},
        {"languages": ["fr"]},
        {"max_reschedules": -1},
        {"max_reschedules": 6},
        {"max_pincode_failures": 0},
        {"max_pincode_failures": 6},
        {"name": "Another name"},
        {"id": str(uuid.uuid4())},
        {"tenant_id": str(uuid.uuid4())},
    ],
)
async def test_wrong_settings_change_nothing(team: Team, wrong: dict[str, Any]) -> None:
    before = await owner_brand(team)
    browser = await team.browser(Role.ADMIN)
    answer = await browser.put(f"{DESK}/brands/{team.brand_id}", json=BRAND_BODY | wrong)
    assert answer.status_code == 422
    assert await owner_brand(team) == before


async def test_quality_shows_the_newest_run_of_each_approach(team: Team) -> None:
    def run(owner: Team, approach: str, version: str, day: int, **values: Any) -> EvalRun:
        return EvalRun(
            tenant_id=owner.tenant_id,
            set_name="Set B",
            approach=approach,
            code_version=version,
            total=100,
            passed=90,
            created_at=MONDAY + timedelta(days=day),
            **{"results": {}} | values,
        )

    tally = {"name": "hi", "total": 25, "passed": 20}
    await team.add(
        run(team, "rules", "old", 0),
        run(team, "rules", "new", 2, results={"by_language": [tally], "texts": ["private"]}),
        run(team, "rules and model", "new", 1, finished_at=MONDAY),
        run(await add_team(team.site), "theirs", "new", 3),
    )
    answer = await (await team.browser(Role.VIEWER)).get(f"{DESK}/quality")
    items = answer.json()["items"]
    assert [(item["approach"], item["code_version"]) for item in items] == [
        ("rules", "new"),
        ("rules and model", "new"),
    ]
    assert items[0]["results"] == {"by_language": [tally], "by_outcome": []}
    assert (items[0]["total"], items[0]["passed"], items[0]["finished_at"]) == (100, 90, None)
    assert "private" not in answer.text
