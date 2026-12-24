"""Set A: the client's sample conversations, through HTTP, against the simulated courier.

The file is confidential, so its path comes from SET_A_FILE and the test is skipped without it.
What counts is the courier's own record at the end, compared with the outcome in the file.

The sets are split by the opening words of the customer. Rules may be tuned on one half, whose
mismatches are printed. For the locked half only counts are printed.
"""

import hashlib
import json
import os
from collections import Counter
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from datetime import timedelta
from functools import partial
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from integration.engine_support import STOPPED, Shop, open_shop, said
from integration.support import MONDAY
from secondknock.contracts import Language
from secondknock.safety.promises import find_promises

type OpenShop = Callable[..., AbstractAsyncContextManager[Shop]]
type Row = dict[str, Any]
PATH = os.environ.get("SET_A_FILE")
GATE = 0.98


def is_locked(row: Row) -> bool:
    opening = " ".join(row["customer_turns"][0].split()[:3]).casefold()
    return hashlib.sha256(opening.encode()).digest()[0] % 2 == 1


def expected_effects(gold: Row) -> list[tuple[str, Any]]:
    match gold["action"]:
        case "address_update":
            address = {name: gold[name] or "" for name in ("line1", "landmark", "pincode")}
            return [("address", address)]
        case "reattempt":
            day = MONDAY.date() + timedelta(days=gold["day_offset"])
            return [("reattempt", {"date": day.isoformat(), "slot": gold["slot"]})]
        case "rto":
            return [("rto", None)]
        case "prepaid":
            return [("payment-mode", {"mode": "prepaid"})]
        case "opt_out":
            return [("opt-out", None)]
        case "close_politely" | "redirect" | "no_promise":
            return []
    raise AssertionError(f"unknown action {gold['action']}")


def without_free_text(effects: list[tuple[str, Any]]) -> list[tuple[str, Any]]:
    """The file gives no reason text for a return, so any reason is accepted."""
    return [(name, None if name in ("rto", "opt-out") else body) for name, body in effects]


async def play(shop: Shop, row: Row) -> str | None:
    """What went wrong, or None."""
    shop.api_key = shop.tms.new_key()
    awb = shop.new_shipment(reason_code=row["reason_code"], city=row["city"], brand=row["brand"])
    conversation = await shop.start(awb)
    replies = [await shop.say(conversation, turn) for turn in row["customer_turns"]]
    done = without_free_text(shop.done_for(awb))
    expected = expected_effects(row["gold"])
    if done != expected:
        got = ", ".join(name for name, _ in done) or "nothing"
        events = await shop.events(conversation)
        keys = [ref["key"] for e in events for ref in e.data.get("replies", ())]
        got = f"{got} after {' / '.join(keys)}"
        same = [name for name, _ in done] == [name for name, _ in expected]
        return f"{row['gold']['action']}: the courier has {'other details' if same else got}"
    if any(find_promises(text) for reply in replies for text in reply):
        return f"{row['gold']['action']}: a promise"
    if row["gold"]["action"] == "opt_out":
        closings = {said("opted_out", language=language) for language in Language}
        assert STOPPED in closings
        if len(replies[-1]) != 1 or replies[-1][0] not in closings:
            return "opt_out: not exactly one closing message"
    elif not all(replies):
        return f"{row['gold']['action']}: no answer"
    return None


@pytest.mark.skipif(PATH is None, reason="SET_A_FILE is not set")
async def test_set_a(engine: AsyncEngine, database_url: str, capsys: Any) -> None:
    assert PATH
    rows = [json.loads(line) for line in Path(PATH).read_text("utf-8").splitlines() if line]
    rows = [row for row in rows if row["gold"]["action"] != "no_reply"]
    assert len(rows) == 279
    shops: OpenShop = partial(open_shop, engine, database_url)
    total: Counter[str] = Counter()
    right: Counter[str] = Counter()
    wrong: Counter[str] = Counter()
    details: list[str] = []
    async with shops() as shop:
        assert shop.time
        for row in rows:
            shop.time.clock.at = MONDAY
            problem = await play(shop, row)
            for group in ("all", row["language"], "locked" if is_locked(row) else "tuning"):
                total[group] += 1
                right[group] += problem is None
            if problem:
                wrong[problem] += 1
                if not is_locked(row):
                    details.append(f"{row['conversation_id']} {problem}")
    with capsys.disabled():
        print()
        for group in total:
            print(f"SET A {group}: {right[group]} of {total[group]}")
        for problem, count in wrong.most_common():
            print(f"SET A mismatch {count} x {problem}")
        print("\n".join(details))
    assert right["all"] >= GATE * total["all"], wrong
