import pytest

from secondknock.tms.remarks import Remark, name_of_remark


@pytest.mark.parametrize(
    ("text", "name"),
    [
        ("No answer on phone", Remark.NO_ANSWER),
        ("Phone SWITCHED OFF", Remark.NO_ANSWER),
        ("Customer wants it later", Remark.ASKED_FOR_LATER),
        ("No cash at home", Remark.NO_CASH),
        ("Wrong pin code on the label", Remark.WRONG_PINCODE),
        ("House number missing", Remark.INCOMPLETE_ADDRESS),
        ("Cannot locate the street", Remark.PLACE_NOT_FOUND),
        ("Parcel refused", Remark.REFUSED_AT_DOOR),
        # Narrower than a refusal: they say that it is not theirs.
        ("Refused, they did not order it", Remark.NOT_ORDERED),
    ],
)
def test_a_remark_gets_one_of_our_names(text: str, name: Remark) -> None:
    assert name_of_remark(text) is name


@pytest.mark.parametrize("text", [None, "", "Call Rosalind on 9000000012", "<b>dog</b>"])
def test_what_fits_nothing_is_left_out(text: str | None) -> None:
    assert name_of_remark(text) is None
