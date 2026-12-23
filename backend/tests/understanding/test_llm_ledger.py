"""The budget keeps a part for the evaluation, and a record does not show the message."""

from hypothesis import given
from hypothesis import strategies as st

from secondknock.understanding.llm_ledger import CallBudget, LlmCall, Outcome, ProviderName


def test_evaluation_still_has_its_calls_after_everyone_else_used_theirs() -> None:
    budget = CallBudget(calls=5, reserved_for_evaluation=2)
    others = [budget.take(evaluation=False) for _ in range(10)]
    evaluation = [budget.take(evaluation=True) for _ in range(10)]
    assert (others.count(True), evaluation.count(True)) == (3, 2)


def test_evaluation_can_use_the_whole_budget() -> None:
    budget = CallBudget(calls=5, reserved_for_evaluation=2)
    assert [budget.take(evaluation=True) for _ in range(6)] == [True] * 5 + [False]


def test_calls_by_the_evaluation_do_not_shrink_the_share_of_others_twice() -> None:
    budget = CallBudget(calls=5, reserved_for_evaluation=2)
    for _ in range(2):
        assert budget.take(evaluation=True)
    assert [budget.take(evaluation=False) for _ in range(4)] == [True, True, True, False]


@given(st.integers(0, 9), st.integers(0, 9), st.lists(st.booleans(), max_size=30))
def test_the_budget_is_never_exceeded(calls: int, reserved: int, order: list[bool]) -> None:
    budget = CallBudget(calls, reserved)
    taken = [evaluation for evaluation in order if budget.take(evaluation=evaluation)]
    assert len(taken) <= calls
    assert taken.count(False) <= max(0, calls - reserved)


def test_a_record_does_not_show_the_message_in_its_repr() -> None:
    call = LlmCall(
        provider=ProviderName.GROQ,
        model="m",
        outcome=Outcome.OK,
        masked_text="the box was torn",
    )
    assert "torn" not in repr(call)
