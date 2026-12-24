"""Random decisions, faults, crashes, recoveries and two workers at once.

JudgedOutbox checks with the courier at the end of every round. The rules below add what must
hold between the rounds, for every decision so far.
"""

import asyncio
import uuid
from collections import Counter
from contextlib import suppress
from typing import Any

import pytest
from hypothesis import HealthCheck, settings
from hypothesis import strategies as st
from hypothesis.stateful import (
    RuleBasedStateMachine,
    initialize,
    invariant,
    precondition,
    rule,
    run_state_machine_as_test,
)
from sqlalchemy.ext.asyncio import AsyncEngine

from integration.outbox_support import (
    ADDRESS,
    BAD_ADDRESS,
    EVENING,
    MORNING,
    PREPAID,
    RTO,
    STOP,
    SUNDAY,
    Desk,
    Killed,
    desk,
)
from secondknock.contracts import WriteIntent, WriteOp
from secondknock.db.engine import create_engine
from secondknock.db.models import OutboxWrite
from secondknock.outbox.store import Refused, Result, Settled, Trouble, Withdrawn
from tms_simulator.faults import Fault, FaultPlan, FaultRule

DECISIONS: list[tuple[WriteIntent, ...]] = [
    (MORNING,),
    (EVENING,),
    (RTO,),
    (ADDRESS, MORNING),
    (ADDRESS, PREPAID, EVENING),
    (BAD_ADDRESS, MORNING),
    (PREPAID, SUNDAY),
    (MORNING, STOP),
]
FAULTS = st.builds(
    FaultRule,
    # Not TIMEOUT: it takes real time, and for us it is the same as a lost response.
    fault=st.sampled_from([fault for fault in Fault if fault is not Fault.TIMEOUT]),
    rate=st.sampled_from([0.1, 0.4, 0.9]),
)
PLANS = st.builds(
    FaultPlan,
    seed=st.integers(0, 1000),
    script=st.lists(FAULTS, max_size=3),
    slow_seconds=st.just(0.0),
    retry_after_seconds=st.sampled_from([1, 30]),
)
NEVER_WRITTEN = {"rejected", "dropped"}
VISITS = {"reattempt", "rto"}


