"""From the customer's phone to the desk and back: both halves meet only in the database."""

import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from integration.desk_support import DESK, browser_of
from integration.signing_in import Site
from integration.stream import open_stream
from integration.worker_support import open_office
from secondknock.api import events
from secondknock.api.access import system_clock
from secondknock.db.models import Role

CHAT = "/api/chat"


async def test_the_desk_sees_a_chat_live_and_the_customer_sees_the_desk(
    engine: AsyncEngine, database_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(events, "LOOK_EVERY_SECONDS", 0.02)
    async with open_office(engine, database_url) as office:
        api, customer = office.shop.api, office.shop.browser
        assert office.shop.time
        clock = office.shop.time.clock
        api.dependency_overrides[system_clock] = lambda: clock
        site = Site(api, clock)
        agent = await browser_of(site, await site.add_user(Role.AGENT, tenant_id=office.tenant_id))
        cookies = "; ".join(f"{name}={value}" for name, value in agent.cookies.items())

        async with open_stream(api, f"{DESK}/events", {"Cookie": cookies}) as page:
            new = {"reason": "OTHER", "language": "en", "client_request_id": str(uuid.uuid4())}
            chat = (await customer.post(CHAT, json=new)).json()
            row = await office.shop.row(chat["id"])
            await page.until('"conversation_started"')
            for number, words in enumerate(("tomorrow evening", "yes"), start=1):
                message = {"text": words, "client_message_id": f"m{number}"}
                answer = await customer.post(f"{CHAT}/{chat['id']}/messages", json=message)
                assert answer.status_code == 200
                await page.until('"message_received"', times=number)
            assert {event["ref"] for _, event in page.events} == {str(row.ref)}
            assert chat["id"] not in page.text

        # Postgres stamps the rows with the real time. This puts them on the test's clock.
        await office.wait(0)
        listed = await agent.get(f"{DESK}/conversations")
        (item,) = listed.json()["items"]
        assert (item["ref"], item["awb"]) == (str(row.ref), chat["awb"])
        assert (item["lifecycle"], item["simulated"]) == ("done", False)
        assert chat["id"] not in listed.text
        numbers = (await agent.get(f"{DESK}/metrics")).json()
        assert (numbers["contacted"], numbers["rescue_booked"]) == (1, 1)

        path = f"{DESK}/conversations/{row.ref}"
        version = (await agent.get(path)).json()["version"]
        assert (await agent.post(f"{path}/takeover", json={"version": version})).status_code == 200
        reply = {"text": "Hello, this is the desk.", "client_message_id": str(uuid.uuid4())}
        assert (await agent.post(f"{path}/messages", json=reply)).status_code == 200
        last = (await customer.get(f"{CHAT}/{chat['id']}")).json()["messages"][-1]
        assert (last["author"], last["text"]) == ("human", reply["text"])
        await agent.aclose()
