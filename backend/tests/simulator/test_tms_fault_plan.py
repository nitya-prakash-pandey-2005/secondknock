"""Which call gets a fault. What each fault does is in test_tms_faults.py."""

import pytest

from tms_simulator.faults import Fault, FaultPicker, FaultPlan, FaultRule, Operation


def picks(plan: FaultPlan, *operations: Operation) -> list[Fault | None]:
    picker = FaultPicker(plan)
    return [picker.next(operation) for operation in operations]


def test_an_empty_plan_never_fails() -> None:
    assert picks(FaultPlan(), *[Operation.REATTEMPT] * 3) == [None, None, None]


def test_the_second_reattempt_can_be_named() -> None:
    plan = FaultPlan(
        script=[FaultRule(Fault.LOST_RESPONSE, operation=Operation.REATTEMPT, nth=2)],
    )
    calls = [Operation.REATTEMPT, Operation.ADDRESS, Operation.REATTEMPT, Operation.REATTEMPT]
    assert picks(plan, *calls) == [None, None, Fault.LOST_RESPONSE, None]


def test_a_rule_without_an_operation_counts_every_call() -> None:
    plan = FaultPlan(script=[FaultRule(Fault.ERROR_BEFORE, nth=2)])
    calls = [Operation.SHIPMENT, Operation.RTO, Operation.RTO]
    assert picks(plan, *calls) == [None, Fault.ERROR_BEFORE, None]


def test_a_rule_without_nth_or_rate_hits_every_matching_call() -> None:
    plan = FaultPlan(script=[FaultRule(Fault.ERROR_AFTER, operation=Operation.RTO)])
    calls = [Operation.RTO, Operation.SHIPMENT, Operation.RTO]
    assert picks(plan, *calls) == [Fault.ERROR_AFTER, None, Fault.ERROR_AFTER]


def test_the_first_matching_rule_wins_and_later_rules_still_count() -> None:
    plan = FaultPlan(
        script=[
            FaultRule(Fault.LOST_RESPONSE, nth=1),
            FaultRule(Fault.TIMEOUT, nth=1),
            FaultRule(Fault.SLOW, nth=2),
        ]
    )
    assert picks(plan, *[Operation.RTO] * 3) == [Fault.LOST_RESPONSE, Fault.SLOW, None]


def test_a_rate_is_repeatable_for_a_seed_and_differs_between_seeds() -> None:
    script = [FaultRule(Fault.ERROR_BEFORE, rate=0.3)]
    calls = [Operation.LIST_NDR] * 1000
    first = picks(FaultPlan(seed=1, script=script), *calls)
    assert first == picks(FaultPlan(seed=1, script=script), *calls)
    assert first != picks(FaultPlan(seed=2, script=script), *calls)
    assert 240 < first.count(Fault.ERROR_BEFORE) < 360


@pytest.mark.parametrize(
    ("nth", "rate"),
    [(0, None), (-1, None), (None, 0.0), (None, 1.1), (1, 0.5)],
)
def test_a_rule_that_could_never_do_what_it_says_is_refused(
    nth: int | None, rate: float | None
) -> None:
    with pytest.raises(ValueError, match=r"nth|rate"):
        FaultRule(Fault.SLOW, nth=nth, rate=rate)