class OutboxMachine(RuleBasedStateMachine):
    database_url: str
    examples = 0

    def __init__(self) -> None:
        super().__init__()
        self.runner = asyncio.Runner()
        self.told: Counter[Any] = Counter()
        self.stopped = False

    def run(self, work: Any) -> Any:
        return self.runner.run(work)

    @initialize(plan=PLANS)
    def open(self, plan: FaultPlan) -> None:
        type(self).examples += 1

        async def start() -> Desk:
            self.engine: AsyncEngine = create_engine(self.database_url)
            self.context = desk(self.engine, plan)
            return await self.context.__aenter__()

        self.shop: Desk = self.run(start())

    @precondition(lambda self: not self.stopped)
    @rule(writes=st.sampled_from(DECISIONS))
    def customer_confirms(self, writes: tuple[WriteIntent, ...]) -> None:
        self.stopped = STOP in writes
        self.run(self.shop.confirm(*writes))

    @precondition(lambda self: not self.stopped)
    @rule()
    def customer_says_stop(self) -> None:
        self.stopped = True
        self.run(self.shop.confirm(STOP))

    @precondition(lambda self: not self.stopped)
    @rule()
    def customer_stops_elsewhere(self) -> None:
        self.stopped = True
        self.shop.stop_elsewhere()

    @rule(ops=st.sets(st.sampled_from(sorted(WriteOp)), min_size=1))
    def customer_changes_their_mind(self, ops: set[WriteOp]) -> None:
        for taken in self.run(self.shop.withdraw(*ops)):
            assert taken.write.op is not WriteOp.OPT_OUT

    @rule(seconds=st.sampled_from([1, 9, 70]))
    def api_drains(self, seconds: float) -> None:
        self.run(self.shop.drain(seconds))

    @rule(call=st.integers(1, 3), wrote=st.booleans())
    def api_dies(self, call: int, wrote: bool) -> None:
        self.shop.outbox.kill_after_send = call if wrote else 0
        self.shop.outbox.kill_before_send = 0 if wrote else call
        with suppress(Killed):
            self.run(self.shop.drain())
        self.shop.outbox.kill_after_send = self.shop.outbox.kill_before_send = 0

    @rule()
    def two_processes_drain(self) -> None:
        async def both() -> None:
            await asyncio.gather(
                self.shop.drain(), self.shop.drain(outbox=self.shop.second_outbox())
            )

        self.run(both())

    @rule(seconds=st.sampled_from([5, 60, 301]))
    def time_passes(self, seconds: float) -> None:
        self.shop.wait(seconds)

    @rule(engine_dies=st.booleans())
    def worker_recovers(self, engine_dies: bool) -> None:
        async def work() -> None:
            async for report in self.shop.outbox.recover(self.shop.client_for):
                if engine_dies:
                    return
                assert report.is_final
                decision = report.result.decision_id
                # The API and the worker both know the outcome, and both want to tell it.
                firsts = await asyncio.gather(self.shop.tell(decision), self.shop.tell(decision))
                self.told[decision] += sum(firsts)
                await self.check_result(report.result)

        self.run(work())

    def repeats(self, rows: list[OutboxWrite]) -> set[uuid.UUID]:
        """Settled without a request, because the customer took the same thing back too late."""
        keys = {effect.idempotency_key for effect in self.shop.effects}
        found = set()
        for row in rows:
            if row.state != "settled" or str(row.idempotency_key) in keys:
                continue
            group = VISITS if row.op in VISITS else {row.op}
            before = [r for r in rows if r.seq < row.seq and r.op in group and r.state == "settled"]
            last = max(before, key=lambda r: r.seq)
            assert (last.op, last.payload) == (row.op, row.payload)
            assert last.error_code == Trouble.WITHDRAWN
            found.add(row.id)
        return found

    async def check_result(self, result: Result) -> None:
        """What the customer hears must be true at the courier."""
        rows = [row for row in await self.shop.rows() if row.decision_id == result.decision_id]
        keys = {effect.idempotency_key for effect in self.shop.effects}
        repeats = self.repeats(await self.shop.rows())
        done = [str(row.idempotency_key) in keys or row.id in repeats for row in rows]
        if isinstance(result, Settled):
            assert all(done)
        if isinstance(result, Refused):
            position = [row.op for row in rows].index(result.op)
            for number, row in enumerate(rows):
                if row.error_code != Trouble.WITHDRAWN:
                    assert done[number] == (number < position)
        if isinstance(result, Withdrawn):
            assert [row.op for row, happened in zip(rows, done, strict=True) if happened] == list(
                result.done
            )

    @invariant()
    def the_courier_and_the_outbox_agree(self) -> None:
        if not hasattr(self, "shop"):
            return
        assert self.shop.outbox.judge.wrong == []
        rows = {str(row.idempotency_key): row for row in self.run(self.shop.rows())}
        effects = self.shop.effects
        per_key = Counter(effect.idempotency_key for effect in effects)
        assert all(count == 1 for count in per_key.values())
        for effect in effects:
            row = rows[str(effect.idempotency_key)]
            assert (row.op, row.payload) == (effect.operation.value, effect.payload)
            assert row.state not in NEVER_WRITTEN
        repeats = self.repeats(list(rows.values()))
        for key, row in rows.items():
            if row.state == "settled":
                assert per_key[key] == 1 or row.id in repeats
        order = [rows[str(effect.idempotency_key)].seq for effect in effects]
        assert order == sorted(order)
        # Every attempt of a write sent the same bytes.
        assert len({(s.key, s.path, s.body) for s in self.shop.road.writes}) == len(
            {s.key for s in self.shop.road.writes}
        )

    def teardown(self) -> None:
        if hasattr(self, "shop"):
            try:
                self.finish()
            finally:
                self.run(self.context.__aexit__(None, None, None))
                self.run(self.engine.dispose())
        self.runner.close()

    def finish(self) -> None:
        """The worker alone brings everything to an end, and each decision is told once."""
        for _ in range(60):
            self.time_passes(301)
            self.worker_recovers(engine_dies=False)
            rows = self.run(self.shop.rows())
            if all(row.reported_at for row in rows):
                break
        self.the_courier_and_the_outbox_agree()
        assert {row.decision_id for row in rows} == set(self.told)
        assert set(self.told.values()) <= {1}


@pytest.fixture
def machine(database_url: str) -> type[OutboxMachine]:
    return type("Machine", (OutboxMachine,), {"database_url": database_url})


def test_no_order_of_events_breaks_the_promise(machine: type[OutboxMachine]) -> None:
    run_state_machine_as_test(
        machine,
        settings=settings(
            max_examples=60,
            stateful_step_count=12,
            deadline=None,
            suppress_health_check=list(HealthCheck),
        ),
    )
    assert machine.examples >= 60
