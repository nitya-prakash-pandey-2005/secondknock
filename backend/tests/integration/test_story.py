"""What happened to a parcel before this conversation."""

import json
from collections.abc import AsyncIterator
from datetime import timedelta

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from integration.desk_support import browser_of
from integration.real_desk import RealDesk, open_real_desk
from secondknock.db.models import Channel, NdrSource, Role


@pytest.fixture
async def desk(engine: AsyncEngine, database_url: str) -> AsyncIterator[RealDesk]:
    async with open_real_desk(engine, database_url) as desk:
        yield desk


async def test_the_failed_attempt_is_there_from_the_beginning(desk: RealDesk) -> None:
    case = await desk.case(
        held=False,
        reason_code="ADDRESS_ISSUE",
        courier_remark="Wrong pincode, ask Rosalind on 9000000012",
    )
    answer = await case.browser.get(f"{case.path}/story")
    assert answer.status_code == 200, answer.text
    [attempt] = answer.json()["attempts"]
    assert attempt.pop("noticed_at")
    assert attempt.pop("at").startswith("2026-12-21T04:30:")
    assert attempt == {
        "number": 1,
        "reason": "ADDRESS_ISSUE",
        "remark": "wrong_pincode",
    }
    # The driver's own words may name a person, so they are not shown and not kept.
    assert "rosalind" not in answer.text.casefold()
    assert (answer.json()["others"], answer.json()["people"]) == ([], [])


async def test_a_second_attempt_shows_the_first_one_and_who_did_what(desk: RealDesk) -> None:
    first = await desk.case()
    login = (await first.detail())["held_by"]["login"]
    await first.act("reattempt", date="2026-12-23", slot="morning")
    client = await desk.shop.engine.couriers.client_for(desk.team.tenant_id)
    assert client
    event = await client.get_ndr(first.awb)
    assert event.attempted_at
    again = event.model_copy(
        update={
            "ndr_id": "NDRSIM2",
            "attempt_no": 2,
            "attempted_at": event.attempted_at + timedelta(days=2),
            "reason_code": "COD_NOT_READY",
            "courier_remark": None,
        }
    )
    started = await desk.shop.engine.start(
        desk.team.tenant_id, again, channel=Channel.WEB_CHAT, source=NdrSource.POLL
    )
    new = f"{first.path.rsplit('/', 1)[0]}/{(await desk.shop.row(started.conversation_id)).ref}"
    story = (await first.browser.get(f"{new}/story")).json()
    assert [(a["number"], a["reason"], a["remark"]) for a in story["attempts"]] == [
        (1, "CUSTOMER_NOT_REACHABLE", "no_answer"),
        (2, "COD_NOT_READY", None),
    ]
    [other] = story["others"]
    assert first.path.endswith(other["ref"])
    assert other["ended_at"]
    kinds = [event["kind"] for event in other["timeline"]]
    assert kinds[0] == "conversation_started"
    assert "person_acted" in kinds
    assert kinds[-1] == "conversation_replaced"
    named = {person["seq"]: person["login"] for person in story["people"]}
    acted = {e["kind"]: e["seq"] for e in other["timeline"] if e["actor"] == "human"}
    assert named == {acted["taken_over"]: login, acted["person_acted"]: login}

    guest = await browser_of(desk.team.site, await desk.team.user(Role.VIEWER))
    seen = await guest.get(f"{new}/story")
    assert seen.status_code == 200
    assert login not in json.dumps(seen.json())
