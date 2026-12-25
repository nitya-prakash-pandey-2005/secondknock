"""The README shows one question and eight answers to it. Here the product answers each of them."""

import re
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import pytest

from secondknock.contracts import BrandPolicy, Decision, DecisionContext, Language, Reason
from secondknock.decisions.decide import decide, open_conversation
from secondknock.understanding.pipeline import read_with_rules

README = Path(__file__).resolve().parents[3] / "README.md"
NOW = datetime.fromisoformat("2026-12-29T10:00:00+05:30")

# What the README says is recorded: the courier actions, and the last thing the customer reads.
MEANS = {
    "Booked": (["reattempt"], None),
    "Nothing yet": ([], "confirm"),
    "Nothing, a person takes over": ([], "handover"),
    "Only the STOP": (["opt-out"], None),
}


def rows() -> list[tuple[str, str]]:
    text = README.read_text("utf-8")
    table = text.split("| The customer answers |", 1)[1].split("\n\n", 1)[0]
    return re.findall(r"^\| `([^`]+)` \| \*\*([^*]+)\*\* \|", table, re.MULTILINE)


def answer(text: str) -> Decision:
    """The parcel failed, the customer wished for tomorrow morning, and we asked: is this correct?"""
    context = DecisionContext(
        now=NOW, city="Mumbai", policy=BrandPolicy(), cod_amount=Decimal(1299), payment_mode="COD"
    )
    said = open_conversation(Reason("CUSTOMER_NOT_REACHABLE"), Language.HINGLISH, BrandPolicy())
    for line in ("kal subah bhej do", text):
        read = read_with_rules(line, False, NOW.date(), said.replies)
        said = decide(said.state, read, context)
    return said


def test_the_readme_has_all_eight() -> None:
    assert len(rows()) == 8
    assert {outcome for _, outcome in rows()} == set(MEANS)


@pytest.mark.parametrize(("text", "outcome"), rows())
def test_the_product_does_what_the_readme_says(text: str, outcome: str) -> None:
    result = answer(text)
    writes, last = MEANS[outcome]
    assert [write.op.value for write in result.writes] == writes
    if last:
        assert result.replies[-1].key == last
