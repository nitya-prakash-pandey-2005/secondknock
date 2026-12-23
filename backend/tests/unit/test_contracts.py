from dataclasses import FrozenInstanceError

import pytest

from secondknock.contracts import Facts, Reason, Slot, WriteOp


def test_known_reason_codes_match_the_tms() -> None:
    assert Reason.parse("ADDRESS_ISSUE") is Reason.ADDRESS


def test_an_unknown_reason_code_does_not_crash() -> None:
    assert Reason.parse("NONSENSE") is Reason.OTHER


def test_write_operations_are_the_tms_paths() -> None:
    assert {op.value for op in WriteOp} == {
        "address",
        "payment-mode",
        "reattempt",
        "rto",
        "opt-out",
    }


def test_facts_cannot_be_changed_in_place() -> None:
    facts = Facts()
    with pytest.raises(FrozenInstanceError):
        facts.slot = Slot.EVENING  # type: ignore[misc]
