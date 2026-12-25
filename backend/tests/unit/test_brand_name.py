"""The shop's name comes from the courier, so it is outside text in our own messages."""

from datetime import date, datetime
from decimal import Decimal

import pytest

from secondknock.clock import IST
from secondknock.contracts import (
    BrandPolicy,
    ConversationState,
    DecisionContext,
    Intent,
    Language,
    Lifecycle,
    Question,
    Reason,
    TemplateRef,
    Understanding,
)
from secondknock.conversation.opening import open_for
from secondknock.decisions.decide import decide
from secondknock.replies.render import catalogue, render, render_message
from secondknock.safety.promises import find_promises
from secondknock.tms.brand_name import MOST_LETTERS, shown_brand
from secondknock.tms.models import NdrEvent, ShipmentState

TODAY = date(2026, 12, 22)
NOW = datetime(2026, 12, 22, 10, tzinfo=IST)


@pytest.mark.parametrize(
    ("name", "shown"),
    [
        ("Example Shop", "Example Shop"),
        ("  Example \n Shop ", "Example Shop"),
        ("Dr. Example's Tea & Co", "Dr. Example's Tea & Co"),
        ("H&M", "H&M"),
        ("24 Seven", "24 Seven"),
        ("उदाहरण दुकान", "उदाहरण दुकान"),
        ("உதாரணக் கடை", "உதாரணக் கடை"),
        ("Ｅｘａｍｐｌｅ", "Example"),
        ("x" * MOST_LETTERS, "x" * MOST_LETTERS),
        ("x" * (MOST_LETTERS + 1), None),
        (None, None),
        ("", None),
        (" . ", None),
        ("12345", None),
        ("Call 9000000001", None),
        ("shop.example", None),
        ("https://shop.example", None),
        ("<b>Shop</b>", None),
        ("{amount}", None),
        ("Shop\u202eevil", None),
        ("Free Delivery Shop", None),
        ("Discount Hub", None),
    ],
)
def test_only_a_plain_name_is_shown(name: str | None, shown: str | None) -> None:
    assert shown_brand(name) == shown


def opening(
    brand: str | None = "Example Shop",
    mode: str | None = "COD",
    amount: str | None = "899.00",
    status: str = "NDR",
) -> tuple[TemplateRef, ...]:
    event = NdrEvent(
        ndr_id="N1",
        awb="A1",
        reason_code="CUSTOMER_NOT_REACHABLE",
        status="open" if status == "NDR" else "closed",
        brand=brand,
        cod_amount=Decimal(amount) if amount else None,
    )
    shipment = ShipmentState(awb="A1", status=status, payment_mode=mode)
    return open_for(event, shipment, BrandPolicy(), TODAY).replies


NAMED = TemplateRef("title_brand", {"brand": "Example Shop"})
WITH_CASH = TemplateRef("title_brand_cash", {"brand": "Example Shop", "amount": "899"})


def test_the_first_message_says_whose_parcel_it_is_and_what_it_costs() -> None:
    title, question = opening()
    assert title == WITH_CASH
    assert question.key == "open_not_reachable"
    text = render_message(opening(), Language.EN)
    assert text.startswith("Your parcel from Example Shop, cash on delivery: Rs 899\nHello!")


@pytest.mark.parametrize(
    ("mode", "amount"),
    [("PREPAID", "899"), ("PREPAID_PENDING", "899"), (None, "899"), ("COD", None), ("COD", "0")],
)
def test_no_cash_is_named_when_there_is_none_to_pay(mode: str | None, amount: str | None) -> None:
    assert opening(mode=mode, amount=amount)[0] == NAMED


@pytest.mark.parametrize("status", ["RTO_CONFIRMED", "DELIVERED"])
def test_nothing_to_pay_after_it_is_settled(status: str) -> None:
    assert [ref.key for ref in opening(status=status)][:2] == ["title_brand", "open_greeting"]


@pytest.mark.parametrize("brand", [None, "shop.example"])
def test_without_a_name_the_message_is_as_before(brand: str | None) -> None:
    assert [ref.key for ref in opening(brand)] == ["open_not_reachable"]


def ask(question: Question, brand: str | None, *, returned: bool = False) -> list[TemplateRef]:
    state = ConversationState(Lifecycle.AWAITING_CUSTOMER, Reason.NOT_REACHABLE, Language.EN)
    ctx = DecisionContext(NOW, "Pune", brand=brand)
    if returned:
        cancel = Understanding(frozenset({Intent.CANCEL}), "rule")
        yes = Understanding(frozenset({Intent.CONFIRM}), "rule")
        state = decide(decide(state, cancel, ctx).state, yes, ctx).state
    asked = Understanding(frozenset({Intent.UNKNOWN}), "rule", question=question)
    return list(decide(state, asked, ctx).replies)


def test_who_we_are_includes_the_shop() -> None:
    named = TemplateRef("answer_who_brand", {"brand": "Example Shop"})
    assert ask(Question.WHO, "Example Shop")[0] == named
    assert ask(Question.WHO, "Example Shop", returned=True)[0].key in (named.key, "received")
    assert ask(Question.WHO, None)[0] == TemplateRef("answer_who")


@pytest.mark.parametrize("language", Language)
def test_the_seller_may_be_named_but_never_the_goods(language: Language) -> None:
    for ref in (NAMED, WITH_CASH, TemplateRef("answer_who_brand", {"brand": "Example Shop"})):
        text = render(ref, language)
        assert "Example Shop" in text
        assert find_promises(text) == []
    # The courier tells us the items, so "we do not know" would not be true.
    assert not {"items", "item"} & set(catalogue(language).replies)
    assert ask(Question.CONTENTS, "Example Shop")[0] == TemplateRef("answer_contents")
